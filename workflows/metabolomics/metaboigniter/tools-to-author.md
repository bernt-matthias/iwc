# Galaxy wrappers for the nf-core/metaboigniter helper scripts

> **Status: 12 of 14 written, pending publication; 2 missing.** Twelve wrappers
> exist in
> [workflow4metabolomics/tools-metabolomics — `tools/metaboigniter`](https://github.com/workflow4metabolomics/tools-metabolomics/tree/master/tools/metaboigniter)
> at version `2.0.1+galaxy0` (requirements `pyopenms=2.9.1`, `pandas=2.1.4`,
> `coreutils=9.4`, `sirius-csifingerid=5.8.6`). The workflow references them by
> bare tool id because the repository is not on the ToolShed yet; once it is,
> the ids become
> `toolshed.g2.bx.psu.edu/repos/workflow4metabolomics/metaboigniter/<tool>/2.0.1+galaxy0`.
> The inventory below is kept as the specification each wrapper implements.

Every Nextflow process in nf-core/metaboigniter that is *not* a thin wrapper
around an OpenMS executable is a thin wrapper around a script in the pipeline's
`bin/` directory. None of those scripts has a Galaxy wrapper anywhere
(ToolShed search for `pyopenms`, `ms2query`: 0 hits; `sirius` only yields the
unrelated `sirius_csifingerid` and the OpenMS adapters).

The workflow contains 17 placeholder steps backed by 14 distinct wrappers
(`pyopenms_conctsv` is used 3×, `general_mergefile` 2×). Authoring
options, cheapest first:

1. **User-defined tool (UDT)** — `class: GalaxyUserTool` YAML wrapping the
   container + command; no admin rights needed. Good for a first working
   workflow. Read `udt-authoring` skill.
2. **tools-iuc style XML** — publishable, needs a home repo (a `metaboigniter`
   suite would fit `galaxyp`, which already hosts the OpenMS wrappers).

### OpenMS 3.0.0 wrappers: `ctdopts` caveat

The galaxyp wrappers at commit `b45b952` require `ctdopts=1.4` (the 3.6 revision
uses 1.5). With Galaxy's per-requirement + merged-conda-env resolution the merged
env can end up **without** `CTDopts`, and every OpenMS step then fails in
`fill_ctd.py` with `ModuleNotFoundError: No module named 'CTDopts'`. Install
`ctdopts` into the same env as `openms` (or pin it in a single env).

### Upstream projects and packages (links verified 2025-12)

| Dependency | Used by | Project / source | Package |
|---|---|---|---|
| `bin/*.py`, `bin/*.sh` | all 14 wrappers | [nf-core/metaboigniter `bin/`](https://github.com/nf-core/metaboigniter/tree/master/bin) | not published — vendored scripts, MIT |
| **pyOpenMS** 2.9.1 | 11 wrappers | [github.com/OpenMS/OpenMS](https://github.com/OpenMS/OpenMS) · [pyopenms.readthedocs.io](https://pyopenms.readthedocs.io/en/latest/) | [bioconda recipe](https://bioconda.github.io/recipes/pyopenms/README.html) · [anaconda.org/bioconda/pyopenms](https://anaconda.org/bioconda/pyopenms) · [quay.io/biocontainers/pyopenms](https://quay.io/repository/biocontainers/pyopenms) |
| **OpenMS** 3.6.0 (CLI, for the existing tools) | `galaxyp` wrappers | [github.com/OpenMS/OpenMS](https://github.com/OpenMS/OpenMS) · [openms.de](https://www.openms.de/) | [anaconda.org/bioconda/openms](https://anaconda.org/bioconda/openms) |
| **MS2Query** 1.2.3 | `ms2query_check_models`, `ms2query_search` | [github.com/iomega/ms2query](https://github.com/iomega/ms2query) | [bioconda recipe](https://bioconda.github.io/recipes/ms2query/README.html) · [anaconda.org/bioconda/ms2query](https://anaconda.org/bioconda/ms2query) |
| **SIRIUS / CSI:FingerID** 5.8.6 | `sirius_search` | [github.com/sirius-ms/sirius](https://github.com/sirius-ms/sirius) · [SIRIUS project page](https://bio.informatik.uni-jena.de/software/sirius/) | [bioconda recipe](https://bioconda.github.io/recipes/sirius-csifingerid/README.html) · [anaconda.org/bioconda/sirius-csifingerid](https://anaconda.org/bioconda/sirius-csifingerid) |
| MS2Query model bundles (GNPS-derived) | `ms2query_check_models` | [Zenodo 7947603 (positive)](https://zenodo.org/record/7947603) · [Zenodo 7944658 (negative)](https://zenodo.org/record/7944658) | — |

### Still missing: the two MS2Query wrappers

`metaboigniter_ms2query_checkmodelfiles` and `metaboigniter_ms2query_search` are
**not** in the wrapper repository, so the MS2Query branch was removed from the
workflow (Galaxy refuses to invoke a workflow with missing tools). Both are
described in the table below (#12, #13); requirements are bioconda
`ms2query=1.2.3`.

### What `bioconda::pyopenms` actually contains (verified from conda metadata)

Checked on the exact build the pipeline's container uses,
`pyopenms-2.9.1-py311h9b8898c_3` (linux-64):

| in the `pyopenms` package | not in it |
|---|---|
| the `pyopenms` Python module (compiled bindings) | **the `bin/*.py` / `bin/*.sh` scripts** — vendored in nf-core/metaboigniter, must be copied into the wrapper |
| `libopenms 2.9.1` (shared libraries) | **OpenMS TOPP executables** (`PeakPickerHiRes`, `MetaboliteAdductDecharger`, `OpenMSInfo`, …) — those are the separate `openms` package, which `pyopenms` does *not* depend on |
| `numpy 1.23.*`, `pandas`, `matplotlib-base` (transitive) | `sirius` / `ms2query` CLIs |
| `python >=3.11,<3.12`, qt-main, boost-cpp, hdf5, xerces-c, zlib | |

Consequences for the 14 wrappers:

* All 12 Python scripts import only `pyopenms`, `numpy`, `pandas` and the
  stdlib — every one of those is satisfied by `pyopenms=2.9.1` alone
  (`conc_tsv.py` needs only pandas; `checkfiles_ms2query.py` only stdlib, but it
  belongs in the MS2Query env).
* **A pyopenms environment has no OpenMS CLI binaries.** `pyopenms` → `libopenms`
  (libs only); the `openms` package (5.4 MB of TOPP executables) depends on
  `libopenms` but `pyopenms` does not depend on `openms`. So a wrapper that
  needs both must pin **`openms=2.9.1` + `pyopenms=2.9.1`**, not `openms=3.6.0`
  (the version the galaxyp Galaxy wrappers use) — 3.6.0 `libopenms` would clash
  with pyopenms 2.9.1's `libopenms 2.9.1.*` pin.
* Two *unused* pipeline modules get this wrong today and are worth not copying:
  `openms_gnpsexport.nf` and `openms_siriusparams.nf` declare
  `conda "bioconda::pyopenms=2.9.1"` but call the `GNPSExport` / `OpenMSInfo`
  executables. Under `-profile conda` that environment cannot resolve them.
  (By dependency resolution the biocontainers `pyopenms` image likewise contains
  `libopenms`, not the TOPP binaries — worth a `conda list openms` check if you
  ever wrap those two.)
* Keep SIRIUS and MS2Query in **separate** environments. `pyopenms 2.9.1` pins
  `numpy 1.23.*`, and `sirius-csifingerid` brings a JDK — merging them into one
  tool env is a good way to get an unsolvable solve.

`<requirements>` for the wrapper tiers:

| Wrapper group | Requirements |
|---|---|
| 10× pyOpenMS scripts in the graph (`split`, `reloadmaps`, `lib_generator`, `merge`, `c13detection`, `extract_mapping`, `split_consensus`, `generate_ms_params`, `conc_tsv`, `cleanup`) | `pyopenms` 2.9.1 (+ `pandas`) |
| optional `split_mgf` (only for `--mgf_splitmgf_pyopenms > 1`) | `pyopenms` 2.9.1 |
| `general_mergefile` | none (`coreutils`) |
| `checkfiles_ms2query`, `ms2query_search` | `ms2query` 1.2.3 |
| `sirius_search` | `sirius-csifingerid` 5.8.6 (+ bash) |

### Executable provenance — where each missing binary is defined

| Executable / entry point | Defined in | File that defines it | Shipped by |
|---|---|---|---|
| `split.py` | nf-core/metaboigniter | [`bin/split.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/split.py) | nothing — vendor into the wrapper |
| `reloadmaps.py` | nf-core/metaboigniter | [`bin/reloadmaps.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/reloadmaps.py) | vendor |
| `lib_generator.py` | nf-core/metaboigniter | [`bin/lib_generator.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/lib_generator.py) | vendor |
| `merge.py` | nf-core/metaboigniter | [`bin/merge.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/merge.py) | vendor |
| `c13detection.py` | nf-core/metaboigniter | [`bin/c13detection.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/c13detection.py) | vendor |
| `extract_mapping.py` | nf-core/metaboigniter | [`bin/extract_mapping.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/extract_mapping.py) | vendor |
| `split_consensus.py` | nf-core/metaboigniter | [`bin/split_consensus.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/split_consensus.py) | vendor |
| `generate_ms_params.py` | nf-core/metaboigniter | [`bin/generate_ms_params.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/generate_ms_params.py) | vendor |
| `conc_tsv.py` | nf-core/metaboigniter | [`bin/conc_tsv.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/conc_tsv.py) | vendor |
| `cleanup.py` | nf-core/metaboigniter | [`bin/cleanup.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/cleanup.py) | vendor |
| `checkfiles_ms2query.py` | nf-core/metaboigniter | [`bin/checkfiles_ms2query.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/checkfiles_ms2query.py) | vendor |
| `siriussearch.sh` | nf-core/metaboigniter | [`bin/siriussearch.sh`](https://github.com/nf-core/metaboigniter/blob/master/bin/siriussearch.sh) | vendor |
| *(optional)* `split_mgf.py` | nf-core/metaboigniter | [`bin/split_mgf.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/split_mgf.py) | vendor |
| **`sirius`** (launcher, default `$executable` in `siriussearch.sh`) | [sirius-ms/sirius](https://github.com/sirius-ms/sirius) | `sirius_dist/sirius_gui_dist/build.gradle` → `startScripts { applicationName = "sirius" }` (Gradle generates the launcher) | bioconda `sirius-csifingerid` — recipe `build.sh` runs `installSiriusDist` and copies `sirius_dist/<dist>/bin/*` into `$PREFIX/bin` ([recipe](https://github.com/bioconda/bioconda-recipes/tree/master/recipes/sirius-csifingerid)) |
| **`ms2query`** (console script) | [iomega/ms2query](https://github.com/iomega/ms2query) | `setup.py`: `entry_points={"console_scripts": ["ms2query=ms2query:command_line"]}` | bioconda `ms2query` ([recipe](https://github.com/bioconda/bioconda-recipes/tree/master/recipes/ms2query)) |
| `cat` (`general_mergefile`) | GNU coreutils | — | base system |
| `pyopenms` (**library, not an executable**) | [OpenMS/OpenMS](https://github.com/OpenMS/OpenMS) | `src/pyOpenMS` | bioconda `pyopenms` |

Not missing — already provided by the `galaxyp` wrappers via bioconda `openms`:
`PeakPickerHiRes`, `FeatureFinderMetabo`, `MapAlignerPoseClustering`, `MapRTTransformer`,
`MetaboliteAdductDecharger`, `FeatureLinkerUnlabeledKD`, `FileFilter`,
`FeatureFinderMetaboIdent` (sources: `OpenMS/OpenMS` `src/topp/*.cpp`). This also
covers `OpenMSInfo` and `GNPSExport`, which the two unused upstream modules
mention (see the pyopenms section above).

Related Galaxy wrappers that exist but are **not** drop-in replacements:
[galaxyp `openms_siriusadapter`](https://toolshed.g2.bx.psu.edu/repos/galaxyp/openms_siriusadapter)
(`SiriusAdapter 3.1+galaxy0`, rev `b7505ec60b7d`) and
[computational-metabolomics `sirius_csifingerid`](https://toolshed.g2.bx.psu.edu/repos/computational-metabolomics/sirius_csifingerid)
(`sirius_csifingerid 4.9.8+galaxy4`, rev `8dac4cef0a22`). Neither consumes the
pipeline's `.ms` files nor emits the paired `sirius_*.tsv` + `fingerid_*.tsv`
that `conc_tsv.py` expects.

Shared requirements for all of them:

* datatypes: `featurexml`, `consensusxml`, `trafoxml`, `mzml`, `mgf`, `tabular`
  (all but `mgf` exist in Galaxy; `mgf` may need to fall back to `txt`).
* the pipeline scripts mostly take **lists** of files and process them in one
  job. Model those inputs as `multiple="true"` data parameters (they then accept
  a list collection) rather than mapping the tool over the collection.

| # | Placeholder tool id | Nextflow process | Script (source) | Command (from the `.nf`) |
|---|---|---|---|---|
| 1 | `metaboigniter_pyopenms_split` | `PYOPENMS_SPLIT` | [`bin/split.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/split.py) | `split.py <consensusxml> <prefix>.complete.consensusXML <prefix>.missing.consensusXML` |
| 2 | `metaboigniter_pyopenms_reloadmaps` | `PYOPENMS_RELOADMAPS` | [`bin/reloadmaps.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/reloadmaps.py) | `reloadmaps.py <featureXML…> <complete.consensusXML> <prefix>.complete.featureXML` |
| 3 | `metaboigniter_pyopenms_libbuilder` | `PYOPENMS_LIBBUILDER` | [`bin/lib_generator.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/lib_generator.py) | `lib_generator.py --input <missing.consensusXML> --output <prefix>.tsv --polarity <pos\|neg>` |
| 4 | `metaboigniter_pyopenms_merge` | `PYOPENMS_MERGE` | [`bin/merge.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/merge.py) | `merge.py --inputc <complete.featureXML> --inputr <requantified.featureXML> --output <prefix>.merged.featureXML` |
| 5 | `metaboigniter_pyopenms_c13detection` | `PYOPENMS_C13DETECTION` | [`bin/c13detection.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/c13detection.py) | `c13detection.py --input_feature <featureXML> --input_mzml <mzML> --output_feature <out.featureXML>` |
| 6 | `metaboigniter_pyopenms_msmapping` | `PYOPENMS_MSMAPPING` | [`bin/extract_mapping.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/extract_mapping.py) | `extract_mapping.py --consensus_input <consensusXML> --mzml_file_paths <mzML…> --output <out.consensusXML>` |
| 7 | `metaboigniter_pyopenms_splitconsensus` | `PYOPENMS_SPLITCONSENSUS` | [`bin/split_consensus.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/split_consensus.py) | `split_consensus.py --consensus_file_path <consensusXML> --output <dir>` |
| 8 | `metaboigniter_pyopenms_generatesearchparams` | `PYOPENMS_GENERATESEARCHPARAMS` | [`bin/generate_ms_params.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/generate_ms_params.py) | `generate_ms_params.py --consensus_file_path <parts> --mzml_file_paths <mzML…> --csv_output <csv…> --ms_output <prefix>.ms --mgf_output <prefix>.mgf` |
| 9 | `metaboigniter_general_mergefile` | `GENERAL_MERGEFILE` | [`general_mergefile.nf`](https://github.com/nf-core/metaboigniter/blob/master/modules/local/general_mergefile.nf) | `cat <parts> > output/<id>.<ext>` — used twice: `.ms` and `.mgf` |
| 10 | `metaboigniter_sirius_search` | `SIRIUS_SEARCH` | [`bin/siriussearch.sh`](https://github.com/nf-core/metaboigniter/blob/master/bin/siriussearch.sh) | `siriussearch.sh --input <x.ms> --output sirius_<x>.tsv --outputfid fingerid_<x>.tsv --prfolder <dir> --project_processors <cpus> --workspace <dir>` |
| 11 | `metaboigniter_pyopenms_conctsv` | `PYOPENMS_CONCTSV` | [`bin/conc_tsv.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/conc_tsv.py) | `conc_tsv.py --input_dir <dir> --output_file <prefix>.contc.csv --input_type <csv\|tsv> --output_type <csv\|tsv>` |
| 12 | `metaboigniter_ms2query_checkmodelfiles` | `MS2QUERY_CHECKMODELFILES` | [`bin/checkfiles_ms2query.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/checkfiles_ms2query.py) | `checkfiles_ms2query.py <model files…>` |
| 13 | `metaboigniter_ms2query_search` | `MS2QUERY_SEARCH` | [MS2Query CLI](https://github.com/iomega/ms2query) | `ms2query --spectra <x.mgf> --library <model dir> --results output/` |
| 14 | `metaboigniter_pyopenms_export` | `PYOPENMS_EXPORT` | [`bin/cleanup.py`](https://github.com/nf-core/metaboigniter/blob/master/bin/cleanup.py) | `cleanup.py --input_consensus <consensusXML> --output output_quantification_<id>.tsv --sirius_id … --sirius_file … --finger_id … --finger_file … --ms2query_id … --ms2query_file …` |

## Implementation notes per wrapper

* **#1 split** — two outputs (`complete`, `missing`). Both must carry
  `format="consensusxml"` and be emitted from one job.
* **#2 reloadmaps** — three inputs (`-in_aligned` list, `-in_complete`, output).
  The script is `reloadmaps(sys.argv[1], sys.argv[2], sys.argv[3])`, i.e.
  *positional* — the `.nf` passes them positionally, not with flags.
* **#3 libbuilder** — `--polarity` is required by the script and comes from
  `ext.args` in `conf/modules.config`; expose it as a select
  (`positive`/`negative`) with `positive` default.
* **#5 c13detection / #2 reloadmaps / #6 msmapping / #7 splitconsensus** —
  pairing of `<featureXML>`/`<mzML>`-lists relies on file base names matching.
  In Galaxy, express it as parallel collections of equal size and map over them,
  or take `multiple="true"` inputs and join in the wrapper's Python.
* **#8 generatesearchparams** — `--csv_output` is *one CSV per input mzML*
  (`output/<mzML basename><_partN>.csv`); the workflow connects the `csv` output
  to nothing because the unmapped-spectra branch (`--run_umapped_spectra`,
  default false) is not represented. Keep the output for that future branch.
* **#9 general_mergefile** — plain `cat`; in Galaxy either use `cat1` on a
  grouped collection or a tiny tool. `merge_ms`/`merge_mgf` must reproduce the
  Nextflow sort order (natural order of `_partN` suffixes within one sample,
  then by sample name), because the parts of *different samples* are
  concatenated separately.
* **#10 sirius_search** — two TSV outputs from one job; heavy compute, needs a
  writable workspace and ~10 GB RAM for a real project. The `.ms` input format is
  documented in the [SIRIUS docs](https://v6.docs.sirius-ms.io/) (`.ms` =
  `>compound` / `>parentmass` / `>charge` / `>rt` / peak list); the CSI:FingerID
  web-service step needs network access unless you run SIRIUS locally with
  downloaded models ([sirius-ms/sirius](https://github.com/sirius-ms/sirius)).
* **#11 conctsv** — `--input_type`/`--output_type` are literals per call site.
  One wrapper reused three times (`sirius`, `fingerid`, `ms2query`).
* **#12/#13 MS2Query** — `checkfiles_ms2query.py` validates and sorts the model
  bundle; the model set is `*.sqlite`, `*.model`, `*.hdf5`, `*.onnx`,
  `*s2v_embeddings.pickle`, `*ms2ds_embeddings.pickle`, `*.syn1neg.npy`,
  `*.wv.vectors.npy` (see `assets/m2query_model_positive.csv`).
  Model training (`train_ms2query.py`, `fulltrain_ms2query.py`) and download
  (`download_models.sh`) are *not* represented in the workflow: in Galaxy the
  bundle is a user-supplied input collection. MS2Query's own docs for the model
  files and the `--library` argument: [iomega/ms2query](https://github.com/iomega/ms2query).
* **#14 export** — the three identification inputs are optional; `cleanup.py`
  must be callable with only `--input_consensus` for the quantification-only
  variant.

## Processes intentionally not represented

| Process | Why |
|---|---|
| `OPENMS_MAPALIGNERPOSECLUSTERINGMZML` | `--ms2_collection_model separate` branch (use the same Galaxy `MapAlignerPoseClustering` on an mzML collection). |
| `PYOPENMS_EXTRACTFEATUREMZ`, `PYOPENMS_CALCULATEBOUNDRIES`, `PYOPENMS_SPLITFEATUREXML`, `PYOPENMS_FILEMERGER` | `--parallel_linking` (default: false). |
| `PYOPENMS_SPLITMGF` | `--mgf_splitmgf_pyopenms` (default: 1). |
| `PYOPENMS_GENERATESEARCHPARAMSUNMAPPED`, second `SIRIUS`/`MS2QUERY` pair | `--run_umapped_spectra` (default: false). |
| `MS2QUERY_DOWNLOADMODEL`, `MS2QUERY_MODELTRAIN`, `MS2QUERY_MODELFULLTRAIN`, `MS2QUERY_EXPORT` | Model provisioning/training ([MS2Query](https://github.com/iomega/ms2query)); the bundle is a workflow input. `ms2query_export.nf` is not referenced by any subworkflow. |
| `OPENMS_IDMAPPER`, `OPENMS_IDMAPPERCONSENSUS`, `OPENMS_GNPSEXPORT`, `OPENMS_SIRIUSPARAMS`, `PYOPENMS_EXTRACTMAPPING`, `PYOPENMS_ISOMAPPING`, `PYOPENMS_REMOVEDUP`, `PYOPENMS_SPLITFEATUREXML` | Not imported by `workflows/metaboigniter.nf` or its subworkflows in this release (dead code in `modules/local`). Galaxy equivalents exist for `IDMapper` and `GNPSExport` if they come back. |
| `FASTQC` | Module exists but is not wired into the pipeline graph. |
| `MULTIQC` | Only aggregates nf-core-internal versions/params YAML; no Galaxy equivalent (see README). |
