# Where the remaining Nextflow/Galaxy difference comes from

This note explains why this workflow and the Nextflow reference run
(`bigbio/quantms` CI run `34121966406`, same BSA/SoCe fixtures) do not report exactly the
same peptide-spectrum matches, after the two-engine union chain of release 0.4 closed the
structural gap.

**Scope of this note.** Everything below was measured on release 0.4, whose search set is the
reference profile's `comet,sage`. Release 0.5 also runs the MS-GF+ engine (the source's
`search_engines` fan), so the workflow's own PSM counts moved again; the reference comparison has to
be recomputed with a three-engine Nextflow run before the numbers can be quoted for 0.5. The root
cause analysis — container builds of the Tool Shed wrappers versus the source image — is unaffected.

**Short answer: the remaining difference is container provenance, not workflow logic.**
The Tool Shed wrappers pin the bioconda OpenMS `3.6.0` build, while the source pipeline runs
its own `ghcr.io/bigbio/openms-tools-thirdparty:2026.07.02` image. The two builds differ in
which Comet metavalues they emit and in the Comet binary version, and both differences move
borderline PSMs across the `-score:fdr 0.1` cutoff.

| | Nextflow image `ghcr.io/bigbio/openms-tools-thirdparty:2026.07.02` | Galaxy (bioconda mulled image behind the galaxyp wrappers) |
| --- | --- | --- |
| OpenMS | `3.6.0-pre-HEAD-2026-07-02`, revision `309b88a` | `3.6.0` final, revision `5d5cbff` (Oct 9 2026) |
| Comet | `2025.01 rev. 1 (4181df6)` | `2024.01 rev. 1` |
| Sage | `0.14.7` | `0.14.6` |

The reference versions are the ones the run itself publishes in
`pipeline_info/nf_core_quantms_software_mqc_versions.yml`:

```yaml
COMET:        CometAdapter: 3.6.0-pre-HEAD-2026-07-02   Comet: 2025.01 rev. 1 (4181df6)
PERCOLATOR:   PercolatorAdapter: 3.6.0-pre-HEAD-2026-07-02
SAGE:         SageAdapter: 3.6.0-pre-HEAD-2026-07-02
```

## Result being explained

KPI comparison against the reference run (`run_fdr_cutoff` 0.1, PSM/protein FDR 1.0):

| artefact | Nextflow reference | this workflow |
| --- | --- | --- |
| PSMs at q ≤ 0.1 | 55 (53 target / 2 decoy) | 47 (45 / 2) |
| identical on (run, scan, sequence, charge) | — | 38 (9 workflow-only, 17 reference-only) |
| peptides (distinct per run) | 42 | 37 |
| features | 41 | 36 |
| protein groups | 22 | 16 |
| MSstats rows | 40 | 34 |

Per run:

| run | reference | this workflow | identical |
| --- | --- | --- | --- |
| `BSA1_F1` | 19 | 17 | 13 |
| `BSA2_F1` | 26 | 30 | 25 |
| `BSA3_F2` | 10 | 0 | 0 |
| `BSA1_F2`, `BSA2_F2`, `BSA3_F1` | 0 | 0 | — |

`BSA2_F1` agrees on 25 of 26 PSMs, so the pipelines are close; `BSA3_F2` is the visible
casualty.

## Method

1. **Rebuilt the source's own image** and drove its binaries directly, so each intermediate
   could be compared with the Galaxy run instead of with the reference run's final tables
   only. (Rebuilt into `/cache/pi-home/scratch/tp_sb`, not through the singularity shim: see
   "How the comparison was run" below.)
2. **Re-ran the source's exact commands** for one run (`BSA3_F2`) using the flags from
   `modules/local/openms/comet/main.nf`, `modules/local/openms/sage/main.nf`,
   `modules/local/utils/psm_clean/main.nf` and `modules/local/openms/percolator/main.nf`, and
   the parameters of the reference run's `params_2026-09-07_12-29-49.json`.
