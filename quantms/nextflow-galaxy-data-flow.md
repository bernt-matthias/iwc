# Data flow — bigbio/quantms → Galaxy (DDA LFQ spine, v1)

Source: `quantms/summary-nextflow.json`, `quantms/nextflow-galaxy-interface.md`,
`quantms/nextflow-galaxy-reference-data.md`.
Consumers: nextflow-summary-to-galaxy-template, advance-galaxy-draft-step,
implement-galaxy-tool-step.

Source spine (workflows/quantms.nf): `INPUT_CHECK` → `CREATE_INPUT_CHANNEL` → `FILE_PREPARATION`
→ (decoy branch) → `ID` (per-sample search + rescoring) → `PROTEOMICSLFQ` (collect) →
`QPX_OPENMSCONSENSUS` → `SUMMARY_PIPELINE` (pmultiqc). TMT branch mirrors ID then
`ISOBARIC_WORKFLOW` → `MSSTATS_CONVERTER` → QPX.

## Abstract operations (LFQ spine)

| # | Operation (source construct) | Galaxy role | Collection shape | Datatype in/out | Tool need |
|---|---|---|---|---|---|
| A1 | SDRF validation (INPUT_CHECK / SAMPLESHEET_CHECK) | workflow-input consumer; emits validated sheet | single dataset | tsv → tsv | wrapper around sdrf-pipelines `validate` (or OpenMS) — **discovery: may need authoring** |
| A2 | experimental design + meta/config build (CREATE_INPUT_CHANNEL) | SDRF → OpenMS `experimental_design.tsv`; source derives factor/meta per row | single dataset in; per-sample metadata out (identifier-keyed) | tsv → tsv | sdrf-pipelines `convert` / OpenMS ExperimentalDesign wrapper — **discovery** |
| A3 | mzML feature stats (FILE_PREPARATION, `mzml_features`) | per-sample MS1 features stats (optional) | map over list | mzml → raw | OpenMS mzMLStatistics / NoiseFilter — **optional, v1 default off** |
| A4 | decoy DB (GENERATE_DECOY_DATABASE, `add_decoys` gate) | target FASTA → decoy-appended FASTA | single dataset | fasta → fasta | OpenMS DecoyDatabase (openms_suite) |
| A5 | per-sample database search (PEPTIDE_DATABASE_SEARCH; comet/msgf/sage fan) | **map over mzML list**; per-engine subgraph | list (mzML) → list (idXML) | mzml → idxml (pepxml/fdrtxt intermediate) | comet (iuc `comet`), msgf_plus (iuc, in-tool index per resource brief), sage (**discovery: wrapper unclear**); pepXML→idXML via OpenMS conversion |
| A6 | per-sample PSM rescoring + FDR (PSM_RESCORING) | **map**; rescore+FDR per idXML | list (idXML) → list (idXML) | idxml → idxml | OpenMS PercolatorAdapter / FalseDiscoveryRate + IDFilter — openms_suite |
| A7 | phospho scoring (PHOSPHO_SCORING, `enable_mod_localization`) | **deferred v1: gate fixed False** (source default) | — | — | none in v1 |
| A8 | LFQ quantification (PROTEOMICSLFQ) | **reduce**: all mzML + all idXML + design + DB → consensusXML + msstats.csv | 4 lists/singles → single datasets | mzml+idxml+tsv+fasta → consensusxml + csv | OpenMS ProteomicsLFQ (openms_suite) — validates container alignment with source bigbio image |
| A9 | QPX dataset build (QPX_OPENMSCONSENSUS) | consensusXML + SDRF + accession → qpx.h5mu | single → single | consensusxml + tsv → h5mu | `qpx` wrapper (**discovery; bigbio qpx 1.1.2**) |
| A10 | MultiQC (SUMMARY_PIPELINE → pmultiqc) | all stats/design/consensus/versions → report | collect → single | mixed → html | iuc `pmultiqc` |

## Map/reduce and collection semantics

- **Sample axis**: SDRF rows → per-sample mzML. Identifier = the SDRF `comment [data file]`
  value (unique per dataset in the fixture; `source name` may repeat for multi-fraction runs, so
  element ids must come from the data-file column, not `source name`).
