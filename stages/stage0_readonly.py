"""Stage 0: read-only reconnaissance. Creates nothing, deletes nothing."""
from __future__ import annotations

from sandbox_qa.context import Context


def run(ctx: Context) -> None:
    c, rec, t = ctx.client, ctx.rec, ctx.target
    r = c.call("GET", t.url("flavors"))
    rec.check("S0-CAT-1", "catalog", "list sizes/flavors", "200 + JSON", f"{r.status} json={r.is_json}", r.status == 200 and r.is_json)
    r = c.call("GET", t.url("templates"))
    rec.check("S0-CAT-2", "catalog", "list templates/images", "200 + JSON", f"{r.status} json={r.is_json}", r.status == 200 and r.is_json)
    r = c.call("GET", t.url("sandboxes"), auth="none")
    rec.check("S0-AUTH-1", "auth", "list without credentials", "401/403", str(r.status), r.status in (401, 403))
    rec.check("S0-AUTH-2", "auth", "auth failure returned as JSON, not an HTML page", "JSON body", "html" if r.is_html else "json/other", not r.is_html, "error format")
    r = c.call("GET", t.url("sandboxes"), auth="bad")
    rec.check("S0-AUTH-3", "auth", "list with a bad credential", "401/403", str(r.status), r.status in (401, 403))
    r = c.call("GET", t.url("sandboxes") + "?limit=1")
    rec.check("S0-LIST-1", "list", "list with a tiny page size", "200 + JSON", f"{r.status}", r.status == 200)
    r = c.call("GET", t.url("sandbox", id="does-not-exist"))
    rec.check("S0-GET-1", "get", "get a non-existent id", "404 (or 403 if existence is hidden)", str(r.status), r.status in (403, 404))
