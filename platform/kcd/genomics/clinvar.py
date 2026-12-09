"""ClinVar's view of each finding, looked up in the local copy (knowledge/sources/clinvar_variants.json.gz).

Nothing is sent out: the copy is fetched ahead of time by `python -m kcd.sources.refresh clinvar`. ClinVar is shown
next to the laboratory's classification and never replaces it (refusal reclassify_variants):

- matched: ClinVar's classification and review level are added to the finding;
- ClinVar disagrees with the laboratory (pathogenic vs benign, or uncertain, or ClinVar's submitters conflict):
  the finding says so and the panel needs a geneticist's review;
- the rsID points to a different change in ClinVar: the variant's notation must be checked, nothing is borrowed
  from the other variant;
- not in ClinVar (or not in the genes kept locally): said plainly.

A match needs the same gene and the same c. change; the rsID is used alone only when the panel gives no change.
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Any

from kcd.knowledge.km import SOURCES_DIR

RECORDS = SOURCES_DIR / "clinvar_variants.json.gz"
SUMMARY = SOURCES_DIR / "clinvar_summary.json"
STARS = {"practice guideline": 4, "reviewed by expert panel": 3,
         "criteria provided, multiple submitters, no conflicts": 2,
         "criteria provided, single submitter": 1, "criteria provided, conflicting classifications": 1}
LAB_GROUP = {"pathogenic": "pathogenic", "likely_pathogenic": "pathogenic", "benign": "benign",
             "likely_benign": "benign", "vus": "uncertain"}
HGVS_C = re.compile(r"(c\.[^\s(]+)")


def clinvar_group(classification: str) -> str | None:
    t = classification.lower()
    if "conflicting" in t:
        return "conflicting"
    if "pathogenic" in t and "benign" not in t:
        return "pathogenic"
    if "benign" in t and "pathogenic" not in t:
        return "benign"
    if "uncertain" in t:
        return "uncertain"
    return None  # risk factor, drug response...: not on the pathogenic-benign scale


class ClinVarIndex:
    def __init__(self, rows: list[dict[str, Any]], citation: str, genes: set[str]):
        self.citation, self.genes = citation, genes
        self.by_change: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.by_rsid: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            if r["hgvs_c"]:
                self.by_change.setdefault((r["gene"], r["hgvs_c"]), []).append(r)
            if r["rsid"]:
                self.by_rsid.setdefault(r["rsid"], []).append(r)

    @classmethod
    def load(cls, records: Path = RECORDS, summary: Path = SUMMARY) -> ClinVarIndex | None:
        """None when the local copy is missing: findings then say nothing about ClinVar."""
        if not records.is_file() or not summary.is_file():
            return None
        meta = json.loads(summary.read_text(encoding="utf-8"))
        with gzip.open(records, "rt", encoding="utf-8") as f:
            return cls(json.load(f), meta["meta"]["citation"], set(meta["records_per_gene"]))

    def lookup(self, gene: str, variant_id: str, hgvs: str) -> dict[str, Any]:
        if gene not in self.genes:
            return {"status": "gene not kept locally"}
        m = HGVS_C.search(hgvs or "")
        change = m.group(1) if m else None
        rows = self.by_change.get((gene, change), []) if change else []
        rs_rows = [r for r in self.by_rsid.get(variant_id or "", []) if r["gene"] == gene]
        if change and not rows and rs_rows:
            return {"status": "rsid points to another change",
                    "clinvar_changes": sorted({r["hgvs_c"] for r in rs_rows if r["hgvs_c"]})}
        if not change:
            rows = rs_rows
        if not rows:
            return {"status": "not in ClinVar"}
        if len({r["classification"] for r in rows}) > 1:
            return {"status": "several ClinVar records disagree", "records": [r["id"] for r in rows]}
        r = rows[0]
        return {"status": "matched", "classification": r["classification"], "review_status": r["review_status"],
                "stars": STARS.get(r["review_status"], 0), "last_evaluated": r["last_evaluated"],
                "variation_id": r["id"], "url": f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{r['id']}/"}

    def annotate(self, data: dict[str, Any]) -> dict[str, Any]:
        """Add ClinVar's view to each finding of km.interpret_variant's output (in place, and returned)."""
        for f in data.get("findings", []):
            cv = self.lookup(f["gene"], f.get("variant_id", ""), f.get("hgvs", ""))
            note = None
            if cv["status"] == "matched":
                lab, other = LAB_GROUP.get(f.get("classification_normalized", "")), clinvar_group(cv["classification"])
                cv["differs"] = bool(lab and other and lab != other)
                stars = f"{cv['stars']} star{'s' if cv['stars'] != 1 else ''}"
                note = (f"ClinVar: {cv['classification']} ({stars})"
                        + (", which differs from the laboratory: geneticist review." if cv["differs"] else "."))
                f["citations"] = [*f.get("citations", []), self.citation]
            elif cv["status"] == "rsid points to another change":
                cv["differs"] = True
                note = (f"ClinVar lists this rsID as {', '.join(cv['clinvar_changes'][:3])}, not {f.get('hgvs')}: "
                        "check the variant notation.")
            elif cv["status"] == "several ClinVar records disagree":
                cv["differs"] = True
                note = "ClinVar has several records for this variant that disagree: geneticist review."
            f["clinvar"] = cv
            if note:
                f["summary"] = f"{f['summary']} {note}"
            if cv.get("differs"):
                data["needs_geneticist_review"] = True
        return data
