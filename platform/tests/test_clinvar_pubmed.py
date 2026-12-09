"""ClinVar next to the laboratory's classification, and PubMed ids for the Knowledge Model's citations.

No network: the lookup runs on canned records and on the committed local ClinVar copy; the PubMed matcher runs on
canned E-utilities answers.
"""

from __future__ import annotations

from copy import deepcopy

import pytest

from kcd.genomics.clinvar import ClinVarIndex
from kcd.knowledge import KnowledgeModel
from kcd.sources import pubmed

ROWS = [
    {"id": "1", "gene": "VHL", "rsid": "rs1", "hgvs_c": "c.10A>G", "classification": "Pathogenic",
     "review_status": "reviewed by expert panel", "last_evaluated": "2025-01-01"},
    {"id": "2", "gene": "VHL", "rsid": "rs2", "hgvs_c": "c.20C>T", "classification": "Benign",
     "review_status": "criteria provided, single submitter", "last_evaluated": "2024-01-01"},
    {"id": "3", "gene": "FH", "rsid": "rs3", "hgvs_c": "c.30G>A", "classification": "Pathogenic",
     "review_status": "criteria provided, single submitter", "last_evaluated": None},
    {"id": "4", "gene": "FH", "rsid": "rs3", "hgvs_c": "c.30G>A", "classification": "Likely benign",
     "review_status": "criteria provided, single submitter", "last_evaluated": None},
]
CITE = "ClinVar, NCBI (test copy)"


@pytest.fixture
def index() -> ClinVarIndex:
    return ClinVarIndex(ROWS, CITE, {"VHL", "FH", "TP53"})


def finding(gene: str, variant_id: str, hgvs: str, normalized: str = "pathogenic") -> dict:
    return {"gene": gene, "variant_id": variant_id, "hgvs": hgvs, "lab_classification": normalized.title(),
            "classification_normalized": normalized, "summary": "Rule summary.", "citations": ["[16] ACMG"]}


def annotate(index: ClinVarIndex, *findings: dict) -> dict:
    return index.annotate({"findings": [deepcopy(f) for f in findings], "needs_geneticist_review": False})


def test_agreement_is_shown_with_its_review_level(index: ClinVarIndex) -> None:
    data = annotate(index, finding("VHL", "rs1", "c.10A>G (p.Lys4Arg)"))
    f = data["findings"][0]
    assert f["clinvar"]["status"] == "matched" and f["clinvar"]["stars"] == 3 and not f["clinvar"]["differs"]
    assert f["summary"] == "Rule summary. ClinVar: Pathogenic (3 stars)."
    assert f["citations"] == ["[16] ACMG", CITE] and f["lab_classification"] == "Pathogenic"  # never changed
    assert data["needs_geneticist_review"] is False


def test_disagreement_goes_to_the_geneticist(index: ClinVarIndex) -> None:
    data = annotate(index, finding("VHL", "rs2", "c.20C>T", normalized="pathogenic"))
    f = data["findings"][0]
    assert f["clinvar"]["differs"] is True and "differs from the laboratory" in f["summary"]
    assert f["lab_classification"] == "Pathogenic" and data["needs_geneticist_review"] is True


def test_an_rsid_that_points_to_another_change_is_flagged_not_borrowed(index: ClinVarIndex) -> None:
    data = annotate(index, finding("VHL", "rs1", "c.99T>C"))
    f = data["findings"][0]
    assert f["clinvar"] == {"status": "rsid points to another change", "clinvar_changes": ["c.10A>G"],
                            "differs": True}
    assert "check the variant notation" in f["summary"] and CITE not in f["citations"]


@pytest.mark.parametrize("gene, rsid, hgvs, status", [
    ("VHL", "rs9", "c.55A>T", "not in ClinVar"),
    ("BRCA2", "rs1", "c.10A>G", "gene not kept locally"),
    ("FH", "rs3", "c.30G>A", "several ClinVar records disagree"),
])
def test_other_outcomes_are_said_plainly(index: ClinVarIndex, gene: str, rsid: str, hgvs: str, status: str) -> None:
    assert annotate(index, finding(gene, rsid, hgvs))["findings"][0]["clinvar"]["status"] == status


def test_rsid_alone_is_used_only_without_a_change(index: ClinVarIndex) -> None:
    assert annotate(index, finding("VHL", "rs1", ""))["findings"][0]["clinvar"]["status"] == "matched"


def test_the_committed_copy_knows_the_test_panels_variants() -> None:
    index = ClinVarIndex.load()
    assert index is not None and {"VHL", "TP53", "FH", "BAP1"} <= index.genes
    assert index.lookup("TP53", "rs28934578", "c.524G>A (p.Arg175His)")["classification"] == "Pathogenic"
    # Sofia's synthetic VHL variant: its rsID is a different change in ClinVar
    assert index.lookup("VHL", "rs5030827", "c.499C>T (p.Arg167Trp)")["status"] == "rsid points to another change"


def test_the_clinvar_citation_exists_in_the_knowledge_model() -> None:
    km, index = KnowledgeModel.load(), ClinVarIndex.load()
    assert index is not None and km.has_citation(index.citation)


# ---------------------------------------------------------------------- PubMed
@pytest.mark.parametrize("text, parsed", [
    ("[3] AGS Beers Criteria 2023 update, J Am Geriatr Soc 2023;71:2052-2081",
     {"journal": "J Am Geriatr Soc", "year": "2023", "volume": "71", "page": "2052"}),
    ("[14] KDIGO 2024 CKD Guideline, Kidney Int 2024;105(4S):S117-S314",
     {"journal": "Kidney Int", "year": "2024", "volume": "105", "page": "S117"}),
    ("[15] EAU Guidelines on Renal Cell Carcinoma (current edition)", None),
])
def test_journal_references_are_parsed(text: str, parsed: dict | None) -> None:
    assert pubmed.parse(text) == parsed


def test_match_uses_ecitmatch_then_confirms_with_esummary(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = {"BEERS": "J Am Geriatr Soc|2023|71|2052||BEERS|37139824", "MISSING": "X|2020|1|1||MISSING|NOT_FOUND"}
    monkeypatch.setattr(pubmed, "eutils_text", lambda path, **p: answers[p["bdata"].split("|")[5]])
    monkeypatch.setattr(pubmed, "eutils", lambda path, **p: {"result": {"37139824": {
        "title": "AGS Beers Criteria", "source": "J Am Geriatr Soc", "pubdate": "2023 Jul",
        "articleids": [{"idtype": "doi", "value": "10.1111/jgs.18372"}]}}})
    out = pubmed.match({"BEERS": "[3] Beers, J Am Geriatr Soc 2023;71:2052-2081",
                        "MISSING": "Something, Xyz J 2020;1:1-2", "SITE": "A website"})
    assert out["references"]["BEERS"]["pmid"] == "37139824" and out["references"]["BEERS"]["doi"] == "10.1111/jgs.18372"
    assert out["references"]["MISSING"]["status"] == "not found" and out["not_journal_articles"] == ["SITE"]


def test_matched_citations_link_to_pubmed() -> None:
    links = KnowledgeModel.load().links()
    km = KnowledgeModel.load()
    assert links[km.citations["KDIGO2024"]] == "https://pubmed.ncbi.nlm.nih.gov/38490803/"
    assert km.citations["EAU_RCC"] not in links  # a guideline website, not a journal article
