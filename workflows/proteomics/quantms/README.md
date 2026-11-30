# quantms: label-free DDA proteomics quantification (Nextflow port)

Galaxy conversion of [bigbio/quantms](https://github.com/bigbio/quantms) (tag `1.10.0`), the
Nextflow pipeline for quantitative mass-spectrometry-based proteomics. This workflow carries the
**label-free (LFQ) DDA spine** that the source pipeline's own `test_lfq` profile exercises:

SDRF validation → experimental design → per-sample Comet database search → PSM feature extraction →
Percolator rescoring → ProteomicsLFQ quantification → QPX dataset → MultiQC report.

The FDR pipeline follows the source pipeline's defaults: Percolator scores PSMs with
`-score_type pep` and applies `-score:fdr` at the experiment level (`run_fdr_cutoff`, default
0.1), ProteomicsLFQ quantifies with Seeding=biosaur2 and `targeted_only=true`, and the QPX
step publishes both the h5mu and the parquet bundle, like upstream.

The isobaric (TMT/iTRAQ) branch, the MSGF+/Sage search engines and the OpenMS `MS2Rescore` feature
path are deliberately **out of scope** for this workflow (see `open-requirements.ledger.yml`).

## Inputs dataset

- `sdrf`: SDRF (Sample and Data Relationship Format) samplesheet, tab-separated, describing the
  experiment, the raw files and the sample metadata
- `mzml`: collection (list) of peak-picked mzML files, one element per run. Element identifiers
  must match the `comment[data file]` column of the SDRF up to the file extension
- `database`: protein database in FASTA format. For DIA data it must not contain decoy sequences;
  for DDA data the decoys may either be present already (`add_decoys` = false) or be appended by
  the workflow (`add_decoys` = true)

## Inputs values

| Input | Meaning |
|---|---|
| `add_decoys` | Generate decoys from the target database and append them before the search |
| `decoy_string` / `decoy_method` | Decoy accession prefix and decoy generation method (`reverse`/`shuffle`) |
| `quantification_method` | `feature_intensity` (also emits the MSstats input table) or `spectral_counting` |
| `instrument` | Comet instrument class, `high_res` or `low_res` |
| `best_per_spectrum_only` | Keep only the best-scoring PSM per spectrum after FDR filtering |
| `psm_level_fdr_cutoff`, `protein_level_fdr_cutoff` | Experiment-wide FDR cutoffs applied inside the quantification step |
| `run_fdr_cutoff` | Percolator PSM-level FDR cutoff (`-score:fdr`, default 0.1), applied before feature extraction |
| `min_peptide_length`, `max_peptide_length` | Peptide length window for the search |
| `quantify_decoys` | Also quantify decoy peptides |
| `mzml_features` | Compute per-file MS1 statistics for the report |
| `accession` | QPX dataset accession (empty = generated) |

## Processing

Steps are labelled as they appear in the Galaxy editor; frames group them into the four phases of
the source pipeline.

01 - SDRF validation, design, decoy database

- **Check SDRF samplesheet** (`samplesheet_check`): validate the SDRF (required columns, one row
  per MS run) and pass it through unchanged
- **Generate experimental design** (`experimental_design`): convert the SDRF into the OpenMS
  experimental design plus the OpenMS parameter files
- **Build decoy protein database** (`decoy_database`): append reversed decoys to the target FASTA,
  gated off unless `add_decoys` is true
- **Merge target and decoy database** (`database_merge`): pick the decoyed FASTA when it exists and
  fall back to the supplied target database otherwise, so the search always gets one FASTA

02 - Per-sample identification (map over mzML)

- **Comet database search** (`comet_search`): CometAdapter search of every mzML against the database
  with the modifications the SDRF declares (carbamidomethyl (C) fixed, oxidation (M) variable)
- **Compute PSM features** (`psm_features`): PSMFeatureExtractor with PeptideIndexer, computes the
  search-engine-specific features Percolator needs
- **Percolator PSM rescoring** (`psm_rescoring`): PercolatorAdapter (target-decoy FDR, `-score_type pep`)

03 - Quantification (reduce to one experiment)

- **Sort mzML for ProteomicsLFQ** (`sort_mzml`): merge the per-sample mzML into one sorted file
- **Sort idXML for ProteomicsLFQ** (`sort_ids`): merge and sort the rescored idXML files so the
  identification order matches the spectra order
- **ProteomicsLFQ label-free quantification** (`proteomics_lfq`): second-pass search, feature
  detection, alignment, linking, protein inference and quantification in one reduce step
- **Build QPX dataset** (`qpx`): build the QPX (h5mu) quantification dataset

04 - Reporting

- **mzML statistics** (`mzml_stats`): per-file MS1 statistics (quantms-utils), gated by `mzml_features`
- **pmultiqc quality-control report** (`pmultiqc`): MultiQC report over the quantification results

## Outputs

- `final_result`: QPX dataset (h5mu), the published quantification artifact
- `qpx_parquet`: list collection of the QPX parquet tables (openms.psm, openms.dataset, ...)
- `msstats_in`: MSstats input table (CSV), for downstream statistical analysis
- `validated_sdrf` / `sdrf_config` / `openms_design`: SDRF artefacts (validated samplesheet,
  configuration table, OpenMS design table)
- `multiqc_report`: MultiQC HTML report
- `idresults`: the rescored idXML collection (checkpoint, promoted for testing)

## Tool sources

Six steps are not available on the Tool Shed and are embedded in the workflow as Galaxy
user-defined tools (full definitions under `tools/<step>/galaxy-user-tool.yml`): `samplesheet_check`
and `mzml_stats` (quantms-utils), `experimental_design` (sdrf-pipelines), `qpx` (bigbio QPX),
and `pmultiqc`. The remaining steps use pinned Tool Shed revisions: the galaxyp **OpenMS 3.6+galaxy0**
wrappers (DecoyDatabase `17:3e0fdec1b948`, CometAdapter `10:cd045b45b80a`, PSMFeatureExtractor
`12:28828e8d9045`, PercolatorAdapter `10:ebeb62fdfb30`, ProteomicsLFQ `0:88dc3dbdcaed`), the iuc
`pick_value` utility (`0.2.0`), and the collection sort utility `__SORTLIST__` (`1.0.0`). The
ProteomicsLFQ step replaced an earlier authored user-defined tool once the published wrapper
reached the Tool Shed.

## Testing

```bash
planemo test quantms.gxwf.yml --singularity
```

The test profile is derived from the source pipeline's `conf/tests/test_lfq.config` and runs the
BSA/SoCe detergent CI dataset (6 mzML runs). It was verified end-to-end against a local Galaxy
26.1 (`--engine external_galaxy`, singularity enabled) with the six pinned Tool Shed revisions
installed: the 30 workflow steps expand to 33 jobs (32 ok, `decoy_database` skipped by its gate)
and every output assertion passes.

The quantified result is in the same regime as the Nextflow reference run (bigbio/quantms CI run
34121966406, same fixtures, `run_fdr_cutoff` 0.1, PSM/protein FDR 1.0):

| artefact | Nextflow reference | this workflow |
| --- | --- | --- |
| PSMs at 0.1 q-value | 55 (53 target / 2 decoy) | 66 (64 / 2) |
| features | 41 | 45 |
| protein groups | 22 | 26 |
| MSstats rows | 40 | 44 |
| h5mu size | 103,632 B | 105,144 B |

The decoy counts and the archive size agree; the remaining delta comes from the extra
PSMFeatureExtractor feature block this workflow runs before Percolator (the 2026 source feeds
CometAdapter features straight into Percolator) and from running a single search engine (Comet)
where the source test profile runs `comet,sage`.

Static checks that do not need a Galaxy instance:

```bash
# downloads and caches the tool schemas that check-workflow.py reads
npx --yes --package @galaxy-tool-util/cli@1.15.0 gxwf validate quantms.gxwf.yml --cache-dir /tmp/gxwf-cache
uvx --from pyyaml python scripts/check-workflow.py quantms.gxwf.yml --cache-dir /tmp/gxwf-cache
```

`planemo workflow_lint --iwc` reports no problems for the workflow and its tests apart from the
optional `creator` field, which is left for the submitting author to fill in.
