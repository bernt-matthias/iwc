# Reference data — bigbio/quantms → Galaxy (DDA LFQ branch)

Source: `quantms/summary-nextflow.json` (bigbio/quantms @ 6a721f0, v1.10.0).
Consumers: nextflow-summary-to-galaxy-interface, nextflow-summary-to-galaxy-data-flow, nextflow-summary-to-galaxy-template.

## Classification

quantms declares **two** path-shaped reference-style inputs and one runtime index build, but no
iGenomes-style bundle, no compute-if-missing fallback, and no pick-list. Classification:
**single asset (required)** + **single asset (optional, branch-guarded)**. Per the v1 Galaxy
posture, everything is surfaced as explicit Galaxy `data` inputs — no data tables, no `.loc`
lookups, no `dbkey`-keyed caches.

Summary evidence: `reference_assets[]` carries exactly one entry — `database`
(`asset_kind: other`, `required: true`, `source_kind: nextflow_schema`, `used_by: [QUANTMS]`).
`reference_rebuilds[]` is empty. `params[]` shows no `getGenomeAttribute` (no key-expanded
bundle) and no `source_kind` other than `nextflow_schema` for path-shaped params.

## Assets

### 1. `database` — protein FASTA (required)

- **Source**: `params.database` (`nextflow_schema.json`, group "Protein database"), `file-path`,
  required, no default (`nextflow.config` line 15: `database = null`). Description: "The `fasta`
  protein database used during database search. *Note:* for DIA data, it must not contain decoys."
- **Consumption**: threaded through `ch_searchengine_in_db`;
  `QUANTMS` feeds it to the TMT / LFQ branches and to `GENERATE_DECOY_DATABASE` when
  `params.add_decoys` is set:
  ```
  ch_searchengine_in_db = params.add_decoys ? channel.empty() : channel.fromPath(params.database)
  ```
  When `add_decoys` is true the decoy-generating step consumes it (`ch_db_for_decoy_creation`) and
  its `*.fasta` output (decoy-appended) is what the search engines see.
- **Galaxy shape (decision)**: required workflow input, format **`fasta`**
  (`auto_compressed_types="gz,bz2"` — a `.fasta.gz` upload sniffs as `fasta`). Description must
  carry the DIA decoy caveat verbatim. The decoy-append branch is an in-workflow step
  (`GENERATE_DECOY_DATABASE` maps to an OpenMS DecoyDatabase tool wrapper), **not** a reference
  input; it is gated on the `add_decoys` boolean and needs no separate FASTA input.
- **Rebuild**: none. The database is user-supplied, never rebuilt. The MSGF index is the one
  runtime build (see below) but it derives from this same FASTA without extra user input.

### 2. `plex_corr_matrix_file` — isobaric isotope-correction matrix (optional)

- **Source**: `params.plex_corr_matrix_file` (`nextflow_schema.json`, optional; `nextflow.config`
  line 67, default `null`). Used only by `ISOBARIC_WORKFLOW` when
  `params.isotope_correction && params.plex_corr_matrix_file != null` (TMT/iTRAQ branch).
  The pipeline ships defaults under `assets/` (e.g. `assets/plex.csv`) when the user does not
  override — i.e. the *param* is optional but the *behavior* defaults to a bundled file.
- **Galaxy shape (decision)**: optional workflow input, generic `data` (tab-separated matrix;
  no built-in datatype — fall back to `data` plus description, per datatype gaps note). Relevant
  only on the isobaric branch; keep the interface surface small by making it optional and
  documenting that the OpenMS isobaric analysis step itself ships default correction matrices
  (in-tool default), mirroring the bundled assets posture.
- **Open until interface pins it**: how to surface the "defaults in pipeline assets" behavior for
  Galaxy users (ledger entry `plex-corr-matrix-default`).

### 3. MSGF index — runtime build, not a reference asset (closed)

- **Source**: `MSGF_DB_INDEXING` (`msgf_plus edu.ucsd.msjava.msdbsearch.BuildSA`) builds
  `cnlcp/canno/csarr/cseq` index files from the user FASTA whenever the MSGF engine is selected.
  This is *compute-if-missing-adjacent*: nothing supplies a prebuilt index; the pipeline always
  builds it from `params.database`.
- **Galaxy shape (decision)**: closed by the **in-tool rebuild** posture — the Galaxy MSGF+
  search tool wrapper indexes the user FASTA internally (iuc `msgf_plus`), so no index reference
  input and no dedicated index workflow step is required in the Galaxy workflow. Ledger entry
  `msgf-index-runtime-build` marked `resolved` here. Verification of the chosen wrapper's index
  capability happens at implementation time (`implement-galaxy-tool-step`); if the chosen
  wrapper cannot index internally, this entry must be reopened.

## Open questions / call-outs for downstream Molds

- The decoy-append step (`GENERATE_DECOY_DATABASE`, `add_decoys` gate) is *data-flow*, not
  reference-data; the data-flow Mold must route the FASTA either directly to search or through
  the decoy step based on the boolean.
- Only the LFQ branch is exercised by the selected test; TMT-only reference behavior
  (`plex_corr_matrix_file`) stays optional surface.
- Non-reference cohort data (the SDRF samplesheet) is the pipeline's main input and is handled by
  the interface Mold, not here.
