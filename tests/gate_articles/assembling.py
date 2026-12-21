"""vignettes/articles/assembling.Rmd ("Assembling multi-file deliverables"):
the two books, assembled here by Python's assemble_rtf() from the two files
R's make() wrote (asm_input_1.rtf, asm_input_2.rtf)."""

from __future__ import annotations

import os
import shutil
import tempfile

import pandas as pd

from gate_articles import GOLD
from rtfreporter import assemble_rtf

INPUTS = {"asm_input_1", "asm_input_2"}


# The names R's tempfile() gave f1 and f2 when the goldens were written (kept
# by the R golden script): a bookmark is named after its input file's base name.
R_NAMES = tuple((GOLD / "assembling" / "asm_input_names.txt").read_text().split())


def _inputs():
    """R's f1 and f2, under the names they had in R's session."""
    d = tempfile.mkdtemp()
    out = []
    for src, name in zip(("asm_input_1.rtf", "asm_input_2.rtf"), R_NAMES, strict=True):
        path = os.path.join(d, name)
        shutil.copyfile(GOLD / "assembling" / src, path)
        out.append(path)
    return out


def _read(path, inputs):
    with open(path, encoding="ascii", newline="") as fh:
        text = fh.read()
    os.unlink(path)
    shutil.rmtree(os.path.dirname(inputs[0]))
    return text


def _tempfile():
    fd, path = tempfile.mkstemp(suffix=".rtf")
    os.close(fd)
    return path


def asm_auto():
    f1, f2 = _inputs()
    pkg = _tempfile()
    assemble_rtf([f1, f2], pkg, toc="auto", overwrite=True)
    return _read(pkg, [f1, f2])


def asm_manual():
    f1, f2 = _inputs()
    pkg2 = _tempfile()
    assemble_rtf(
        [f1, f2], pkg2,
        cover={"title": "Study XYZ-001", "subtitle": "Final Tables", "version": "v1.0"},
        toc=pd.DataFrame({
            "file": [f1, f2],
            "heading": ["EFFICACY ANALYSES", "SAFETY ANALYSES"],
            "label": ["Table 14.1.1 Demographics", "Table 14.2.1 Adverse Events"],
        }),
        overwrite=True,
    )
    return _read(pkg2, [f1, f2])


REPORTS = {"asm_auto": asm_auto, "asm_manual": asm_manual}
