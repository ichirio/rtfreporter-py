"""examples/assemble.py runs to the end, its own checks included (#86)."""

from __future__ import annotations

import os
import runpy
import tempfile

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(REPO, "examples", "assemble.py")
if not os.path.isfile(EXAMPLE):
    pytest.skip("examples/ is not here (an sdist)", allow_module_level=True)


def test_assemble_example_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    out = runpy.run_path(EXAMPLE)["main"]()
    assert os.path.isfile(out)
