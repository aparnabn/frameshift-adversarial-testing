"""Stage 2: gaps between documentation and behaviour (limits, reserved names, network policy)."""
from __future__ import annotations

from sandbox_qa.context import Context


def run(ctx: Context) -> None:
    c, rec, t, own = ctx.client, ctx.rec, ctx.target, ctx.owned

    # environment variable limits and reserved prefixes
    rid, r = own.create("env65", env={f"V{i}": "x" for i in range(65)})
    rec.check("S2-ENV-1", "env", "65 environment variables (documented max 64)", "400-class", f"{r.status}", 400 <= r.status < 500 and not rid)
    for bad in ("1BAD", "has-dash", "has space", "has.dot"):
        rid, r = own.create("envname", env={bad: "x"})
        rec.check(f"S2-ENV-N-{bad[:4]}", "env", f"invalid env var name {bad!r}", "400-class", f"{r.status}", 400 <= r.status < 500 and not rid)

    # TTL semantics
    rid, r = own.create("ttl-default", ttl=None)
    rec.add("S2-TTL-1", "ttl", "create without ttl", "documented default applied", f"{r.status}", "INFO", "compare with docs")

    # network policy: accepted-and-echoed is not the same as enforced
    sid = own.new_active("net")
    if sid:
        r = c.call("PUT", t.url("network", id=sid), {"egress": {"default_action": "deny", "allow": ["example.com"]}})
        rec.add("S2-NET-1", "network", "set deny-by-default + one allowed host", "2xx", str(r.status), "INFO")
        r = own.exec(sid, "curl -s -m6 -o /dev/null -w '%{http_code}' https://example.com; echo; curl -s -m6 -o /dev/null -w '%{http_code}' https://example.org || echo blocked", timeout_seconds=25)
        out = (r.find("stdout") or "").split()
        rec.check("S2-NET-2", "network", "deny rule enforced on the data plane, not just stored", "allowed host reachable, other host blocked", str(out)[:80], len(out) >= 2 and out[0].startswith("2") and (out[1] in ("000", "blocked") or not out[1].startswith("2")), "proof of effect, not configuration echo")
        r = c.call("PUT", t.url("network", id=sid), {"egress": {"allow": ["x"]}})
        rec.check("S2-NET-3", "network", "egress rules without default_action", "400-class or documented default", str(r.status), r.status < 500)
        c.call("PUT", t.url("network", id=sid), {})

    # documented stdin limit vs real limit (binary search over sizes)
    if sid:
        for size in (1024, 16384, 65536, 90000, 200000):
            r = own.exec(sid, "wc -c", stdin="a" * size)
            rec.add(f"S2-STDIN-{size}", "exec", f"stdin of {size} bytes", "accepted up to the documented limit", f"{r.status}", "PASS" if r.status == 200 else "INFO", "find the real ceiling")
