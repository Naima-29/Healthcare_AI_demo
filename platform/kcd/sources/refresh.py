"""Fetch the public sources again and rewrite knowledge/sources/. Run from platform/:

    python -m kcd.sources.refresh              # everything (ClinVar takes a few minutes)
    python -m kcd.sources.refresh drugs        # RxNorm + openFDA only
    python -m kcd.sources.refresh clinvar
    python -m kcd.sources.refresh pubmed

Then review the diff (new ingredients, brand names, label sentences, record counts, matched titles) like any change
to the Knowledge Model.
"""

from __future__ import annotations

import argparse
import json
import sys

from kcd.knowledge.km import KNOWLEDGE_DIR, SOURCES_DIR
from kcd.sources import clinvar, pubmed
from kcd.sources.openfda import fetch_labels
from kcd.sources.rxnorm import fetch_nsaids


def write(name: str, data: dict) -> None:
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    (SOURCES_DIR / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_knowledge(name: str) -> dict:
    return json.loads((KNOWLEDGE_DIR / name).read_text(encoding="utf-8"))


def drugs() -> None:
    print("RxNorm: NSAID ingredients and brand names ...", flush=True)
    nsaids = fetch_nsaids()
    write("rxnorm_nsaids.json", nsaids)
    names = [i["name"] for i in nsaids["ingredients"]]
    print(f"  {len(names)} ingredients, {sum(len(i['brands']) for i in nsaids['ingredients'])} brand names "
          f"({sum(len(i['brands_for_review']) for i in nsaids['ingredients'])} left for review)", flush=True)
    print("openFDA: kidney warnings in the labels ...", flush=True)
    labels = fetch_labels(names)
    write("openfda_labels.json", labels)
    print(f"  {len(labels['labels'])} labels with a kidney warning, none found for "
          f"{len(labels['no_kidney_warning_found'])}", flush=True)


def clinvar_records() -> None:
    genes = clinvar.genes_to_fetch(read_knowledge("variant_rules.json"))
    print(f"ClinVar: classified records for {', '.join(genes)} ...", flush=True)
    rows, summary = clinvar.fetch(genes, log=lambda line: print(line, flush=True))
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    clinvar.write(rows, SOURCES_DIR / "clinvar_variants.json.gz")
    write("clinvar_summary.json", summary)
    print(f"  {summary['total']} records", flush=True)


def pubmed_ids() -> None:
    citations = {**read_knowledge("rules.json")["citations"], **read_knowledge("variant_rules.json")["citations"]}
    print(f"PubMed: matching {len(citations)} citations ...", flush=True)
    out = pubmed.match(citations)
    write("pubmed_citations.json", out)
    found = [k for k, r in out["references"].items() if r["pmid"]]
    print(f"  found {len(found)}, not found {len(out['references']) - len(found)}, "
          f"not journal articles {len(out['not_journal_articles'])}", flush=True)


STEPS = {"drugs": drugs, "clinvar": clinvar_records, "pubmed": pubmed_ids}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kcd.sources.refresh")
    ap.add_argument("only", nargs="*", choices=[*STEPS, []], help="refresh only these (default: all)")
    for name in ap.parse_args(argv).only or STEPS:
        STEPS[name]()
    print(f"written to {SOURCES_DIR}: review the diff before committing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
