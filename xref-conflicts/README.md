# xref-conflicts

Finds mapping disagreements between disease ontologies.

MONDO says which external IDs (OMIM, Orphanet, MeSH, UMLS, NCIT, ...) and which Disease Ontology (DOID) term each of its diseases is equivalent to. DOID carries its own cross-references to the same external IDs. When MONDO says disease *H* equals external ID *X* and DOID term *B1*, but DOID puts *X* only on a different term *B2*, one of the mappings is probably wrong.

## Use

```
curl -LO https://github.com/monarch-initiative/mondo/releases/latest/download/mondo.obo
curl -LO https://raw.githubusercontent.com/DiseaseOntology/HumanDiseaseOntology/main/src/ontology/doid.obo
python xref_conflicts.py --hub mondo.obo --other doid.obo --other-prefix DOID --out mondo_doid_conflicts.csv
```

Python 3.8+, no dependencies. Add `--prefixes Orphanet,OMIM` to limit the ID sources.

## Output

One row per conflict, with a `kind`:

| kind | meaning |
|---|---|
| `unrelated` | the two DOID terms are not parent and child: the best candidates for real errors |
| `granularity` | one DOID term is an ancestor of the other: usually a broader/narrower judgment call |
| `hub_points_to_obsolete_or_missing` | MONDO maps to a DOID term that is obsolete or gone |

These are candidates, not confirmed errors. Check each against the original source (omim.org, orpha.net, ...) before reporting it. A MONDO term that is equivalent to two DOID terms is not reported as a conflict when either one matches.

## Results, December 2026 releases

Distinct external IDs per source (`mondo_doid_conflicts.csv`):

| source | agree | unrelated | granularity | obsolete |
|---|---|---|---|---|
| EFO | 96 | 1 | 1 | 0 |
| ICD10CM | 1345 | 9 | 10 | 1 |
| MESH | 3098 | 14 | 32 | 0 |
| NCIT | 4055 | 15 | 25 | 2 |
| OMIM | 5237 | 6 | 7 | 0 |
| OMIMPS | 285 | 1 | 1 | 0 |
| Orphanet | 1909 | 10 | 24 | 1 |
| SCTID | 2230 | 16 | 22 | 1 |
| UMLS | 5582 | 26 | 37 | 2 |

Reported so far: [DiseaseOntology/HumanDiseaseOntology#1651](https://github.com/DiseaseOntology/HumanDiseaseOntology/issues/1651), [monarch-initiative/mondo#11071](https://github.com/monarch-initiative/mondo/issues/11071).

## Other ontologies

`--other` also accepts Orphanet's ORDO OWL file (`--other-prefix Orphanet`), using only Orphanet's exact ("E") mappings by default. Tested on ORDO 4.9 (download the English `.owl` from orphadata.com):

```
python xref_conflicts.py --hub mondo.obo --other ORDO_en_4.9.owl --other-prefix Orphanet --out mondo_ordo_conflicts.csv
```

MONDO (December 2026) vs ORDO 4.9, distinct external IDs (`mondo_ordo_conflicts.csv`):

| source | agree | unrelated | granularity |
|---|---|---|---|
| MESH | 2582 | 12 | 15 |
| OMIM | 3244 | 4 | 27 |
| UMLS | 6694 | 14 | 19 |

Orphanet data: Orphadata, CC BY 4.0.

The 31 `unrelated` rows were hand-checked against MeSH, OMIM titles and UMLS concepts (the last two read through NCBI MedGen) and Orphanet's mapping relations on the Orphadata API. The four OMIM IDs were then re-checked on omim.org itself (27 Dec 2026), which changed two labels. Result in `mondo_ordo_unrelated_checked.csv`, with a label, the side at fault and a note per row:

| label | rows |
|---|---|
| error, MONDO side | 7 |
| error, Orphanet side | 10 |
| error, both sides | 1 |
| judgment call (source concept lumps two diseases, or parent/child granularity) | 13 |

The `granularity` rows have not been hand-checked.
