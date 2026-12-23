# quantms: label-free DDA proteomics quantification (Nextflow port)

Galaxy conversion of [bigbio/quantms](https://github.com/bigbio/quantms) (tag `1.10.0`), the
Nextflow pipeline for quantitative mass-spectrometry-based proteomics. This workflow carries the
**label-free (LFQ) DDA spine** that the source pipeline's own `test_lfq` profile exercises:

SDRF validation → experimental design → mzML indexing → per-sample Comet, MS-GF+ and Sage database
search → multi-engine PSM union → spectrum-quality features → Percolator rescoring → ProteomicsLFQ
quantification → QPX dataset → MultiQC report.

The FDR pipeline follows the source pipeline's defaults: Percolator scores PSMs with
`-score_type pep` and applies `-score:fdr` at the experiment level (`run_fdr_cutoff`, default
0.1), ProteomicsLFQ quantifies with Seeding=biosaur2 and `targeted_only=true`, and the QPX
step publishes both the h5mu and the parquet bundle, like upstream.

The isobaric (TMT/iTRAQ) branch lives in `variants/quantms-tmt.gxwf.yml`, a single workflow that can
derive the branch from the SDRF in `variants/quantms-single.gxwf.yml`, and the MS2PIP/AlphaPeptDeep
model paths are the one part that still needs external model bundles (see
`open-requirements.ledger.yml` and `test-coverage.md`).

## Inputs dataset

- `sdrf`: SDRF (Sample and Data Relationship Format) samplesheet (`sdrf.tsv`), describing the
  experiment, the raw files and the sample metadata
- `mzml`: collection (list) of peak-picked mzML files, one element per run. Element identifiers
  must match the `comment[data file]` column of the SDRF up to the file extension
- `database`: protein database in FASTA format. For DIA data it must not contain decoy sequences;
  for DDA data the decoys may either be present already (`add_decoys` = false) or be appended by
  the workflow (`add_decoys` = true)

## Inputs values

| Input | Meaning |
|---|---|
| `add_decoys` | Generate decoys from the target database and append them before the search |
| `decoy_string` / `decoy_method` | Decoy accession prefix and decoy generation method (`reverse`/`shuffle`) |
| `quantification_method` | `feature_intensity` (also emits the MSstats input table) or `spectral_counting` |
| `instrument` | Comet instrument class, `high_res` or `low_res` |
| `best_per_spectrum_only` | Keep only the best-scoring PSM per spectrum after FDR filtering |
| `psm_level_fdr_cutoff`, `protein_level_fdr_cutoff` | Experiment-wide FDR cutoffs applied inside the quantification step |
| `run_fdr_cutoff` | Percolator PSM-level FDR cutoff (`-score:fdr`, default 0.1), applied before feature extraction |
| `min_peptide_length`, `max_peptide_length` | Peptide length window for the search |
| `quantify_decoys` | Also quantify decoy peptides |
| `mzml_features` | Compute per-file MS1 statistics for the report |
| `accession` | QPX dataset accession (empty = generated) |
| `search_engines` | Multi-select of search engines to run: `comet`, `sage`, `msgf` (default all three); gates the corresponding search steps, at least one engine must be selected |
| `fixed_modifications` / `variable_modifications` | Multi-selects of Unimod terms passed to Comet, Sage and MS-GF+; options are derived from the connected search tool parameters. Defaults: `Carbamidomethyl (C)` fixed / `Oxidation (M)` variable (TMT variant: `Methylthio (C)`, `TMT6plex (N-term)`, `TMT6plex (K)` fixed) |
| `msgf_protocol` | MS-GF+ protocol (`automatic`, `phospho`, `iTRAQ`, `iTRAQ_phospho`, `TMT`, `none`); default `automatic`, TMT variant `TMT` |
| `enzyme` | Search enzyme passed to Comet/Sage; MS-GF+ gets the mapped spelling (`Trypsin/P` etc.). Defaults `Trypsin` (LFQ/combined) / `Trypsin/P` (TMT) |
| `precursor_mass_tolerance`, `precursor_mass_tolerance_unit` | Precursor mass tolerance and unit (`ppm`/`Da`) for Comet, MS-GF+ and the Sage right tolerance |
| `fragment_mass_tolerance`, `fragment_mass_tolerance_unit`, `sage_fragment_tol_left` | Fragment mass tolerance and unit for Comet/Sage (left Sage value negative); Comet keeps fragment unit `Da` |
| `fragment_method`, `comet_fragment_bin_offset` | MS-GF+ fragmentation method (`CID`/`HCD`/`ETD`) and Comet bin offset (`0.0`/`0.4`) |
| `ms2_tolerance`, `ms2_tolerance_unit` | Fragment tolerance passed to the MS2/retention-time prediction step |
| `tmt6plex_correction_matrix`, `isotope_correction` | Isobaric correction matrix (default matches `assets/tmt6plex_default_correction.matrix`) and isotope-correction switch (combined/TMT variants) |
| `id_only`, `enable_mod_localization`, `enable_fine_tuning` | Single workflow: skip the quantification/QPX tail, run OpenMS PhosphoScoring after Percolator, or fine-tune AlphaPeptDeep via `quantmsrescoring_transfer_learning` |
| `feature_generators`, `ms2pip_bundle`, `alphapeptdeep_bundle` | Single workflow: prediction generators (`ms2pip`, `deeplc`, `alphapeptdeep`; default `deeplc`) and model bundles (defaults `ms2pip_4.2.0_CID`, `alphapeptdeep_v3_generic_1.4.1`) |

## Processing

Steps are labelled as they appear in the Galaxy editor; frames group them into the four phases of
the source pipeline.

01 - SDRF validation, design, decoy database

- **Check SDRF samplesheet** (`samplesheet_check`): validate the SDRF (required columns, one row
  per MS run) against the `ms-proteomics` template and publish the check report
- **Generate experimental design** (`experimental_design`): convert the SDRF into the OpenMS
  experimental design plus the OpenMS parameter files
- **Build decoy protein database** (`decoy_database`): append reversed decoys to the target FASTA,
  gated off unless `add_decoys` is true
- **Merge target and decoy database** (`database_merge`): pick the decoyed FASTA when it exists and
  fall back to the supplied target database otherwise, so the search always gets one FASTA

02 - Per-sample identification (map over mzML)

- **Index mzML** (`mzml_indexing`): FileConverter rewrites every mzML with a spectrum index, the
  source's `MZML_INDEXING`; all downstream steps read the indexed file
- **Search engine gates** (`gate_comet`, `gate_sage`, `gate_msgf`): `map_param_value` turns the
  `search_engines` multi-select into three booleans; each search step is skipped via the
  conditionally-skip trigger when its engine is not selected. A skipped engine yields an empty
  bundle entry that the union step ignores; at least one engine is required.
- **Comet database search** (`comet_search`): CometAdapter search of every mzML against the database
  with the modifications the SDRF declares (carbamidomethyl (C) fixed, oxidation (M) variable),
  written as an OpenMS idparquet bundle (gated by `search_engines`)
- **Sage database search** (`sage_search`): SageAdapter search of the same mzML with the source's
  Sage parameters (5 ppm / 0.03 Da, 6–40 residues, `rev` decoy prefix, IL-equivalent indexing),
  also as an idparquet bundle (gated by `search_engines`)
- **MSGF+ database search** (`msgf_search`): MSGFPlusAdapter with the source's MS-GF+ parameters
  (`Trypsin/P`, CID, high-res, charges 2–4, at most 3 modifications), also as an idparquet bundle
  (gated by `search_engines`)
- **Merge and clean engine PSMs** (`psm_clean`): `quantms-rescoring psm_feature_clean` on one run —
  keeps PSMs that have an MS2 spectrum, drops invalid/duplicate hits, rebuilds the protein tables
  and writes the union Percolator feature table of all engines (the step the source pipeline runs
  whenever more than one search engine is configured)
- **Predict MS2 and retention-time features** (`ms_rescore_features`): `rescoring msrescore2feature`
  annotates the bundle with predicted features — the source's `MSRESCORE_FEATURES` step, run here
  after the union so the workflow keeps both the cleaned multi-engine table and the predictions.
  **It needs both model data tables populated first**, because the wrapper stages
  `--ms2pip <bundle>` and `--alphapeptdeep <bundle>` unconditionally: run the galaxyp
  `data_manager_ms2pip_models` (current `1.0.0+galaxy3` handles one or more selected models; older
  revisions passed the multiselect as one comma-joined argument, so they only worked with a single
  model) and `data_manager_alphapeptdeep_models`. The step's
  `tool_state` names two installed bundles: `ms2pip_4.2.0_CID` (the BSA test data is CID; HCD/TMT
  datasets need another model installed) and `alphapeptdeep_v3_generic_1.4.1` (the only v3 bundle).
  Without those data tables the workflow fails validation — this is the one deployment prerequisite
  beyond Tool Shed tools. The step runs the **DeepLC** generator only: the earlier wrapper
  (0.0.25+galaxy0) handed MS2Rescore the Galaxy object-store path (`dataset_<uuid>.dat`) as `--mzml`,
  and MS2Rescore requires a `.mzML`-suffixed file or a directory there, so MS2PIP and AlphaPeptDeep
  annotations failed on any real Galaxy dataset (DeepLC predicts retention times from the sequence
  and does not read the spectrum). The pinned wrapper `0.0.25+galaxy1` (`608284553893`) stages the
  spectrum under its run name and passes a directory; `feature_generators` is still `[deeplc]` here
  and `ms2pip`/`alphapeptdeep` can be enabled as a follow-up (see `test-coverage.md`, ledger entry
  `msrescore2feature-spectrum-path-extension`)
- **Add spectrum quality features** (`spectrum_features`): `rescoring spectrum2feature` annotates the
  merged bundle with spectrum-quality columns (the source's `SPECTRUM_FEATURES`)
- **Convert PSMs to idXML** (`id_to_idxml`): IDFileConverter turns each run's merged bundle into the
  idXML that Percolator and ProteomicsLFQ consume
- **Sanitize non-finite search features** (`sanitize_features`): the union bundle can carry a
  non-finite MS-GF+ fragment-error standard deviation (`StdevErrorAll`/`StdevErrorTop7` = `NaN` for a
  degenerate variance); the released OpenMS 3.6.0 container rejects NaN in the Percolator feature
  matrix, while newer OpenMS (the source image) clamps it to `0.0` in
  `PercolatorFeatureSetHelper::addMSGFFeatures`. This `tp_awk_tool` step applies the same rewrite on
  the idXML (output format inherited) and is a no-op when every value is finite
- **Percolator PSM rescoring** (`psm_rescoring`): PercolatorAdapter (target-decoy FDR, `-score_type pep`)

03 - Quantification (reduce to one experiment)

- **Sort mzML for ProteomicsLFQ** (`sort_mzml`): merge the per-sample mzML into one sorted file
- **Sort idXML for ProteomicsLFQ** (`sort_ids`): merge and sort the rescored idXML files so the
  identification order matches the spectra order
- **ProteomicsLFQ label-free quantification** (`proteomics_lfq`): second-pass search, feature
  detection, alignment, linking, protein inference and quantification in one reduce step
- **Build QPX dataset** (`qpx`): build the QPX dataset from the consensusXML (h5mu plus the
  parquet table set)

04 - Reporting

- **mzML statistics** (`mzml_stats`): per-file MS1 statistics (quantms-utils), gated by `mzml_features`
- **pmultiqc quality-control report** (`pmultiqc`): MultiQC report over the quantification results,
  driven by its `quantms` plugin (ProteomicsLFQ mzTab + OpenMS design + per-file mzML statistics)

## Outputs

- `final_result`: QPX dataset (h5mu), the published quantification artifact
- `qpx_parquet`: list collection of the QPX parquet tables (`qpx.psm`, `qpx.dataset`, `qpx.feature`,
  `qpx.pg`, `qpx.run`, `qpx.sample`, `qpx.ontology`, `qpx.provenance`)
- `msstats_in`: MSstats input table (CSV), for downstream statistical analysis
- `sdrf_validation_report` / `sdrf_config` / `openms_design`: SDRF artefacts (samplesheet check
  report, OpenMS configuration table, OpenMS design table)
- `multiqc_report`: MultiQC HTML report
- `idresults`: the rescored idXML collection (checkpoint, promoted for testing)

## One workflow for both branches

`variants/quantms-single.gxwf.yml` (31 steps) reproduces the source's single-workflow behaviour:

```
sdrf ─┬─ tp_awk_tool  (prints true/false from comment[label], case-insensitive)
      ├─ tp_awk_tool  (same, for "label free")
      └─ param_value_from_file (x2)  → expression.json booleans
                                       Is the experiment isobaric? / Is the experiment label-free?
   shared identification chain ──►  Predict MS2 and retention-time features   when ← label-free
                                ──►  mzML statistics                           when ← label-free
                                ──►  pmultiqc quality-control report           when ← label-free
                                ──►  ProteomicsLFQ label-free quantification   when ← label-free
                                ──►  Rewrite design spectra paths              when ← isobaric
                                ──►  Isobaric quantification                   when ← isobaric
                                ──►  MSstats converter                         when ← isobaric
   pick_value × 3 (pick_style first): PSM bundle, consensusXML, MSstats table → one QPX step
```

The gating uses Galaxy's **"Conditionally skip step?"** trigger: the step carries `when: $(inputs.when)`
and an extra `when` input connection (`in: {when: <step>/boolean_param}`, no tool parameter involved).
The booleans come from the SDRF (`comment[label]` read by awk, cast by `param_value_from_file` into
`expression.json` datasets). A `when` expression only evaluates to a boolean when its source arrives as
an `expression.json` dataset, and a skipped step's outputs are null expression.json datasets, which
`pick_value` (pick_style `first`) ignores:

- **Predict MS2 and retention-time features** (DeepLC, label-free only) sits between the union and the
  spectrum-quality step; `Pick the PSM bundle` takes its output when it ran and the cleaned union
  otherwise.
- **Label-free tail** (label-free only): sort steps, ProteomicsLFQ, mzML statistics and pmultiqc.
- **Isobaric tail** (isobaric only): design-path rewrite, IsobaricWorkflow and MSstatsConverter (which
  runs only when IsobaricWorkflow ran, because it consumes its output).
- **Results** (both): `consensus_pick` and `msstats_pick` select the running branch's consensusXML and
  MSstats table, and one QPX step builds the dataset. `multiqc_report` is produced by the label-free
  branch only.

Verified on the kept Galaxy: the one-run smoke test (30 ok, 4 skipped) and the full `test_lfq`
fixture test pass (110 jobs ok, 4 skipped: `DecoyDatabase`, `Rewrite design spectra paths`,
`IsobaricWorkflow`, `MSstatsConverter`), and the label-free branch reproduces the per-mode workflow
exactly (184 PSMs, 102 features, 38 protein groups, 90 MSstats rows, h5mu 139,536 B, 100 % identical
PSMs).

The combined workflow carries the **label-free search parameters** (Carbamidomethyl fixed, MS-GF+
CID/high-res, Sage 5 ppm/0.03 Da): fixed modifications and MS-GF+'s `protocol` are wrapper parameters
that are not derived from the SDRF, so a TMT run through the combined workflow needs the TMT variant
unless those parameters are changed (they are the TMT profile's values there). The SDRF-driven gates
themselves work for both branches.

## Tool sources

Every step comes from a Tool Shed repository pinned to an explicit changeset revision; **the workflow
embeds no user-defined tool**. The galaxyp **OpenMS 3.6+galaxy0/galaxy1** wrappers do the
mass-spectrometry work (DecoyDatabase `17:3e0fdec1b948`, FileConverter `e396ecee2c3d`, CometAdapter
`10:cd045b45b80a`, MSGFPlusAdapter `2cd98b91453b`, SageAdapter `308df9e927d2`, IDFileConverter
`5c901e09d346` (3.6+galaxy1), PercolatorAdapter `10:ebeb62fdfb30`, ProteomicsLFQ `0:88dc3dbdcaed`),
the quantms-utils / quantms-rescoring / sdrf-pipelines / QPX / pmultiqc steps the same owner's
published wrappers (quantmsutils_checksamplesheet `3a9e85677195`,
sdrfpipelines_convert_openms `3cb2aea55859`, quantmsrescoring_psm_feature_clean `7d8ed4e929ad`,
quantmsrescoring_spectrum2feature `6c034d2dbae3`, quantmsrescoring_msrescore2feature
`608284553893` (0.0.25+galaxy1), quantmsutils_mzmlstats `d250f3160155`,
qpx_convert_openms_consensus `eb807589b9e1`, pmultiqc `e984dbc15307`), plus the iuc `pick_value`
utility (`1:b19e21af9c52`), the iuc `map_param_value` utility (`2:022a635f2283`) and the core
`__SORTLIST__` collection-sort utility (`1.0.0`). The `quantmsrescoring_psm_feature_clean` pin is
still `7d8ed4e929ad` (`0.0.25+galaxy0`): the engine-subset input needs the optional-repeat-parameter
revision `0.0.25+galaxy1` (tools-galaxyp branch `fix/psm-feature-clean-optional-engines`), which is
bumped in once published; the default all-three selection works with the current pin.

**Merge and clean engine PSMs** runs the published `quantmsrescoring_psm_feature_clean` wrapper: one
`repeat engines` entry per search engine, each connected to that engine's nested per-run bundle
collection (four tables per run), plus the run's mzML. The wrapper reads the merge priority from each
bundle's `search_params.parquet`, so the engines are merged in the source's order (Comet, MS-GF+,
Sage) whatever order the repeat uses.

**Add spectrum quality features** (`quantmsrescoring_spectrum2feature`) is the source's
`SPECTRUM_FEATURES` step: it annotates the merged bundle with spectrum-quality columns before the
idXML conversion.

Source steps whose wrappers exist but are **not** wired, because they need resources a stock Galaxy
does not have:

- `quantmsrescoring_transfer_learning` (`8a757d5a2d77`) — the model fine-tuning path: it needs a
  model file as input and a trained model to hand on, so it only makes sense with MS2PIP/AlphaPeptDeep
  bundles installed
- `thermo_raw_file_converter` (`5c04f9decc01`) and `openms_peakpickerhires` (`8379caf4c692`) — raw
  input preparation. It needs a second spectra input (`.raw`) merged with the mzML collection, and
  gxformat2 has no collection-concatenation primitive, so it cannot live in the same workflow as the
  mzML input

The isobaric (TMT/iTRAQ) branch is a separate workflow, `variants/quantms-tmt.gxwf.yml` (17 steps),
built from the source's `workflows/tmt.nf` with `openms_isobaricworkflow` (`2856a17d21c0`,
`3.6+galaxy1`, where `psm_score`/`protein_score` are optional and left unset/`null`) and
`openms_msstatsconverter` (`1fbdf93e8794`). Two steps are specific to it: **Rewrite design spectra
paths** (`tp_awk_tool`) keeps the first table of the two-table experimental design and prefixes its
`Spectra_Filepath` column with `in_cond.in/0/` (the staged layout `IsobaricWorkflow` resolves
literally; `MSstatsConverter` keeps reading the untouched two-table design), and its search
parameters carry the TMT modifications (Methylthio (C) + TMT6plex (N-term/K), MS-GF+ `protocol=TMT`,
`fragment_method=HCD`, `instrument=low_res`). Its test uses the full centroided PXD000001 mzML
(78 MB, 7,534 scans) and the patched SDRF `test-data/PXD000001.with-dda.sdrf.tsv`. The variant's test
runs green as a planemo test (17/17 jobs): 3,170 PSMs, 3,066 protein groups, 16,644 MSstats rows,
2,819 PSMs identical to the Nextflow `test_tmt` reference; the like-for-like `comet,msgf` copy
(no Sage, no spectrum features) was the configuration compared in `test-coverage.md` (15/15 jobs,
3,097 PSMs, 2,808 identical).

Because the SDRF-consuming wrappers declare the `sdrf.tsv` format, the workflow needs a Galaxy that
registers that datatype (`galaxyproject/galaxy` `release_26.1` or newer); the `sdrf` input is
uploaded with that filetype.

## Testing

```bash
planemo test quantms.gxwf.yml --singularity
```

The test profile is derived from the source pipeline's `conf/tests/test_lfq.config` and runs the
BSA/SoCe detergent CI dataset (6 mzML runs). Release 0.4 was verified end-to-end against a local
Galaxy 26.1 (`--engine external_galaxy`, singularity enabled): 32 workflow steps expanded to 45 jobs
(44 ok, `decoy_database` skipped by its gate) and every output assertion passed (invocation
`96990fedc6fbbfff`, history `e01ab6a2899dc8b0`).

0.6/0.7 add the sanitize step and run both profiles against their Nextflow counterparts. Current
comparisons (fixtures, parameters and numbers in `test-coverage.md`):

| profile | Nextflow | Galaxy | identical PSMs |
| --- | --- | --- | --- |
| `test_lfq` (`comet,sage`) | 55 PSMs, 41 features, 22 protein groups | 65 PSMs, 50 features, 24 protein groups | 42 of 55 |
| `test_tmt` (`comet,msgf`) | 3,025 PSMs, 3,048 protein groups, 16,278 MSstats rows | 3,097 PSMs, 3,048 protein groups, 16,488 MSstats rows | 2,808 of 3,025 (93 %) |

The LFQ run is the 0.6 configuration (engine set matched, MS2/SNR steps removed, sanitize step a
no-op); the TMT comparison used the same engine-set/parameter-matched copy of the TMT variant.

The delivered `quantms.gxwf.yml` test (all 21 steps, three engines, spectrum-quality features and the
DeepLC prediction step) passed end to end on a Galaxy with the `ms2pip_models` and
`alphapeptdeep_models` data tables populated by the galaxyp data managers: **80 jobs ok, 1 gated
skip, 0 failed**, 184 PSMs. Without those data tables the MS2-prediction step's bundle selects fail
validation, so that Galaxy is a deployment prerequisite for the workflow as published.

The two-engine union is now part of the workflow, so the earlier structural gap (Comet-only
searches ranked by `PSMFeatureExtractor`) is closed: `interaction-log.md` §11 records that audit and
§12 the conversion. What remains is **container provenance, not workflow logic** (§13 has the
measurements): the Tool Shed wrappers pin the bioconda OpenMS `3.6.0` build (revision `5d5cbff`, Comet
`2024.01`), the source runs its own `ghcr.io/bigbio/openms-tools-thirdparty:2026.07.02` (OpenMS
`3.6.0-pre-HEAD-2026-07-02`, revision `309b88a`, Comet `2025.01 rev. 1`). Two measurable consequences:

- the newer OpenMS emits four fewer Comet metavalues (`COMET:xcorr`, `COMET:spscore`, `COMET:sprank`,
  `Comet:lnrSp`). quantms-rescoring's consensus registry is keyed on those names, so they are neither
  advertised nor imputed and Percolator receives **30 features instead of 34** — the missing ones are
  absent (rather than worst-case imputed) on the 163 of 480 merged PSMs that only Sage identified
- Comet `2025.01` and `2024.01` score differently: the candidate sets are the same (316 of 317 hits
  shared) but 97 of 200 shared candidates get a different xcorr

Everything else was verified to match: Sage produces the same 266 PSMs with the same metavalues in
both containers, the union produces the same 480 candidate PSMs with the same row patterns, and the
source image's `PercolatorAdapter` on this workflow's union bundle gives the same result as the
workflow's own (`BSA3_F2`: no identification at q-value 0.1, 9 at 0.3), so the adapter build, the
`-threads` value and the parquet→idXML conversion are not levers. Every reported PSM in both runs is
borderline (reference PEPs 0.13–0.39), which is why `BSA3_F2` is the visible casualty: all ten of its
reference PSMs are candidates here with the same sequences, they just sit above the q-value cutoff.

The QPX wrapper bundles qpx 1.3.0 where the reference run runs 1.1.3, so it writes larger members
for the same tables and adds one column (`modification_candidates`); the parquet collection also
names its elements `qpx.*` after the wrapper's file pattern where the Nextflow run writes
`openms.*`.

Static checks that do not need a Galaxy instance:

```bash
# downloads and caches the tool schemas that check-workflow.py reads
npx --yes --package @galaxy-tool-util/cli@1.15.0 gxwf validate quantms.gxwf.yml --cache-dir /tmp/gxwf-cache
uvx --from pyyaml python scripts/check-workflow.py quantms.gxwf.yml --cache-dir /tmp/gxwf-cache
```

`planemo workflow_lint --iwc` reports no problems for the workflow and its tests apart from the
optional `creator` field, which is left for the submitting author to fill in.

## Backlog / open items

Recorded as open entries in `open-requirements.ledger.yml` (non-blocking; none affects the
delivered workflows or their tests):

- **MS2PIP / AlphaPeptDeep prediction** — `ms_rescore_features` still runs
  `feature_generators: [deeplc]`. Unblocked in 0.9 by `msrescore2feature 0.0.25+galaxy1` and
  `data_manager_ms2pip_models 1.0.0+galaxy3`; needs a test Galaxy with both model data tables
  (and a new run of the data manager for multi-model selection) and a comparison with Nextflow.
- **Combined workflow TMT branch** — `variants/quantms-single.gxwf.yml` has only been run on the
  label-free fixture; its shared search steps carry the LFQ search parameters
  (Carbamidomethyl, MS-GF+ CID/high_res, Sage 5 ppm/0.03 Da). Needs branch-specific search
  settings (or a documented split: TMT runs use the TMT variant) and a second test case with the
  TMT SDRF + PXD000001 mzML.
- **TMT / localize / id_only profile tests** — workflow features are present and the single
  workflow tests now include `test_lfq`, `test_lfq_sage`, `test_tmt`, `test_tmt_corr`,
  `test_dda_id_ms2pip` and `test_dda_id_alphapeptdeep` (7 tests total). They were not executed in
  this pass: the TMT/dda_id cases need list-valued workflow inputs (`fixed_modifications`,
  `feature_generators`) that planemo 0.75.48's workflow-test staging turns into collections (API
  driver or planemo fix needed), engine subsets depend on the pending
  `quantmsrescoring_psm_feature_clean 0.0.25+galaxy1` pin, and the dda_id cases need the model data
  tables. `test_localize` and `test_dda_id_fine_tuning` cannot be added yet: `lfq_ci_phospho` ships
  only SDRF and FASTA, no mzML fixture.
- **Full-size profiles** — `test_full_lfq`/`test_full_tmt` (tens-of-GB PXD001819/PXD005486
  fixtures) are out of scope for standard Galaxy CI; document them as manual/nightly runs against
  the same single workflow.
- **Extract modifications directly from the SDRF (TODO)** — 0.12 exposes `fixed_modifications`,
  `variable_modifications` and `msgf_protocol` as workflow inputs (defaults preserve the LFQ/TMT
  profiles) so other chemistries can be selected, but that is a manual workaround: fixed and
  variable modifications should be extracted directly from the SDRF (its
  `fixed_modifications`/`variable_modifications` columns, already converted into
  `openms_config`/`openms.tsv` by `Generate experimental design`) and fed to Comet, Sage and
  MS-GF+ without user input. That needs a small expression-tool companion wrapper (or added
  converter outputs) emitting `expression.json` JSON-list values, plus a consistency check across
  runs. MS-GF+ protocol is a profile parameter in the source (not SDRF-derived) and stays an input;
  enzyme, tolerances, fragment method and instrument remain pinned per workflow variant.
- **Per-profile engine sets** — implemented in 0.11 for the workflow side: `search_engines` is a
  multi-select (`comet`, `sage`, `msgf`; default all three) mapped by three `map_param_value` steps
  to booleans that gate the search steps, and the upstream wrapper branch
  `fix/psm-feature-clean-optional-engines` makes the repeat `idparquet` parameter optional so
  skipped engines are ignored. Remaining: publish the wrapper revision on the Tool Shed, bump the
  workflow pin to `0.0.25+galaxy1`, and add engine-subset test cases (the default all-three test
  runs unchanged; subset runs need the new pin).
- **SDRF-derived modifications** — fixed/variable modifications and MS-GF+ `protocol` are pinned
  in `tool_state`, not read from the SDRF; matching the source for other chemistries needs
  workflow inputs.
- **Unwired source steps** — `quantmsrescoring_transfer_learning` (needs a model file),
  `openms_phosphoscoring` (and the `test_localize` profile), `thermo_raw_file_converter` /
  `openms_peakpickerhires` (second spectra collection cannot be merged in gxformat2), and
  `TDF2MZML` / `DECOMPRESS` (no wrappers).
- **Remaining Nextflow test profiles** — `test_lfq_sage` (needs a target-only FASTA for
  `add_decoys=true`), `test_tmt_corr` (expose `correction_matrix` / `isotope_correction` and a
  fixture), the three `test_dda_id_*` profiles (`id_only` gate skipping quantification; assertion
  on `idresults`; model bundles / transfer learning), and `test_full_lfq` / `test_full_tmt`
  (full-size PXD001819/PXD005486 fixtures, likely manual/nightly). Also add gate-off tests
  (`mzml_features=false`, `add_decoys=true` on LFQ) and stronger content assertions (QPX tables,
  consensusXML/mzTab bounds, MSstats counts, MultiQC sections).
- **Test portability** — `planemo test` of the workflows assumes a Galaxy with the `sdrf.tsv`
  datatype (26.1+) and the MS2PIP/AlphaPeptDeep data tables populated; a fresh Galaxy needs the
  data managers run or test data-table overrides. Fixtures are remote GitHub URLs.
- **Subworkflow restructuring (candidate)** — factor the 4 components (`prep` = SDRF validation /
  design / decoy / merge, `identification` = indexing / searches / union / features / rescoring,
  `lfq_quant`, `isobaric_quant`) into Galaxy subworkflows so the LFQ/TMT/combined workflows share
  them. Assessment: it helps editor readability (31 → ~6 nodes) and reuse, and prep plus the
  rescoring tail are identical across branches; but LFQ and TMT differ in 10 search-parameter
  values (Comet/Sage/MS-GF+ enzymes, fixed modifications, tolerances, MS-GF+ protocol, fragment
  method, instrument), so true 1:1 reuse requires exposing those as subworkflow inputs (or two
  generated identification flavours). Inline subworkflows are portable; relative `@import` is only
  resolved by local tooling (not bare Galaxy upload), and nested collection mapping plus `when`
  gating of subworkflow outputs needs a prototype run; `check-workflow.py` would need recursion
  into `run:`.
- **IWC submission hygiene** — move Foundry working files (`foundry-run.yml`,
  `galaxy-test-plan.yml`, `iwc-comparison-notes.md`, `nextflow-galaxy-*.md`,
  `test-data-refs.json`, etc.) out of the deliverable directory before opening the PR; optional
  `creator` metadata (lint warning).
