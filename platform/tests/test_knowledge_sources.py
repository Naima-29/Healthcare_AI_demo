"""The public sources behind the Knowledge Model (RxNorm, openFDA): what they add, and the code that fetches them.

No network here: the fetch code runs on canned answers, and the Knowledge Model reads the committed files in
knowledge/sources/.
"""

from __future__ import annotations

import pytest

from kcd.knowledge import KnowledgeModel
from kcd.sources import openfda, rxnorm


@pytest.fixture(scope="module")
def km() -> KnowledgeModel:
    return KnowledgeModel.load()


@pytest.fixture(scope="module")
def km_rules_only() -> KnowledgeModel:
    return KnowledgeModel.load(sources_dir=None)


# ---------------------------------------------------------------------- what the Knowledge Model gains
@pytest.mark.parametrize("text, drug", [
    ("I take Advil for the pain", "advil"),             # US brand, from RxNorm
    ("my doctor gave me celecoxib", "celecoxib"),       # ingredient, from ATC M01A
    ("Celebrex twice a day", "celebrex"),
    ("meloxicam 15 mg", "meloxicam"),
    ("prendo ibuprofene 600", "ibuprofene"),            # Diana's Italian names still work
    ("un Brufen stasera", "brufen"),
])
def test_more_nsaids_are_recognised(km: KnowledgeModel, text: str, drug: str) -> None:
    assert km.classify_drug(text) == {"drug": drug, "class": "NSAID"}


@pytest.mark.parametrize("text", [
    "I take glucosamine for my joints",   # in ATC M01A, but not an NSAID: left out
    "I feel a bit better today",
    "Ibu said hello",                      # a brand name held back for review (too short)
    "I took paracetamol",                  # the other class, unchanged
])
def test_no_false_nsaid(km: KnowledgeModel, text: str) -> None:
    found = km.classify_drug(text)
    assert found is None or found["class"] != "NSAID"


def test_without_the_sources_nothing_changes(km_rules_only: KnowledgeModel) -> None:
    assert km_rules_only.classify_drug("I take Advil") is None
    assert km_rules_only.classify_drug("ibuprofene 600") == {"drug": "ibuprofene", "class": "NSAID"}


def _ibuprofen_conflict(km: KnowledgeModel, drug: str | None) -> dict:
    return km.check_conflicts(drug_class="NSAID", drug=drug, egfr=49, sbp=150, conditions=["hypertension"])[0]


@pytest.mark.parametrize("drug", ["advil", "ibuprofen", "ibuprofene", "Motrin"])
def test_a_conflict_cites_the_fda_label_of_that_drug(km: KnowledgeModel, drug: str) -> None:
    cites = _ibuprofen_conflict(km, drug)["citations"]
    label = next(c for c in cites if c.startswith("US FDA label, Ibuprofen"))
    assert km.has_citation(label)  # what the Safety Verifier checks: the citation exists in the Knowledge Model
    assert cites[:2] == [km.citations["KDIGO2024"], km.citations["BEERS2023"]]  # rules.json's own come first


@pytest.mark.parametrize("drug", [None, "brufen", "aceclofenac"])  # unknown, no US brand, no US label
def test_no_label_citation_when_there_is_no_label(km: KnowledgeModel, drug: str | None) -> None:
    assert not any(c.startswith("US FDA label") for c in _ibuprofen_conflict(km, drug)["citations"])


def test_label_citations_never_replace_rules_json(km: KnowledgeModel) -> None:
    rules = KnowledgeModel.load(sources_dir=None)
    assert all(km.citations[k] == v for k, v in rules.citations.items())
    assert all(k.startswith("FDA_LABEL_") or k == "CLINVAR" for k in set(km.citations) - set(rules.citations))


# ---------------------------------------------------------------------- the fetch code, on canned answers
@pytest.mark.parametrize("name, ok", [
    ("Advil", True), ("Celebrex", True), ("Ibu", False), ("Samson 8", False), ("Aleve Arthritis Pain", False),
])
def test_brand_names_that_could_match_ordinary_text_are_held_back(name: str, ok: bool) -> None:
    assert rxnorm.brand_is_safe(name)[0] is ok


def test_fetch_nsaids_leaves_out_what_is_not_an_nsaid(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = {
        "/rxclass/classMembers.json": {"drugMemberGroup": {"drugMember": [
            {"minConcept": {"name": "Ibuprofen", "rxcui": "5640"}},
            {"minConcept": {"name": "glucosamine", "rxcui": "4845"}}]}},
        "/rxcui/5640/related.json": {"relatedGroup": {"conceptGroup": [
            {"conceptProperties": [{"name": "Advil"}, {"name": "Ibu"}]}]}},
        "/version.json": {"version": "test"},
    }
    monkeypatch.setattr(rxnorm, "get_json", lambda base, path, params=None, **kw: answers[path])
    out = rxnorm.fetch_nsaids()
    assert [i["name"] for i in out["ingredients"]] == ["ibuprofen"]
    assert out["ingredients"][0]["brands"] == ["Advil"]
    assert out["ingredients"][0]["brands_for_review"][0]["name"] == "Ibu"
    assert out["left_out"][0]["name"] == "glucosamine" and out["meta"]["status"] == "draft"


LABEL = {
    "set_id": "abc-123", "effective_time": "20261204",
    "openfda": {"brand_name": ["Ibuprofen"], "product_type": ["HUMAN PRESCRIPTION DRUG"]},
    "warnings": ["Renal Effects ( 5.6 ) Long-term administration of NSAIDs has resulted in renal papillary necrosis. "
                 "Take with food. Avoid use in women at 30 weeks gestation due to fetal renal dysfunction. "
                 "Patients with impaired kidney function are at greatest risk."],
}


def test_label_entry_keeps_the_patients_kidney_warnings_only() -> None:
    entry = openfda.label_entry("ibuprofen", LABEL)
    assert entry["key"] == "FDA_LABEL_IBUPROFEN" and entry["effective"] == "2026-12-04"
    assert entry["citation"] == ("US FDA label, Ibuprofen (prescription), set id abc-123, effective 2026-12-04 "
                                 "(openFDA)")
    assert entry["kidney_warning"] == [
        "Renal Effects Long-term administration of NSAIDs has resulted in renal papillary necrosis.",
        "Patients with impaired kidney function are at greatest risk."]


def test_a_label_without_a_kidney_warning_gives_no_entry() -> None:
    assert openfda.label_entry("x", {**LABEL, "warnings": ["Take with food."]}) is None
