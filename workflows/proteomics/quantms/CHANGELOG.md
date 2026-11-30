# Changelog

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
- Percolator `trainFDR`/`testFDR` pinned to 0.05, the OpenMS CLI default the source relies on
  (the wrapper would have used 0.01)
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
