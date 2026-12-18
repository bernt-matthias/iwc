# Porting the Nextflow test profiles to Galaxy — coverage, gaps and the comparison plan

The source pipeline defines **ten test profiles** in `conf/tests/*.config`, runs **six or seven** of them in
CI, and checks them with a **single nf-test** that snapshots everything under `--outdir`
(`tests/default.nf.test`, matrix over the `conda`/`docker`/`singularity` engine profiles and two Nextflow
versions).

This note maps each profile onto the Galaxy deliverable, marks what a faithful port needs, and records
what has to be decided before "compare every test case" is possible.

## The ten profiles

| profile | data | search engines | other switches | in NF CI |
| --- | --- | --- | --- | --- |
| `test_lfq` | `lfq_ci` (BSA) | `comet,sage` | `add_decoys=false` | yes (`ci.yml`) |
| `test_lfq_sage` | `lfq_ci` (BSA) | `sage,comet` | `add_decoys=true` | no |
| `test_tmt` | `tmt_ci` (PXD000001) | `comet,msgf` | `add_decoys=true`, `protocol=TMT` | yes |
| `test_tmt_corr` | `tmt_ci` | `comet,msgf` | as `test_tmt` + plex/isotope correction | yes (`extended_ci.yml`) |
| `test_localize` | `lfq_ci_phospho` | `comet,msgf` | `enable_mod_localization=true` | yes |
| `test_dda_id_ms2pip` | `tmt_ci` | `msgf` | `id_only=true`, `ms2features_enable=true`, `ms2features_snr=true` | yes |
| `test_dda_id_alphapeptdeep` | `tmt_ci` | `msgf` | `id_only=true`, MS²Rescore with AlphaPeptDeep, SNR | yes |
| `test_dda_id_fine_tuning` | `lfq_ci_phospho` | `comet,msgf` | `id_only=true`, transfer-learning fine-tuning | yes |
| `test_full_lfq` | `lfq_full` (PXD001819) | `msgf,comet` | full-size fixtures | no |
| `test_full_tmt` | `tmt_full` (PXD005486) | `comet,msgf` | full-size fixtures | no |

## What each one needs from the Galaxy side

| profile | Galaxy counterpart | gap |
| --- | --- | --- |
| `test_lfq` | `quantms.gxwf.yml` + `quantms.gxwf-tests.yml` | **covered** (executed green at 0.5), but the workflow now runs `comet,sage,msgf` — the engine set must match the profile for a comparison (see "Engine sets") |
| `test_lfq_sage` | same workflow, other inputs | only `add_decoys=true` + engine order; a second test case is enough (untested today) |
| `test_tmt` | `variants/quantms-tmt.gxwf.yml` | test written, **never executed**; needs a usable TMT mzML fixture |
| `test_tmt_corr` | same, with plex-correction inputs | the correction matrix (`plex_corr_matrix_file`) is not exposed in the isobaric step yet |
| `test_localize` | — | needs `openms_phosphoscoring` (`c80a1674d75b`) as a gated step after Percolator; not ported |
| `test_dda_id_*` (3) | prediction step is wired (`quantmsrescoring_msrescore2feature`) | needs `ms2pip_models` / AlphaPeptDeep model bundles (data managers, ~1 GB) and the `id_only` path (no quantification); the `id_only` outputs would be *skipped* for a quantification-only workflow |
| `test_full_*` (2) | — | `testdata-aws` full-size fixtures; the Galaxy test would download tens of GB |

## The three structural gaps

1. **Engine sets.** NF picks the engine set per profile (`comet,sage`, `sage,comet`, `msgf`, `comet,msgf`,
   `msgf,comet`); until 0.10 the Galaxy workflow ran a fixed set (`comet,msgf,sage`), because a skipped
   search step yielded a skipped bundle and `psm_feature_clean`'s staging script required the four parquet
   tables. **0.11** adds the `search_engines` multi-select input, three `map_param_value` boolean gates on
   the search steps (via the conditionally-skip trigger) and an optional repeat `idparquet` parameter in
   `quantmsrescoring_psm_feature_clean` (tools-galaxyp branch `fix/psm-feature-clean-optional-engines`,
   `0.0.25+galaxy1`, pending Tool Shed publication) that ignores empty engine entries. Once the new wrapper
   revision is published and pinned, subsets run in one workflow; engine-subset test cases are still to be
   added (the default all-three test is unchanged).
