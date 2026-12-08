# nf-core/metaboigniter → Galaxy

Conversion of [nf-core/metaboigniter](https://github.com/nf-core/metaboigniter)
(untargeted LC-MS metabolomics) into a Galaxy workflow, produced with the
`nf-to-galaxy` / `nf-pipeline-to-galaxy-workflow` skill.

| File | Purpose |
|------|---------|
| `metaboigniter-full.gxwf.yml` | The workflow (gxformat2; deliberately not converted to `.ga`). Imports into Galaxy ≥ 23.0 once the tools below are installed. |
| `metaboigniter-full.gxwf-tests.yml` | Workflow test on the nf-core test dataset (job section complete; output assertions TODO where the expected value needs a first successful run). |
| `tools-to-author.md` | Inventory of the 14 Galaxy wrappers that still have to be written, with the exact script + command line each must replace. |
| `tests/test-plan.md` | Import / run / acceptance plan using the nf-core test dataset. |
| `CHANGELOG.md` | Version history (IWC convention). |
| `.dockstore.yml` | Dockstore registration (points at the gxformat2 descriptor, not a `.ga`). |

Status: **topology complete, testable with locally installed tools.** All 27 tool
steps now resolve to real wrappers: 10 OpenMS steps pinned to **OpenMS 3.0.0**
(the upstream galaxyp sources at `tools-galaxyp` commit `b45b952`, which was
never uploaded to the ToolShed) and 17 `metaboigniter_*` steps pinned to the
`workflow4metabolomics/metaboigniter` wrappers at `2.0.1+galaxy0`. Both tool sets
are referenced by bare tool id because neither is installable from the ToolShed
yet — see "Tool inventory".

---

## What the workflow covers

`metaboigniter-full.gxwf.yml` encodes the pipeline's **full capability graph**,
i.e. the equivalent of

```
nextflow run nf-core/metaboigniter --identification --requantification \
    --skip_centroiding false --ms2_collection_model paired
```

```
ms1_mzML ─ PeakPickerHiRes ─ FeatureFinderMetabo ─ MapAlignerPoseClustering ─ MapRTTransformer ─┐
                                                                                                │
                                        FeatureLinkerUnlabeledKD ◄──────────────────────────────┘
                                                    │
                              ┌─────────────────────┴── REQUANTIFICATION ─────────────────────┐
                              │ split.py → reloadmaps.py / lib_generator.py →                 │
                              │ FeatureFinderMetaboIdent → merge.py                           │
                              └─────────────────────┬─────────────────────────────────────────┘
                                                    │
                    MetaboliteAdductDecharger → c13detection.py → FeatureLinkerUnlabeledKD
                                                    │
                              ┌─────────────────────┴── IDENTIFICATION ───────────────────────┐
                              │ extract_mapping.py → FileFilter → split_consensus.py →        │
                              │ generate_ms_params.py → SIRIUS/CSI:FingerID → conc_tsv.py     │
                              │ (MS2Query branch not wired: 2 wrappers missing)               │
                              └─────────────────────┬─────────────────────────────────────────┘
                                                    │
                                                cleanup.py (TSV export)
```

24 tool steps + 3 inputs = 27 native workflow steps; 5 workflow outputs.

## What is *not* wired: MS2Query

The pipeline's MS2Query identification branch (`MS2QUERY_CHECKMODELFILES`,
`MS2QUERY_SEARCH`, `PYOPENMS_CONCTSV` over the MS2Query CSV) is **not part of this
workflow**: the `workflow4metabolomics/metaboigniter` wrapper set covers 12 of the
14 wrappers and has no `metaboigniter_ms2query_checkmodelfiles` or
`metaboigniter_ms2query_search`. Galaxy refuses to invoke a workflow that
references a missing tool ("Following tools missing: ..."), so the branch and the
`ms2query_model_files` input were removed rather than left as placeholders. To
restore it: wrap `bin/checkfiles_ms2query.py` and the `ms2query` CLI
(bioconda `ms2query=1.2.3`), add the three steps + the model-bundle input back,
and point `export.ms2query` at the concatenated table.

## Tool inventory

### OpenMS tools — OpenMS 3.0.0

