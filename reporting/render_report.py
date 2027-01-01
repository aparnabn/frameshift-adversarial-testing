"""Render stage result JSON files into one Markdown + HTML report.

  python -m reporting.render_report results/ report_out/
Optional annotations file (JSON): {"S3-ISO-2": {"priority": "P2", "impact": "plain-language customer impact"}}
"""
from __future__ import annotations

import html
import json
import os
import sys

COLOURS = {"PASS": "#d9ead3", "FAIL": "#f4cccc", "INFO": "#fff2cc", "BLOCKED": "#fce5cd", "DEFERRED": "#e7e6e6", "NOT RUN": "#e7e6e6"}


def load(results_dir: str) -> list[dict]:
    rows: list[dict] = []
    for name in sorted(os.listdir(results_dir)):
        if name.startswith("stage") and name.endswith(".json"):
            with open(os.path.join(results_dir, name), encoding="utf-8") as handle:
                payload = json.load(handle)
            for record in payload["records"]:
                record["stage"] = payload["stage"]
                rows.append(record)
    return rows


def main(results_dir: str, out_dir: str, annotations_path: str | None = None) -> None:
    os.makedirs(out_dir, exist_ok=True)
    notes = {}
    if annotations_path and os.path.isfile(annotations_path):
        with open(annotations_path, encoding="utf-8") as handle:
            notes = json.load(handle)
    rows = load(results_dir)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    md = ["# Test report", "", "Summary: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), ""]
    md += ["| ID | Area | Test | Expected | Actual | Status | Priority | Impact |", "|---|---|---|---|---|---|---|---|"]
    page = ["<html><body><h1>Test report</h1><p>" + html.escape(str(counts)) + "</p><table border=1 cellpadding=4>"]
    page.append("<tr><th>ID</th><th>Area</th><th>Test</th><th>Expected</th><th>Actual</th><th>Status</th><th>Priority</th><th>Impact</th></tr>")
    for row in rows:
        extra = notes.get(row["id"], {})
        cells = [row["id"], row["area"], row["what"], row["expected"], row["actual"], row["status"], extra.get("priority", ""), extra.get("impact", "")]
        md.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |")
        colour = COLOURS.get(row["status"], "#fff")
        page.append(f'<tr style="background:{colour}">' + "".join(f"<td>{html.escape(str(c))}</td>" for c in cells) + "</tr>")
    page.append("</table></body></html>")
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(md) + "\n")
    with open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(page))
    print(f"{len(rows)} rows -> {out_dir}/report.md, report.html")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results", sys.argv[2] if len(sys.argv) > 2 else "report_out", sys.argv[3] if len(sys.argv) > 3 else None)
