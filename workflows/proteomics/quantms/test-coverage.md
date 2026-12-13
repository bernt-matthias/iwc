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

## Status

- Executed: 1 profile (`test_lfq`, at 0.5, three-engine configuration).
- Written but never executed: `test_tmt` (variant), and the single-file variant's label-free test.
- The runtime is the current bottleneck: the ephemeral Galaxy used for the 0.5 run is torn down as soon as
  planemo marks an invocation failed, and the persisted instance does not boot (`gravity` looks for
  `/bin/gunicorn` unless the conda env's `bin` is on `PATH`). A persistent server with the 21 Tool Shed
  revisions installed is the prerequisite for running any further profile.