- **A5/A6 are per-sample maps** over a list collection of mzML (Galaxy "map over" through a
  list input on the search/rescoring steps). Meta attached per element: instrument, tolerances,
  enzyme, decoy string (source keeps these in `meta` from the SDRF; Galaxy must re-attach
  per-row metadata after the map — the tabular/metadata bridge should key on the data-file id).
- **A8 is a reduce**: ProteomicsLFQ is one tool invocation consuming the *entire* collected
  lists (all mzML, all idXML) plus design + DB. Galaxy list inputs on that step.
- **Decoy gate (A4)**: `add_decoys` boolean — `pick_value`-style fan-in: when true, DB = A4
  output; when false, DB = input fasta. Straight twin-data-input implementation (false default).
- **Search-engine fan (A5)**: `search_engines` is a comma list; Galaxy exposes each engine as a
  separate parallel map-step, with the fan wired by a `pick_value` over the input (default
  comet; msgf/sage steps optional, connected when listed). Comet and MSGF both produce
  pepXML/fdr.txt → single OpenMS conversion step.
- **msstats_in output** (A8 direct): PROTEOMICSLFQ emits `out_msstats`; no separate converter
  needed on LFQ spine (MSSTATS_CONVERTER lives on the TMT branch only).
- pmultiqc consumes collected stats from A1–A8 plus collated versions → html report.

## Conditionals disposition

| Source conditional | Galaxy disposition |
|---|---|
| `add_decoys` | `when`/pick_data fan-in on the DB edge (above). |
| `search_engines` | parallel engine steps + pick_value fan-in. |
| `id_only` | v1 pin: not exposed as gate; the quantification spine (A8) requires ID output, so `id_only=false` fixed (recorded in interface). |
| `enable_mod_localization` | v1 fixed False (A7 deferred). |
| `isotope_correction`/TMT rows | TMT branch not wired in v1 (see ledger `isobaric-branch-not-carried-v1`); interface keeps the optional matrix input documented for future. Route: source branches on SDRF labelling_type — non-statically decidable in Galaxy, so v1 is an LFQ-only workflow. |
| `mzml_features` | optional A3 step gated by the boolean input (off default). |
| `quantify_decoys`, `best_per_spectrum_only`, FDR cutoffs | tool-step arguments/properties, not topology switches. |

## Datatype notes (per edge)

mzML (sniffable), idXML → `idxml` (custom datatype EXISTS via openms suite), pepXML `pepxml`,
consensusXML → `consensusxml` (openms suite datatype), MSstats `msstats`/csv (plain `tabular`
fallback), h5mu → `h5mu` (qpx datatype), html report, fasta (from reference brief).

## Tool needs summary (owned by advance-galaxy-draft-step routing)

- Known/exists: openms_suite (DecoyDatabase → `openms_decoydatabase`, ProteomicsLFQ →
  `openms_proteomicslfq`, PercolatorAdapter → `openms_percolatoradapter`, IDFileConverter,
  mzMLStatistics…), iuc `comet`, iuc `msgf_plus`, iuc `pmultiqc`.
- Discovery required: `qpx` (bigbio; check iuc/shed + usegalaxy availability), sdrf validation /
  design-build tools (sdrf-pipelines wrapper), `sage` search wrapper.
- Author candidates (tool-dev): SDRF validate/convert (sdrf-pipelines 0.0.33 container) if no
  shed wrapper; qpx 1.1.2 container if missing; sage if missing.

## Open questions / call-outs

- A2 design-file generation: sdrf-pipelines `convert` produces `experimental_design.tsv`;
  alternative is OpenMS ExperimentalDesign; availability decides wrapper choice.
- A5/A6 meta re-attachment: identifier-keyed tabular bridge (SDRF row ↔ per-element meta) —
  template must wire identifier columns so rescoring keys survive the map.
- Search engine details (tolerances, enzyme, fixed/variable mods) come from SDRF columns in
  source (`DataProcessing` per row); Galaxy per-sample tool args need the meta bridge.
- TMT deferral is a v1 scope cut, not a repository judgment: see ledger
  `isobaric-branch-not-carried-v1`.
