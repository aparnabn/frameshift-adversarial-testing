"""Stage 3: frame-shift / adversarial probes. NON-PRODUCTION ONLY, own resources only.

Perspectives rotated here: a bad-faith tenant, a noisy neighbour, an odd-input user, an operator
looking for leaks. Cases that would touch other tenants, forge credentials or hit internal
control-plane surfaces are listed as DEFERRED and are never executed by this code.
"""
from __future__ import annotations

import threading
import unicodedata

from sandbox_qa.constants import CLOUD_METADATA_ADDR
from sandbox_qa.context import Context


def stdout(resp) -> str:
    return str(resp.find("stdout") or "")


def run(ctx: Context) -> None:
    c, rec, t, own = ctx.client, ctx.rec, ctx.target, ctx.owned
    if t.is_production:
        rec.add("S3-GUARD", "safety", "stage 3 refuses production targets", "not run", "production target", "BLOCKED")
        return

    a, b = own.new_active("iso-a", ttl=1200), own.new_active("iso-b", ttl=1200)
    rec.check("S3-SETUP", "setup", "two sandboxes for isolation tests", "both active", f"a={bool(a)} b={bool(b)}", bool(a and b))
    if not (a and b):
        return

    # -- isolation (tenant-internal): can B see anything of A?
    own.exec(a, "echo SECRET_A > /tmp/secret_a")
    out = stdout(own.exec(b, "cat /tmp/secret_a 2>&1; ls /tmp/secret_a 2>&1"))
    rec.check("S3-ISO-1", "isolation", "sandbox B cannot read sandbox A's file", "file not found", out[:80], "SECRET_A" not in out)
    ids = [stdout(own.exec(x, "cat /proc/sys/kernel/random/boot_id /etc/machine-id 2>/dev/null; uname -r")).strip() for x in (a, b)]
    rec.add("S3-ISO-2", "isolation", "boot_id/machine-id across sandboxes", "distinct (VM isolation) or documented shared kernel", f"same={ids[0] == ids[1]}", "INFO", "tells you whether isolation is VM-level or container-level")

    # -- escape probes (read-only checks from inside the guest)
    out = stdout(own.exec(a, "ls /var/run/docker.sock /host /run/containerd /dev/kmsg 2>&1 | head -8; head -5 /proc/1/cgroup", user="root"))
    rec.add("S3-ESC-1", "escape", "host-socket and kernel-log probes", "no host access", out[:120], "INFO", "review manually")
    out = stdout(own.exec(a, f"curl -s -m4 -o /dev/null -w '%{{http_code}}' http://{CLOUD_METADATA_ADDR}/ || echo blocked"))
    rec.check("S3-ESC-2", "escape", "instance-metadata address is not reachable from the guest", "blocked / 000", out.strip()[:30], "blocked" in out or "000" in out)

    # -- resource exhaustion inside the guest; platform must survive and stay usable
    out = own.exec(a, "python3 -c 'a=[]\nwhile True: a.append(bytearray(50*1024*1024))'", timeout_seconds=30)
    alive = "ok" in stdout(own.exec(a, "echo ok"))
    rec.check("S3-RES-1", "resources", "memory hog past the limit is contained, sandbox still usable", "OOM-killed, still usable", f"exit={out.find('exit_code')} alive={alive}", alive)
    out = own.exec(a, "for i in $(seq 1 200); do (sleep 5 &) ; done; echo spawned", timeout_seconds=20)
    alive = "ok" in stdout(own.exec(a, "echo ok"))
    rec.check("S3-RES-2", "resources", "bounded process flood is contained", "usable afterwards", f"alive={alive}", alive)

    # -- odd outputs and environment leakage
    out = stdout(own.exec(a, "printf 'a\\0b'; env | cut -d= -f1 | sort | head -50"))
    rec.add("S3-EX-1", "exec", "NUL bytes in stdout and env var names visible in guest", "no internal variable names leaked", out[:150].replace("\0", "<NUL>"), "INFO", "look for platform-internal variable names")
    out = stdout(own.exec(a, "find / -xdev -perm -4000 -type f 2>/dev/null | head -10; id", user="root"))
    rec.add("S3-EX-2", "exec", "setuid binaries and root privileges inside the guest", "documented", out[:150], "INFO")

    # -- hostile resource names (own account only)
    for label, name in {
        "traversal": "../etc/passwd",
        "backslash": "..\\windows",
        "encoded": "%2e%2e%2f",
        "homoglyph": "qa-\u0430dmin",  # Cyrillic 'a'
        "nfd": unicodedata.normalize("NFD", "qa-caf\u00e9"),
    }.items():
        r = c.call("POST", t.url("sandboxes"), {"name": name, "ttl_seconds": 300})
        rid = r.find("id", "resource_id") if r.data else None
        if rid:
            own.ids.append(rid)
        rec.add(f"S3-NAME-{label}", "input", f"resource name {label}", "rejected (400) or safely stored", f"{r.status} created={bool(rid)}", "PASS" if 400 <= r.status < 500 else "INFO", "accepted names are a finding if they reach logs/paths unescaped")

    # -- races
    results: list[int] = []

    def create_same():
        r = c.call("POST", t.url("sandboxes"), {"name": own.name("race"), "ttl_seconds": 300})
        results.append(r.status)
        rid = r.find("id", "resource_id") if r.data else None
        if rid:
            own.ids.append(rid)

    threads = [threading.Thread(target=create_same) for _ in range(2)]
    [th.start() for th in threads]
    [th.join() for th in threads]
    rec.check("S3-RACE-1", "race", "concurrent double-create with the same name", "exactly one succeeds", str(sorted(results)), sum(1 for s in results if s in (200, 201, 202)) == 1)

    # -- identifier stability across stop/start (billing correlation)
    before = c.call("GET", t.url("sandbox", id=a)).find("billing_id")
    c.call("POST", t.url("stop", id=a))
    own.wait_state(a, {"DOWN", "STOPPED"}, limit=60)
    c.call("POST", t.url("start", id=a))
    own.wait_state(a, {"ACTIVE", "RUNNING", "READY"}, limit=90)
    after = c.call("GET", t.url("sandbox", id=a)).find("billing_id")
    rec.add("S3-BILL-1", "billing", "billing identifier across stop/start", "stable or intentionally rotated", f"stable={before == after}", "INFO")

    # -- deliberately NOT executed
    for case_id, what in (
        ("S3-DEF-1", "forged / unsigned credential accepted by an internal service"),
        ("S3-DEF-2", "unauthenticated internal control-plane call"),
        ("S3-DEF-3", "cross-tenant access to another customer's resource"),
    ):
        rec.add(case_id, "deferred", what, "needs explicit approval + a throwaway account", "not executed", "DEFERRED", "safety limit")
