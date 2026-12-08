# Test plan — metaboigniter (full pipeline) Galaxy workflow

Three stages, each of which should pass before moving on. Nothing here is
runnable until the wrappers in `../tools-to-author.md` exist (or are stubbed),
because 17 of the 27 tool steps are TODO placeholders.

---

## Stage 0 — Static validation (no Galaxy needed)

```bash
pip install gxformat2
gxwf-lint ../metaboigniter-full.gxwf.yml          # expect: no output
gxwf-to-native ../metaboigniter-full.gxwf.yml > /tmp/metaboigniter-full.ga
gxwf-mermaid ../metaboigniter-full.gxwf.yml       # eyeball the topology
```

Pass criteria:

* lint exits 0 with no errors/warnings;
* the `.ga` contains 31 steps, 4 inputs, 6 workflow outputs;
* the mermaid graph matches the graph in `../README.md`.

Additional automated checks:

```bash
python3 - <<'PY'
import json
d = json.load(open("/tmp/metaboigniter-full.ga"))
# every non-input step has input_connections
missing = [s["label"] for s in d["steps"].values()
           if s["type"] == "tool" and not s.get("input_connections")]
assert not missing, missing
print("ok")
PY
```

## Stage 1 — Import into Galaxy

1. Install the galaxyp OpenMS repositories (`openms_peakpickerhires`,
   `openms_featurefindermetabo`, `openms_mapalignerposeclustering`,
   `openms_maprttransformer`, `openms_metaboliteadductdecharger`,
   `openms_featurelinkerunlabeledkd`, `openms_filefilter`,
   `openms_featurefindermetaboident`) — version `3.6+galaxy0`.
2. Add the wrappers from `../tools-to-author.md` and re-point the 17
   `metaboigniter_*` steps at them (overwrite the placeholder `tool_id`/
   `tool_version` in the `.gxwf.yml`, then re-lint).
3. `Workflow → Import` the `.gxwf.yml`.

Pass criteria — the import warning report contains:

* **no** "Tool is not installed" for `galaxyp` tools;
* **no** "No value found for 'in'/'trafo_in'/'id' … default ''" warnings;
* **no** version substitutions that change parameter names.

Any dataset-input warning means a connection key or a conditional selector is
wrong — see "Gotchas" in `../README.md` before editing blindly.

## Stage 2 — Quantification-only smoke run

Purpose: prove the eight existing Galaxy tools are wired correctly, *without*
waiting for the 14 new wrappers. Derive the quantification-only variant (see
README, "Deriving the variants") and stub `metaboigniter_pyopenms_export` with
Galaxy's `TextExporter`-like output or simply inspect the consensusXML.

### Test data (nf-core test profile)

| Input | Source |
|---|---|
| `ms1_mzml` (list, 3 elements) | `https://raw.githubusercontent.com/nf-core/test-datasets/metaboigniter/mzML_POS_Quant/X2_Rep1.mzML`, `…/X3_Rep1.mzML`, `…/X6_Rep1.mzML` |
| `ms2_mzml` (list, 1 element) | `https://raw.githubusercontent.com/nf-core/test-datasets/metaboigniter/mzML_POS_ID/Pilot_MS_Control_2_peakpicked.mzML` |

These are the rows of
`https://raw.githubusercontent.com/nf-core/test-datasets/metaboigniter/samplesheet.csv`
(`test1/test2/test3` = MS1, `ID1` = MS2). The MS1 files are already peak-picked
(`--skip_centroiding true` in the pipeline profile), so **delete the two
`PeakPickerHiRes` steps** for this run and connect `ms1_mzml`/`ms2_mzml`
directly downstream.

Set `FeatureFinderMetabo → algorithm.ffm.charge_upper_bound = 1`
(the test profile's `--algorithm_ffm_charge_upper_bound_featurefindermetabo_openms 1`),
otherwise the tiny test files produce no features.

### Assertions

| Check | Expectation |
|---|---|
| `align_features/out` | 3 elements, one featureXML per MS1 file |
| `align_features/trafo_out` | 3 trafoxml |
| `rt_transform/out` | 3 mzML |
| `linker/out` | 1 consensusXML, non-empty (`grep -c '<consensusElement' > 0`) |
| `adduct_decharger/out_fm` | 3 featureXML |
| `c13_detection/featurexml` | 3 featureXML |
| `linker_req/out` | 1 consensusXML with the same feature count as after requantification (≥ `linker/out` count) |
| `export/tsv` (or the stub) | tabular, one row per consensus feature, ≥ 15 columns |

### Reference

Run the Nextflow pipeline once on the same data for baseline counts:

```bash
nextflow run nf-core/metaboigniter -profile test,docker --outdir results \
  --identification false --requantification false
```

Compare the emitted consensusXML feature count and the exported table's column
headers with the Galaxy run. Do not expect identical numbers — OpenMS version
(3.6.0 in Galaxy vs 3.0.0 in the Nextflow modules) and RT alignment randomness
change the exact feature set.

## Stage 3 — Full run (identification + requantification)

Additional inputs: `ms2query_model_files` = the positive-mode bundle from
`assets/m2query_model_positive.csv` (Zenodo record 7947603), `polarity` =
`positive`.

For a first full run set the consensus split to a single part: delete
`split_consensus_parts`, `merge_ms`, `merge_mgf` and wire
`file_filter/out → gen_search_params.input_target`,
`gen_search_params/ms → sirius_search.input_target`,
`gen_search_params/mgf → ms2query_search.msms`.

| Check | Expectation |
|---|---|
| `ms_mapping/consensusxml` | features carry MS2 spectra references |
| `file_filter/out` | consensusXML, feature count ≤ `ms_mapping` count |
| `gen_search_params/ms`, `/mgf` | non-empty `.ms` and `.mgf` |
| `sirius_search/sirius_tsv`, `/fingerid_tsv` | tabular with `inchikey` / `score` columns |
| `ms2query_check_models/models` | 8 model files accepted |
| `ms2query_search/csv` | one CSV per MGF with ≥ 1 hit |
| `export/tsv` | union table: quantification + SIRIUS + CSI:FingerID + MS2Query columns |

## Failure triage

| Symptom | Likely cause |
|---|---|
| A step runs once on a collection instead of per element | a `multiple="true"` wrapper is bound to a collection that was meant to be mapped (or vice versa). Check the "Collections vs single datasets" section of the README. |
| Only `stdout` dataset appears | `OPTIONAL_OUTPUTS` flag missing for `MapAlignerPoseClustering`, `MapRTTransformer`, `MetaboliteAdductDecharger`. |
| Empty dataset input warning | conditional selector not set (`in_cond.in_select`), or wrong key (`in_cond|in`). |
| `cleanup.py`/`lib_generator.py` crash on missing argument | wrapper did not forward `--polarity` / the optional identification files. |
| Feature counts differ from Nextflow | OpenMS 3.6 vs 3.0, alignment variance — record, don't chase. |