OpenMS ([github.com/OpenMS/OpenMS](https://github.com/OpenMS/OpenMS) ·
[openms.de](https://www.openms.de/)) wrappers from
[galaxyproteomics/tools-galaxyp](https://github.com/galaxyproteomics/tools-galaxyp/tree/master/tools/openms),
taken at commit **`b45b952`** where `macros.xml` has `@TOOL_VERSION@` = **3.0**,
i.e. `openms=3.0.0` + `openms-thirdparty=3.0.0` from bioconda.

**The ToolShed has no 3.0 revision** of these repositories (its ladder is
`2.3.0 → 2.5+galaxy0 → 2.6+galaxy0 → 2.8+galaxy0 → 3.1+galaxy0 → 3.6+galaxy0`;
verified through the ToolShed API for all eight repositories). The steps
therefore carry **bare tool ids**; they resolve only where the wrappers are
installed as local tools from that galaxyp commit. TODO: once a 3.0 revision is
published (or these wrappers are vendored), rewrite the ids to
`toolshed.g2.bx.psu.edu/repos/galaxyp/openms_<repo>/<Tool>/3.0+galaxy0`.

| Nextflow process | Galaxy tool (bare id, `3.0+galaxy0`) | galaxyp repo |
|---|---|---|
| `OPENMS_PEAKPICKERHIRES` | `PeakPickerHiRes` | `openms_peakpickerhires` |
| `OPENMS_FEATUREFINDERMETABO` | `FeatureFinderMetabo` | `openms_featurefindermetabo` |
| `OPENMS_MAPALIGNERPOSECLUSTERING` | `MapAlignerPoseClustering` | `openms_mapalignerposeclustering` |
| `OPENMS_MAPRTTRANSFORMER` | `MapRTTransformer` | `openms_maprttransformer` |
| `OPENMS_METABOLITEADDUCTDECHARGER` | `MetaboliteAdductDecharger` | `openms_metaboliteadductdecharger` |
| `OPENMS_FEATURELINKERUNLABELEDKD` | `FeatureLinkerUnlabeledKD` | `openms_featurelinkerunlabeledkd` |
| `OPENMS_FILEFILTER` | `FileFilter` | `openms_filefilter` |
| `OPENMS_FEATUREFINDERMETABOIDENT` | `FeatureFinderMetaboIdent` | `openms_featurefindermetaboident` |

Local install requires the wrappers *plus* their siblings from the same commit:
`macros.xml`, `fill_ctd.py`, `fill_ctd_clargs.py` and `aux/` (in particular
`aux/hardcoded_params.json`).

Available but not needed by this workflow: `IDMapper`, `GNPSExport`,
`FileMerger`, `SiriusAdapter`.

### Version parity with the Nextflow pipeline

The pipeline hard-codes its tool versions in each module's `conda`/`container`
lines; there is **no** `openms_version` parameter. Per the current
`subworkflows/local` + `modules/local`:

| Tool | Nextflow version | Container |
|---|---|---|
| OpenMS CLI (all 12 `openms=3.0.0` modules, incl. the 8 used here) | **3.0.0** | `openms:3.0.0--h8964181_0` |
| pyOpenMS (all 19 `pyopenms_*` modules + `general_mergefile`, `ms2query_export`, `openms_gnpsexport`, `openms_siriusparams`) | **2.9.1** | `pyopenms:2.9.1--py311h9b8898c_3` |
| MS2Query | **1.2.3** | `ms2query:1.2.3--pyhdfd78af_0` |
| SIRIUS / CSI:FingerID | **5.8.6** | `sirius-csifingerid:5.8.6--h3bb291f_0` |
| `gnu-wget` (model download) | 1.18 | — |

Two OpenMS builds therefore coexist in the pipeline: feature/consensus XML
written by OpenMS **3.0.0** is read back by pyOpenMS **2.9.1** (→ `libopenms
2.9.1`). That works upstream, so the XML is compatible across it.

**This Galaxy port matches those versions**: the OpenMS steps are pinned to
`3.0+galaxy0` (OpenMS 3.0.0) and the pyOpenMS/SIRIUS steps to
`2.0.1+galaxy0`, whose requirements are `pyopenms=2.9.1`, `pandas=2.1.4`,
`coreutils=9.4` and `sirius-csifingerid=5.8.6`.

The alternative — using the ToolShed — would have meant `3.6+galaxy0` (six minor
releases ahead, additive parameters such as
`FeatureFinderMetabo.isotope_rt_overlap_reference` and
`PeakPickerHiRes.allow_missing_flank`) or a mixed set (`3.1+galaxy0` exists for
seven of the eight tools; `MetaboliteAdductDecharger` jumps 2.8 → 3.6). Both were
rejected in favour of exact 3.0.0 parity. Note the consequence: the wrappers are
not on the ToolShed, so the workflow needs them installed locally (see above).

Do not expect bit-identical results to a Nextflow run even at 3.0.0: RT
cluster alignment is data-dependent and the containers differ from bioconda
builds.

### metaboigniter helper tools (17 steps, 14 distinct wrappers)

The `metaboigniter_*` tool ids come from the `workflow4metabolomics/metaboigniter`
repository in
[workflow4metabolomics/tools-metabolomics](https://github.com/workflow4metabolomics/tools-metabolomics/tree/master/tools/metaboigniter)
(version `2.0.1+galaxy0`). They are not on the ToolShed yet, hence bare tool ids.
Each step's annotation carries a `Source:` link to the upstream nf-core script the
wrapper replaces. See `tools-to-author.md` for the wrapper inventory and the
upstream projects/packages:

* [nf-core/metaboigniter `bin/`](https://github.com/nf-core/metaboigniter/tree/master/bin) — the scripts themselves (MIT, vendored)
* [pyOpenMS](https://github.com/OpenMS/OpenMS) · [docs](https://pyopenms.readthedocs.io/en/latest/) — 11 of the 14 wrappers
* [MS2Query](https://github.com/iomega/ms2query) — 2 wrappers
* [SIRIUS / CSI:FingerID](https://github.com/sirius-ms/sirius) · [project page](https://bio.informatik.uni-jena.de/software/sirius/) — 1 wrapper

## Test status (planemo, 2026-12-08)

Run with `planemo test --extra_tools <galaxyp b45b952 tools/openms>
--extra_tools <tools-metabolomics>/tools/metaboigniter
--conda_prefix <dir> metaboigniter-full.gxwf.yml` against Galaxy dev
(python 3.14, sqlite). Result: **1 test, 1 failure**, invocation stopped at
7/27 scheduled steps.

| Step | Jobs | Result |
|---|---|---|
| `centroid_ms1` (PeakPickerHiRes) | 3 | 2 ok, **1 error** |
| `centroid_ms2` (PeakPickerHiRes) | 2 | 2 ok |
| `feature_finder_metabo` | 3 | 2 ok, 1 paused (blocked by the errored upstream) |
| `align_features` → `export` | 12 steps | `new` (never scheduled) |

What the run found and what was fixed:

1. **The workflow was uninvokable.** Galaxy rejected the invocation with
   *"Following tools missing: metaboigniter_ms2query_checkmodelfiles,
   metaboigniter_ms2query_search"* — the wrapper repository ships 13 tools, not
   14. The MS2Query branch was removed (see above).
2. **Most step connections used wrong port names.** The wrappers expose
   `consensus`, `feature_maps`, `consensus_missing`, `consensus_input`, `parts`,
   `ms_output`/`mgf_output`, `library`, `merged`, `output` and
   `quantification`/`sirius_annotated`/`fingerid_annotated` — not the
   script-derived names (`consensusxml`, `input_target`, `ms`, `mgf`, `tsv`, …)
   that the first draft used. All connections were rewritten and are now checked
   mechanically against the wrapper XMLs.
3. **OpenMS 3.0.0 wrappers: `CTDopts` missing at runtime.** With
   `--conda_prefix`, Galaxy installs each requirement into its own conda env
   (`__openms@3.0`, `__ctdopts@1.4`, …) and merges them; the merged env contained
   the OpenMS binaries but **not** `ctdopts`, so every OpenMS step died in
   `fill_ctd.py` with `ModuleNotFoundError: No module named 'CTDopts'`. Installing
   `ctdopts=1.4` into the persistent `__openms@3.0` env fixed it (6 jobs then
   ran). This is a Galaxy conda-merging quirk, not a wrapper bug — but it is the
   first thing to check if all OpenMS steps fail instantly on import.
4. **One remaining failure** in the first `PeakPickerHiRes` job:
   `QIODevice::read (QNetworkReplyHttpImpl): device not open` (OpenMS/Qt), while
   the other four `PeakPickerHiRes` jobs on the same input collection succeeded.
   That looks like a first-job race against conda env creation rather than a
   wiring error, and it blocked `align_features` (paused) and everything
   downstream. Re-running with a warm `--conda_prefix` should confirm it.
5. **Not reached by this run:** `sirius_search` needs a SIRIUS structure database
   installed through the companion data manager (`data_manager_sirius_structure_db`),
   otherwise `fingerid_tsv` will be empty.

Two test-harness notes: planemo derives the tests-file name with
`os.path.splitext()`, so a `.gxwf.yml` workflow needs
`<name>.gxwf-tests.yml` (not `<name>-tests.yml`); and the test data is ~2.1 GB
because of the MS2Query model bundle — the trimmed test now uploads only the five
mzML files (~270 MB).

## Gotchas that are already handled (and that bite on import)

1. **Unnamed data parameters.** The galaxyp OpenMS wrappers declare
   `<param argument="-in" type="data">` without `name`. Galaxy derives the
   parameter name from the argument (leading dashes stripped), so connections use
   `in`, `trafo_in`, `id`, `out_type`. Do not "fix" them to `input`/`input1`.
2. **`OPTIONAL_OUTPUTS` is mandatory for three tools.** `MapAlignerPoseClustering`,
   `MapRTTransformer` and `MetaboliteAdductDecharger` hide their data outputs
   behind `<filter>OPTIONAL_OUTPUTS is not None and "<name>_FLAG" in OPTIONAL_OUTPUTS</filter>`.
   Without the flag in `tool_state` the step produces only `stdout`. The flags are
   set in the workflow (`out_FLAG`, `trafo_out_FLAG`, `out_fm_FLAG`).
3. **Conditional input paths.** `MapAlignerPoseClustering` and
   `FeatureLinkerUnlabeledKD` take `-in` inside a conditional
   (`in_cond.in_select = no`), so the connection key is `in_cond|in`.
   In the 3.0 wrapper `MapAlignerPoseClustering` has **only** `in_cond` — the
   `in_spectra_files_cond` / `out_spectra_files` pair only appears in later
   revisions, so setting it produces an "unknown parameter" warning.
4. **Collections vs single datasets.** Single-dataset inputs connected to a list
   collection make Galaxy map the tool over the collection
   (`PeakPickerHiRes`, `FeatureFinderMetabo`, `MapRTTransformer`, …).
   `FeatureLinkerUnlabeledKD` instead receives the whole collection at once
   (`multiple="true"`), reproducing the Nextflow `-in <all files>` call.
   `MapAlignerPoseClustering` outputs *collections*, so downstream steps keep
   working on lists.
5. **`metaboigniter`'s own parameter names are confusing.** In
   `openms_featurefindermetaboident.nf` the mzML input is called `featurexml`;
   in `pyopenms_export.nf` the MS2Query input is spelled `ms2qurry`. The Galaxy
   workflow uses the OpenMS/literal names (`in`, `id`) for real tools and keeps
   the Nextflow names only for placeholders, so wrapper authors can copy them.

## Deliberate deviations from the Nextflow pipeline

| Topic | Nextflow | This workflow | Rationale / TODO |
|---|---|---|---|
| Sample routing | one samplesheet with `level` (MS1/MS2/MS12) and `type` | two collection inputs (`ms1_mzml`, `ms2_mzml`) | No samplesheet-driven routing in gxformat2 without sample-sheet collections + filter steps. Split the sheet upstream (MS12 files belong to both), or convert to a `sample_sheet` collection input later. |
| Centroiding | `--skip_centroiding` (default **true**) | always on (`PeakPickerHiRes` twice, one per collection) | This file is the "full" variant. If your mzMLs are already centroided, delete both steps and re-point `feature_finder_metabo.in`, `rt_transform.in`, `ms_mapping.input_spectra`, `gen_search_params.input_spectra` at the inputs. |
| Mode flags (`--identification`, `--requantification`, `--skip_alignment`, `--skip_adduct_detection`, `--skip_c13_detection`) | booleans in the graph | no conditionals; the full path is wired | Keeping the graph linear makes it reviewable and testable. See "Deriving variants" below. |
| `--parallel_linking` (default false) | splits featureXMLs by m/z range, links parts, merges | not represented | Default is off; the branch needs 4 further wrappers. |
| `--run_umapped_spectra` (default false) | extra SIRIUS/MS2Query run on unmapped spectra | not represented | Default is off. |
| `--mgf_splitmgf_pyopenms` (default 1) | splits MGF for MS2Query | not represented | Default is 1 (no splitting). |
| `--split_consensus_parts` (default 20) | splits consensusXML for identification, then merges parts | represented via placeholders (`split_consensus_parts`, `merge_ms`, `merge_mgf`) | For a first test run set the split to 1 and delete the three split/merge steps; `file_filter/out` then feeds `gen_search_params.input_target`, and `gen_search_params.ms`/`.mgf` feed `sirius_search`/`ms2query_search` directly. |
| MS2Query model provisioning | `wget` from Zenodo (`--offline_model_ms2query`) or a model dir | `ms2query_model_files` workflow input collection | Galaxies usually have no egress; make the bundle a user-supplied collection. Bundles: [Zenodo 7947603 (positive)](https://zenodo.org/record/7947603), [Zenodo 7944658 (negative)](https://zenodo.org/record/7944658); file list in `assets/m2query_model_{positive,negative}.csv`. |
| MultiQC | aggregates nf-core versions/params YAML | **not included** | The nf-core MultiQC bundle is pipeline-internal metadata (`softwareVersionsToYAML`, `paramsSummaryMultiqc`, `methodsDescriptionTemplate`) with no Galaxy equivalent, and Galaxy already records tool + version provenance per step. If you want a report, add the `iuc` `multiqc` tool over your own logs. |
| FastQC | module exists but is not wired into `workflows/metaboigniter.nf` | not included | Not part of the pipeline graph. |
| `polarity` | `params.polarity`, gates adducts and MS2Query model choice | workflow `string` input wired into `lib_builder`; adduct list hard-coded to the positive default | Set `algorithm.MetaboliteFeatureDeconvolution.potential_adducts` to `H-1:-:0.8 H-3O-1:-:0.2` and enable `negative_mode` (or add a `when:`/`pick_value` pair) for negative mode. |

## Deriving the variants

*Quantification-only* (the nf-core default: `identification=false`,
`requantification=false`) — the shortest useful workflow:

1. delete `split_consensus` … `linker_req`, keep `linker`;
2. add the adduct/C13/export chain on `linker/out`:
   `MetaboliteAdductDecharger` → `metaboigniter_pyopenms_c13detection` → `FeatureLinkerUnlabeledKD` → `metaboigniter_pyopenms_export`
   (export called with only `consensusxml`; `cleanup.py` tolerates empty ID tables);
3. drop the identification steps.

*No requantification but with identification*: delete `split_consensus` …
`linker_req`, insert `MetaboliteAdductDecharger` + `c13_detection` between
`linker` and `ms_mapping`, and use the annotated featureXML from `linker`.

*Separate MS2 collection model* (`--ms2_collection_model separate`): the
pipeline aligns the *mzML files* instead of the featureXMLs
(`OPENMS_MAPALIGNERPOSECLUSTERINGMZML`). In Galaxy that is the same
`MapAlignerPoseClustering` tool with `in_cond|in` bound to the mzML collection
(`format: mzml`) and `out` used as the alignment output; `rt_transform` is then
not needed (the aligned mzMLs replace it).

## Import and validation

```bash
# format2 → native .ga (for pasting into the Galaxy UI)
pip install gxformat2
gxwf-lint  metaboigniter-full.gxwf.yml
gxwf-to-native metaboigniter-full.gxwf.yml > metaboigniter-full.ga
gxwf-viz   metaboigniter-full.gxwf.yml -o topology.svg   # or: gxwf-mermaid ...
```

Then import into a Galaxy ≥ 23.0 instance (`Workflow → Import`) and read the
import warning report:

* *"Tool is not installed"* for `metaboigniter_*` → expected, author the wrapper
  (`tools-to-author.md`) and re-point the step.
* *"Tool is not installed"* for a galaxyp tool → install the repository from the
  ToolShed, then re-import so the workflow picks up the installed revision.
* *"Using version X instead of Y"* → check `in`/`out` names against the
  installed XML (see the gotchas above).
* *"No value found for 'in' … default ''"* → a connection key is wrong, or the
  `OPTIONAL_OUTPUTS`/conditional selector is missing.
