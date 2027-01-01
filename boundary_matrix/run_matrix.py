"""Run the boundary matrix and render it as CSV + Markdown.

  python -m boundary_matrix.run_matrix --plan      # print the plan, no network
  python -m boundary_matrix.run_matrix             # execute against the configured target
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

from sandbox_qa.client import dig
from boundary_matrix.cases import CASES


def render(rows: list[list[str]], out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    header = ["ID", "Area", "Test", "Expected", "Actual", "Status"]
    with open(os.path.join(out_dir, "boundary_matrix.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    with open(os.path.join(out_dir, "boundary_matrix.md"), "w", encoding="utf-8") as handle:
        handle.write("| " + " | ".join(header) + " |\n|" + "---|" * len(header) + "\n")
        for row in rows:
            handle.write("| " + " | ".join(str(x).replace("|", "/") for x in row) + " |\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true", help="no network: list cases as NOT RUN")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()

    if args.plan:
        rows = [[cid, area, desc, "/".join(map(str, sorted(ok))), "", "NOT RUN"] for cid, area, desc, _b, ok in CASES]
        render(rows, args.out)
        print(f"planned {len(rows)} cases -> {args.out}/boundary_matrix.md")
        return 0

    from sandbox_qa.context import make_context

    ctx = make_context("boundary")
    c, t, own = ctx.client, ctx.target, ctx.owned
    resource = own.new_active("bnd", ttl=900)
    rows = []
    for cid, area, desc, build, allowed in CASES:
        spec = build(own.name(cid.lower()))
        path = spec["path"].replace("{id}", resource or "none")
        if spec.get("needs_resource") and not resource:
            rows.append([cid, area, desc, "/".join(map(str, sorted(allowed))), "no resource", "BLOCKED"])
            continue
        resp = c.call(spec["method"], "/" + path, spec.get("body"), raw=spec.get("raw"))
        created = dig(resp.data, t.id_path) if resp.data and spec["method"] == "POST" and spec["path"] == "sandboxes" else None
        if created:
            own.ids.append(created)  # so that cleanup removes anything a lax validator accepted
        status = "PASS" if resp.status in allowed else "FAIL"
        if resp.status >= 500:
            status = "FAIL"
        rows.append([cid, area, desc, "/".join(map(str, sorted(allowed))), f"{resp.status}{' (created)' if created else ''}", status])
        print(rows[-1])
    render(rows, ctx.results_dir)
    own.cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())
