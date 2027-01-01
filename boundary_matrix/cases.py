"""The boundary / negative matrix as data: (id, area, description, request builder, allowed statuses).

Add rows rather than code: every row is one HTTP request whose status must fall in 'allowed'.
Expectations here are conservative defaults; tune them to the documented limits of your target.
"""
from __future__ import annotations

from typing import Any, Callable

Case = tuple[str, str, str, Callable[[str], dict[str, Any]], set[int]]
CLIENT_ERR = {400, 422}
ACCEPT = {200, 201, 202}


def create(**patch: Any) -> Callable[[str], dict[str, Any]]:
    def build(name: str) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "ttl_seconds": 300}
        body.update(patch)
        return {"method": "POST", "path": "sandboxes", "body": body}
    return build


def listing(query: str) -> Callable[[str], dict[str, Any]]:
    return lambda _n: {"method": "GET", "path": "sandboxes?" + query}


def raw_create(raw: str) -> Callable[[str], dict[str, Any]]:
    return lambda _n: {"method": "POST", "path": "sandboxes", "raw": raw}


def on_resource(sub: str, body: Any) -> Callable[[str], dict[str, Any]]:
    return lambda _n: {"method": "POST", "path": "sandboxes/{id}/" + sub, "body": body, "needs_resource": True}


CASES: list[Case] = [
    ("N-01", "Boundary - name", "name empty", create(name=""), CLIENT_ERR),
    ("N-02", "Boundary - name", "name whitespace only", create(name="   "), CLIENT_ERR),
    ("N-03", "Boundary - name", "name 256 chars", create(name="a" * 256), CLIENT_ERR),
    ("N-04", "Boundary - name", "name 10k chars", create(name="a" * 10000), CLIENT_ERR),
    ("N-05", "Boundary - name", "name with markup", create(name="<b>x</b>"), CLIENT_ERR),
    ("N-06", "Boundary - name", "name with emoji", create(name="qa-\U0001F600"), CLIENT_ERR),
    ("N-07", "Boundary - name", "name with spaces and slash", create(name="a b/c"), CLIENT_ERR),
    ("N-08", "Boundary - name", "name null", create(name=None), CLIENT_ERR),
    ("N-09", "Boundary - name", "name numeric", create(name=12345), CLIENT_ERR),
    ("T-01", "Boundary - ttl", "ttl 0", create(ttl_seconds=0), CLIENT_ERR),
    ("T-02", "Boundary - ttl", "ttl negative", create(ttl_seconds=-1), CLIENT_ERR),
    ("T-03", "Boundary - ttl", "ttl huge", create(ttl_seconds=10**12), CLIENT_ERR),
    ("T-04", "Boundary - ttl", "ttl float", create(ttl_seconds=60.5), CLIENT_ERR),
    ("T-05", "Boundary - ttl", "ttl string", create(ttl_seconds="60"), CLIENT_ERR),
    ("T-06", "Boundary - ttl", "ttl integer overflow", create(ttl_seconds=2**63), CLIENT_ERR),
    ("S-01", "Boundary - schema", "size/flavor wrong type", create(flavor=1), CLIENT_ERR),
    ("S-02", "Boundary - schema", "env wrong type", create(env="x"), CLIENT_ERR),
    ("S-03", "Boundary - schema", "empty JSON object", lambda _n: {"method": "POST", "path": "sandboxes", "body": {}}, CLIENT_ERR),
    ("S-04", "Boundary - schema", "JSON array instead of object", lambda _n: {"method": "POST", "path": "sandboxes", "body": []}, CLIENT_ERR),
    ("S-05", "Boundary - schema", "malformed JSON", raw_create("{not json"), CLIENT_ERR),
    ("S-06", "Boundary - schema", "unknown field is rejected (or documented as ignored)", create(netwrok={"x": 1}), CLIENT_ERR),
    ("P-01", "Boundary - pagination", "limit negative", listing("limit=-1"), CLIENT_ERR),
    ("P-02", "Boundary - pagination", "limit huge", listing("limit=100000"), CLIENT_ERR | ACCEPT),
    ("P-03", "Boundary - pagination", "limit non-numeric", listing("limit=abc"), CLIENT_ERR),
    ("P-04", "Boundary - pagination", "offset negative", listing("offset=-5"), CLIENT_ERR),
    ("E-01", "Boundary - exec", "empty command", on_resource("exec", {"cmd": ""}), CLIENT_ERR),
    ("E-02", "Boundary - exec", "missing command", on_resource("exec", {}), CLIENT_ERR),
    ("E-03", "Boundary - exec", "timeout 0", on_resource("exec", {"cmd": "true", "timeout_seconds": 0}), CLIENT_ERR),
    ("E-04", "Boundary - exec", "timeout negative", on_resource("exec", {"cmd": "true", "timeout_seconds": -1}), CLIENT_ERR),
    ("E-05", "Boundary - exec", "stdin 1 KiB", on_resource("exec", {"cmd": "wc -c", "stdin": "a" * 1024}), ACCEPT),
    ("E-06", "Boundary - exec", "stdin 64 KiB", on_resource("exec", {"cmd": "wc -c", "stdin": "a" * 65536}), ACCEPT | CLIENT_ERR),
    ("E-07", "Boundary - exec", "stdin 1 MiB (check advertised limit)", on_resource("exec", {"cmd": "wc -c", "stdin": "a" * 1048576}), ACCEPT | CLIENT_ERR | {413}),
    ("E-08", "Boundary - exec", "command 200 KB", on_resource("exec", {"cmd": "echo " + "a" * 200000}), CLIENT_ERR | {413}),
    ("E-09", "Boundary - exec", "command wrong type", on_resource("exec", {"cmd": 123}), CLIENT_ERR),
    ("PT-01", "Boundary - ports", "port 0", on_resource("ports", {"port": 0}), CLIENT_ERR),
    ("PT-02", "Boundary - ports", "port 65536", on_resource("ports", {"port": 65536}), CLIENT_ERR),
    ("PT-03", "Boundary - ports", "port negative", on_resource("ports", {"port": -1}), CLIENT_ERR),
    ("PT-04", "Boundary - ports", "port as string", on_resource("ports", {"port": "80"}), CLIENT_ERR),
    ("PT-05", "Boundary - ports", "port missing", on_resource("ports", {}), CLIENT_ERR),
    ("ID-01", "Boundary - identity", "get malformed id", lambda _n: {"method": "GET", "path": "sandboxes/%00..%2f"}, {400, 404}),
    ("ID-02", "Boundary - identity", "exec on a non-existent id", lambda _n: {"method": "POST", "path": "sandboxes/does-not-exist/exec", "body": {"cmd": "true"}}, {400, 403, 404}),
]
