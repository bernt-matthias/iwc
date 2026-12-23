# Changelog

## [0.14] - 2026-12-19

Implement the three staged extensions for the single workflow: remaining search-setting inputs, id_only /
model-generator / localization / fine-tuning features, and the full-size profile scope decision.

- **Stage 1 – all remaining pinned search settings become workflow inputs** in all three workflows:
  `enzyme` (with `map_msgf_enzyme` applying the source's Trypsin→Trypsin/P etc. mapping for MS-GF+),
  `precursor_mass_tolerance` / `fragment_mass_tolerance` and their units, the Sage left tolerances
  (`sage_precursor_tol_left`, `sage_fragment_tol_left`, because Galaxy cannot negate a runtime
  parameter), `fragment_method`, `comet_fragment_bin_offset`, `ms2_tolerance` / `ms2_tolerance_unit`
  (for ms_rescore_features), and `tmt6plex_correction_matrix` / `isotope_correction` (variants; the
  default matrix equals `assets/tmt6plex_default_correction.matrix`). Defaults preserve the current
  LFQ and TMT profiles. Step counts: label-free 25, combined single 39, TMT variant 21.
  The `quantmsrescoring_psm_feature_clean` pin bump is still pending Tool Shed publication of
  `0.0.25+galaxy1`; existing tests keep the published pin.
- **Stage 2 – single workflow gains the remaining profile features**:
  - `id_only` gates the quantification/report/QPX steps via `when` expressions
    (`$(inputs.when && !inputs.id_only)` on the branch tails, `$(inputs.id_only == false)` on the
    picks/QPX), leaving `idresults` available for identification-only profiles;
  - `feature_generators` (multi-select `[ms2pip, deeplc, alphapeptdeep]`, default `[deeplc]`),
    `ms2pip_bundle` and `alphapeptdeep_bundle` (options derived from the connected data-table
    selects) are inputs; `ms_rescore_features` is gated by `Is the experiment label-free? || id_only`;
  - `enable_mod_localization` gates a new `openms_phosphoscoring` step (`3.6+galaxy0`, changeset
    `c80a1674d75b`) after Percolator; a `pick_value` (`Pick the rescored identification`) selects its
    output when it ran and the Percolator idXML otherwise;
  - `enable_fine_tuning` gates a new `quantmsrescoring_transfer_learning` step (`0.0.25+galaxy0`,
    changeset `b23c5d8e45b4`) whose `retrained_model` feeds a second prediction step
    (`Predict MS2 and retention-time features (fine-tuned model)`); `psm_bundle_pick` now picks
    among the fine-tuned prediction, the normal prediction and the cleaned union.
- **Tests**: `variants/quantms-single.gxwf-tests.yml` now has seven cases: the original label-free
  three-engine branch, `test_lfq` and `test_lfq_sage` (engine subsets passed as comma strings
  because planemo 0.75.48 workflow test staging turns YAML lists into collections; `test_lfq_sage`
  uses the target-only BSA FASTA and `add_decoys=true`), `test_tmt` and `test_tmt_corr` (TMT
  PXD000001 fixture, engines `comet,msgf`, TMT modifications/protocol/25 ppm/0.2 Da/HCD/low_res;
  `test_tmt_corr` with isotope_correction=true), and `test_dda_id_ms2pip` /
  `test_dda_id_alphapeptdeep` (msgf only, `id_only=true`, asserting `idresults`, feature generators
  deeplc+ms2pip with the TMT bundle or deeplc+alphapeptdeep with the generic bundle). None of the
  six new cases was executed in this pass: the TMT/dda_id cases need list-valued workflow inputs
  (`fixed_modifications`, `feature_generators`) which planemo 0.75.48's workflow-test staging cannot
  pass (planemo fix or API driver needed) and depend on the pending
  `quantmsrescoring_psm_feature_clean 0.0.25+galaxy1` pin for engine subsets; `test_localize` and
  `test_dda_id_fine_tuning` have no mzML fixture in `quantms-test-datasets` (`lfq_ci_phospho` ships
  only the SDRF and FASTA).
- **Stage 3 – full-size profiles documented as out of scope** for standard Galaxy CI: `test_full_lfq`
  (PXD001819) and `test_full_tmt` (PXD005486) use tens-of-GB fixtures and would only run
  manually/nightly against the same single workflow.
- Verification: `gxwf validate` passes for all three workflows (25/25, 39/39, 21/21) and
  `scripts/check-workflow.py` reports 0 problems; a small probe verified boolean `when` expressions
  reference connected inputs (`$(inputs.id_only == false)`) in Galaxy.


## [0.12] - 2026-12-18

Expose the chemistry-defining search parameters as workflow inputs instead of pinning them in `tool_state`.

- **New workflow inputs** in all three workflows:
  - `fixed_modifications` and `variable_modifications`: multi-select (`type: [string]`), option list
    derived from the connected Comet/Sage/MS-GF+ select parameters (`restrictOnConnections: true`;
    the three wrappers share the same 3035 Unimod values), defaults matching the profile chemistry
    (label-free/combined: `Carbamidomethyl (C)` fixed, `Oxidation (M)` variable; TMT variant:
    `Methylthio (C)`, `TMT6plex (N-term)`, `TMT6plex (K)` fixed, `Oxidation (M)` variable). Connected
    to `comet_search`, `sage_search` and `msgf_search`; the pinned values are removed from their
    `tool_state`.
  - `msgf_protocol`: select (`automatic`, `phospho`, `iTRAQ`, `iTRAQ_phospho`, `TMT`, `none`),
    default `automatic` in the label-free and combined workflows and `TMT` in the TMT variant;
    connected to `msgf_search.protocol`. In the source this is a profile parameter too (not from
    SDRF).
- **Automatic SDRF derivation is not done yet**: `Generate experimental design` already emits
  `openms_config` (`openms.tsv`) with `FixedModifications`/`VariableModifications`/tolerances/enzyme
  per run, but converting its cells into a list-valued tool parameter needs a small expression-tool
  companion wrapper (or extending the sdrf-pipelines converter) to emit `expression.json` JSON
  arrays; that tool is not on the Tool Shed yet. Enzyme, tolerances, fragment method and instrument
  also remain pinned per workflow variant.
- **Verification**: `gxwf validate` passes for all three workflows (24/24, 34/34, 20/20 steps), and
  `scripts/check-workflow.py` reports 0 problems. Probe on the kept Galaxy (one BSA mzML, Comet
  search, workflow defaults omitted): the job completed and the generated `CometAdapter.ctd` carried
  `<ITEMLIST name="fixed_modifications"><LISTITEM value="Carbamidomethyl (C)"/>` and
  `<ITEMLIST name="variable_modifications"><LISTITEM value="Oxidation (M)"/>`.


## [0.11] - 2026-12-18

Make the search-engine set selectable per run, and prepare the wrapper-side support for subset runs.

- **Workflow input `search_engines`** (multi-select: `comet`, `sage`, `msgf`; default all three) in
  all three workflows (label-free 24 steps, combined single 34, TMT variant 20). Three
  `iuc/map_param_value` (`0.2.0`, changeset `022a635f2283`) steps (`gate_comet`, `gate_sage`,
  `gate_msgf`) map the selected list to booleans, and the three search steps are gated with the
  conditionally-skip trigger (`when: $(inputs.when)` + extra `when` connection). Galaxy passes a
  multi-select workflow input to a text parameter as the Python list repr string
  (`"['comet', 'sage']"`), so each gate maps all 11 permutations of the subsets containing its
  engine to `true` (unmapped default `false`).
- **Wrapper-side support (tools-galaxyp branch `fix/psm-feature-clean-optional-engines`, commits
  `0af5be72` and `8523c340`)**:
  the shared `idparquet_input` macro gained a `token_optional` token (`optional="@OPTIONAL@"`) and
  `quantmsrescoring_psm_feature_clean` expands it with `optional="true"`, so a repeat entry can be
  connected to a conditional search step that was skipped; `idparquet_bundle.py`
  ignores empty/`expression.json` repeat entries and requires at least one complete engine bundle;
  the command builds the `--idparquet` flags from the staged directories via a new
  `@STAGED_IDPARQUET_ARGS@` token; version pinned to `@TOOL_VERSION@+galaxy1`; a new tool test
  covers a skipped (`expression.json`/`null`) repeat entry. **The workflows still pin the published
  `0.0.25+galaxy0` (`7d8ed4e929ad`)** until the new revision is published on the Tool Shed: with
  the current pin all three engines selected (the default and existing tests) runs unchanged,
  while subset selections need the `0.0.25+galaxy1` pin.
- **Verification**: `gxwf validate` passes for all three workflows (24/24, 34/34, 20/20 steps) and
  `scripts/check-workflow.py` reports 0 problems; the wrapper branch's `planemo lint` is clean and
  `planemo test quantmsrescoring_psm_feature_clean.xml` passes 4/4 (including the new skipped-entry
  test); a Galaxy probe with the locally patched wrapper (`search_engines = [comet, sage]`, one BSA
  mzML) skipped `MSGF+ database search`, ran Comet and Sage, and `psm_feature_clean` produced the
  4-table cleaned bundle (invocation `e3a96d530a2eeedc`).


## [0.10] - 2026-12-18

Bump the isobaric wrapper pin to the published optional-score-filter revision and record the
remaining work as a backlog.

- **`openms_isobaricworkflow` `3.6+galaxy0` → `3.6+galaxy1`** (changeset `2856a17d21c0`, the Tool
  Shed publication of tools-galaxyp #878): `psm_score` and `protein_score` are now optional floats
  with no prefilled value, and the wrapper command restores the CTD default `nan` when they arrive
  empty. Both variants (`variants/quantms-single.gxwf.yml`, `variants/quantms-tmt.gxwf.yml`) set the
  two parameters to `null` instead of the quoted `'nan'` workaround. `psm_score`/`protein_score`
  remain unset, so the score filters behave exactly as before; the wrapper keeps the empty→NaN
  rewrite in its command.
- **Validation**: with the new pin `gxwf validate` passes for all three workflows (combined 21/21,
  single 31/31, TMT 17/17 steps; the variants no longer report the `IsobaricWorkflow` `psm_score`
  schema error) and `scripts/check-workflow.py` reports 0 problems for all three against a schema
  cache of the pinned versions.
- **Backlog recorded**: `README.md` has a new "Backlog / open items" section and
  `open-requirements.ledger.yml` now carries 10 open entries covering MS2PIP/AlphaPeptDeep
  prediction, the untested combined-workflow TMT branch, per-profile engine sets, SDRF-derived
  modifications, unwired source steps, the remaining Nextflow test profiles, gate-off/content
  assertions, test portability, the candidate four-component subworkflow restructuring, and IWC
  submission hygiene. No delivered workflow behaviour changes beyond the pin/parameter cleanup.


## [0.9] - 2026-12-17

Refresh every pinned Tool Shed wrapper to the revisions published after the upstream fixes.

- **Upstream fixes now published on the Tool Shed and pinned**:
  - `quantmsrescoring_msrescore2feature` `0.0.25+galaxy0` → `0.0.25+galaxy1` (`608284553893`,
    tools-galaxyp #875): stages the mzML under its run name and passes a directory to MS2Rescore,
    unblocking MS2PIP/AlphaPeptDeep annotation. Pinned in the combined and single workflows
    (`ms_rescore_features`); `feature_generators` still stays `[deeplc]` in this pass.
  - `data_manager_ms2pip_models` (the data manager behind the MS2PIP bundles) is now published as
    `1.0.0+galaxy3` (`bd1522d8577e`, tools-galaxyp #874): one `--model` per selected model. It is a
    data manager, not a workflow step, so no workflow pin changes for it.
  - `openms_idfileconverter` `3.6+galaxy0` → `3.6+galaxy1` (`5c901e09d346`) in all three workflows
    (`id_to_idxml`): the latest published revision; its inputs are unchanged from `3.6+galaxy0`.
- **Pins corrected to the revisions the Tool Shed actually publishes**:
  `quantmsrescoring_psm_feature_clean` changeset `8bb8dbb955bc` → `7d8ed4e929ad` and
  `quantmsrescoring_spectrum2feature` changeset `74805de9c3cb` → `6c034d2dbae3` (both remain
  `0.0.25+galaxy0`; their parsed schemas are identical). The other 17 pinned repositories were
  already at their latest published revision and are unchanged.
- **Not published yet**: `openms_isobaricworkflow` is still on the Tool Shed only at `3.6+galaxy0`
  (`0264798cd993`) even though tools-galaxyp #878 (optional `psm_score`/`protein_score`, empty→NaN
  restore) is merged upstream. The two variants keep their pin and the `'nan'` string values; when
  `3.6+galaxy1` appears the pin moves and `psm_score`/`protein_score` can be left unset.
- Verification: `gxwf validate` on the combined workflow passes (21/21 steps) and
  `scripts/check-workflow.py` reports 0 problems for all three workflows against a schema cache
  built from the Tool Shed's current versions; the two variants report only the known
  `IsobaricWorkflow` `psm_score` `'nan'` schema error caused by the unpublished wrapper revision.


## [0.8] - 2026-12-17

The combined workflow gets real conditional steps, the three label-free-only steps, and a clean
canvas layout.

- **Conditional execution now uses Galaxy's "Conditionally skip step?" trigger** instead of the
  `adv_opts|force` parameter workaround. A step carries `when: $(inputs.when)` plus an extra `when`
  input connection (`in: {when: <label>/boolean_param}`) fed by the `param_value_from_file`
  `expression.json` boolean. Verified step by step: the gated job is `skipped` for `false` and `ok`
  for `true` (including mapped-over steps like `Predict MS2 and retention-time features`); the
  earlier probe that concluded the `when` pseudo-input is dropped for tool steps was wrong (the
  warning `Failed to use input connections for inputs [{'when'}]` is logged but the connection is
  consumed by the `when` evaluation).
- **Three label-free steps added to `variants/quantms-single.gxwf.yml`** (now 31 steps), all gated
  with the label-free boolean: `Predict MS2 and retention-time features` (DeepLC, with the pinned
  `ms2pip_4.2.0_CID` / `alphapeptdeep_v3_generic_1.4.1` bundle values), `mzML statistics` and
  `pmultiqc quality-control report`. Because the prediction step is skipped for isobaric runs, a
  new `Pick the PSM bundle` (`pick_value`, style `first`) takes its output when it exists and the
  cleaned union otherwise; it is mapped over the per-run bundle collections like the steps around it.
- `ProteomicsLFQ` (label-free) and `IsobaricWorkflow` / `MSstatsConverter` / `Rewrite design spectra
  paths` (isobaric) are gated with the trigger; `MSstatsConverter` is skipped together with
  `IsobaricWorkflow` whose output it consumes, and `consensus_pick` / `msstats_pick` select the
  branch results. `multiqc_report` is a new output.
- **Fix: the label-detection awk regex was case-sensitive** (`/(tmt|itraq)/`), so the TMT SDRF
  labels `TMT126`…`TMT131` were classified as label-free and the isobaric branch would never run.
  Both awk steps now match case-insensitively.
- `IsobaricWorkflow` options aligned with the TMT variant: `picked_fdr: true`,
  `picked_decoy_string: rev`.
- Canvas reorganised into six frames: SDRF validation/design → labelling mode → identification
  chain → label-free quantification → isobaric quantification → results.
- Verified on the kept Galaxy: one-run smoke test (30 ok, 4 skipped) and the full `test_lfq`
  fixture test **passed** — 110 jobs ok, 4 skipped (`DecoyDatabase`, `Rewrite design spectra
  paths`, `IsobaricWorkflow`, `MSstatsConverter`), 0 failed (invocation `36f89b9ee2fe30e1`).
  The label-free branch reproduces the per-mode workflow exactly: 184 PSMs (10 decoys, 100 %
  identical on scan/peptide/charge), 102 features, 38 protein groups, 90 MSstats rows, h5mu
  139,536 B, MultiQC 2,588,834 B, 6 idXML and 8 QPX tables.
- **Workflow-editor validity of the conditional isobaric tail**: Galaxy's editor marks outputs of a
  conditional (`when`) step as optional and refuses to connect an optional output to a non-optional
  input (`Cannot connect an optional output to a non-optional input`). MSstatsConverter's `in` hence
  now comes from `Pick the experiment consensusXML` (`pick_value`, whose inputs are optional and
  whose output is not) instead of directly from the conditional IsobaricWorkflow; in the isobaric
  branch the pick yields the IsobaricWorkflow consensusXML, in the label-free branch it yields the
  ProteomicsLFQ one and MSstatsConverter is skipped anyway
- **`psm_score` / `protein_score` are written as the string `'nan'`** in the isobaric variants
  instead of YAML `.nan`: YAML NaN becomes JSON null, which a required float parameter rejects with
  `Parameter 'protein_score': an integer or workflow parameter is required Using default: 'nan'.`
  on every load. The string `'nan'` is accepted by the float parameter (`float('nan')`) and loads
  cleanly. The proper wrapper fix — the same as tools-galaxyp PR #866 for IDFilter: mark both
  parameters optional and restore the CTD default NaN for empty values in the command — is prepared
  on the tools-galaxyp branch `fix/isobaricworkflow-optional-score-filters` (verified with
  `planemo test`); once that revision is on the Tool Shed the workflows can move to the new pin and
  leave both parameters unset


## [0.7] - 2026-12-15

Run both pipelines' tests side by side, compare them, and fix what the comparison exposed.

- **Nextflow `test_tmt` now runs here end to end.** A container runtime was rebuilt from scratch
  (Apptainer 1.6.0 from conda-forge plus a shim that keeps one persistent sandbox per `docker://`
  URI, JDK 17 + Nextflow 26.10.8, squashfs-tools), together with a local SDRF pointing at the PRIDE
  `TMT_Erwinia` `.raw` and the Erwinia FASTA. `BIGBIO_QUANTMS:QUANTMS` completed successfully:
  QPX `psm` 3,025 × 26 (0 decoys), `feature` 3,025 × 38, `pg` 3,048 × 22, MSstats input 16,278 rows
  (4,748,418 B), h5mu 759,422 B; Comet 5,586 and MS-GF+ 5,433 PSMs, union 7,676. The fixes that made
  it run (`unset TMPDIR`, a dedicated container `TMPDIR`, `ociAutoPull = false`, SIF → sandbox) are
  recorded in `test-coverage.md`
- **Galaxy `test_tmt` like-for-like (`comet,msgf`, same fixtures and parameters) is green**:
  `planemo test` 1/1 passed, 15/15 jobs ok — 3,097 PSMs (0 decoys), **2,808 identical** to Nextflow
  on (scan, sequence, charge), 2,471 peptides, 3,097 features, 3,048 protein groups, 16,488 MSstats
  rows, consensusXML 17,647,798 B, h5mu 810,700 B. The search stage matches the reference exactly
  (Comet 5,586, MS-GF+ 5,433, union 7,674 vs 7,676); the 7 % PSM difference is the same
  container-provenance residual as for LFQ (39 vs 43 Percolator features)
- **Fix: `IsobaricWorkflow` consumed the pre-Percolator union.** `in_id_cond|in_id` pointed at
  `Convert PSMs to idXML/out` while the Percolator output was unconnected; the source feeds
  `TMT_clean_perc.idparquet`. Both isobaric variants now wire `Percolator PSM rescoring/out` into
  `IsobaricWorkflow` (the earlier 4,918 "PSMs" were unfiltered union rows; the corrected run yields
  3,097 at `psmFDR` 1.0)
- **New step: Sanitize non-finite search features** (`tp_awk_tool` 9.12+galaxy0, after
  `Convert PSMs to idXML`, in all three workflows). The union bundle writes exactly one decoy PSM
  with `StdevErrorAll`/`StdevErrorTop7` = `NaN` (degenerate variance, one matched ion) as string meta
  values; the bioconda OpenMS 3.6.0 container in the wrapper rejects NaN in the Percolator feature
  matrix (`the value 'NaN' was used but is not valid` / `Reached strange feature with val=nan`),
  while OpenMS after 3.6.0 (and the source image) clamps non-finite MS-GF+ fragment-error standard
  deviations to `0.0` in `PercolatorFeatureSetHelper::addMSGFFeatures`. The step performs the same
  rewrite on the idXML (format inherited via `format_source`) and is a no-op when all values are
  finite
- **New step: Rewrite design spectra paths** (`tp_awk_tool`, in both isobaric variants).
  `IsobaricWorkflow` resolves the design's `Spectra_Filepath` literally while the wrapper stages the
  spectra under `in_cond.in/0/`, and the `--twotables` design's second table (and its missing blank
  separator in the Galaxy tool version) makes the OpenMS parser abort with `Wrong number of cells in
  line 8`. The step keeps the first table and prefixes the spectra column; `MSstatsConverter` keeps
  the untouched two-table design
- **Fix: `variants/quantms-single.gxwf.yml`** pointed the MSstats output pick at
  `MSstats converter/out_msstats`, an output that does not exist (`MSstatsConverter`'s output is
  `out`)
- **TMT variant aligned with the TMT profile**: comet/msgf/sage use the TMT modifications
  (Methylthio (C), TMT6plex (N-term/K) fixed, Oxidation (M) variable), 25 ppm / 0.2 Da, Trypsin/P;
  MS-GF+ runs `protocol = TMT`, `fragment_method = HCD`, `instrument = low_res`; IsobaricWorkflow
  enables `picked_fdr` with `picked_decoy_string = rev`. Its test now uses the full centroided
  PXD000001 mzML (78 MB, 7,534 scans; the 732 kB wrapper test-data copy is truncated) and the
  patched SDRF `test-data/PXD000001.with-dda.sdrf.tsv`
- **MS2PIP and AlphaPeptDeep reference bundles installed** on the verification Galaxy through the
  galaxyp data managers (`data_manager_ms2pip_models` `ffaa31744458`: CID, TMT and HCD2019 for
  ms2pip 4.2.0; `data_manager_alphapeptdeep_models` `c147a32f03f8`: `alphapeptdeep_v3_generic_1.4.1`).
  `quantmsrescoring_msrescore2feature` (`230a7e3b2b0c`) is installed in the same Galaxy and the
  `Predict MS2 and retention-time features` step now selects `ms2pip_4.2.0_CID` and
  `alphapeptdeep_v3_generic_1.4.1` (the wrapper references both data tables unconditionally, so the
  workflow carries these two values; they are the deployment prerequisite). The data manager's
  `--model` multiselect is passed to the installer as one comma-joined argument while the installer
  expects a repeatable option, so only one model can be installed per run — run it once per model
- **MS2PIP/AlphaPeptDeep annotation blocked by the wrapper's spectrum path.** With the bundles in
  place the step configures, stages both model bundles and runs, but the published
  `quantmsrescoring_msrescore2feature` wrapper passes `$mzml` — the Galaxy object-store path
  `dataset_<uuid>.dat` — as `--mzml`; MS2Rescore's `infer_spectrum_path` requires a file name ending
  in `.mzML`/`.mgf`/`.d` or a directory, so the MS2PIP annotation logs
  `Resolved spectrum filename ... does not contain a supported file extension` (AlphaPeptDeep calls
  the same helper). Galaxy then fails the job on the logged error (`detect_errors="aggressive"`).
  DeepLC needs no spectrum, so `feature_generators` is `deeplc` in the workflow; the bundles stay
  selected and installed so re-enabling `ms2pip`/`alphapeptdeep` is a one-line change once the
  wrapper stages the spectrum under the run name
- **The delivered `quantms.gxwf.yml` test runs green end to end** on a Galaxy with the two model data
  managers run: `planemo test` passed, 80 jobs ok, 1 gated skip, 0 failed (invocation
  `e4c9d99ffdb8366c`). The quantification outcome is unchanged from the 19-step 0.5 equivalent (184
  PSMs: 174 target / 10 decoy, 102 features, 38 protein groups, 90 MSstats rows, h5mu 139,536 B,
  MultiQC 2,588,834 B); the `Predict MS2 and retention-time features` step stages both model bundles
  and adds DeepLC retention-time features before the spectrum-quality step
- The delivered `variants/quantms-tmt.gxwf.yml` test runs green as well (17/17 jobs): 3,170 PSMs
  (0 decoys), 3,066 protein groups, 16,644 MSstats rows, consensusXML 21,802,835 B, h5mu 832,823 B,
  2,819 PSMs identical to the Nextflow `test_tmt` reference
- `test-coverage.md` records both comparisons, the runtime recipes and the remaining gaps;
  `parity-root-cause.md` stays as the container-provenance analysis for LFQ

## [0.6] - 2026-12-13

One workflow for both branches: derive the labelling mode from the SDRF and gate the quantification tails.

- New **`variants/quantms-single.gxwf.yml`** (25 steps): the shared identification chain runs once, two
  `tp_awk_tool` steps read `comment[label]` from the SDRF header, `param_value_from_file` casts the result
  to an `expression.json` boolean (`is_isobaric` / `is_label_free`), and the two quantification tails —
  ProteomicsLFQ (label-free) and IsobaricWorkflow + MSstatsConverter (isobaric) — are gated with
  `when: $(inputs['adv_opts|force'])`. The gate rides on each OpenMS wrapper's `force` parameter because a
  `when` condition is evaluated over the step's *own parameters*: a connection to a pseudo-input named
  `when` is dropped by Galaxy (`Failed to use input connections for inputs [{'when'}]`), and a dataset is
  only parsed for that purpose when its datatype is `expression.json` (see
  `interaction-log.md` §16 for the probe evidence). `pick_value` (pick_style `first`) then selects the
  consensusXML and MSstats table of whichever branch ran, so a single QPX step serves both
- Adds `bgruening/text_processing` (`54b63b99ef63`, `tp_awk_tool/9.12+galaxy0`) and the core
  `param_value_from_file` expression tool (part of Galaxy's standard tool set) as prerequisites
- The reporting steps (pmultiqc, mzML statistics) stay in the per-mode workflows: their wrappers expose no
  boolean parameter to gate on
- Run status: the mechanism is proven step by step (probe workflows and the variant's own `tp_awk_tool`,
  `param_value_from_file` and skipped `DecoyDatabase` jobs are green in a Galaxy run), but no complete green
  run of the variant exists yet — two attempts were torn down when the ephemeral Galaxy was shut down
  mid-flight (one job each time recorded as "killed when Galaxy was restarted"). Recorded as an open risk

## [0.5] - 2026-12-13

Run every remaining source step from a published wrapper; add the isobaric variant.

- **The workflow embeds no user-defined tool any more.** `Merge and clean engine PSMs` now runs the
  published `galaxyp/quantmsrescoring_psm_feature_clean` wrapper (`8bb8dbb955bc`,
  `0.0.25+galaxy0`, container `ghcr.io/bigbio/quantms-rescoring:0.0.25`) instead of the inline
  `GalaxyUserTool`: one `repeat engines` entry per search engine, each taking that engine's
  four-table idparquet bundle, plus the run's mzML
- New **Index mzML** (`galaxyp/openms_fileconverter` `e396ecee2c3d`, `FileConverter/3.6+galaxy1`) at
  the source's `MZML_INDEXING` position: every mzML is rewritten with a spectrum index and all
  downstream steps — both searches, the union, the ProteomicsLFQ input, the per-file statistics —
  read the indexed file, as in the source
- New **MSGF+ database search** (`galaxyp/openms_msgfplusadapter` `2cd98b91453b`) with the parameters
  of `modules/local/openms/msgf/main.nf`. The union takes it as the third engine
  (`engines_2`), so the workflow now covers the source's `comet,sage,msgf` fan; note that the
  reference profile runs `comet,sage` only, so the parity numbers in `README.md` and
  `parity-root-cause.md` describe the two-engine 0.4 configuration
- New **Add spectrum quality features** (`galaxyp/quantmsrescoring_spectrum2feature`
  `74805de9c3cb`, `0.0.25+galaxy0`), the source's `SPECTRUM_FEATURES` step, between the union and the
  idXML conversion
- New **`variants/quantms-tmt.gxwf.yml`**: the isobaric branch (TMT/iTRAQ) of the source pipeline. Same SDRF
  validation, design, decoy handling, three-engine search, union and rescoring, then
  `openms_isobaricworkflow` (`0264798cd993`) instead of ProteomicsLFQ,
  `openms_msstatsconverter` (`1fbdf93e8794`) with `-method ISO` for the MSstats table and the same
  QPX step. Statically validated (`gxwf validate` 15/15, `check-workflow.py` 0 problems); it has no
  test profile yet: the source's TMT CI profile points at a single ~400 MB PRIDE `.raw` file, and
  the draft test added with it (tmt_ci SDRF + FASTA + the 732 kB truncated mzML from the
  quantms-rescoring wrapper test data) has never been executed
- New **Predict MS2 and retention-time features** (`galaxyp/quantmsrescoring_msrescore2feature`
  `230a7e3b2b0c`, `0.0.25+galaxy0`), the source's `MSRESCORE_FEATURES` step, between the union and the
  spectrum-quality annotation. The wrapper stages an MS2PIP model directory unconditionally (its command
  always passes `--ms2pip <bundle>/models`, even for DeepLC-only runs), so the target Galaxy must have the
  `ms2pip_models` data manager installed with a bundle — a hard prerequisite, recorded in the ledger. Note
  that the source's own reference run has `ms2features_enable = False`, so this path has no Nextflow
  counterpart to compare against
- Not wired, with the wrapper pins recorded in the ledger: the fine-tuning path
  (`quantmsrescoring_transfer_learning` `8a757d5a2d77`, needs a model file as input); raw-format preparation
  (`thermo_raw_file_converter` `5c04f9decc01`, `openms_peakpickerhires` `8379caf4c692`) needs a second
  spectra input merged with the mzML collection, which gxformat2 cannot express (no collection
  concatenation)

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
- Re-verified end to end with `planemo test` on a Galaxy 26.1 built for this release
  (`--engine galaxy --singularity`, 20 pinned Tool Shed revisions installed, container sandboxes
  rebuilt): 69 jobs, **0 failed**, all output assertions pass. The run used the 19-step equivalent
  without the MS² prediction step, because that step needs MS2PIP model bundles (see below);
  invocation `e2e9a8e449db4f8a`
- Result of that run, with the three engines and the spectrum-quality features: 184 PSMs (174 target
  / 10 decoy) across five runs (BSA1_F1 62, BSA1_F2 33, BSA2_F1 33, BSA2_F2 28, BSA3_F1 28,
  BSA3_F2 0), 102 features, 38 protein groups, 90 MSstats rows, h5mu 139,536 B, `psm` parquet
  31,597 B, MultiQC 2,588,823 B
- That is *not* comparable to the reference run, which searches `comet,sage` and has no MS²
  features: against it, 32 of its 55 PSMs are reproduced, 152 are added and 23 missed. The 2-engine
  configuration of 0.4 matched better (38 of 55, 47 PSMs total), so the extra engines widen the gap
  to the reference rather than closing it — recorded as an open comparison item
- `ProteomicsLFQ` needed help with the larger peptide set: it runs its own internal indexer with a
  fixed `unmatched_action = error`, and that is not reachable from outside (its `--helphelp` lists no
  `PeptideIndexing:` option, its CTD has no such node, its wrapper exposes nothing for it), so two
  unmappable peptides in one run's rescoring output aborted the quantification. A new **Index
  identifications against the FASTA** step (`galaxyp/openms_peptideindexer` `80943dd5ca71`) re-maps
  the rescored peptides and drops the unmappable ones via the wrapper's `unmatched_action = remove`
  before quantification — verified on the run that failed (64 -> 62 peptide hits, AFNRMYR and
  VEDLHEAVHR removed, the other five runs unchanged)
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
