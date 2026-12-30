"""TMEM120B across GEO deposits, library scaling rules and frozen assignment counts."""
import csv
import gzip
import hashlib
import math
import re
import tarfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np


ARMS = ("strict", "multimapping", "overlap")
TISSUES = ("T", "N")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def count_matrix(path):
    with gzip.open(path, "rt", encoding="ascii") as stream:
        label, *ids = next(stream).rstrip().split("\t")
        require(label == "GeneID" and len(ids) == len(set(ids)) == 95, "Invalid NCBI header")
        matrix = np.loadtxt(stream, dtype=np.int64, delimiter="\t", comments=None)
    require(matrix.shape == (39376, 96) and (matrix >= 0).all(), "Invalid NCBI matrix")
    genes = matrix[:, 0].tolist()
    require(len(set(genes)) == len(genes) and 144404 in genes, "Missing or repeated GeneID")
    return ids, matrix[:, 1:], genes.index(144404)


def roster(members, columns):
    by_label = {}
    for entry in members:
        match = re.fullmatch(r"(GSM\d+)_([TN])([1-9]\d*)-RNA\.txt\.gz", entry.name)
        require(match and entry.isfile(), "Unexpected deposited file")
        gsm, tissue, number = match.groups()
        key = (number, tissue)
        require(key not in by_label, "Duplicate pair and tissue label")
        by_label[key] = gsm
    numbers = sorted({k for k, _ in by_label})  # Preserve the frozen string order.
    require(len(numbers) == 72 and len(set(by_label.values())) == len(by_label) == 144,
            "Invalid series roster")
    require(set(columns) <= set(by_label.values()), "Unknown NCBI sample")
    keep = [k for k in numbers if all(by_label[k, t] in columns for t in TISSUES)]
    require(len(keep) == 47, "Incomplete common roster")
    keys = [(k, t) for k in keep for t in TISSUES]
    ids = [by_label[key] for key in keys]
    require(hashlib.sha256("\n".join(ids).encode("ascii")).hexdigest()
            == "8e676987b58697be09768ec7a0f945123da43c78fc7b9d28bef06a45b8ab52b1",
            "Public sample order differs from the assignment count roster")
    return keys, ids, len(numbers)


def deposited(path, columns, progress):
    values = []
    with tarfile.open(path, "r:") as bundle:
        keys, ids, total = roster(bundle.getmembers(), columns)
        for i, ((pair, tissue), gsm) in enumerate(zip(keys, ids, strict=True)):
            title = tissue + pair + "-RNA"
            with gzip.open(bundle.extractfile(f"{gsm}_{title}.txt.gz"), "rb") as stream:
                require(next(stream).strip() == f"geneid\t{title}_FPKM".encode(),
                        "Submitter header disagrees with file")
                hits = [float(row.split(b"\t")[1]) for row in stream if row.startswith(b"TMEM120B\t")]
            require(len(hits) == 1 and math.isfinite(hits[0]) and hits[0] >= 0,
                    "Missing, invalid or ambiguous TMEM120B")
            values.append(hits[0])
            if (i + 1) % 10 == 0 or i + 1 == len(ids):
                progress(.12 + .35 * (i + 1) / len(ids), f"Read {i + 1} of {len(ids)} deposited tables")
    return keys, ids, total, paired(np.log2(1 + np.asarray(values)))


