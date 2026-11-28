# IWC exemplar comparison — quantms LFQ spine

## Retrieval & ranking

Corpus: `galaxyproject/iwc` @ current checkout (`/work/berntm/projects/iwc`), workflows under
`workflows/proteomics/`. Candidates found: `clinicalmp-*` (MaxQuant-based clinical proteomics:
discovery / quantitation / database-generation / data-interpretation) and
`openms-metaprosip` (OpenMS DDA metaproteomics).

Ranking against the quantms LFQ briefs (feature hierarchy: domain → input topology → primary
tool families → DAG motifs → outputs/report → test style):

| Candidate | Domain | Input topology | Tool families | DAG motif | Outputs/test | Verdict |
|---|---|---|---|---|---|---|
| **openms-metaprosip** | DDA proteomics (OpenMS) | mzML list + FASTA + scalars | galaxyp openms suite (DecoyDatabase → MSGFPlusAdapter → PeptideIndexer → FalseDiscoveryRate) | decoy → search → indexer → FDR → downstream map | CSV tables; remote URL fixtures + SHA-1 hashes | **Medium confidence — nearest exemplar** |
| clinicalmp-quantitation | MaxQuant quant proteomics | MaxQuant evidence tables | MaxQuant wrappers (galaxyp `maxquant`) | quant-only, no search stage, no collections | CSVs; local test-data | Low (different engine family; no collection topology) |
| clinicalmp-discovery | MaxQuant discovery | raw spectra | maxquant | search+quant fused in one tool | CSV | Low (single-tool engine; no per-sample map over collections) |

**Result: Medium — `workflows/proteomics/openms-metaprosip` is the nearest exemplar**, chosen for
the OpenMS DDA search spine and identical input topology. No corpus exemplar covers the
quantification tail (ProteomicsLFQ → QPX → pmultiqc): that segment has **no nearest exemplar**
and routes to template/implementation as novel authoring with discovery-first wrappers.

## Structural diff (briefs vs exemplar)

Shared idiom with metaprosip (carry into template):

- **Input topology identical**: list of mzML + single FASTA + analysis scalars → map-over
  search, decoy branch. Template should mirror the exemplar's input declaration shape
  (`collection_type: list` mzML input, `format fasta` DB, scalar inputs with
  `restrictOnConnections: true` where a tool param derives from a workflow scalar).
- **Decoy step exact match**: exemplar `openms_decoydatabase` (`galaxyp`,
  `toolshed.g2.bx.psu.edu/repos/galaxyp/openms_decoydatabase/DecoyDatabase/3.1+galaxy0`)
  decoy_string `DECOY_`, method `reverse`, position `prefix`, only_decoy `false`, `type:
  protein` — parameter-for-parameter the quantms `GENERATE_DECOY_DATABASE` defaults
  (`decoy_string: DECOY_`, `decoy_method: reverse`). Wire the same tool_state.
- **Search step**: exemplar `openms_msgfplusadapter` sets `reindex: true` — confirms the
  **in-tool index build posture** (ledger `msgf-index-runtime-build` stays resolved) and pins
  MSGF search params (min/max_peptide_length 6/40, min/max_precursor_charge 2/3,
  isotope_error_range 0,1, max_mods 2) that mirror quantms schema defaults.
- **PeptideIndexer → FalseDiscoveryRate chain** is exactly quantms's post-search FDR spine for
  the non-Percolator path; quantms's PSM_RESCORING additionally runs Percolator (galaxyp
  `openms_percolatoradapter`) before FDR — the template keeps PEP-idiom`Indexer`+`FDR` and adds
  Percolator per idXML (map), with `best_per_spectrum_only` realized as IDFilter
  `-best_per_spectrum_only`-style filtering or FDR `-top` selection.

Divergences (no exemplar coverage → template guidance + discovery):

- **Map-over + meta**: metaprosip relies on implicit collection propagation through one
  collection. quantms carries per-mzML metadata (SDRF factors) through search/rescoring and
  then **reduces** all lists into one ProteomicsLFQ call — a map-over → collect-to-list recipe
  the corpus lacks; the template must wire list inputs on ProteomicsLFQ and re-attach
  identifiers. Galilean analog: exemplar `__SORTLIST__` step sorts the collection up front;
  retain an equivalent deterministic ordering step for reproducible reduce (source sorts by
  charge/fraction in peptide_database_search).
- **Comet/sage engines**: corpus has no galaxy workflow using iuc `comet` behind a
  `search_engines` fan; per-engine synonym/PeptideIndexer steps follow the MSGF step shape.
