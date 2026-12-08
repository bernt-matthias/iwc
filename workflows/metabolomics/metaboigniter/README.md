# nf-core/metaboigniter → Galaxy

Conversion of [nf-core/metaboigniter](https://github.com/nf-core/metaboigniter)
(untargeted LC-MS metabolomics) into a Galaxy workflow, produced with the
`nf-to-galaxy` / `nf-pipeline-to-galaxy-workflow` skill.

| File | Purpose |
|------|---------|
| `metaboigniter-full.gxwf.yml` | The workflow (gxformat2; deliberately not converted to `.ga`). Imports into Galaxy ≥ 23.0. |
| `metaboigniter-full-tests.yml` | Workflow test on the nf-core test dataset (job section complete; output assertions TODO where the expected value needs a first successful run). |
| `tools-to-author.md` | Inventory of the 14 Galaxy wrappers that still have to be written, with the exact script + command line each must replace. |
| `tests/test-plan.md` | Import / run / acceptance plan using the nf-core test dataset. |
| `CHANGELOG.md` | Version history (IWC convention). |
| `.dockstore.yml` | Dockstore registration (points at the gxformat2 descriptor, not a `.ga`). |

Status: **topology complete, execution blocked on wrapper authoring** — of the 27
tool steps, 10 resolve to existing ToolShed tools and 17 are TODO placeholders
(backed by 14 distinct wrappers).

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
                              │ generate_ms_params.py → SIRIUS/CSI:FingerID ∥ MS2Query →      │
                              │ conc_tsv.py                                                   │
                              └─────────────────────┬─────────────────────────────────────────┘
                                                    │
                                                cleanup.py (TSV export)
```

27 tool steps + 4 inputs = 31 native workflow steps; 6 workflow outputs.

## Tool inventory

### Existing Galaxy tools (verified against the ToolShed API)

All from the `galaxyp` tool shed owner
([galaxyproteomics/tools-galaxyp](https://github.com/galaxyproteomics/tools-galaxyp/tree/master/tools/openms)),
OpenMS ([github.com/OpenMS/OpenMS](https://github.com/OpenMS/OpenMS) ·
[openms.de](https://www.openms.de/)) 3.6.0 wrappers. The workflows pin the changeset revision of the latest
installable revision at conversion time; **re-check the installed revision on
your Galaxy instance** — the ToolShed may have moved on.

| Nextflow process | Galaxy tool | Repository / changeset |
|---|---|---|
| `OPENMS_PEAKPICKERHIRES` | `PeakPickerHiRes` | `openms_peakpickerhires` / `8379caf4c692` |
| `OPENMS_FEATUREFINDERMETABO` | `FeatureFinderMetabo` | `openms_featurefindermetabo` / `d922f83e273b` |
| `OPENMS_MAPALIGNERPOSECLUSTERING` | `MapAlignerPoseClustering` | `openms_mapalignerposeclustering` / `142aef770211` |
| `OPENMS_MAPRTTRANSFORMER` | `MapRTTransformer` | `openms_maprttransformer` / `159739224880` |
| `OPENMS_METABOLITEADDUCTDECHARGER` | `MetaboliteAdductDecharger` | `openms_metaboliteadductdecharger` / `82ae54b27e2c` |
| `OPENMS_FEATURELINKERUNLABELEDKD` | `FeatureLinkerUnlabeledKD` | `openms_featurelinkerunlabeledkd` / `dd8386bc539b` |
| `OPENMS_FILEFILTER` | `FileFilter` | `openms_filefilter` / `18f2d84c695f` |
| `OPENMS_FEATUREFINDERMETABOIDENT` | `FeatureFinderMetaboIdent` | `openms_featurefindermetaboident` / `acc6a34a49db` |

Available but not needed by this workflow: `openms_idmapper`,
`openms_gnpsexport`, `openms_filemerger`, `openms_siriusadapter`.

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

**This Galaxy port uses OpenMS 3.6.0**, not 3.0.0: `galaxyp` has no 3.0 wrapper —
the version ladder is `2.8+galaxy0 → 3.1+galaxy0 → 3.6+galaxy0`. If you need to
get as close to the pipeline as possible, `3.1+galaxy0` revisions are
`openms_peakpickerhires@401f500aae50`, `openms_featurefindermetabo@a49dde5a836e`,
`openms_mapalignerposeclustering@e527a8a430dd`,
`openms_maprttransformer@317a5cb79894`,
`openms_featurelinkerunlabeledkd@902d0f778dcf`,
`openms_filefilter@86a9dd43dd09`,
`openms_featurefindermetaboident@a93b05cf3a38` — but
`openms_metaboliteadductdecharger` skips 3.1 (2.8 → 3.6), so exact parity is not
reachable from the ToolShed alone. Expect parameter sets to be additive (3.6 adds
e.g. `FeatureFinderMetabo.isotope_rt_overlap_reference`,
`PeakPickerHiRes.allow_missing_flank`) and expect feature counts to differ from a
Nextflow run — record the difference rather than chasing it.

### TODO placeholders (17 steps, 14 distinct wrappers)

`metaboigniter_*` tool ids with version `0.0.0+TODO`. Galaxy will report
*"tool is not installed"* for these on import — that is the intended marker.
Each step's annotation in the workflow carries a `Source:` link to the upstream
script it must replace. See `tools-to-author.md`, which also lists the upstream
projects and their packages:

* [nf-core/metaboigniter `bin/`](https://github.com/nf-core/metaboigniter/tree/master/bin) — the scripts themselves (MIT, vendored)
* [pyOpenMS](https://github.com/OpenMS/OpenMS) · [docs](https://pyopenms.readthedocs.io/en/latest/) — 11 of the 14 wrappers
* [MS2Query](https://github.com/iomega/ms2query) — 2 wrappers
* [SIRIUS / CSI:FingerID](https://github.com/sirius-ms/sirius) · [project page](https://bio.informatik.uni-jena.de/software/sirius/) — 1 wrapper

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