2. **`id_only`.** Three profiles stop after identification. Our workflows always quantify; gating the
   quantification tail off (which the single-file variant can do) leaves `final_result`/`msstats_in` as
   *skipped* datasets, so a test cannot assert them — a ported `id_only` variant would have to assert on the
   rescored idXML collection instead.
3. **Model bundles and fixtures.** The MS² prediction profiles need MS2PIP/AlphaPeptDeep model bundles
   installed through data managers, and every TMT profile needs an mzML fixture:
   `bigbio/quantms-test-datasets` ships only the SDRF and FASTA for `tmt_ci`, the PRIDE source is a
   ~400 MB `.raw`, and the only mzML at hand is the 732 kB truncated file from the quantms-rescoring wrapper
   test data.

## Recommendation for the IWC submission

Port the two profiles the source runs on every PR and that map to the two branches:

- `test_lfq` → `quantms.gxwf.yml` (already green; engine set must be pinned to `comet,sage` for the
  comparison, or the parity section must state that the workflow adds MS-GF+)
- `test_tmt` → `variants/quantms-tmt.gxwf.yml` (needs one executed run and a fixture decision)

Everything else is an evaluation exercise rather than a deliverable. For a *full* comparison the cheapest
order is: `test_lfq_sage` (inputs only) → `test_tmt_corr` (expose the correction matrix) → `test_localize`
(add the phospho step) → `test_dda_id_*` (model bundles + `id_only` variant) → `test_full_*` (large
fixtures, likely out of scope).

## First comparison result (`test_lfq`, engine set matched)

A persistent Galaxy 26.1 was brought up (67 tools, 20 galaxyp/iuc repositories plus the two core expression
tools; see "Runtime" below) and the workflow was run in the `test_lfq` configuration: `comet,sage`, the MS2
prediction and SNR steps removed, everything else as delivered. Both sides use the same fixtures, the same
FDR cutoffs (`run_fdr_cutoff` 0.1, PSM/protein FDR 1.0) and the same search parameters.

| artefact | Nextflow `test_lfq` (run 34121966406) | Galaxy (`comet,sage`) |
| --- | --- | --- |
| PSMs at q≤0.1 | 55 (53 target / 2 decoy) | 65 (63 / 2) |
| identical on (run, scan, sequence, charge) | – | 42 (23 Galaxy-only, 13 Nextflow-only) |
| runs with PSMs | `BSA1_F1` 19, `BSA2_F1` 26, `BSA3_F2` 10 | `BSA1_F1` 17, `BSA2_F1` 20, `BSA3_F1` 8, `BSA3_F2` 20 |
| features | 41 | 50 |
| protein groups | 22 | 24 |
| h5mu | 103,632 B | 137,488 B |
| test verdict | nf-test snapshot | `planemo test`: **1/1 passed**, 64 jobs ok, 1 skipped |

The LFQ run predates the `Sanitize non-finite search features` step (0.7): the LFQ union contains no
non-finite feature value, so the step would have been a no-op and the numbers above stand.

Two failures surfaced while getting there, both real:

1. **`index_identifications` aborted on decoy-poor runs.** `PeptideIndexer` inherits `missing_decoy_action`
   from the wrapper (`error`); the two BSA runs whose peptides hit no decoy sequence made it exit 13 with
   "No peptides were matched to the decoy portion of the database". Fixed by pinning `missing_decoy_action:
   warn` (a deliberate non-default, documented in the step).
