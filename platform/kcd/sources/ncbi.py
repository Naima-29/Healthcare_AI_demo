"""NCBI E-utilities (ClinVar, PubMed): the shared request settings.

NCBI asks clients to name themselves with `tool` (and optionally an email). Only the tool name is sent: the requests
carry no contact details and nothing about any patient. Without an API key NCBI allows 3 requests a second, so the
calls are spaced; set NCBI_API_KEY to go faster.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from kcd.sources.http import get_text

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "kcd-knowledge-refresh"
_last = [0.0]


def eutils_text(path: str, **params: Any) -> str:
    key = os.environ.get("NCBI_API_KEY")
    wait = _last[0] + (0.11 if key else 0.35) - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()
    params = {**params, "tool": TOOL, **({"api_key": key} if key else {})}
    return get_text(EUTILS, path, params, timeout=60) or ""


def eutils(path: str, **params: Any) -> dict[str, Any]:
    return json.loads(eutils_text(path, retmode="json", **params) or "{}")