def aligned_reads(path, keys):
    """Read only the sequencing statistics sheet and its shared string dictionary."""
    with ZipFile(path) as archive:
        sheets = ET.fromstring(archive.read("xl/workbook.xml")).findall(".//{*}sheet")
        require(sheets[1].get("name") == "Data2 Seq data statistics", "Wrong workbook")
        words = ["".join(x.itertext()) for x in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        rows = ET.fromstring(archive.read("xl/worksheets/sheet2.xml")).findall(".//{*}row")
    values = {}
    for row in rows:
        index = int(row.get("r"))
        if index < 3:
            continue
        fields = {}
        for cell in row:
            column = cell.get("r").removesuffix(str(index))
            if column in ("A", "B", "F", "I", "J", "N"):
                raw = cell.findtext("{*}v")
                fields[column] = words[int(raw)] if cell.get("t") == "s" else raw
        if index == 3:
            require(fields["F"] == fields["N"] == "RNA-seq aligned reads", "Wrong scale field")
            continue
        require(fields["A"] == fields["I"] and fields["B"] == "Tumor"
                and fields["J"] == "Native tissue", "Workbook tissue mismatch")
        for tissue, field in (("T", "F"), ("N", "N")):
            key = (fields["A"], tissue)
            require(key not in values, "Repeated sequencing record")
            values[key] = fields[field]
    out = np.array([int(values[key]) for key in keys], dtype=float)
    require((out > 0).all(), "Nonpositive scaling factor")
    return out


def paired(logs):
    return logs[::2] - logs[1::2]


def count(mask):
    return int(np.count_nonzero(mask))


def interval(values, draws):
    medians = np.median(values[draws], axis=1)
    lo, hi = np.quantile(medians, [.025, .975], method="linear")
    return dict(median=float(np.median(values)), ci_low=float(lo), ci_high=float(hi))


def effect(values, baseline, draws):
    return dict(**interval(values, draws), lower=count(values < 0), higher=count(values > 0),
                tied=count(values == 0), lower_to_higher=count((baseline < 0) & (values > 0)),
                higher_to_lower=count((baseline > 0) & (values < 0)))


def center(values, benchmark):
    require((values > 0).all() and np.isfinite(values).all(), "Invalid denominator")
    return values / np.exp(np.log(values).mean()) * benchmark


def scaling(matrix, target, aligned, draws):
    totals = matrix.sum(axis=0)
    require((totals > 0).all(), "Empty count column")
    benchmark = np.exp(np.log(totals).mean())
    positive = (matrix > 0).all(axis=1)
    detected = (matrix > 0).any(axis=1)
    logs = np.log(matrix[positive])
    ratios = np.exp(np.median(logs - logs.mean(axis=1, keepdims=True), axis=0))
    upper = np.quantile(matrix[detected], .75, axis=0, method="linear")
    denom = dict(cpm=totals, aligned_reads=center(aligned, benchmark),
                 median_of_ratios=center(ratios, benchmark), upper_quartile=center(upper, benchmark),
                 fixed_denominator=np.full(len(totals), benchmark))
    delta = {name: paired(np.log2(1 + matrix[target] * 1e6 / scale)) for name, scale in denom.items()}
    cpm = delta["cpm"]
    effects = {name: effect(values, cpm, draws) for name, values in delta.items()}
    for name, arm in effects.items():
        focal = matrix[target].astype(float)
        cross = focal[::2] * denom[name][1::2] - focal[1::2] * denom[name][::2]
        require(np.array_equal(np.sign(cross), np.sign(delta[name])), "Scale sign mismatch")
        arm["point_reversal"] = effects["cpm"]["median"] < 0 < arm["median"]
        arm["interval_supported_reversal"] = effects["cpm"]["ci_high"] < 0 < arm["ci_low"]
        arm["historical_size_reversal"] = (arm["interval_supported_reversal"]
                                           and arm["median"] >= .5 and arm["higher"] / len(cpm) >= .7)
    shift = interval(delta["aligned_reads"] - cpm, draws)
    report = dict(pairs=len(cpm), samples=len(totals), gene_id="144404", rows=len(matrix),
                  median_ratio_rows=count(positive), upper_quartile_rows=count(detected),
                  positive_tmem120b_samples=count(matrix[target] > 0),
                  effects=effects, aligned_minus_cpm=shift)
    return report, cpm, denom["aligned_reads"]


def reconstructed_counts(path, n):
    with path.open(newline="", encoding="utf8") as stream:
        reader = csv.reader(stream)
        require(next(reader) == [f"{arm}_{t}" for t in ("tumor", "adjacent") for arm in ARMS],
                "Wrong frozen count order")
        matrix = np.array(list(reader), dtype=float)
    require(matrix.shape == (n, 6) and np.isfinite(matrix).all() and (matrix >= 0).all(),
            "Invalid assignment table")
    counts = matrix.reshape(2 * n, 3)
    require((counts[:, 0] % 1 == 0).all() and (counts[:, 1] >= counts[:, 0]).all(),
            "Invalid strict or multimapping counts")
    require(count(counts[:, 0] > 0) >= 90, "Insufficient strict coverage")
    return counts


def verdict(a, b, shift):
    if a["ci_high"] < 0 < b["ci_low"] and shift["ci_low"] > 0:
        return "Supported"
    if a["ci_high"] < 0 and b["ci_high"] < 0:
        return "Weakened"
    return "Inconclusive"


def assignment(counts, scale, draws):
    logs = np.log2(1 + 1e6 * counts / scale[:, None])
    delta = paired(logs)
    strict = delta[:, 0]
    effects = {name: effect(values, strict, draws) for name, values in zip(ARMS, delta.T, strict=True)}
    shifts = {}
    for j, name in enumerate(ARMS[1:], start=1):
        change = logs[:, j] - logs[:, 0]
        shifts[name] = dict(paired=interval(delta[:, j] - strict, draws),
                            tumor=interval(change[::2], draws), adjacent=interval(change[1::2], draws))
    a, b = effects["strict"], effects["multimapping"]
    shift = shifts["multimapping"]["paired"]
    decision = verdict(a, b, shift)
    supported = decision == "Supported"
    report = dict(verdict=decision, strict_positive_libraries=count(counts[:, 0] > 0),
                  frozen_pairs=len(strict), target_gene="ENSG00000188735.13",
                  effects=effects, shifts=shifts, primary_point_reversal=a["median"] < 0 < b["median"],
                  interval_supported_primary_reversal=supported,
                  historical_size_reversal=supported and b["median"] >= .5 and b["higher"] / len(strict) >= .7,
                  primary_shift_within_technical_margin=-.20 < shift["ci_low"] and shift["ci_high"] < .20)
    return report, delta.T


def run(files, progress):
    progress(0, "Checking NCBI count matrix and unique Gene IDs")
    columns, matrix, target = count_matrix(files["counts.tsv.gz"])
    progress(.12, "Matching tumor and adjacent tissues by library labels")
    keys, ids, series_pairs, submitted = deposited(files["GSE156451_RAW.tar"], columns, progress)
    n = len(keys) // 2
    matrix = matrix[:, [columns.index(gsm) for gsm in ids]]
    progress(.5, "Linking the published aligned read totals by tissue")
    aligned = aligned_reads(files["data2.xlsx"], keys)
    draws = np.random.default_rng(144404).integers(0, n, size=(20000, n))
    progress(.6, "Testing five scaling rules on identical NCBI counts")
    scales, ncbi, scale = scaling(matrix, target, aligned, draws)
    progress(.78, "Resampling the same pairs for three frozen counting rules")
    counts = reconstructed_counts(files["counts.csv"], n)
    arms, (strict, multi, overlap) = assignment(counts, scale, draws)
    old, new = ncbi * submitted < 0, strict * overlap < 0
    deposits = dict(pairs=n, series_pairs=series_pairs, ncbi_columns=len(columns),
                    unpaired_columns=len(columns) - len(ids), lower_counts=count(ncbi < 0),
                    higher_submitted=count(submitted > 0), sign_changes=count(old),
                    median_counts=float(np.median(ncbi)), median_submitted=float(np.median(submitted)),
                    both_lower=count((ncbi < 0) & (submitted < 0)),
                    both_higher=count((ncbi > 0) & (submitted > 0)),
                    reverse_flip=count((ncbi > 0) & (submitted < 0)))
    switches = dict(both=count(old & new), historical_only=count(old & ~new),
                    reconstructed_only=count(new & ~old), neither=count(~(old | new)),
                    multimapping_changes=count(strict * multi < 0),
                    overlap_matches_ncbi=count(np.sign(overlap) == np.sign(ncbi)),
                    strict_matches_submitted=count(np.sign(strict) == np.sign(submitted)))
    progress(1, "Compared historical and reconstructed sign changes")
    return dict(deposits=deposits, scaling=scales, assignment=arms, switches=switches)
