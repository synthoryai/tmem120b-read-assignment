# TMEM120B in paired colorectal tissue

## Evidence and unit

[Li et al.](https://www.nature.com/articles/s41467-021-26600-5) deposited [GSE156451](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE156451). This retrospective technical study uses the same people in every comparison. The earlier discrepancy was known when the scaling and read-assignment protocols were fixed internally. All results are tumor minus adjacent non-tumor tissue within person. A counting sensitivity cannot establish biological direction.

The [input manifest](inputs.json) pins three public files and one derived table. The run starts from processed deposits for the historical comparison and scaling tests, and retained gene counts for the assignment comparison. It does not realign or recount reads. The original 94 libraries represent approximately 254 GB of compressed FASTQs. See [NCBI policies](https://www.ncbi.nlm.nih.gov/home/about/policies/) and the article's data availability and license sections. Source files stay at the original repositories.

## Historical discrepancy

1. Match the 144 submitter filenames by library number and tissue (T or N). Require distinct public accessions and complete pairs. The [NCBI count matrix](https://www.ncbi.nlm.nih.gov/geo/info/rnaseqcounts.html) has 39,376 genes and 95 sample columns. Of 72 series pairs, 47 have both columns and 25 do not. Exclude one unmatched column. Check the frozen digest of 94 accessions, LF-separated without a trailing LF. Sort **as strings** by library number, tumor before adjacent within each pair.
2. For [GeneID 144404](https://www.ncbi.nlm.nih.gov/gene/144404), use log₂(1 + 10⁶ × count / sample column total). From the corresponding compressed tables require one TMEM120B symbol and the matching library header, then use log₂(1 + deposited value). The archive name contains RAW but these are processed tables.
3. The median changed from −0.885 to +0.513. Of 47 signs, 31 switched from lower to higher, eight remained lower and eight remained higher. These scales cannot be assumed interchangeable. The journal's RNA-seq methods describe unique reads and featureCounts on hg19 with GENCODE 19. [GEO sample processing](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSM4731714) mentions Cufflinks and RPKM. Table headers say FPKM. The recipe behind the deposited values remains unresolved.

## Scaling with NCBI counts fixed

Read [Supplementary Data 1](https://pmc-oa-opendata.s3.amazonaws.com/PMC8568941.1/41467_2021_26600_MOESM3_ESM.xlsx), worksheet **Data2 Seq data statistics**, columns A/B/F and I/J/N. Match library number and tissue, taking RNA-seq aligned-read totals as the primary alternative. Their use in the original deposit and equivalence to fragment totals are unverified.

For every alternative, multiply each raw denominator by the geometric mean of the 94 NCBI column totals divided by the geometric mean of the raw denominator vector. Use the same log₂ formula throughout. Secondary scales use the exponentiated median log ratio to the gene geometric mean over 15,147 universally positive rows, or the linearly interpolated upper quartile over 37,414 rows detected at least once. The raw-count diagnostic uses one common denominator equal to the geometric mean of column totals.

The primary alternative gave −0.990, keeping all 47 signs. All five median intervals were below zero. An interval-supported upward reversal would require an entirely negative baseline interval and entirely positive alternative interval. The additional historical-size benchmark requires median ≥ +0.50 and ≥70% higher pairs. The tested scaling choices weaken the proposed explanation on this count matrix. Other sample-specific lengths or scales remain possible.

## Counting with the scale fixed

The bundled [counts](inputs/counts.csv) retain the single ENSG00000188735.13 row from each of 282 original count tables, preserving fractional precision. Original processing used [GENCODE 40](https://www.gencodegenes.org/human/release_40.html), GRCh38.p13, paired unstranded HISAT2 2.2.1 alignments with up to five placements, and [featureCounts](https://manpages.debian.org/trixie/subread/featureCounts.1.en.html) 2.0.8. Both ends had to map. The three rules shared one alignment per sample, exon features, gene grouping and the centered aligned-read denominator calculated above. Alignment checks and read-level assignment are upstream.

* **Strict.** Count unique placements assigned to one gene. Require at least 90 positive libraries. All 94 passed.
* **Multimapping, primary.** Add `-M --fraction`. Weight by 1/NH across reported placements, still excluding multi-gene overlaps.
* **Gene overlap, prespecified sensitivity.** Add `-O --fraction` to strict. Split weight equally among overlapping genes at a unique placement.

Support requires the strict upper limit below zero, multimapping lower limit above zero and a positive lower limit for their paired shift. Both arm upper limits below zero would weaken the explanation. Otherwise the result is inconclusive. The strict median was already positive (+0.679), and multimapping (+0.683) changed no signs. Its paired shift interval fell inside the technical margin of ±0.20. The overlap sensitivity gave −1.053 with 30 higher-to-lower switches. It cannot rescue the upward primary test.

## Uncertainty and interpretation

Use 20,000 common resamples of 47 people with replacement, NumPy default_rng seed 144404, with fixed scaling vectors. Report the median and linearly interpolated 2.5th and 97.5th percentiles of bootstrap medians. Intervals are pointwise. Shifts are medians of within-person changes. Separate tumor and adjacent shifts show that overlap assignment increased adjacent values more. [Reference results](expected.json) came from the historical deposit audit and frozen scaling and assignment records.

The retrospective switch comparison ignores switch direction when intersecting the two sets. Twenty-eight pairs switched in both comparisons, three only historically, two only in reconstruction and 14 in neither. The comparison orders run in opposite directions. A prior read-level trace implicated opposite-strand RHOF overlap in one selected pilot pair only. The bundled counts cannot reproduce that trace or localize the original transcripts. A strand-specific, transcript-resolved assay and the original processing records would address different remaining questions.
