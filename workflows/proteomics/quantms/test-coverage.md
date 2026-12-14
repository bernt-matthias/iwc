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
   `msgf,comet`); the Galaxy workflow runs a fixed set — 0.5 always runs `comet,msgf,sage`. The union step
   (`quantmsrescoring_psm_feature_clean`) takes a static `repeat engines`, so the engine set cannot simply be
   switched by a parameter: a skipped search step yields a skipped bundle, and the wrapper's staging script
   requires the four parquet tables. Options: one workflow per engine set (3–4 files, IWC-conventional), or
   several gated union steps inside one workflow (one per engine-set combination, merged with `pick_value`).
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

### `test_tmt` runs green on the real data

With the fixture from `bigbio/quantms-rescoring`'s test data
(`TMT_Erwinia_1uLSike_Top10HCD_isol2_45stepped_60min_01.mzML`, 78 MB, converted from the PRIDE `.raw`), the
patched SDRF, `PeakPickerHiRes`, `-protocol TMT`, the first table of the `--twotables` design and the design's
staged paths, the isobaric chain runs end to end:

| artefact | Galaxy (`comet,msgf`, PXD000001) |
| --- | --- |
| test verdict | **`planemo test` passed**, 18 jobs ok |
| consensusXML | 32,679,688 B |
| mzTab | 6,911,742 B |
| MSstats table | 9,719,897 B (29,286 rows) |
| QPX `psm` / `feature` / `pg` | 4,918 × 27 / 4,918 × 39 / 14,328 × 22 |
| h5mu | 1,333,786 B |

Two more workflow bugs surfaced on the way, both in the isobaric step's wiring:

- `psm_score` / `protein_score` were `0.0` instead of **NaN**. The wrapper's defaults are `nan` (which disables
  the score filters); a generator that turned NaN into 0.0 made the tool filter every PSM ("Filtering by PSM
  score (better than 0)"), which is what produced `Building graph on 9576 features … and 0 proteins`
- `MSstatsConverter`'s output is named **`out`**, not `out_msstats`; the workflow output `msstats_in` pointed at
  the wrong name, so the table was produced but never surfaced

There is still **no Nextflow `test_tmt` reference run** to compare these numbers against — the reference at hand
is `test_lfq`.

## Can the Nextflow side be run here? (attempted)

Yes in principle — a Nextflow runtime was built from scratch on this host and drives the pipeline several
stages in, but a full run does not complete because of the container handling of this environment:

| piece | how it was obtained |
| --- | --- |
| JDK 17 | conda-forge `openjdk-17.0.21.1` package, unpacked (`zstandard` + `tarfile`) |
| Nextflow | `get.nextflow.io` launcher (26.10.8) |
| `unsquashfs` | conda-forge `squashfs-tools` 4.7.5, RPATH-patched (`$ORIGIN/../lib`) with `liblzo2` copied next to it, because Apptainer needs it to extract SIF images without `/dev/fuse` |
| SIF handling | the `depot.galaxyproject.org` images are pre-converted to sandboxes and the `.img` in Nextflow's `NXF_SINGULARITY_CACHEDIR` is replaced by the sandbox directory; `singularity.ociAutoPull = false` keeps `docker://` URIs going through the shim (which builds sandboxes) |
| inputs | `SAMPLESHEET_CHECK` and `SDRF_PARSING` both run; the PRIDE `.raw` URI in the upstream SDRF fails the pipeline's `file(uri).exists()` check, so a local SDRF with absolute paths plus the local `.raw`/FASTA is needed |

Blocked at: the converted SIF sandboxes are **incomplete** — `quantms-utils`' python reports
`Could not find platform independent libraries` because files are missing from the extracted tree. That is the
same file-loss symptom this host shows for every large directory tree, and it is what prevents a complete
Nextflow `test_tmt` reference run here. On a machine with a working container runtime the same recipe should
suffice.

## Status

- Executed: `test_lfq` (compared above) and `test_tmt` (green, no Nextflow counterpart to compare against yet).
- Written but never executed: `test_tmt` (variant) — the persistent Galaxy still lacks
  `openms_isobaricworkflow` and `openms_msstatsconverter`; and the single-file variant's label-free test.
- Not portable as-is: `test_lfq_sage` (needs a target-only FASTA that `quantms-test-datasets` does not ship).
- The comparison for the TMT profile also needs a **Nextflow side**: the reference run at hand is
  `test_lfq`, so there are no TMT reference artifacts to compare against yet.

## Runtime

`/cache/pi-home/tmp/tmpn0qvml7_` is a persistent Galaxy 26.1 (dev `ac63da52`) with the Tool Shed revisions
installed, `param_value_from_file` and `expression_text_to_bool` added through `tool_conf.xml`, and the user
API key `9c178075200833b45b6e4aac728df1d9` (user `planemo@galaxyproject.org`, admin). It is started with

```bash
PATH=/cache/pi-home/.conda/envs/_galaxy_/bin:$PATH GALAXY_CONFIG_FILE=/cache/pi-home/tmp/tmpn0qvml7_/galaxy.yml GALAXY_VIRTUAL_ENV=/cache/pi-home/.conda/envs/_galaxy_   galaxyctl --state-dir /cache/pi-home/tmp/tmpn0qvml7_/gravity start
```

(the conda env's `bin` must be on `PATH`, otherwise gravity looks for `/bin/gunicorn`), and tests run against
it with `planemo test --engine external_galaxy --no_shed_install`. Note that its `master_api_key` is
deprecated and returns 500 on some endpoints — pass the user key as both `--galaxy_admin_key` and
`--galaxy_user_key`.
