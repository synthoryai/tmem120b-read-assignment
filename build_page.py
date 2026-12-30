"""Render the reviewed article or a local report. No computation is run on import."""
import csv
from html import escape
import json
from pathlib import Path

from compare_results import fields

ROOT = Path(__file__).resolve().parent


def invalid(n):
    raise ValueError("Invalid number "+n)


def load(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8-sig"), object_pairs_hook=fields, parse_constant=invalid)


def value(data, path):
    for key in path.split("/"):
        data = data[int(key)] if isinstance(data,list) else data[key]
    if type(data) not in (int,float):
        raise ValueError("Figure needs a number at "+path)
    return data


def flatten(data, prefix=""):
    if isinstance(data, (dict,list)):
        seq = sorted(data.items()) if isinstance(data,dict) else enumerate(data)
        for k,v in seq:
            yield from flatten(v, prefix+"/"+str(k))
    else:
        yield prefix, type(data).__name__, data


def panel(data, figure, i):
    fmt = lambda x: f"{x:.{figure['digits']}f}".replace("-", "−")
    threshold = figure.get("threshold")
    points = [0]
    if threshold is not None:
        points.append(threshold)
    rows = []
    for label, *paths in figure["rows"]:
        vals = [value(data,p) for p in paths]
        if len(vals) not in (1,3) or (len(vals)==3 and not vals[1]<=vals[0]<=vals[2]):
            raise ValueError("Invalid interval")
        rows.append((escape(label),vals))
        points.extend(vals)
    a,b = min(points),max(points)
    span = (b-a) or 1
    lo,hi = a-span*.05, b+span*.05
    def pos(x):
        return 100*(x-lo)/(hi-lo)
    def spanbar(l,h):
        return f"left:{pos(l):.5f}%;width:{pos(h)-pos(l):.5f}%"
    html = [f'<section id="figure{i}" class="panel" aria-labelledby="heading{i}"><h3 id="heading{i}">{escape(figure["title"])}</h3>',
            f'<p class="caption">{escape(figure["caption"])}</p>']
    for label, vals in rows:
        x=vals[0]
        readout=fmt(x)
        if len(vals)==3:
            readout+=f' <span>({fmt(vals[1])} to {fmt(vals[2])})</span>'
        chart=f'<i class="zero" style="left:{pos(0):.5f}%"></i>'
        if threshold is not None:
            chart+=f'<i class="target" style="left:{pos(threshold):.5f}%"></i>'
        if len(vals)==3:
            chart+=f'<i class="interval" style="{spanbar(*vals[1:])}"></i>'
        else:
            chart+=f'<i class="bar" style="{spanbar(min(0,x),max(0,x))}"></i>'
        chart+=f'<i class="point" style="left:{pos(x):.5f}%"></i>'
        html.append(f'<div class="row"><div class="lab">{label}</div><div class="track" aria-hidden="true">{chart}</div><div class="val">{readout}</div></div>')
    html.append(f'<div class="axis" aria-hidden="true"><span>{fmt(a)}</span><span>{escape(figure["axis"])}</span><span>{fmt(b)}</span></div>')
    if threshold is not None:
        html.append(f'<p class="key">Dashed line · {escape(figure["threshold_label"])} {fmt(threshold)}</p>')
    html.append('</section>')
    return "".join(html)


def export(data, folder, receipt=None):
    m=load("article.json")
    repo="https://github.com/synthoryai/"+m["repo"]
    site="https://synthoryai.github.io/"+m["repo"]+"/"
    folder.mkdir(exist_ok=True,parents=True)
    def put(name,text):
        (folder/name).write_bytes(text.encode("utf8"))
    put("evidence.json",json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n")
    with (folder/"estimates.csv").open("w",encoding="utf8",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["field","type","value"])
        writer.writerows(flatten(data))
    figs=m["figures"]
    buttons="".join(f'<button data-view="figure{i}" aria-controls="figure{i}" aria-pressed="{str(i==0).lower()}">{escape(f["tab"])}</button>' for i,f in enumerate(figs))
    charts="".join(panel(data,figure,i) for i,figure in enumerate(figs))
    refs="".join(f'<li><a href="{escape(url)}">{escape(label)}</a></li>' for label,url in m["refs"])
    def get(k):
        return escape(m[k])
    if receipt:
        commit=receipt["commit"]
        source=repo+"/tree/"+commit if commit!="unknown" else repo
        revision = (f'<a href="{source}">{commit[:12]}</a>' if receipt["run"]
                    else f'<code>{escape(commit[:12])}</code>')
        label=escape(receipt["execution"])+" · "+escape(receipt["system"])+" · Python "+escape(receipt["python"])
        run=f'<a href="{escape(receipt["run"])}">Exact execution</a>' if receipt["run"] else ""
        evidence=f"""<aside><b>✓ Computationally reproduced</b> · {receipt['matched_fields']} scalar fields matched
        <p>{label} · {revision} {'with local changes' if receipt['modified'] else ''} {run}</p>
        <a href="verification.json">Verification receipt</a> · <a href="{site}">Published article</a></aside>"""
        where="Recalculated report"
    else:
        source=repo
        evidence=f"""<p>These are the reviewed reference estimates. The full Python run produces a new report with its own commit, execution time and comparison count. <a href="{repo}/actions/workflows/verify.yml">View verification runs</a> and their downloadable receipts.</p>"""
        where="Research article"
        put(".nojekyll","")
    css=(ROOT/"article.css").read_text(encoding="utf8")
    js=(ROOT/"controls.js").read_text(encoding="utf8")
    page=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{get("title")} · Synthory</title><meta name="description" content="{get("lead")}">
<meta property="og:title" content="{get("title")} · Synthory">
<meta property="og:description" content="{get("lead")}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{get("title")} · Synthory">
<meta name="twitter:description" content="{get("lead")}">
<style>{css}</style></head>
<body><header><nav><strong>Synthory</strong><span>Research / {where}</span><a href="{repo}">GitHub ↗</a></nav>
<div class="hero"><small>{get("field")}</small><h1>{get("title")}</h1><p>{get("lead")}</p></div></header>
<main>
<div class="meta"><span>{get("units")}</span><a href="#verify">{get("level")} ↓</a></div>
<article id="chart"><div class="tools"><div role="group" aria-label="Figure views">{buttons}</div><button id="zoom" aria-pressed="false">Enlarge</button></div>{charts}
<div class="links"><a href="estimates.csv" download>All estimates · CSV</a><a href="evidence.json" download>Results · JSON</a><a href="#sources">Data sources ↓</a></div></article>
<section><small>Abstract</small><h2>What did the study test?</h2>
<p><b>Question.</b> {get("question")}</p><p><b>Methods.</b> {get("method")} <a href="{repo}/blob/main/METHODS.md">Analysis specification</a> · <a href="#sources">Source records</a></p>
<p><b>Results.</b> {get("results")} <a href="evidence.json">Estimates</a></p>
<p><b>Conclusion.</b> {get("lead")}</p></section>
<section><small>Interpretation</small><h2>What limits the conclusion?</h2><p>{get("limit")} <a href="#sources">Study context</a></p>
<h3>Additional checks</h3><p>{get("checks")} <a href="estimates.csv">Inspect the calculations</a></p>
<h3>Next test</h3><p>{get("next")}</p></section>
<section id="verify"><small>Computational verification</small><h2>{get("level")}</h2>
<p>{get("scope")}</p><p><b>Starting point.</b> {get("source")}</p>{evidence}
<pre>python reproduce.py</pre><p>Use Python 3.13 with the <a href="{repo}#reproduce">documented environment</a>. The comparison counts scalar fields, including labels and decisions. A match establishes computational agreement only.</p>
<div class="links"><a href="{repo}/blob/main/inputs.json">Input hashes</a><a href="{repo}/blob/main/study.py">Analysis code</a><a href="{repo}/actions">Run history</a></div></section>
<section id="sources"><small>Sources and acknowledgments</small><h2>Data and prior work</h2><ul>{refs}</ul>
<p>We thank the participants, study investigators and data providers. Synthory conducted the secondary analysis. Internal AI review covered the methods, interpretation and citations. External peer review and clinical validation are outside this release.</p></section>
<footer>Synthory · Research use only · <a href="#chart">Return to figure ↑</a></footer>
</main><script>{js}</script></body></html>"""
    put("index.html",page)


if __name__ == "__main__":
    export(load("expected.json"), ROOT/"docs")