3. **Dumped the Galaxy intermediates** from history `e01ab6a2899dc8b0`: the Comet bundle
   (job 845), the Sage bundle (job 851), the merged/cleaned bundle (job 857), the idXML and
   the Percolator output (job 869) — row counts, `psm_metavalues` names and values.
4. **Cross-fed the two chains**: source-image union into the source-image PercolatorAdapter,
   Galaxy union into the source-image PercolatorAdapter, both with 1/2/4 threads.

## Cause 1 — the newer OpenMS no longer emits four Comet metavalues

`CometAdapter` on the same `BSA3_F2.mzML` and the same FASTA with the same flags, in both
images, produces the same **317 PSMs** but different metavalue names:

```
source image  : MS:1002252 COMET:xcorr  MS:1002253 COMET:deltaCn  MS:1002255 COMET:spscore
                MS:1002256 COMET:sprank Comet:lnrSp Comet:IonFrac COMET:IonFrac …
biocontainer  : MS:1002252             MS:1002253 COMET:deltaCn  MS:1002255
                MS:1002256             —          COMET:IonFrac …
```

`quantms-rescoring`'s consensus registry (`quantmsrescore/consensus_features.py`,
`COMET_FEATURE_ORIENTATION`) is keyed on **those names**:

```python
"COMET:xcorr": True,      # MS:1002252 (primary)
"COMET:spscore": True,    # MS:1002255
"COMET:sprank": False,    # MS:1002256
"Comet:lnrSp": True,
```

so in the Galaxy chain they are never registered, never imputed and never advertised to
Percolator. The union step reports exactly that:

```
Galaxy    : WARNING Consensus features declared by the registry but never observed in the data,
            so they are NOT advertised to Percolator:
            COMET:sprank, COMET:spscore, COMET:xcorr, Comet:lnrSp, MS:1002257.
source img: WARNING … never observed …: MS:1002257.
```

Effect on the Percolator input — same run, same union container, same mzML:

```
Galaxy union        -> Rescoring 376 PSMs in-process with 30 features
source-image union  -> Rescoring 376 PSMs in-process with 34 features
```

It is not merely four extra columns. In the source-image table `COMET:xcorr`,
`COMET:spscore`, `COMET:sprank`, `Comet:lnrSp` and `Comet:IonFrac` are present on **every**
row — worst-case imputed for the rows that only Sage identified — while in the Galaxy table
they are missing on exactly those rows. The three row patterns otherwise match one-for-one
(214 / 163 / 103 rows of 480 in both):

```
source image, all 480 rows : COMET:xcorr present (imputed where Comet found nothing)
Galaxy, 163 Sage-only rows : no xcorr, no spscore, no sprank, no lnrSp
```

## Cause 2 — different Comet binary, so different scores

`search_params.parquet` of the two Comet bundles: `# comet_version 2024.01 rev. 1` (Galaxy)
vs `# comet_version 2025.01 rev. 1 (4181df6)` (source image). The candidate sets are the same
(316 of 317 Comet hits shared; 2 PSMs appear only in one of them), but the scores are not:
comparing `MS:1002252` (xcorr) for 200 shared candidates, **97 differ**, in the third or
fourth decimal (`0.275` vs `0.274`, `0.196` vs `0.195`, `0.451` vs `0.451`, …).

## What was checked and excluded

