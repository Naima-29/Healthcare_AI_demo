"""New synthetic patients, added from the browser: checked input, a FHIR record, and what the screens show.

The desk has no login and runs on this computer only, so these are made-up patients for demos and testing. Each
one gets a FHIR bundle in the desk's working folder (the same format as Marco's), so every seat reads them like any
other patient: the Companion, the Renal Guardian, the Case Briefer. They have no CT and no DNA panel unless one is
added later (a CT can be uploaded through /api/pacs/upload).
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NEUTRAL_FEATURES = {"au": {"AU4": 0, "AU6": 0, "AU9": 0, "AU43": 0},
                    "voice": {"tremor": 0.05, "pitch_var": 0.1, "rate_dev": 0}}
DEFAULT_SCRIPT = {
    "en": ["Hello, I have had some pain in my side for a few days.", "The pain is about 4 out of 10."],
    "it": ["Buongiorno, da qualche giorno ho un dolore al fianco.", "Il dolore è circa 4 su 10."],
}
DEFAULT_IBUPROFEN = {"en": "For the pain I take ibuprofen 400 sometimes.",
                     "it": "Per il dolore a volte prendo ibuprofene 400."}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Lab(_Strict):
    date: date
    egfr: float = Field(gt=0, le=150, description="mL/min/1.73m2")
    creatinine: float | None = Field(default=None, gt=0, le=20, description="mg/dL")


class HomeBP(_Strict):
    sbp: int = Field(ge=60, le=260)
    dbp: int = Field(ge=30, le=160)


class NewPatient(_Strict):
    name: str = Field(min_length=2, max_length=60)
    birth_date: date
    sex: Literal["female", "male", "other"]
    language: Literal["en", "it"] = "en"
    headline: str | None = Field(default=None, max_length=80)
    conditions: list[str] = Field(default_factory=list, max_length=12)
    medications: list[str] = Field(default_factory=list, max_length=15)
    egfr_history: list[Lab] = Field(default_factory=list, max_length=12, description="from the record")
    home_bp: HomeBP | None = None
    recent_lab: Lab | None = Field(default=None, description="what the patient's lab photo will show")
    script: list[str] = Field(default_factory=list, max_length=6, description="what the patient writes in step 1")

    @field_validator("conditions", "medications", "script")
    @classmethod
    def _short_lines(cls, v: list[str]) -> list[str]:
        v = [x.strip() for x in v if x and x.strip()]
        if any(len(x) > 300 for x in v):
            raise ValueError("each line must be at most 300 characters")
        return v

    @model_validator(mode="after")
    def _dates(self) -> NewPatient:
        today = date.today()
        if not date(1900, 1, 1) <= self.birth_date <= today:
            raise ValueError("birth_date must be between 1900 and today")
        labs = [*self.egfr_history, *([self.recent_lab] if self.recent_lab else [])]
        if any(lab.date > today or lab.date < self.birth_date for lab in labs):
            raise ValueError("lab dates must be between the birth date and today")
        return self


def new_id(name: str) -> str:
    slug = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")[:20] or "patient"
    return f"{slug}-{uuid.uuid4().hex[:6]}"


def initials(name: str) -> str:
    return "".join(w[0] for w in name.split()[:2]).upper() or "?"


def age(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def fhir_bundle(pid: str, p: NewPatient) -> dict[str, Any]:
    """A FHIR R4 collection bundle in the shape kcd.fhir.FolderFhir reads (as Marco's fixture)."""
    given, _, family = p.name.partition(" ")
    ref = {"reference": f"Patient/{pid}"}
    entries: list[dict[str, Any]] = [{"resourceType": "Patient", "id": pid,
                                      "name": [{"given": [given], "family": family}], "gender": p.sex,
                                      "birthDate": p.birth_date.isoformat(),
                                      "communication": [{"language": {"coding": [
                                          {"system": "urn:ietf:bcp:47", "code": p.language}]}, "preferred": True}],
                                      "meta": {"tag": [{"code": "synthetic", "display": "added from the desk"}]}}]
    entries += [{"resourceType": "Condition", "id": f"c{i}", "subject": ref, "code": {"text": text,
                 "coding": [{"display": text}]}} for i, text in enumerate(p.conditions, 1)]
    entries += [{"resourceType": "MedicationStatement", "id": f"m{i}", "subject": ref, "status": "active",
                 "medicationCodeableConcept": {"text": text}} for i, text in enumerate(p.medications, 1)]
    for i, lab in enumerate(p.egfr_history, 1):
        entries.append({"resourceType": "Observation", "id": f"egfr{i}", "status": "final", "subject": ref,
                        "code": {"text": "eGFR"}, "effectiveDateTime": lab.date.isoformat(),
                        "valueQuantity": {"value": lab.egfr, "unit": "mL/min/1.73m2"}})
        if lab.creatinine is not None:
            entries.append({"resourceType": "Observation", "id": f"crea{i}", "status": "final", "subject": ref,
                            "code": {"text": "Creatinine"}, "effectiveDateTime": lab.date.isoformat(),
                            "valueQuantity": {"value": lab.creatinine, "unit": "mg/dL"}})
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": r} for r in entries]}


def display(p: NewPatient) -> dict[str, Any]:
    """What the screens and the golden path use (the same fields as Marco's and Sofia's)."""
    return {"name": p.name, "initials": initials(p.name), "born": p.birth_date.isoformat(), "sex": p.sex,
            "headline": p.headline or (", ".join(p.conditions[:2]) or "Added from the desk"),
            "story": "Added from the desk (synthetic).", "script": p.script or DEFAULT_SCRIPT[p.language],
            "ibuprofen": DEFAULT_IBUPROFEN[p.language], "features": NEUTRAL_FEATURES, "study": None,
            "added": datetime.now().isoformat(timespec="seconds")}


def lab_photo(p: NewPatient) -> list[dict[str, Any]]:
    if p.recent_lab is None:
        return []
    lab = p.recent_lab
    return [{"id": "photo", "label": "Lab report photo", "data": {
        "egfr": lab.egfr, "creatinine": lab.creatinine, "date": lab.date.isoformat(),
        "source": "patient photo (synthetic)"}}]
