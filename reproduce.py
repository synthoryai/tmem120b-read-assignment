"""Clean Python reproduction with immutable inputs, results and release targets."""
from pathlib import Path
from time import monotonic, sleep
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid

from compare_results import check, fields
from build_page import export, load, ROOT

WORK = ROOT / "work"
CACHE = WORK / "cache"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def version():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT.resolve():
            return "unknown", None
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except (OSError, subprocess.CalledProcessError):
        return "unknown", None


class Display:
    def __init__(self, online):
        self.start = monotonic()
        self.tty = sys.stdout.isatty()
        self.last = -10
        self.lines = 0
        self.index = 0
        self.steps = ["Computing environment", "Public data retrieval" if online else "Bundled input inventory",
                      "File integrity", "Study analysis and identity checks",
                      "Frozen result comparison", "Aggregate files and local report"]

    def update(self, index, fraction=0., detail="", force=False):
        self.index = index
        now = monotonic()
        if not force and now-self.last < (.3 if self.tty else 5):
            return
        self.last = now
        lo, hi = (0, 4, 39, 45, 91, 96, 100, 100)[index:index+2]
        pct = min(100 if index == 6 else 99, int(lo+(hi-lo)*max(0., min(1., fraction))))
        blocks = "🟩"*(pct//10) + "⬜"*(10-pct//10)
        title = f"Reproduction in progress — {pct}%"
        elapsed = f"Elapsed: {now-self.start:.1f} s"
        if self.tty:
            width = max(25, shutil.get_terminal_size((96, 24)).columns-4)
            frame = [title, blocks, elapsed]
            for j, step in enumerate(self.steps):
                mark = "✓" if j < index else "⏳" if j == index else "○"
                frame.append(f"{mark} {step}" + (f" — {detail}" if detail and index == j else ""))
            prefix = f"\033[{self.lines}A" if self.lines else ""
            print(prefix + "\n".join("\033[2K"+s[:width] for s in frame), flush=True)
            self.lines = len(frame)
        else:
            label = self.steps[index] if index < len(self.steps) else "All stages complete"
            print(title, blocks, elapsed, "·", label, detail, flush=True)


def integrity(path, spec):
    require(path.stat().st_size == spec["bytes"], f"Size mismatch for {path.name}")
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    require(sha == spec["sha256"], f"SHA-256 mismatch for {path.name}")


def acquire(specs, display):
    CACHE.mkdir(parents=True, exist_ok=True)
    result = {}
    tally = {"downloaded": 0, "cached": 0, "bundled": 0}
    total = sum(s["bytes"] for s in specs.values())
    require(total > 0, "Missing input inventory")
    for name, spec in specs.items():
        require(name == Path(name).name and name not in ("", ".", "..") and "/" not in name and "\\" not in name,
                "Unsafe input name")
        url = spec.get("url")
        target = CACHE/name if url else ROOT/"inputs"/name
        done = sum(tally.values())
        if not url or target.exists():
            integrity(target, spec)
            tally["cached" if url else "bundled"] += spec["bytes"]
        else:
            require(url.startswith("https://"), "HTTPS input required")
            for attempt in range(4):
                temp = target.with_name(name+"."+uuid.uuid4().hex+".partial")
                try:
                    req = urllib.request.Request(url, headers={"User-Agent":"SynthoryResearch/1.0 (public reproduction)"})
                    with urllib.request.urlopen(req, timeout=120) as incoming, temp.open("xb") as stream:
                        require(incoming.geturl().startswith("https://"), "Unexpected download redirect")
                        count = 0
                        while chunk := incoming.read(1024*512):
                            count += len(chunk)
                            require(count <= spec["bytes"], f"Unexpected size for {name}")
                            stream.write(chunk)
                            display.update(1, (done+count)/total, f"{name} {count:,}/{spec['bytes']:,} B")
                    integrity(temp, spec)
                    temp.replace(target)
                    tally["downloaded"] += count
                    break
                except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                    if attempt == 3:
                        raise RuntimeError(f"Download failed for {name}") from exc
                    sleep(2**attempt)
                finally:
                    temp.unlink(missing_ok=True)
        result[name] = target
        display.update(1, sum(tally.values())/total, f"{len(result)}/{len(specs)} files", True)
    print("Input bytes ·", " · ".join(f"{n} {k:,}" for n,k in tally.items()), flush=True)
    display.lines = 0
    display.update(2, 0, "Rechecking all files", True)
    for name, path in result.items():
        integrity(path, specs[name])
    return result, tally


def strict(x):
    return json.loads(json.dumps(x, allow_nan=False), object_pairs_hook=fields)


def compare(reference, result, info):
    n = check(reference, result, "$", info["absolute"], info["relative"])
    require(n > 0, "No fields to verify")
    return n


def main():
    meta = load("article.json")
    specs = load("inputs.json")
    display = Display(any(x.get("url") for x in specs.values()))
    output = WORK/"report"
    WORK.mkdir(exist_ok=True)
    if output.exists():
        output.rename(WORK/("previous-"+uuid.uuid4().hex))
    try:
        display.update(0, 0, platform.python_version(), True)
        require(sys.version_info[:2] == (3, 13), "Use Python 3.13 as described in README")
        require(__debug__, "Do not run with Python optimization enabled")
        import study
        commit, changed = version()
        expected = load("expected.json")
        display.update(1, force=True)
        data, sizes = acquire(specs, display)
        display.update(3, force=True)
        def progress(fraction, message):
            display.update(3, fraction, message, True)
        observed = strict(study.run(data, progress))
        display.update(4, force=True)
        require(load("expected.json") == expected, "Reference changed during run")
        n = compare(expected, observed, meta)
        display.update(5, force=True)
        hosted = os.getenv("GITHUB_ACTIONS") == "true"
        env = "GitHub Actions" if hosted else "Local"
        run = None
        if hosted:
            run = "https://github.com/"+os.environ["GITHUB_REPOSITORY"]+"/actions/runs/"+os.environ["GITHUB_RUN_ID"]
        receipt = dict(commit=commit, modified=changed, execution=env, run=run,
                       python=platform.python_version(), system=platform.system(),
                       level=meta["level"], source=meta["source"], units=meta["units"],
                       bytes=sizes, matched_fields=n, total_fields=n)
        with tempfile.TemporaryDirectory(dir=WORK) as scratch:
            pending = Path(scratch)/"report"
            export(observed, pending, receipt)
            receipt["seconds_to_report"] = round(monotonic()-display.start, 3)
            (pending/"verification.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf8")
            require(not output.exists(), "Another run created a report")
            pending.rename(output)
        display.update(6, force=True)
        print("\n✓ Computationally reproduced")
        print("Verification level —", meta["level"])
        print("Data source —", meta["source"])
        print("Analysis units —", meta["units"])
        print(f"Matched results — {n}/{n} scalar fields (100%)")
        print("Execution environment —", env, platform.system(), "Python", platform.python_version())
        print("Revision —", commit, "(local modifications)" if changed else "")
        if run:
            print("Run —", run)
        print(f"Duration — {monotonic()-display.start:.2f} s")
        print("Report —", output/"index.html")
    except (Exception, KeyboardInterrupt) as exc:
        print("Reproduction stopped during", display.steps[min(display.index, 5)], type(exc).__name__, str(exc),
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