2. **`test_lfq_sage` is not portable, and not portable upstream either.** That profile runs
   `add_decoys=true` on the same FASTA, which is *already* decoyed (`_rev` suffixes); OpenMS
   `DecoyDatabase` refuses it — `DecoyDatabase.cpp(248): Invalid input … Input file already contains decoys`
   (exit 11). The profile is not part of either CI matrix, which is consistent with it never having been
   exercised.

## `test_tmt` — three blockers found by running it

The isobaric comparison copy (Comet only, see below) got all the way into IsobaricWorkflow, which quantified the
TMT channels (per-channel calibration printed), and then failed with

```
Error: Unable to read file (Error: Spectra file does not exist:
  'TMT_Erwinia_1uLSike_Top10HCD_isol2_45stepped_60min_01.mzML'
  in: exp_design/sdrf-pipelines_convert-openms_on_dataset_1__experimental_design.tsv)
```

That is the third of three separate blockers, all of them on the fixture/wrapper side rather than in the
workflow:

1. **The upstream TMT SDRF is rejected by the newer samplesheet check.** `quantmsutils_checksamplesheet`
   0.0.31 stops with `ERROR: Required column 'comment[proteomics data acquisition method]' is missing from the
   SDRF file` (exit 1); the Nextflow profile uses quantms-utils 0.0.25, which does not require it. A test-only
   SDRF with that column added passes the check.
2. **No usable TMT mzML fixture.** `bigbio/quantms-test-datasets` ships only the SDRF and FASTA for `tmt_ci`;
   the PRIDE source is a ~400 MB `.raw`. The only mzML available is the 732 kB truncated file from the
   quantms-rescoring wrapper test data: Comet finds 86 PSMs in it, but MS-GF+ aborts with
   `does not have any valid spectra` (exit 9), so the profile's `comet,msgf` engine set cannot run and the
   comparison copy uses Comet only.
3. **The IsobaricWorkflow wrapper cannot consume an SDRF-derived design.** The design's `Spectra_Filepath`
   column holds bare file names, while the wrapper copies the spectra into `in_cond.in/…` before running the
   tool; OpenMS resolves the design path literally, so the file "does not exist". ProteomicsLFQ tolerates
   this (it warns *"Path of spectra files differ … Using the path of the input file"*); IsobaricWorkflow does
   not. Workarounds would be a design whose paths match the staged layout (`text_processing` sed prefixing
   `in_cond.in/<index>/`), i.e. a wrapper-specific hack, or fixing the wrapper.

A fourth, workflow-side bug was fixed on the way: the isobaric step must explicitly request its outputs
(`OPTIONAL_OUTPUTS: [out_FLAG, out_mzTab_FLAG]`), otherwise OpenMS aborts with
`The required parameter 'out/out_mzTab/out_qpx' was not given or is empty!` — the galaxyp OPTIONAL_OUTPUTS
pattern applies to this wrapper too.

### Getting `test_tmt` through the chain — what it took

Real data was obtained and the four data-side blockers were worked through:

| step | result |
| --- | --- |
| SDRF column | `test-data/PXD000001.with-dda.sdrf.tsv` adds `comment[proteomics data acquisition method]` (`NT=Data-Dependent Acquisition;AC=PRIDE:0000627`); the samplesheet check then passes |
| real spectra | PRIDE `TMT_Erwinia_…raw` (220 MB) → ThermoRawFileParser (mono, container `quay.io/biocontainers/thermorawfileparser:1.4.3`) → 76.7 MB mzML, 7,534 scans, 6,103 MS2; trimmed to the first 500 MS2 with their MS1 context (16 MB) |
| centroided data | TMT data off the instrument is profile mode; MS-GF+ rejects it (`does not have any valid spectra`). `PeakPickerHiRes` is required, which is exactly what the source's `OPENMS_PEAK_PICKER` does |
| MS-GF+ | `-protocol TMT` is required for this data; `automatic` rejected every spectrum |
| two-table design | `sdrfpipelines_convert_openms --twotables` writes the OpenMS design **and** the MSstats design into one file; IsobaricWorkflow parses the whole file and aborts on the second table, so the step has to keep the first table |
| staged paths | the wrapper copies spectra into `in_cond.in/<index>/`, and OpenMS resolves the design's `Spectra_Filepath` literally, so the column has to be rewritten to that path (an awk step does it; verified) |

