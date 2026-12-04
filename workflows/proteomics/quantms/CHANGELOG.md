# Changelog

## [0.4] - 2026-12-04

Carry the source pipeline's two-engine PSM union instead of documenting the gap.

- Search with both engines the source profile configures (`search_engines=comet,sage`): the Comet
  step now emits an OpenMS idparquet bundle and a new **Sage database search** step
  (`openms_sageadapter` `308df9e927d2`, SageAdapter 3.6+galaxy0) runs SageAdapter with the source's
  Sage parameters (5 ppm precursors, ±0.03 Da fragments, 6–40 residues, at most 3 variable
  modifications, `-charges '2, 4'`, `-isotope_error_range '0,1'`, IL-equivalent indexing, `rev`
  decoy prefix, `-min_peaks 10`, `-max_peaks 500`, `-report_psms 1`)
- Add **Merge and clean engine PSMs**, an inline `GalaxyUserTool` running the source's own
  `ghcr.io/bigbio/quantms-rescoring:0.0.24` `rescoring psm_feature_clean` (no Tool Shed wrapper
  exists). It maps over the per-run bundles, drops PSMs without an MS2 spectrum, removes invalid and
  duplicate hits, rebuilds the protein/protein-group tables and writes the union feature table of
  both engines — the branch the source takes whenever more than one engine is configured
- Add **Convert PSMs to idXML** (`openms_idfileconverter` `3fb82584edfd`) so the merged bundle reaches
  PercolatorAdapter and ProteomicsLFQ in the format their Galaxy wrappers accept
- Drop **Compute PSM features**: the source bypasses `PSMFeatureExtractor` on this branch, the union
  feature table replaces it
- The nested parquet bundles are consumed as collections: the merge step takes one four-table bundle
  per run plus the whole mzML collection, identifies its run from `reference_file_name` in the Comet
  bundle and matches it against the mzML element identifiers
- Verified with `planemo test` against the same local Galaxy 26.1: 32 steps, 45 jobs (44 ok,
  `decoy_database` skipped by its gate), all output assertions pass (invocation
  `96990fedc6fbbfff`, history `e01ab6a2899dc8b0`). 47 PSMs (45 target / 2 decoy) against the
  reference run's 55, 36 features (41), 16 protein groups (22), 34 MSstats rows (40)
- Parity: the structural gap is closed (same engines, same union step, same Percolator settings);
  38 of the reference's 55 PSMs are identical, 9 are added, 17 missing. The remaining difference is
  container provenance, measured against the source's own image: the wrappers pin bioconda OpenMS
  3.6.0 (rev 5d5cbff, Comet 2024.01), the source runs OpenMS 3.6.0-pre-HEAD-2026-07-02 (rev 309b88a,
  Comet 2025.01 rev. 1). The newer OpenMS drops four Comet metavalues the rescoring registry is keyed
  on (`COMET:xcorr`, `COMET:spscore`, `COMET:sprank`, `Comet:lnrSp`), so Percolator gets 30 features
  instead of 34 and gets no worst-case imputation for them on the 163 of 480 Sage-only PSMs; and
  Comet 2025.01 vs 2024.01 changes 97 of 200 shared xcorr values. Sage output, union row patterns,
  candidate sets, Percolator build and thread count were all verified to be equal, and every reported
  PSM is borderline (reference PEPs 0.13–0.39), which is why `BSA3_F2` (10 PSMs in the reference, all
  present here as candidates) ends up above the q-value cutoff

## [0.3] - 2026-12-03

Run every step from Tool Shed wrappers; retire the authored user-defined tools.

- Replace the five authored `GalaxyUserTool` steps with the published galaxyp wrappers:
  `quantmsutils_checksamplesheet` `0.0.31+galaxy0`, `sdrfpipelines_convert_openms` `0.1.7+galaxy0`,
  `quantmsutils_mzmlstats` `0.0.31+galaxy0`, `qpx_convert_openms_consensus` `1.3.0+galaxy0` and
  `pmultiqc` `0.0.48+galaxy0`; every step now carries an explicit changeset revision
- `sdrf` is typed `sdrf.tsv`, the format the new wrappers declare, and the design/QPX steps read the
  samplesheet directly. The published samplesheet check only reports on the sheet (it no longer
  passes it through), so `validated_sdrf` is dropped and `sdrf_validation_report` replaces it
- pmultiqc runs its `quantms` plugin over ProteomicsLFQ's mzTab, the OpenMS experimental design and
  the quantms-utils mzML statistics; ProteomicsLFQ therefore publishes its mzTab (`out`) as a
  workflow intermediate
