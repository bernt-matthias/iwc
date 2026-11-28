# Interface — bigbio/quantms → Galaxy (DDA LFQ branch)

Source: `summary-nextflow.json` + `nextflow-galaxy-reference-data.md`.
Consumers: nextflow-summary-to-galaxy-data-flow, nextflow-summary-to-galaxy-template, test-plan work.

## Scope note

The pipeline branches on the SDRF rows (label-free → LFQ, isobaric → TMT) at runtime; the
Galaxy workflow keeps both branches' *interface surface* but the selected test exercises only
the LFQ branch. All inputs below are workflow-level; branch-routing is data-flow's job.

## Workflow inputs

| # | Galaxy input | gxformat2 shape | Source param | Evidence / requiredness | Confidence |
|---|---|---|---|---|---|
| 1 | `input` — SDRF samplesheet file | `type: collection`, `collection_type: sample_sheet:record`, `optional: false`, `column_definitions` (below) | `params.input` (schema: file-path, required; matches `*.sdrf.tsv`) | `sample_sheets[0]` ad-hoc (no nf-schema `schema:` key; validated in-pipeline by SAMPLESHEET_CHECK). Row-structured with two data columns (`comment[data file]`, `comment[file uri]`) → `sample_sheet:record`. The literal TSV is consumed by SAMPLESHEET_CHECK, sdrf-pipelines → OpenMS design, and QPX. Via Galaxy sample-sheet semantics the underlying dataset stays addressable. | Medium |
| 2 | `database` — protein FASTA | `type: data`, `format: fasta` (`auto_compressed_types: gz,bz2`), `optional: false` | `params.database` | Reference-data brief (required, no default). Same asset also feeds decoy-append branch. | High (pinned by reference brief) |
| 3 | ~~`search_engines`~~ **dropped** | — | `params.search_engines` | Not carried as a workflow input: no Galaxy port can select a search-tool subgraph, so v1 fixes the engine to Comet (the source default and `test_lfq` value). Re-introducing it requires a per-engine sub-workflow fan (msgf/sage) — ledger decision `search-engines-fan-v1-comet`. | High |
| 4 | `quantification_method` | `type: string`, `enum: ["feature_intensity","spectral_counting"]` (restrictions), `default: "feature_intensity"` | `params.quantification_method` | Enum-backed scalar, mode switch into PROTEOMICSLFQ. | High |
| 5 | `instrument` | `type: string`, optional, restrictions `["low_res","high_res"]` | `params.instrument` | Optional; passed to Comet/MSGF tool args. | Medium |
| 6 | `add_decoys` | `type: boolean`, `default: false` | `params.add_decoys` | Config default false; gates GENERATE_DECOY_DATABASE branch (structural). | High |
| 7 | `decoy_string` | `type: string`, `default: "DECOY_"` | `params.decoy_string` | Default per schema. | High |
| 8 | `decoy_method` | `type: string`, restrictions `["reverse","shuffle"]`, `default: "reverse"` | `params.decoy_method` | Enum-backed; wired to DecoyDatabase `method`. | High |
| 9 | `id_only` | `type: boolean`, `default: false` | `params.id_only` | Gates running ID subworkflow only (feedback into quantification step feeds `ch_ids_pmultiqc` anyway). | Medium |
| 10 | `best_per_spectrum_only` | `type: boolean`, `default: true` | `params.best_per_spectrum_only` | Wired to PercolatorAdapter `adv_opts.train_best_positive` ("at most one PSM per spectrum in the positive set"), the same behaviour as the source `-best_per_spectrum_only` flag. | High |
| 11 | `psm_level_fdr_cutoff` | `type: float`, `default: 0.01` | `params.psm_level_fdr_cutoff` | | High |
| 12 | `protein_level_fdr_cutoff` | `type: float`, `default: 0.01` | `params.protein_level_fdr_cutoff` | | High |
| 13 | `min_peptide_length` | `type: int`, `default: 6` | `params.min_peptide_length` | | High |
| 14 | `max_peptide_length` | `type: int`, `default: 40` | `params.max_peptide_length` | | High |
| 15 | `quantify_decoys` | `type: boolean`, `default: false` | `params.quantify_decoys` | | Medium |
| 16 | `mzml_features` | `type: boolean`, `default: false` | `params.mzml_features` | Changes output set (adds RAW features output). | Medium |
| 17 | `isotope_correction` | `type: boolean`, `default: false` | `params.isotope_correction` | TMT-branch guard; on LFQ it is inert. | Medium |
| 18 | `plex_corr_matrix_file` | `type: data`, optional, generic `data` (TSV matrix) | `params.plex_corr_matrix_file` | Reference-data brief; closes ledger `plex-corr-matrix-default`. Only meaningful when `isotope_correction` on the isobaric branch. | Medium |
| 19 | `accession` | `type: string`, optional, `default: ""` | `params.accession` | QPX dataset accession string (empty = auto). | Low |