| hypothesis | measurement | verdict |
| --- | --- | --- |
| Sage batching (source searches all 6 runs in one task, then `IDRipper -split_ident_runs`) or `-min_peaks 1` vs `10` | `SageAdapter` on `BSA3_F2` gives **266 PSMs with identical metavalues** in both images | not a cause |
| union semantics (`psm_feature_clean` behaviour) | same container, same 480 candidate PSMs (376 after deduplication), same row patterns | not a cause |
| PercolatorAdapter build | source-image adapter on the *Galaxy* union bundle → same result as the Galaxy run (BSA3_F2: no identification at q 0.1) | not a cause |
| thread count | `-threads` 1, 2 and 4 → identical output | not a cause |
| parquet→idXML conversion (the Galaxy wrapper only declares `idxml,mzid`) | feeding `PercolatorAdapter` the bundle directly and the converted idXML gives the same identifications | not a cause |
| Percolator CTD options | `testFDR`/`trainFDR` 0.01, `maxiter` 10, `nested_xval_bins` 1, `cpos`/`cneg` 0, `subset_max_train` 300000, `post_processing_tdc`, `score_type pep`, `decoy_pattern rev`, `best_per_spectrum_only` — identical in both (checked with `-write_ctd` in both images) | not a cause |
| `use_subprocess` (external percolator binary vs in-process library) | CTD default is `false` in **both** images, so both run the in-process OpenMS::Percolator | not a cause |

## Why the difference lands on the FDR cutoff

Every reported PSM in both pipelines is weak. The reference run's own `qpx.psm` reports
posterior error probabilities of **0.13–0.39**, and ours are in the same range for the PSMs
both pipelines find (e.g. `YICDNQDTISSK` BSA1_F1 scan 2791: 0.170 vs 0.143; `VATVSLPR`
BSA2_F1 scan 2856: 0.136 vs 0.256).

What the `-score:fdr 0.1` cutoff filters is the q-value (TDC on the SVM score), and with ~376
PSMs per run the estimate is coarse — the in-process Percolator library quantises it heavily.
Running the Galaxy union with `-score:fdr 1.0`: 474 hits, of which **465 carry PEP 1.0** and 9
carry PEP `1/41 = 0.0244`. Small score and feature shifts therefore move PSMs across the
cutoff.

`BSA3_F2` shows it end to end. All ten reference PSMs exist as candidates in the Galaxy union
with identical sequences:

| scan | sequence | reference PEP | candidate here |
| --- | --- | --- | --- |
| 2876 | `GAAVGHGARPGLDFMTMLR` | 0.278 | yes |
| 2885 | `FVEGLYK` | 0.291 | yes |
| 2981 / 3003 | `YLYEIAR` | 0.181 | yes |
| 3007 | `HLVDEPQNLIK` | 0.227 | yes |
| 3040 | `HLVDEPQNLIK` | 0.380 | yes |
| 3091 | `GFAPPTSRPIVVAWR` | 0.356 | yes |
| 3106 | `KVPQVSTPTLVEVSR` | 0.181 | yes |
| 3168 | `VLRPELARSEQGR` | 0.376 | yes |
| 3190 | `VAYQELARKVK` | 0.386 | yes |

and their q-values sit just above the cutoff — measured on the source-image union:

```
-score:fdr 0.15 -> remaining peptide identifications: 0
-score:fdr 0.20 -> remaining peptide identifications: 0
-score:fdr 0.30 -> remaining peptide identifications: 9
```

## Conclusion and what would be needed to close it

The workflow now performs the same work as the source (both engines, the SDRF tolerances, the
`psm_feature_clean` union in the source's own container, the same Percolator settings, the
same FDR cutoffs). The residual difference comes from the **container builds the Tool Shed
wrappers pin**: a newer OpenMS that drops four Comet metavalues the rescoring registry is
keyed on (30 vs 34 features, missing instead of worst-case imputed on the Sage-only PSMs) and
an older Comet binary (97 of 200 shared candidates scored differently).

Closing the gap would require either

- a galaxyp wrapper built against a bioconda OpenMS whose Comet still emits those metavalues,
  or
- user-defined tools over `ghcr.io/bigbio/openms-tools-thirdparty:2026.07.02` for the search
  and rescoring steps,

both of which trade the published-wrapper policy (and the reproducibility it buys) for a
numeric match on 8 borderline PSMs of a 6-run pilot. This workflow therefore documents the
difference instead; see `README.md` ("Testing" and "Tool sources"), `interaction-log.md` §11–§13
and the ledger discoveries `wrapper-containers-differ-from-source-image`,
`sage-version-and-batching-difference` and `percolator-accepts-idparquet-but-wrapper-lacks-it`.