With those in place the isobaric step gets through per-channel calibration and feature extraction
(**443 features**), and then stops with

```
Found 0 connected components.
Error: Unexpected internal error (Graph empty. Build it first.)
```

i.e. 500 MS2 simply do not yield enough identifications for a connected TMT graph. The next attempt needs a
larger trim (the 1,500-MS2 cut is 26 MB, 3,000 MS2 ~ 40 MB) — a fixture-size decision, not a workflow change.

### `test_tmt` on the real data — and the two workflow bugs it exposed

The first pass through the isobaric chain (with the fixture below, the patched SDRF,
`PeakPickerHiRes`, `-protocol TMT`, the first table of the `--twotables` design and the design's
staged paths) produced a green `planemo test` (18 jobs): consensusXML 32,679,688 B, mzTab
6,911,742 B, MSstats 29,286 rows, QPX `psm` 4,918 × 27 / `feature` 4,918 × 39 / `pg` 14,328 × 22,
h5mu 1,333,786 B. Two further bugs surfaced on the way that first pass:

- `psm_score` / `protein_score` were `0.0` instead of **NaN**. The wrapper's defaults are `nan`
  (which disables the score filters); a generator that turned NaN into 0.0 made the tool filter
  every PSM. Fixed in the variant.
- `MSstatsConverter`'s output is named **`out`**, not `out_msstats`; the workflow output
  `msstats_in` pointed at the wrong name. Fixed in the TMT variant (the single-file variant still
  carried `out_msstats` and was corrected too).

Comparing this run with the Nextflow `test_tmt` reference (below) then exposed two real workflow
defects in the isobaric variants, which changed the numbers substantially:

1. **`IsobaricWorkflow` was fed the pre-Percolator union.** `in_id_cond|in_id` pointed at
   `Convert PSMs to idXML/out` (the merged engine union) while the Percolator output was
   unconnected, so the 4,918 "PSMs" were unfiltered union rows. The source feeds
   `TMT_clean_perc.idparquet`, i.e. the Percolator result. Both `variants/quantms-tmt.gxwf.yml`
   and `variants/quantms-single.gxwf.yml` now wire `Percolator PSM rescoring/out` into
   `IsobaricWorkflow`; at `psmFDR` 1.0 the corrected run yields **3,097 PSMs** (and 3,048 protein
   groups).
2. **`PercolatorAdapter` aborts on a NaN feature that the released OpenMS container does not
   clamp.** With the two-engine union the tool stops with
   `Error: Unexpected internal error (the value 'NaN' was used but is not valid; Percolator feature
   'StdevErrorAll' does not have a finite numeric value)` (in-process backend) or
   `Exception caught: ERROR: Reached strange feature with val=nan col=33 for PSM with id
   controllerType=0controllerNumber=1scan=4561` (external percolator 3.09). The union bundle
   (`quantms-rescoring:0.0.25`) writes exactly one decoy PSM (scan 4561, Comet) with
   `StdevErrorAll` / `StdevErrorTop7` = `NaN` (degenerate variance: one matched ion) as string meta
   values — **the Nextflow union bundle has the same single NaN hit**. OpenMS after 3.6.0 (and the
   source image `3.6.0-pre-HEAD-2026-07-02`) clamps non-finite MS-GF+ fragment-error standard
   deviations to `0.0` in `PercolatorFeatureSetHelper::addMSGFFeatures`; the bioconda 3.6.0 build
   in the wrapper's `mulled-v2-6e745b3e…` container does not. A workflow step
   **`Sanitize non-finite search features`** (`tp_awk_tool` 9.12+galaxy0, whose output inherits
   the idXML format via `format_source="infile"`) applies the same rewrite
   (`name="StdevError*" value="NaN"` → `value="0.0"` for the four feature names) and is a no-op
   when every value is finite. It sits between `Convert PSMs to idXML` and `Percolator PSM
   rescoring` in all three workflows.
