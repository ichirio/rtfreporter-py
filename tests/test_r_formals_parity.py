"""Formals parity with R v0.9.0: each ported function takes the R function's
arguments, by name and in the same order.

``data-raw/r_api/r_formals.json`` snapshots the R formals (refresh it with
``data-raw/r_api/r_formals.R``), so this runs without an R checkout.
Defaults are not compared: R and Python literals differ.

What differs for the language's sake is handled in ``_diff()``; every other
difference is a gap and is listed in ``KNOWN_GAPS`` with the reason.  The
test fails on a new difference and on a stale entry, so the list shrinks as
the gaps close.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import rtfreporter as rr

SNAPSHOT = Path(__file__).resolve().parents[1] / "data-raw" / "r_api" / "r_formals.json"

#: Documented in docs/r-differences.md ("Where the shape of a call differs"):
#: ``rtf_section(secinfo = list(header, footer))`` takes keyword arguments here.
LANGUAGE_DIFFS = {
    "rtf_section": {"missing": ["secinfo"], "extra": ["watermark"]},
}

_UMBRELLA = "no own issue; umbrella #3 (parity with R 0.9.0)"

#: Gaps: {fn: {"missing": R-only names, "extra": Python-only names, "order_ok":
#: the names both share come in R's order, "why": reason}}.
KNOWN_GAPS = {
    "fmt_value_paren": {
        "missing": ["rounding"], "extra": [], "order_ok": True,
        "why": "R 0.9.0 rounding= is not ported; " + _UMBRELLA,
    },
    "generate_rtfreport": {
        "missing": ["doc"], "extra": [], "order_ok": False,
        "why": "R's first argument doc is not ported (Python's first is "
               "report, which is R's last); " + _UMBRELLA,
    },
    "rtf_config": {
        "missing": ["font_lang"], "extra": [], "order_ok": False,
        "why": "font_lang is not ported; the Python order of page/style/"
               "color_table/font_table differs; " + _UMBRELLA,
    },
    "rtf_document": {
        "missing": ["font_lang", "file"], "extra": [], "order_ok": False,
        "why": "font_lang and file are not ported; the Python argument order "
               "differs from R; " + _UMBRELLA,
    },
    "rtf_figures": {
        "missing": ["render_width", "render_height", "render_dpi",
                    "png_device", "render_format"],
        "extra": [], "order_ok": True,
        "why": "R's figure render options are not ported; " + _UMBRELLA,
    },
    "rtf_footer": {
        "missing": [], "extra": [], "order_ok": False,
        "why": "Python orders row_height_twips and the cell_padding_* "
               "arguments before width_twips; " + _UMBRELLA,
    },
    "rtf_header": {
        "missing": [], "extra": [], "order_ok": False,
        "why": "same Python argument order as rtf_footer; " + _UMBRELLA,
    },
    "rtf_table_style": {
        "missing": ["border_group"], "extra": [], "order_ok": True,
        "why": "border_group is not ported; " + _UMBRELLA,
    },
    "rtfplot": {
        "missing": ["png_device", "render_format"], "extra": [], "order_ok": True,
        "why": "R graphics-device options; not ported (render_width, "
               "render_height and render_dpi are); " + _UMBRELLA,
    },
}


def _r_formals() -> dict[str, list[str]]:
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["formals"]
    return {fn: [a["name"] for a in args] for fn, args in data.items()}


def _py_params(obj) -> list[str]:
    ps = inspect.signature(obj).parameters.values()
    return [p.name for p in ps
            if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
            and not p.name.startswith("_")]


def _diff(r_names: list[str], py_names: list[str]) -> dict:
    """The difference between R's formals and a Python signature.

    Language rules: R's ``...`` maps to ``*args`` / ``**kwargs`` or to nothing,
    and when R has ``...`` a named Python parameter may stand for something
    R passes through it (so it is not "extra"); a Python name starting with
    an underscore is private; keyword-only versus positional is not compared.
    """
    has_dots = "..." in r_names
    r_real = [n for n in r_names if n != "..."]
    missing = [n for n in r_real if n not in py_names]
    extra = [] if has_dots else [n for n in py_names if n not in r_real]
    r_common = [n for n in r_real if n in py_names]
    py_common = [n for n in py_names if n in r_real]
    return {"missing": missing, "extra": extra, "order_ok": r_common == py_common}


def _compare() -> tuple[dict[str, dict], int]:
    r = _r_formals()
    ported = [fn for fn in r
              if fn in rr.__all__ and callable(getattr(rr, fn, None))]
    diffs = {}
    for fn in ported:
        d = _diff(r[fn], _py_params(getattr(rr, fn)))
        lang = LANGUAGE_DIFFS.get(fn)
        if lang:
            d["missing"] = [n for n in d["missing"] if n not in lang["missing"]]
            d["extra"] = [n for n in d["extra"] if n not in lang["extra"]]
        if d["missing"] or d["extra"] or not d["order_ok"]:
            diffs[fn] = d
    return diffs, len(ported)


def _describe(fn: str, d: dict) -> str:
    parts = []
    if d["missing"]:
        parts.append(f"missing in Python {d['missing']}")
    if d["extra"]:
        parts.append(f"extra in Python {d['extra']}")
    if not d["order_ok"]:
        parts.append("different order")
    return f"{fn}: " + "; ".join(parts)


def test_formals_match_r_except_the_known_gaps():
    diffs, _ = _compare()
    new = [_describe(fn, d) for fn, d in diffs.items()
           if fn not in KNOWN_GAPS]
    assert not new, "new formals differences from R 0.9.0:\n" + "\n".join(new)
    changed = []
    for fn, d in diffs.items():
        k = KNOWN_GAPS.get(fn)
        if k and (sorted(k["missing"]) != sorted(d["missing"])
                  or sorted(k["extra"]) != sorted(d["extra"])
                  or k["order_ok"] != d["order_ok"]):
            changed.append(_describe(fn, d) + "  (listed differently)")
    assert not changed, "known gap changed:\n" + "\n".join(changed)


def test_no_stale_known_gap():
    diffs, _ = _compare()
    stale = sorted(fn for fn in KNOWN_GAPS if fn not in diffs)
    assert not stale, f"gap closed, remove from KNOWN_GAPS: {stale}"


def test_known_gaps_are_well_formed():
    r = _r_formals()
    for fn, k in KNOWN_GAPS.items():
        assert fn in r and fn in rr.__all__, fn
        assert set(k) == {"missing", "extra", "order_ok", "why"}, fn
        assert k["why"].strip(), fn
        assert set(k["missing"]) <= set(r[fn]), fn


def test_the_comparison_covers_every_ported_function():
    r = _r_formals()
    diffs, n = _compare()
    assert n == len([fn for fn in r if fn in rr.__all__]) and n > 60
    assert len(diffs) == len(KNOWN_GAPS)
