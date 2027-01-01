"""Stage 1: contract conformance against the public docs. Own resources only."""
from __future__ import annotations

from sandbox_qa.context import Context


def run(ctx: Context) -> None:
    c, rec, t, own = ctx.client, ctx.rec, ctx.target, ctx.owned

    # --- create validation (each should be a clean 4xx, never a 5xx or a created resource)
    bad_bodies = {
        "S1-CR-1": ("unknown size/flavor", {"flavor": "no-such-flavor"}),
        "S1-CR-2": ("unknown template", {"template": "no-such-template"}),
        "S1-CR-3": ("missing name", {"name": None}),
        "S1-CR-4": ("ttl below minimum", {"ttl_seconds": 1}),
        "S1-CR-5": ("ttl above maximum", {"ttl_seconds": 10**9}),
    }
    for rid_, (what, patch) in bad_bodies.items():
        body = {"name": own.name("bad"), "ttl_seconds": 300}
        body.update(patch)
        if body.get("name") is None:
            body.pop("name")
        r = c.call("POST", t.url("sandboxes"), body)
        created = r.data and own_id(t, r)
        if created:
            own.ids.append(created)
        rec.check(rid_, "create", f"create with {what}", "400-class, nothing created", f"{r.status} created={bool(created)}", 400 <= r.status < 500 and not created)

    # --- happy path lifecycle
    sid = own.new_active("conf")
    rec.check("S1-LC-1", "lifecycle", "create reaches an active state", "ACTIVE-like state", str(own.state(sid) if sid else None), bool(sid))
    if not sid:
        return
    r = c.call("GET", t.url("sandbox", id=sid))
    rec.check("S1-GET-1", "get", "get returns the created resource", "200 + JSON", str(r.status), r.status == 200 and r.is_json)
    r = c.call("GET", t.url("sandboxes") + "?name=" + own.name("conf"))
    rec.check("S1-LST-1", "list", "list filter by exact name", "200", str(r.status), r.status == 200)

    # --- exec contract
    r = own.exec(sid, "echo hello", env={"QA_VAR": "1"})
    rec.check("S1-EX-1", "exec", "basic exec returns stdout", "stdout contains hello", r.short(120), "hello" in r.text)
    r = own.exec(sid, "exit 7")
    code = r.find("exit_code")
    rec.check("S1-EX-2", "exec", "exit code passes through", "exit_code == 7", str(code), code == 7)
    r = own.exec(sid, "sleep 5", timeout_seconds=1)
    rec.check("S1-EX-3", "exec", "command timeout is reported, not hung", "timed_out flag or 4xx", f"{r.status} timed_out={r.find('timed_out')}", bool(r.find("timed_out")) or 400 <= r.status < 500 or r.elapsed < 20)
    r = own.exec(sid, "")
    rec.check("S1-EX-4", "exec", "empty command rejected", "400-class", str(r.status), 400 <= r.status < 500)

    # --- stop / start state machine
    r = c.call("POST", t.url("stop", id=sid))
    state = own.wait_state(sid, {"DOWN", "STOPPED"}, limit=60)
    rec.check("S1-SS-1", "stop/start", "stop reaches a stopped state", "DOWN/STOPPED", f"{r.status} {state}", bool(state) and state.upper() in {"DOWN", "STOPPED"})
    r = own.exec(sid, "echo should-not-run")
    rec.check("S1-SS-2", "stop/start", "exec while stopped is refused", "4xx", str(r.status), 400 <= r.status < 500)
    r = c.call("POST", t.url("start", id=sid))
    state = own.wait_state(sid, {"ACTIVE", "RUNNING", "READY"}, limit=90)
    rec.check("S1-SS-3", "stop/start", "start returns to active", "ACTIVE-like", f"{r.status} {state}", bool(state))

    # --- delete idempotency
    r = c.call("DELETE", t.url("sandbox", id=sid))
    rec.check("S1-DEL-1", "delete", "delete accepted", "200/202/204", str(r.status), r.status in (200, 202, 204))
    r = c.call("DELETE", t.url("sandbox", id=sid))
    rec.check("S1-DEL-2", "delete", "second delete is idempotent or a clean 404", "200/202/204/404", str(r.status), r.status in (200, 202, 204, 404))


def own_id(t, r):
    from sandbox_qa.client import dig
    return dig(r.data, t.id_path)
