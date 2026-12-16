"""PARITY_GATE.md's inputs (data-raw/gate/*.csv) stay consistent with the
repository: every status is known, every report said to match R has its R
golden, and every R golden of the gate is one of the reports.  The page itself
needs the R repository to regenerate (data-raw/gate/make_gate.py); this part
runs in CI."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "data-raw" / "gate"
if not (GATE / "make_gate.py").is_file():
    pytest.skip("data-raw/ is not here (an sdist)", allow_module_level=True)

spec = importlib.util.spec_from_file_location("make_gate", GATE / "make_gate.py")
mg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mg)


def test_statuses_are_known_and_reasons_given():
    for r in mg.read_csv("r_tests.csv"):
        assert r["status"] in mg.TEST_STATUS, r
        if r["status"] not in ("ported", "p5b", "p5d"):
            assert r["reason"], r
    blocks, errors = mg.read_blocks()
    assert not errors
    for b in blocks:
        assert b["status"] in mg.BLOCK_STATUS, b
        assert b["reason"], b
        assert bool(b["python_test"]) == (b["status"] in ("covered", "partial", "ported")), b
    for r in mg.read_csv("reports.csv"):
        assert r["status"] in mg.REPORT_STATUS, r
        if r["status"] in ("differs", "out_of_scope", "r_only", "bug", "open"):
            assert r["reason"], r


def test_every_matching_report_has_its_golden():
    for r in mg.read_csv("reports.csv"):
        if r["status"] in ("identical", "differs", "fixed", "figure", "open"):
            assert r["golden"] and (ROOT / r["golden"]).is_file(), r


def test_every_gate_golden_is_a_report():
    named = {r["golden"] for r in mg.read_csv("reports.csv") if r["golden"]}
    gold = ROOT / "tests" / "xcheck_golden" / "gate"
    for f in sorted(gold.rglob("*.rtf")) if gold.is_dir() else []:
        rel = f.relative_to(ROOT).as_posix()
        if "input" in f.stem:   # an input a report is built from
            continue
        assert rel in named, f"{rel}: an R golden no PARITY_GATE.md row names"
