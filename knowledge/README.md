# Knowledge Model data

Owner: Diana (Person 4). Language-neutral, reviewable data that the seats read; no code here.

| File | What | Read by |
|---|---|---|
| `rules.json` | Citations, drug classes, CKD stages (KDIGO), drug–disease conflict rules | `platform/kcd/knowledge/km.py` (Renal Guardian, Safety Verifier) |
| `variant_rules.json` | Variant relevance rules (ACMG context, APOL1 allele counting) | `platform/kcd/genomics/rules.py` (Genomics Interpreter) |

`rules.json` is also used by the Node stage demo, which keeps its own copy at
`demo/kidney-care-desk/backend/knowledge/rules.json`. A test (`platform/tests/test_knowledge.py`) fails if the two
copies differ, and checks that every citation used by `variant_rules.json` exists in `rules.json`, so the Safety
Verifier's "every citation exists in the Knowledge Model" check passes for genomic context.

Both files are **drafts**: `reviewed_by` is empty and every rule must be reviewed by a clinician (and the variant
rules by a geneticist) before any real use.

## Public sources (`sources/`)

Generated from free public APIs by `python -m kcd.sources.refresh` (run from `platform/`), then reviewed like any
other change here. The seats never call these APIs while they work, so nothing a patient writes leaves the desk.
They only add to `rules.json`: more names for the NSAID class, label citations, ClinVar's view of variants and
PubMed links. Delete the folder and the Knowledge Model behaves exactly as before.

| File | Source | What it adds |
|---|---|---|
| `sources/rxnorm_nsaids.json` | RxNorm / RxClass (US National Library of Medicine) | The NSAID ingredients of ATC class M01A and their US brand names, so "Advil", "celecoxib" or "Celebrex" count as NSAIDs. Not-NSAIDs in M01A (glucosamine, chondroitin...) and risky brand names are listed separately, for review. |
| `sources/openfda_labels.json` | openFDA drug labels (US FDA) | The kidney warnings of each NSAID's US label. A drug-disease conflict for that drug cites its label, and the Safety Verifier accepts it because the citation exists here. |
| `sources/clinvar_variants.json.gz`, `sources/clinvar_summary.json` | ClinVar (NCBI) | Every classified germline record of the genes in `variant_rules.json` (plus PBRM1, TP53), kept locally so a patient's variant is never sent out. The Genomics Interpreter shows ClinVar's classification and review level next to the laboratory's (never instead of it), and asks for a geneticist when they disagree or when the rsID belongs to another change. The `.gz` is generated data; review `clinvar_summary.json` (records per gene). |
| `sources/pubmed_citations.json` | PubMed (NCBI ECitMatch) | The PubMed id of each journal article cited here, matched on journal, year, volume and first page. Matched citations link to PubMed on the Clinical Board; guideline websites and labels are listed as not journal articles. |

To review: RxNorm also lists veterinary brands (Metacam, Equizone) and eye or skin products (Acular, Pennsaid);
they are kept, which errs on the side of a warning. All files are drafts (`reviewed_by` is empty); check that each
PubMed title is the article meant.