### column_definitions for `input` (SDRF, sample_sheet:record)

Inferred from the BSA LFQ CI fixture (`BSA_design.sdrf.tsv`, 23 columns). Key roles:

| column | role | gxformat2 |
|---|---|---|
| `source name` | row identifier | string, optional: false |
| `comment [data file]` | per-element dataset (mzML) | data, optional: false, format mzml |
| `comment [file uri]` | dataset or remote URI | data or string, optional: true |
| `characteristics [organism]`, `characteristics [organism part]`, `characteristics [disease]` | factor metadata | string, optional: true |
| `factor value[...]` (labelling, fraction, etc.) | group / fraction factors | string, optional: true |
| `comment [fraction identifier]`, `comment [label]`, `comment [technical replicate]` | fraction / label keys | string, optional: true |
| `comment [proteomics database]` | per-row DB override | string, optional: true |
| remaining `characteristics[…]`/`comment[…]` | pass-through metadata | string, optional: true |

Ad-hoc note: columns are a regular `key [unit]` pattern; full 23-column set is pinned in the
test fixture, not repeated here. SAMPLESHEET_CHECK's required columns (source name,
comment[data file]) are the only required ones per the pipeline's own validation (`required` in
`schema_input`-style check is absent; validation is in `modules/bigbio/utils/samplesheet_check`).

## Workflow outputs (LFQ branch)

| Galaxy output | Source channel | Shape | Notes |
|---|---|---|---|
| `final_result` | `LFQ.out.final_result` (QPX_OPENMSCONSENSUS.out.qpx_dataset) | data (qpx.h5mu / dataset dir) | Published quantification artifact. |
| `msstats_in` | `LFQ.out.msstats_in` (PROTEOMICSLFQ.out.out_msstats) | data (csv) | MSstats input table. |
| `multiqc_report` | `SUMMARY_PIPELINE.out.ch_pmultiqc_report` | data (html) | MultiQC report. |
| `idresults` (checkpoint) | `ID.out.id_results` (idXML per sample) | collection (list) | Promoted for tests: per-sample ID step output. |
| `consensus_results` (checkpoint) | `ID.out.ch_consensus_results` / `PROTEOMICSLFQ.out.out_consensusXML` | data (consensusXML) | Promoted for tests: LFQ consensus. |

TMT branch emits `final_result`, `msstats_in` (MSstats CSV), `report*`; same two primary
outputs plus `consensusXML`. Tests address `final_result` / `msstats_in` / `multiqc_report`
for stability (labels fixed above).

## Excluded control params (recorded, not carried)

Assessment key: `safe` = runtime/publish/report UX only; `problematic` = would change scientific
output or is required with no Galaxy substitute (→ promoted above instead).

| Class | Params | Assessment |
|---|---|---|
| Output location | `outdir`, `publish_dir_mode`, `root_folder`, `local_input_type` | safe (Galaxy owns histories) |
| Notification | `email`, `email_on_fail`, `plaintext_email`, `max_multiqc_email_size` | safe |
| Runtime/report UX | `monochrome_logs`, `validate_params`, `trace_report_suffix`, `multiqc_title`, `skip_table_plots`, `multiqc_logo`, `pipelined variants`, `custom_config_version`, `custom_config_base`, `config_profile_*` | safe (`multiqc_logo`/`multiqc_title` cosmetic; multiqc wrapper in Galaxy pins its own config) |
| CLI plumbing | `help`, `help_full`, `show_hidden`, `version` | safe |
| Test infra | `pipelines_testdata_base_path` | safe |
| Resource limits | `max_memory`, `max_cpus`, `max_time` (if present in config, not schema) | safe (Galaxy scheduling) |
| Container/runtime | container-specific overrides (`conda`, `singularity_*`, `docker_registry`, engine env) | safe (Galaxy tool containers fixed by wrappers) |
| Report customization consumed live | `multiqc_methods_description` | safe — alters report prose only; note: a real file input in source, dropped because Galaxy MultiQC wrapper doesn't consume it; report content differs cosmetically from pipeline output. |

