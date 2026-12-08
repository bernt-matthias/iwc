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
- `metaboigniter-full-tests.yml`: workflow test on the nf-core test dataset.
- `.dockstore.yml`.

### Known limitations
- 17 of the 27 tool steps are TODO placeholders (tool ids `metaboigniter_*`,
  version `0.0.0+TODO`) for the pipeline's `bin/*.py` scripts, which have no
  Galaxy wrapper yet. The workflow is therefore not runnable as committed and
  the test above is expected to fail at `split_consensus`.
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