## How the comparison was run

The singularity shim's sandbox tree (`/cache/pi-home/apptainer/sboxes`) loses files minutes
after a build completes — a sandbox that reported 20,785 files ended up with ~9k–19k, missing
`/opt/OpenMS/bin/CometAdapter` and `SageAdapter`, and the quantms-rescoring sandbox lost
python's `encodings` directory. Every measurement above therefore comes from sandboxes built
directly into a scratch directory, where they stayed complete:

```bash
# source image (OpenMS 3.6.0-pre-HEAD, Comet 2025.01)
apptainer --config /cache/pi-home/apptainer/custom.conf build --sandbox \
  /cache/pi-home/scratch/tp_sb docker://ghcr.io/bigbio/openms-tools-thirdparty:2026.07.02
# 19,111 files, 156 binaries in /opt/OpenMS/bin — stable

# rescoring container (quantms-rescoring 0.0.24)
apptainer --config /cache/pi-home/apptainer/custom.conf build --sandbox \
  /cache/pi-home/scratch/qres_sb docker://ghcr.io/bigbio/quantms-rescoring:0.0.24
```

Representative commands (both images, same flags, results in the tables above):

```bash
# Comet, source flags — compare psm_metavalues and MS:1002252 between the two images
CometAdapter -in BSA3_F2.mzML -out comet.idparquet -threads 1 -database db.fasta \
  -instrument high_res -missed_cleavages 2 -min_peptide_length 6 -max_peptide_length 40 \
  -num_hits 1 -num_enzyme_termini fully -enzyme Trypsin -isotope_error 0/1 \
  -precursor_charge 2:4 -fixed_modifications 'Carbamidomethyl (C)' \
  -variable_modifications 'Oxidation (M)' -max_variable_mods_in_peptide 3 \
  -precursor_mass_tolerance 5 -precursor_error_units ppm \
  -fragment_mass_tolerance 0.03 -fragment_bin_offset 0.0 -minimum_peaks 10 \
  -clip_nterm_methionine true -PeptideIndexing:IL_equivalent \
  -PeptideIndexing:unmatched_action warn -debug 0 -force

# union (quantms-rescoring container)
rescoring psm_feature_clean --idparquet comet.idparquet --idparquet sage.idparquet \
  --mzml BSA3_F2.mzML --output clean.idparquet

# rescoring (note: -post_processing_tdc and -best_per_spectrum_only are flags in this build)
PercolatorAdapter -in clean.idparquet -out perc.idXML -out_type idXML -threads 1 \
  -subset_max_train 300000 -decoy_pattern rev -post_processing_tdc -score_type pep \
  -score:fdr 0.1 -best_per_spectrum_only
```

The Galaxy side is reproducible from history `e01ab6a2899dc8b0` (invocation
`96990fedc6fbbfff`). The per-step bundles quoted above were read from that run's
`job_working_directory/000/{845,851,857,869}` (Comet, Sage, union and Percolator for
`BSA3_F2`); it is scratch space, so a later Galaxy cleanup removed it — the numbers are
reproducible, the files are not permanent.

Both scratch sandboxes used for this pass were also temporary: they live under
`/cache/pi-home/scratch`, which the host cleaned after the run. Re-running the experiment
means rebuilding them with the two `apptainer build --sandbox` commands above.

## Related

- `interaction-log.md` §11 — the parity audit that named the union as the structural gap
- `interaction-log.md` §12 — building the two-engine union chain (0.4)
- `interaction-log.md` §13 — this root-cause pass
- `open-requirements.ledger.yml` — discoveries `wrapper-containers-differ-from-source-image`,
  `sboxes-tree-loses-files`, `sage-version-and-batching-difference`,
  `percolator-accepts-idparquet-but-wrapper-lacks-it`; decision
  `document-container-provenance-as-the-residual-cause`
