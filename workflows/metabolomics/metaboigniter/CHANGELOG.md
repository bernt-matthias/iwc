# Changelog

## [0.1] - 2026-12-08

### Added
- Initial version of the metaboigniter Galaxy workflow, a port of
  `nf-core/metaboigniter` (untargeted LC-MS metabolomics): centroiding, feature
  detection, RT alignment, linking across runs, requantification of missing
  values, adduct and 13C annotation, SIRIUS/CSI:FingerID and MS2Query
  identification, and export of a metabolite quantification/identification
  table.
- Workflow is kept in gxformat2 (`metaboigniter-full.gxwf.yml`) and is not
  converted to `.ga`.
- `tools-to-author.md`: inventory of the 14 Galaxy wrappers the workflow still
  needs, with the command line and upstream project/package of each.
- `tests/test-plan.md`: 3-stage validation plan (static checks, import checks,
  quantification-only smoke run, full run).
- `metaboigniter-full.gxwf-tests.yml`: workflow test on the nf-core test dataset.
- `.dockstore.yml`.
- OpenMS steps pinned to **OpenMS 3.0.0** (`3.0+galaxy0`), matching the version
  used by the Nextflow pipeline's 12 `openms=3.0.0` modules, instead of the
  `3.6+galaxy0` ToolShed revisions. The wrappers are the upstream galaxyp
  sources at tools-galaxyp `b45b952`; the ToolShed has no 3.0 revision, so the
  steps use bare tool ids.
- `metaboigniter_*` steps pinned to the real wrapper version `2.0.1+galaxy0`
  (previously `0.0.0+TODO`).

### Changed
- Rewired all helper-tool steps to the real wrapper ports after a planemo run
  showed that most connections used script-derived names instead of the wrapper
  parameter names.
- Removed the MS2Query branch (`ms2query_check_models`, `ms2query_search`,
  `ms2query_concat`) and the `ms2query_model_files` input / `ms2query_tsv`
  output: those two wrappers do not exist yet and Galaxy refuses to invoke a
  workflow that references missing tools.

### Known limitations
- The OpenMS 3.0.0 wrappers and the `metaboigniter_*` wrappers are not on the
  ToolShed, so both are referenced by bare tool id and must be installed locally
  (see README).
- The MS2Query identification branch is not implemented (2 wrappers missing).
- The planemo run stopped at `centroid_ms1`: one of five `PeakPickerHiRes` jobs
  failed with `QIODevice::read (QNetworkReplyHttpImpl): device not open` after
  the `ctdopts` workaround; see "Test status" in the README.
- The workflow uses OpenMS 3.6.0 (`galaxyp` wrappers; no 3.0 wrapper exists),
  while the Nextflow pipeline pins OpenMS 3.0.0 for its CLI steps. Feature
  counts will not match a Nextflow run.
- MultiQC is not part of the port: the nf-core MultiQC bundle is pipeline
  internal metadata (versions/params YAML) with no Galaxy equivalent.
- CLI modes of the pipeline (`--skip_centroiding`, `--identification`,
  `--requantification`, `--parallel_linking`, `--run_umapped_spectra`,
  `--mgf_splitmgf_pyopenms`, `--split_consensus_parts`) are not modelled as
  conditionals; the full-capability graph is wired instead. See the "Deliberate
  deviations" section of the README.
