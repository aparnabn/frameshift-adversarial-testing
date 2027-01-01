"""Offline tests: no network, no credentials."""
import json
import os
import tempfile
import unittest

from sandbox_qa.client import dig, find
from sandbox_qa.redact import Redactor
from sandbox_qa.recorder import Recorder
from boundary_matrix.cases import CASES
from boundary_matrix.run_matrix import render


class RedactTests(unittest.TestCase):
    def test_exact_secret_and_host(self):
        r = Redactor()
        r.add_secret("supersecretvalue123")
        r.add_url("https://api.example.test/v1")
        out = r("call https://api.example.test/v1 with supersecretvalue123")
        self.assertNotIn("supersecretvalue123", out)
        self.assertNotIn("api.example.test", out)

    def test_patterns(self):
        r = Redactor()
        for raw in ("Authorization: Bearer abcdef123456", "password=hunter2xyz", "user@example.test", "10.1.2.3"):
            out = r(raw)
            self.assertNotIn("hunter2xyz", out)
            self.assertNotIn("abcdef123456", out)
            self.assertNotIn("user@example.test", out)
            self.assertNotIn("10.1.2.3", out)


class HelperTests(unittest.TestCase):
    def test_dig_find(self):
        obj = {"details": {"id": "x1", "nested": {"exit_code": 7}}}
        self.assertEqual(dig(obj, "details.id"), "x1")
        self.assertEqual(find(obj, ["exit_code"]), 7)
        self.assertIsNone(dig(obj, "details.nope"))

    def test_recorder_summary(self):
        rec = Recorder("t")
        rec.add("A", "a", "w", "e", "x", "PASS")
        rec.add("B", "a", "w", "e", "x", "FAIL")
        self.assertEqual(rec.summary(), {"PASS": 1, "FAIL": 1})


class MatrixTests(unittest.TestCase):
    def test_cases_well_formed(self):
        ids = [c[0] for c in CASES]
        self.assertEqual(len(ids), len(set(ids)))
        for _id, _area, _desc, build, allowed in CASES:
            spec = build("qa-name")
            self.assertIn(spec["method"], ("GET", "POST"))
            self.assertTrue(allowed)

    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            render([["N-01", "area", "desc", "400", "", "NOT RUN"]], tmp)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "boundary_matrix.md")))


if __name__ == "__main__":
    unittest.main()
