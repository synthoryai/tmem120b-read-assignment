# Two ways to assign ambiguous RNA reads give different TMEM120B results

The primary multimapping test changed no signs in 47 tumor–adjacent pairs and was inconclusive. Splitting reads across overlapping genes reversed the median contrast in a sensitivity analysis.

[Interactive article](https://synthoryai.github.io/tmem120b-read-assignment/) · [Methods and decisions](METHODS.md) · [Full verification runs](https://github.com/synthoryai/tmem120b-read-assignment/actions/workflows/verify.yml) · [CSV](docs/estimates.csv) · [JSON](docs/evidence.json)

## Study

We compared submitter values labeled FPKM with counts per million (CPM) calculated from NCBI counts for 47 of 72 paired donors in GSE156451. We then held alignments, gene models and sample scaling fixed while varying the treatment of ambiguous fragments.

In 47 of 72 colorectal pairs shared across deposits, strict counting gave +0.679 log₂ units. The primary fractional multimapping comparison gave +0.683 and changed no signs. A prespecified sensitivity that split reads across overlapping genes gave −1.053 and reversed 30 of 47 pairs.

The overlap rule was sufficient to reverse the median in this reconstruction. The original pipeline remains unknown because the paper, sample record and supplied labels differ. A separate trace in one pair implicated the opposite-strand gene RHOF. It cannot assign every ambiguous read to RHOF. The public verifier starts from retained counts for this step and excludes the single-pair trace.

## Reproduce

**Processed data and count-table reproduction** · 47 paired donors · 94 libraries

The two deposited measurements and alternative scaling rules are checked from source. The assignment test starts from retained counts. The verifier does not realign reads, repeat the single-pair fragment trace or test new strand-aware cohorts.

The starting inputs are GSE156451, NCBI counts, published measurements and retained assignment counts. [Manifest](inputs.json) · [Reference answers](expected.json) · [Study implementation](study.py)

Use 64-bit CPython 3.13.5. The example below uses Windows PowerShell.

```powershell
git clone https://github.com/synthoryai/tmem120b-read-assignment.git
cd tmem120b-read-assignment
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe reproduce.py
```

On Linux or macOS, use the same clone and directory, followed by

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python reproduce.py
```

In an activated 3.13 environment the full command is `python reproduce.py`. Input transfer is 46.3 MB from public sources, plus the Python environment. Allow up to 2 GB of working disk space and 4 GB of available RAM as planning estimates. Runtime depends on download speed. Allow several minutes. No token or model API is required.

The command checks the inputs and calculates new results before reading out agreement. It compares keys, order, counts, categories and decisions exactly and uses absolute tolerance 1e-10 and relative tolerance 0 for floating-point estimates. It exits with a failure on drift. Field counts include metadata. They do not measure confidence in a biological conclusion.

Open `work/report/index.html` for your calculation and its CSV, JSON and verification receipt. Prior successful outputs are moved out of the current report on rerun. Downloaded files in `work/cache` are checked again before use. To run from empty storage use a new clone. The [published figure](https://synthoryai.github.io/tmem120b-read-assignment/) reads only the reviewed reference data at build time.

## Test and inspect

Run `python -m unittest -v` for offline regression tests and `python build_page.py` to rebuild the published page. Check `git diff --exit-code -- docs`. GitHub Actions performs the full calculation on a fresh runner and stores only aggregate outputs. Open a successful run to download its reproduction artifact and see the exact source revision.

## Interpretation

The historical medians were −0.885 for NCBI-derived CPM and +0.513 on the submitted scale. The 31 lower-to-higher switches between deposits and 30 higher-to-lower switches in the reconstruction shared 28 pairs. Three were historical only, two were reconstruction only and 14 appeared in neither set.

Test whether strand-aware counting changes the result in independent colorectal cohorts and whether unique sequence supports the proposed transcript origin.

Synthory conducted a secondary analysis with internal AI review. The numerical check does not validate the upstream research process or establish a clinical decision rule. Original investigators and data providers retain credit for the studies linked below. Follow each provider’s terms for access and reuse.

- [GSE156451 · Colorectal tumor and adjacent tissue · RNA sequencing](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE156451)
- [Li et al. · Colorectal enhancer study, RNA-seq quantification methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC8568941/)
- [GSM4731714 · GEO sample record · submitted processing description](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSM4731714)
- [NCBI · pipeline and release of gene counts for GEO RNA-seq studies](https://www.ncbi.nlm.nih.gov/geo/info/rnaseqcounts.html)
- [featureCounts · -M, -O and --fraction options](https://manpages.debian.org/trixie/subread/featureCounts.1.en.html)
- [Subread · featureCounts fragment assignment](https://subread.sourceforge.net/featureCounts.html)
- [GSE146009 · Strand-aware follow-up · 32 registered pairs, metadata only](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE146009)
- [GSE251845 · Strand-aware follow-up · 22 registered pairs, metadata only](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE251845)