Excluded **analysis scalars** (default-bearing, shape-neutral — carried as workflow *defaults*
embedded in tool steps rather than inputs; listed for audit): `num_enzyme_termini`,
`allowed_missed_cleavages`, `precursor_mass_tolerance*`, `fragment_mass_tolerance*`,
`variable_mods`, `ms2_fragment_method`, `isotope_error_range`, `min/max_precursor_charge`,
`num_hits`, `max_mods`, `enable_mod_localization`, `fdr_*`, `klammer`, `percolator*`,
`picked_fdr`, `fdr_conservative`, `protein_inference_method`, `use_shared_peptides`,
`min_peptides_per_protein`, `top_PSMs`, `update_PSM_probabilities`, `ratios`, `normalize`,
`fix_peptides`, `include_all`, `protein_quant`/`protein_quant_debug`, `lfq_seeding_algorithm`,
`mass_recalibration`, `targeted_only`, `feature_*_min_score`, `lfq_intensity_threshold`,
`alignment_order`, `contaminant_string`, `enable_pmultiqc`, `pmultiqc_idxml_skip`,
`skip_rescoring`, `skip_ms_validation`, `skip_factor_validation`, `skip_experimental_design_validation`,
`validate_ontologies`, `use_ols_cache_only`, `peakpicking*`, `convert_dotd`, `reindex_mzml`,
`mzml_statistics`, `met_excision`, `sage_processes`, `db_debug`, `min_peaks`,
`quant_activation_method`, `reporter_mass_shift`, `min_reporter_intensity`,
`precursor_isotope_deviation`, `iso_normalization`, `reference_channel`, `iso_debug`,
`on_rt_tolerance`, `onsite_*` (rescore-by-Site option), `IL_equivalent`, `ms2features_*`,
`force_transfer_learning`, `epoch_to_train_ms2`, `transfer_learning_test_ratio`,
`run_fdr_cutoff`, `pp_debug`, `psm_clean`, `fdr_level`, `train_FDR`, `test_FDR`,
`subset_max_train`, `description_correct_features`, `export_decoy_psm`, `top`, `average`,
`best_charge_and_fraction`. Diminishing return; restore on demand — the Galaxy design fixes
sensible defaults in tool wrappers instead of exposing 168 knobs.

## Implementation resolution

Wiring completed after the first Galaxy import of the workflow (all three inputs that were
previously carried but unconnected are now resolved):

| Input | Resolution |
|---|---|
| `decoy_method` | connected to DecoyDatabase `method` |
| `best_per_spectrum_only` | connected to PercolatorAdapter `adv_opts.train_best_positive` |
| `search_engines` | removed from the workflow surface (v1 is Comet-only); the interface row above stays as the design record |

Every remaining input is consumed by at least one step; `scripts/check-workflow.py` enforces
this (check `unconnected`).

## Open questions / call-outs

- `sample_sheet:record` requires Galaxy ≥ sample-sheet input support; if the target instance
  cannot deliver the literal SDRF TSV to the SAMPLESHEET_CHECK / sdrf-pipelines steps alongside
  typed per-row mzML datasets, the template must add a `collect` dataset step (ledger:
  `sdrf-literalsheet-addressability`).
- SDRF validation steps (`SAMPLESHEET_CHECK` with `skip_*` / `validate_ontologies` params) are
  retained as workflow steps with the validation scalars above fixed to source defaults.
- Parameter/database file-format note: mzML per-row datasets assume `format: mzml`; full-raw
  instrument formats (thermo .raw → thermorawfileparser) are supported in source but the Galaxy
  surface keeps mzML (test fixture is mzML).