- QPX moves from the authored tool (qpx 1.1.2) to the published wrapper (qpx 1.3.0): the parquet
  collection keeps 8 tables, now identified `qpx.{dataset,feature,ontology,pg,provenance,psm,run,sample}`
- ProteomicsLFQ takes its `design` from the published SDRF converter and quantifies with the same
  source-derived settings (Seeding=biosaur2, targeted_only, PSM FDR type, picked protein FDR,
  feature-intensity quantification, `out_cxml` + `out_msstats` enabled)
- Delete the orphan `tools/` tree (six user-defined tool definitions) and `scripts/embed-udts.py`;
  no step is embedded as a user-defined tool any more
- The workflow needs a Galaxy that registers the `sdrf.tsv` datatype
  (`galaxyproject/galaxy` `release_26.1`)
- Verified with `planemo test` against a local Galaxy 26.1 with the eleven pinned revisions
  installed: 33 jobs (`decoy_database` skipped by its gate) and all output assertions pass;
  78 PSMs (75 target / 3 decoy), 43 peptides, 53 features, 32 protein groups, 8 QPX parquet tables
- Parity pass: Percolator's `trainFDR`/`testFDR` go back to the wrapper default 0.01, which the
  source pipeline also runs (it passes neither flag; `PercolatorAdapter -write_ctd` inside its own
  container prints 0.01/0.01). The 0.05 of 0.2/0.3 was a deviation from the source, not a fidelity
  fix. A/B on the same fixtures: 0.01 -> 78 PSMs, 0.05 -> 66
- Documented the one remaining difference to the source run instead of tuning it: the source searches
  with `comet,sage` and merges both engines through `quantms-rescoring psm_feature_clean` before
  Percolator (union of 14 Comet + 9 Sage features and two engine indicators), while this workflow is
  Comet-only and feeds OpenMS `PSMFeatureExtractor` (feature-neutral here). Same candidates, different
  discriminant: 48 of the reference's 55 PSMs are reproduced identically, 7 are missing, 30 are added;
  BSA1_F2 and BSA2_F2 stay empty in both runs

## [0.2] - 2026-11-30

Close the FDR fidelity gap and expose the upstream artefacts.

- Bump the five OpenMS steps to the galaxyp **3.6+galaxy0** wrappers (DecoyDatabase, CometAdapter,
  PSMFeatureExtractor, PercolatorAdapter, ProteomicsLFQ) pinned to explicit revisions
- Percolator now applies the experiment-level PSM FDR cutoff (`run_fdr_cutoff`, new input,
  default 0.1) via `score.fdr` with `-score_type pep`, mirroring upstream `-score:fdr`; the
  PSM counts at 0.1 FDR land in the Nextflow reference run's regime (66 vs 55 PSMs on the BSA CI
  dataset; 2 decoys in both)
- Replace the authored ProteomicsLFQ user-defined tool with the published wrapper (full
  tool_state, generated from the wrapper defaults with only source-derived overrides:
  Seeding=biosaur2, targeted_only, FDR_type PSM, picked protein FDR, feature-intensity
  quantification, out_cxml/out_msstats enabled)
- New workflow outputs: `qpx_parquet` (parquet bundle), `validated_sdrf`, `sdrf_config`,
  `openms_design`; tests assert on all of them
- Comet searches with the SDRF's modifications (carbamidomethyl (C) fixed, oxidation (M)
  variable); the missing fixed modification was costing ~40% of the identifications
- Percolator `trainFDR`/`testFDR` pinned to 0.05, which this workflow assumed was the OpenMS CLI
  default the source relies on (reverted in 0.3: the source's container defaults them to 0.01)
- Drop the inert `when: $(inputs.when)` gate from the ProteomicsLFQ step: the replacement wrapper
  has no `when` parameter, so Galaxy refused to schedule the invocation (`when_not_boolean`)
- `qpx_parquet` elements are typed `parquet` (Galaxy ships that datatype) instead of generic `data`
- Verified with `planemo test` against a local Galaxy 26.1 with the six pinned revisions installed:
  32/32 executed jobs ok, all output assertions pass, and the quantification lands in the reference
  run's regime (66 PSMs vs 55, 45 features vs 41, 26 protein groups vs 22, 105 kB vs 104 kB h5mu)

## [0.1] - 2026-11-28

First release: Galaxy conversion of bigbio/quantms 1.10.0, label-free DDA branch.

- SDRF validation and OpenMS experimental-design generation
- Comet database search, PSMFeatureExtractor, Percolator rescoring
- ProteomicsLFQ quantification, QPX MuData build, MultiQC report
- Steps carry IWC-style labels and annotations, grouped in four canvas frames
- SDRF input, mzML collection and protein database as the only data inputs; the remaining
  14 inputs are search/quantification parameters with the source pipeline's defaults