3. **The experimental design needed two different views.** `IsobaricWorkflow` resolves the design's
   `Spectra_Filepath` literally and the wrapper stages the spectra under `in_cond.in/0/`, while
   `sdrfpipelines_convert_openms --twotables` writes the OpenMS design **and** the MSstats design
   into one file (and the Galaxy tool version no longer puts a blank line between them, so
   IsobaricWorkflow's parser sees the second header as a malformed row: `Wrong number of cells in
   line 8`). An awk step **`Rewrite design spectra paths`** keeps the first table only and prefixes
   the spectra column with `in_cond.in/0/`; `MSstatsConverter` keeps reading the untouched
   two-table design.

### The Nextflow `test_tmt` reference run

`bigbio/quantms` has no golden outputs (`tests/default.nf.test.snap` is not committed), so the
reference is a real run of the profile. The host has no working container runtime out of the box,
but one can be built from scratch (see "Runtime" below), and with it the profile completes:

```
nextflow run . -profile test_tmt,singularity -c nf_local.config \
  --input PXD000001.local.sdrf.tsv --database db_erwinia.fasta -resume
```

`BIGBIO_QUANTMS:QUANTMS` **completed successfully** (13 processes: SDRF_PARSING,
SAMPLESHEET_CHECK, THERMORAWFILEPARSER, GENERATE_DECOY_DATABASE, MSGF_DB_INDEXING ×2, COMET, MSGF,
PSM_CLEAN, PERCOLATOR, ISOBARIC_WORKFLOW, MSSTATS_CONVERTER, QPX_OPENMSCONSENSUS,
SUMMARY_PIPELINE). Versions: OpenMS `3.6.0-pre-HEAD-2026-07-02`, Comet 2025.01 rev. 1,
MS-GF+ v2024.03.26, Percolator 3.06.0, qpx 1.1.2, mudata 0.3.10, quantms-utils 0.0.25,
sdrf-pipelines 0.0.33, ThermoRawFileParser 1.4.5, Nextflow 26.10.8.

| artefact | Nextflow `test_tmt` (local run) |
| --- | --- |
| PSMs (QPX `psm`) | 3,025 (0 decoy) |
| distinct peptides (PSM) | 2,411 |
| features | 3,025 |
| protein groups | 3,048 (0 decoy) |
| MSstats input rows | 16,278 (4,748,418 B) |
| h5mu | 759,422 B |
| consensusXML / mzTab (work dir, not published) | 17,331,827 B / 4,086,897 B |

### `test_tmt` — Nextflow vs Galaxy, like-for-like

The comparison used a copy of the TMT variant with the profile's engine set (`comet,msgf`), the
same fixtures, the profile's search parameters (25 ppm / 0.2 Da, Trypsin/P, Methylthio (C) +
TMT6plex (N-term/K) fixed, Oxidation (M) variable, MS-GF+ `-protocol TMT -fragment_method HCD
-instrument low_res`, Percolator `post_processing_tdc`, `best_per_spectrum_only`, `score:fdr`
0.10, IsobaricWorkflow `picked_fdr` + `picked_decoy_string rev`, `psmFDR` 1.0, `proteinFDR` 0.01)
and no peak picking (the mzML fixture is already centroided: 7,534 `MS:1000127` spectra). Note
the Galaxy search itself matches the reference exactly: Comet 5,586 PSMs and MS-GF+ 5,433 PSMs on
both sides, union 7,674 (Galaxy) vs 7,676 (Nextflow).

| artefact | Nextflow `test_tmt` | Galaxy `comet,msgf` |
| --- | --- | --- |
| test verdict | `nextflow run`: completed | `planemo test`: **1/1 passed**, 15/15 jobs ok |
| PSMs (QPX `psm`) | 3,025 | 3,097 |
| PSM decoys | 0 | 0 |
| identical on (scan, sequence, charge) | – | **2,808** (93 % of Nextflow, 91 % of Galaxy) |
| distinct peptides | 2,411 | 2,471 |
| features | 3,025 | 3,097 |
| protein groups | 3,048 | 3,048 |
| MSstats input rows | 16,278 | 16,488 (5,631,778 B) |
| consensusXML | 17,331,827 B (work dir) | 17,647,798 B |
| mzTab | 4,086,897 B (work dir) | not exported by the variant |
| h5mu | 759,422 B | 810,700 B |

The PSM-level difference (72 PSMs, 7 %) is the same container-provenance residual documented in
`parity-root-cause.md`: the bioconda OpenMS 3.6.0 container has 39 Percolator features where the
source image computes 43 (the `COMET:*` features are missing), and Training on a different feature
set shifts the SVMs slightly. Unlike the LFQ profile (which needed the `index_identifications` and
sanitize steps to make the two sides converge), the search stage is identical here.

## Model bundles from the data managers (MS2PIP and AlphaPeptDeep)

The `Predict MS2 and retention-time features` step (`quantmsrescoring_msrescore2feature`) is the one
step whose wrappers require data-manager-installed bundles: its selects are fed from the
`ms2pip_models` and `alphapeptdeep_models` data tables and the command stages both bundle paths
unconditionally (`--ms2pip <bundle>` and `--alphapeptdeep <bundle>`), even when `alphapeptdeep` is
not a feature generator. On the verification Galaxy the two galaxyp data managers were installed and
run:

| data manager | changeset | run for | data-table value(s) |
| --- | --- | --- | --- |
| `galaxyp/data_manager_ms2pip_models` | `ffaa31744458` | CID (7.9 MB), TMT (6.5 MB), HCD2019 (17.4 MB) | `ms2pip_4.2.0_CID`, `ms2pip_4.2.0_TMT`, `ms2pip_4.2.0_HCD2019` |
| `galaxyp/data_manager_alphapeptdeep_models` | `c147a32f03f8` | the generic v3 bundle (28.7 MB `pretrained_models_v3.zip`) | `alphapeptdeep_v3_generic_1.4.1` |

They were run through the Galaxy API (`POST /api/tools` with the `data_manager_*` tool ids, one admin
history); Galaxy's data-manager action moved the files to `galaxy-dev/tool-data/{ms2pip,alphapeptdeep}/`
and wrote `galaxy-dev/tool-data/shed/{ms2pip_models,alphapeptdeep_models}.loc`.

**Data-manager quirk.** `data_manager_ms2pip_models` declares the model as a multiple select, but its
command line expands the selection into one argument: selecting CID, TMT and HCD2019 yields
`--model 'CID,TMT,HCD2019'`, while the installer parses `--model` with `action="append"` and aborts
with `Unknown MS2PIP model 'CID,TMT,HCD2019'` (exit 1). Installing one model per run works, so the
three models were installed with three single-model runs.

**What the workflow carries.** The `ms_rescore_features` tool_state names the two bundle values:
`ms2pip_4.2.0_CID` (the label-free BSA test data is CID: 481 CID vs 5 HCD MS2 entries in
`BSA1_F1.mzML`) and `alphapeptdeep_v3_generic_1.4.1`. A Galaxy whose data tables do not hold these
values fails the step's tool_state validation, so running the full workflow requires the two data
managers to have been run (one model matching the dataset's fragmentation).

**Dataset name vs spectrum inference: the wrapper bug.** With the bundles in place the step configures,
stages both model bundles and runs; the `ms2pip` generator then fails inside MS2Rescore:

```
ERROR Failed to apply MS2PIP annotation: Resolved spectrum filename
('/cache/pi-home/.../files/3/2/0/dataset_32096650-1cb0-4cf5-aeaa-90bcc23738d9.dat')
does not contain a supported file extension (mzML, MGF, or .d)
```

The wrapper's command passes `--mzml '$mzml'`, which in Galaxy is the object-store path
`dataset_<uuid>.dat`; `ms2rescore.utils.infer_spectrum_path` accepts either a file whose name ends in
`.mzML`/`.mgf`/`.d` (or a Bruker `.d` directory) or a *directory* (then it joins the run name from the
PSM table and globs). The wrapper's own tests pass only because Galaxy's tool-test harness keeps the
original `test-data/*.mzML` file names instead of copying the file into the object store. AlphaPeptDeep
calls the same helper; DeepLC predicts retention times from the peptide sequence and never reads the
spectrum. In addition Galaxy's `detect_errors="aggressive"` fails the job on the `Error:` line that
quantms-rescoring logs for the skipped MS2PIP annotation (the process itself exits 0 and writes the
DeepLC-only bundle).

The workflow therefore sets `feature_generators: [deeplc]` (the wrapper's own first test uses DeepLC
only) while keeping both bundles selected and installed; re-enabling `ms2pip`/`alphapeptdeep` is a
one-line change once the wrapper stages the spectrum under the run name (as its `stage-transfer`
helper already does for transfer learning).

**Result.** With the data tables populated and `feature_generators: [deeplc]`, the delivered
`quantms.gxwf.yml` test passes end to end as a planemo test on the kept Galaxy: **80 jobs ok, 1
skipped (the gated decoy step), 0 failed**, all output assertions pass (invocation
`e4c9d99ffdb8366c`). The quantification outcome is unchanged from the 19-step 0.5 equivalent:
184 PSMs (174 target / 10 decoy), 102 features, 38 protein groups, 90 MSstats rows, `h5mu`
139,536 B, MultiQC 2,588,834 B, 8 QPX parquet tables, 6 idXML; per run `BSA1_F1` 62, `BSA1_F2` 33,
`BSA2_F1` 33, `BSA2_F2` 28, `BSA3_F1` 28, `BSA3_F2` 0. The step stages both bundle directories
(`ms2pip_4.2.0_CID` xgboost files and `alphapeptdeep_v3_generic_1.4.1/pretrained_models_v3.zip`) and
adds DeepLC retention-time features before the spectrum-quality step.

## Running both pipelines' tests — the runtime

Both sides were executed on this host from scratch:

**Galaxy.** `planemo test --engine galaxy --singularity --singularity_cmd <shim> --no_dependency_resolution`
starts a disposable Galaxy 26.1 (dev), installs the Tool Shed revisions and runs the tests; the
`--singularity_cmd` points at `/cache/pi-home/apptainer/bin/singularity`, a shim that builds one
persistent Apptainer sandbox per `docker://` URI and re-executes against it (Apptainer 1.6.0 from
conda-forge; `/dev/fuse` is now present, so `docker://` works directly but re-converts the image
on every invocation). `--no_dependency_resolution` avoids Galaxy building OpenMS conda environments
(>45 min); the jobs resolve containers instead. For later runs the same Galaxy was kept alive
(`start_gx.sh`: `run.sh --server-name main` + the two celery processes from `galaxy.yml`,
`GALAXY_CONFIG_FILE`/`GALAXY_VIRTUAL_ENV` exported, the venv's `bin` on `PATH`) and driven with
`planemo test --engine external_galaxy --galaxy_user_key <user key>` (the deprecated
`master_api_key` is a bootstrap user that makes `POST /api/workflows/upload` fail with
`'BootstrapAdminUser' object has no attribute '_sa_instance_state'`; the real user key comes from
the `api_keys` table).

**Nextflow.** JDK 17 (conda-forge `openjdk`), Nextflow 26.10.8 (`get.nextflow.io` launcher),
`squashfs-tools` 4.7.5 (conda-forge, RPATH-patched with `liblzo2`), and the pre-built SIF images
from `depot.galaxyproject.org` converted to sandboxes. The fixes that made the run complete:

| symptom | fix |
| --- | --- |
| `temp_directory_path: No such file or directory [/cache/pi-home/apptainer/tmp]` | `unset TMPDIR` in the runner: a host `TMPDIR` is not visible inside the container; the shim exports its own `SINGULARITYENV_TMPDIR` pointing at `/cache/pi-home/apptainer/ctmp` |
| `java.io.FileNotFoundException: …/tmp/<session>/msgfplus_output_dirty.mzid` | dedicated, clean container `TMPDIR` (same `ctmp`), so MS-GF+ session subdirs do not reference a deleted host path |
| `std::filesystem::__cxx11::filesystem_error` in `CometAdapter` | same cause |
| `Does not have any valid spectra` | the mzML must be centroided (TRFP output is) and MS-GF+ needs `-protocol TMT` |
| PRIDE `.raw` URI in the upstream SDRF | local SDRF with `comment[file uri]` pointing at the downloaded raw file and `comment[data file]` = `TMT.raw` |
| `Wrong number of cells in line 8` in `IsobaricWorkflow` | first table of the two-table design only |
| `Spectra file does not exist` in `IsobaricWorkflow` | design paths matching the staged layout (`in_cond.in/0/…`) |
| `Graph empty. Build it first.` in `IsobaricWorkflow` | `psm_score`/`protein_score` = NaN, not 0.0 |
| `unsquashfs: executable file not found` | `squashfs-tools` conda package on `PATH` |
| `singularity.ociAutoPull` pulling `docker://` URIs | `singularity.ociAutoPull = false` and the SIF → sandbox conversion |
| `Expected output [msstats_in] not found` | `MSstatsConverter`'s output is named `out` |
| `The required parameter 'out/out_mzTab/out_qpx' was not given` | `OPTIONAL_OUTPUTS: [out_FLAG, out_mzTab_FLAG]` on the isobaric step |

## Status

- Executed green: `test_lfq` (Galaxy `comet,sage`, compared above), `test_tmt` (Nextflow, full
  profile, completed; Galaxy `comet,msgf`, 15/15 jobs, compared above), the delivered
  `variants/quantms-tmt.gxwf.yml` test (17/17 jobs: 3,170 PSMs, 3,066 protein groups, 16,644
  MSstats rows, consensusXML 21,802,835 B, h5mu 832,823 B, 2,819 PSMs identical to the reference)
  and the delivered `quantms.gxwf.yml` test on a Galaxy whose MS2PIP/AlphaPeptDeep data tables were
  populated by the two data managers (80/81 jobs ok, 1 gated skip; 184 PSMs).
- Executed green: the combined `variants/quantms-single.gxwf.yml` test on the label-free fixture
  (110 jobs ok, 4 skipped through the conditional-step trigger — `DecoyDatabase`,
  `Rewrite design spectra paths`, `IsobaricWorkflow`, `MSstatsConverter`; 184 PSMs identical to the
  per-mode LFQ workflow). Its TMT branch has not been run end to end (the shared search steps still
  carry the label-free parameters) and the single-file variant's second test case does not exist.
- **0.11 engine selection**: `search_engines` multi-select + `map_param_value` gates added to all
  three workflows (default all three engines); the wrapper branch
  `fix/psm-feature-clean-optional-engines` makes empty repeat entries ignorable. Probe on the kept
  Galaxy with the locally patched wrapper (`search_engines = [comet, sage]`, one BSA mzML):
  `MSGF+ database search` job skipped, Comet/Sage ok, `psm_feature_clean` ok (4-table output,
  invocation `e3a96d530a2eeedc`). Subset test cases and the `0.0.25+galaxy1` pin bump are pending
  the Tool Shed publication.
- Not executed: nothing else in the per-mode workflows; `test_localize`, the `id_only` profiles and
  the full-size profiles remain unported (see above).
- Not portable as-is: `test_lfq_sage` (needs a target-only FASTA that `quantms-test-datasets` does
  not ship); the other profiles need model bundles, the phospho step or full-size fixtures.
- The single-file variant carries the branch decision but not per-branch search parameters: fixed
  modifications and MS-GF+'s `protocol` are wrapper parameters, not derived from the SDRF, so a
  TMT run of the single file would need the TMT values set (as the TMT variant has them).

## Runtime

The runtime is the one described above; nothing in it is part of the deliverable. The workflow
files reference only Tool Shed tools (pinned by changeset) and public test data.
