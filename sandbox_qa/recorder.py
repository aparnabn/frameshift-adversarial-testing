"""Result recorder: one row per check, with a fixed status vocabulary."""
from __future__ import annotations

import json
import os
from collections import Counter
from dataclasses import asdict, dataclass

STATUSES = ("PASS", "FAIL", "INFO", "BLOCKED", "DEFERRED", "NOT RUN")


@dataclass
class Record:
    id: str
    area: str
    what: str
    expected: str
    actual: str
    status: str
    note: str = ""


class Recorder:
    def __init__(self, stage: str) -> None:
        self.stage = stage
        self.records: list[Record] = []

    def add(self, id: str, area: str, what: str, expected: str, actual: str, status: str, note: str = "") -> None:
        assert status in STATUSES, status
        self.records.append(Record(id, area, what, expected, str(actual)[:400], status, note[:400]))
        print(f"[{status:8}] {id:14} {what[:70]}", flush=True)

    def check(self, id: str, area: str, what: str, expected: str, actual: str, ok: bool, note: str = "") -> bool:
        self.add(id, area, what, expected, actual, "PASS" if ok else "FAIL", note)
        return ok

    def summary(self) -> dict[str, int]:
        return dict(Counter(r.status for r in self.records))

    def save(self, directory: str) -> str:
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, f"{self.stage}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"stage": self.stage, "summary": self.summary(), "records": [asdict(r) for r in self.records]}, handle, indent=2)
        return path
