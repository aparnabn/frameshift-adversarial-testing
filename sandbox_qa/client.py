"""Minimal HTTP adapter (standard library only) with evidence logging.

Every call is appended to a JSONL evidence file after redaction. Swap this class for your own
adapter if the target platform is not a plain JSON-over-HTTP API: the stages only rely on
ApiClient.call() and the Resp fields.
"""
from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .config import Target
from .redact import redact

KEPT_HEADERS = {"content-type", "retry-after", "x-request-id", "server", "via"}


def dig(obj: Any, path: str) -> Any:
    """Follow a dotted path ("details.status") through nested dicts; None if absent."""
    for part in path.split("."):
        if isinstance(obj, dict) and part in obj:
            obj = obj[part]
        else:
            return None
    return obj


def find(obj: Any, keys: list[str]) -> Any:
    """Depth-first search for the first value stored under any of the given keys."""
    if isinstance(obj, dict):
        for key in keys:
            if key in obj:
                return obj[key]
        for value in obj.values():
            hit = find(value, keys)
            if hit is not None:
                return hit
    elif isinstance(obj, list):
        for value in obj:
            hit = find(value, keys)
            if hit is not None:
                return hit
    return None


@dataclass
class Resp:
    status: int
    text: str
    elapsed: float
    headers: dict[str, str] = field(default_factory=dict)
    data: Any = None  # parsed JSON or None

    @property
    def is_json(self) -> bool:
        return self.data is not None

    @property
    def is_html(self) -> bool:
        return self.text.lstrip()[:1] == "<"

    def find(self, *keys: str) -> Any:
        return find(self.data, list(keys))

    def short(self, limit: int = 200) -> str:
        return redact(self.text, limit)


class ApiClient:
    def __init__(self, target: Target, evidence_path: str | None = None) -> None:
        self.target = target
        self.evidence = None
        if evidence_path:
            os.makedirs(os.path.dirname(evidence_path) or ".", exist_ok=True)
            self.evidence = open(evidence_path, "a", encoding="utf-8")
        self._ctx = ssl.create_default_context()

    def _headers(self, auth: str, extra: dict[str, str] | None) -> dict[str, str]:
        t = self.target
        headers = {"Accept": "application/json"}
        if t.region:
            headers[t.region_header] = t.region
        if auth == "valid":
            key = t.api_key
        elif auth == "bad":
            key = "invalid-credential-for-negative-test"
        else:
            key = ""
        if key:
            if t.auth_scheme == "bearer":
                headers["Authorization"] = "Bearer " + key
            else:
                headers[t.auth_header] = key
        headers.update(extra or {})
        return headers

    def call(
        self,
        method: str,
        path: str,
        body: Any = None,
        *,
        timeout: float = 60,
        auth: str = "valid",  # valid | bad | none
        headers: dict[str, str] | None = None,
        raw: bytes | str | None = None,
    ) -> Resp:
        url = self.target.base_url.rstrip("/") + self.target.api_prefix + path
        hdrs = self._headers(auth, headers)
        data = None
        if raw is not None:
            data = raw if isinstance(raw, bytes) else raw.encode()
        elif body is not None:
            data = json.dumps(body).encode()
            hdrs.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        started = time.time()
        status, text, resp_headers = -1, "", {}
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=self._ctx) as resp:
                status, text = resp.status, resp.read().decode(errors="replace")
                resp_headers = dict(resp.headers)
        except urllib.error.HTTPError as exc:
            status, text, resp_headers = exc.code, exc.read().decode(errors="replace"), dict(exc.headers)
        except Exception as exc:  # network errors are recorded, not raised
            status, text = -1, repr(exc)
        elapsed = round(time.time() - started, 3)
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        out = Resp(status, text, elapsed, {k: v for k, v in resp_headers.items()}, parsed)
        self._log(method, path, body, out)
        return out

    def _log(self, method: str, path: str, body: Any, resp: Resp) -> None:
        if not self.evidence:
            return
        record = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "method": method,
            "path": redact(path),
            "request": redact(body, 500) if body is not None else None,
            "status": resp.status,
            "elapsed_s": resp.elapsed,
            "headers": {k: v for k, v in resp.headers.items() if k.lower() in KEPT_HEADERS},
            "response": redact(resp.text, 3000),
        }
        self.evidence.write(json.dumps(record) + "\n")
        self.evidence.flush()
