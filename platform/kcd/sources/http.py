"""A small GET for the refresh scripts: a timeout, a couple of retries, and a generic client name."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "kcd-knowledge-refresh/0.1"  # no contact details: the request carries nothing about anyone


class SourceError(RuntimeError):
    pass


def get_text(base: str, path: str, params: dict[str, Any] | None = None, *, timeout: float = 20,
             retries: int = 2, not_found_ok: bool = False) -> str | None:
    query = urllib.parse.urlencode(params, safe=':+"') if params else ""
    url = f"{base}{path}" + (f"?{query}" if query else "")
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404 and not_found_ok:
                return None
            if e.code < 500 and e.code != 429 or attempt == retries:
                raise SourceError(f"{url}: HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == retries:
                raise SourceError(f"{url}: {e}") from e
        time.sleep(1.5 * (attempt + 1))
    raise SourceError(url)  # not reached


def get_json(base: str, path: str, params: dict[str, Any] | None = None, *, timeout: float = 20,
             retries: int = 2, not_found_ok: bool = False) -> dict[str, Any] | None:
    text = get_text(base, path, params, timeout=timeout, retries=retries, not_found_ok=not_found_ok)
    return None if text is None else json.loads(text)
