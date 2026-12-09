"""Fetch the public sources again and rewrite knowledge/sources/*.json. Run from platform/:

    python -m kcd.sources.refresh

Then review the diff (new ingredients, brand names, label sentences) like any change to the Knowledge Model.
"""

from __future__ import annotations

import json
import sys

from kcd.knowledge.km import SOURCES_DIR
from kcd.sources.openfda import fetch_labels
from kcd.sources.rxnorm import fetch_nsaids


def write(name: str, data: dict) -> None:
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    (SOURCES_DIR / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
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
    print(f"written to {SOURCES_DIR}: review the diff before committing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