- **ProteomicsLFQ, QPX, pmultiqc**: no IWC exemplar; treat as **no-nearest-exemplar** findings.
  ProteomicsLFQ → galaxyp `openms_proteomicslfq` (openms suite) — confirm availability at
  implementation; QPX → sherlock `qpx`? (discovery); pmultiqc → iuc. Report as guidance, do
  not block.
- **Outputs**: exemplar exposes CSV outputs; quantms publishes qpx dataset (h5mu) + msstats csv
  + MultiQC html. Test style matches remote-URL fixtures with SHA-1 hashes (quantms-test-datasets
  mirrors abibuilder pattern).

## Inline excerpt — nearest exemplar subgraph (openms-metaprosip)

Abstract IWC workflow: `proteomics/openms-metaprosip` (metaprosip.ga). Slice covering the
decoy → search → index → FDR spine the quantms DDA_ID branch pattern-matches against.
Full view: `quantms/iwc-exemplar.gxwf.yml`.

```yaml
inputs:
  - id: Centroided LC-MS datasets
    type: collection
    collection_type: list
    optional: false
  - id: Fasta Database
    type: data
    optional: false
  - id: Precursor monoisotopic mass tolerance (ppm)
    type: float
    optional: false
steps:
  - id: _unlabeled_step_6
    tool_id: __SORTLIST__          # deterministic ordering of the mzML collection
    in: [{ id: input, source: "Centroided LC-MS datasets" }]
  - id: _unlabeled_step_7
    tool_id: toolshed.g2.bx.psu.edu/repos/galaxyp/openms_decoydatabase/DecoyDatabase/3.1+galaxy0
    in: [{ id: in_cond|in, source: "Fasta Database" }]
    tool_state:
      decoy_string: DECOY_
      decoy_string_position: prefix
      method: reverse
      only_decoy: false
      type: protein
  - id: _unlabeled_step_9
    tool_id: toolshed.g2.bx.psu.edu/repos/galaxyp/openms_msgfplusadapter/MSGFPlusAdapter/3.1+galaxy0
    in:
      - { id: in, source: "_unlabeled_step_6/output" }
      - { id: database, source: "_unlabeled_step_7/output" }
      - { id: precursor_mass_tolerance, source: "Precursor monoisotopic mass tolerance (ppm)" }
    tool_state:
      reindex: true                # in-tool MSGF index build
      min_peptide_length: "6"
      max_peptide_length: "40"
      min_precursor_charge: "2"
      max_precursor_charge: "3"
      isotope_error_range: "0,1"
      max_mods: "2"
  - id: _unlabeled_step_10
    tool_id: toolshed.g2.bx.psu.edu/repos/galaxyp/openms_peptideindexer/PeptideIndexer/3.1+galaxy0
    in:
      - { id: in, source: "_unlabeled_step_9/output" }
      - { id: fasta, source: "_unlabeled_step_7/output" }
        # decoy-aware indexing; unmatched_action: error
  - id: _unlabeled_step_11
    tool_id: toolshed.g2.bx.psu.edu/repos/galaxyp/openms_falsediscoveryrate/FalseDiscoveryRate/3.1+galaxy0
    in: [{ id: in, source: "_unlabeled_step_10/output" }]
    tool_state:
      FDR: { PSM: "1.0", protein: "1.0" }
      algorithm: { conservative: true, split_charge_variants: false }
```

## Routing findings

| Finding | Owner surface | Action |
|---|---|---|
| Decoy/search/index/FDR idiom matches corpus | template + implement-galaxy-tool-step | mirror exemplar tool_state; pin galaxyp openms 3.1+galaxy0 revisions where possible |
| Collection map-over → reduce (ProteomicsLFQ) has no exemplar | template (data-flow) | wire list inputs; deterministic sort step; identifier bridge |
| Comet/sage fan, ProteomicsLFQ, QPX, pmultiqc — no IWC exemplar | discovery (implement-galaxy-tool-step) | shed-search per tool; author qpx/sdrf only if missing |
| Test fixture style (remote URL + SHA-1) | test-plan + implement-galaxy-workflow-test | follow metaprosip-tests.yml job shape; quantms-test-datasets URLs stand in for abibuilder |

## Confidence

Medium (domain + topology + decoy→search→FDR motif match, partial tool-family match, no
exemplar for quantification tail). Do not block template authoring; treat tail as guided
discovery.
