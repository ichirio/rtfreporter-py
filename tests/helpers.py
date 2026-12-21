"""Importable test helpers (pytest puts the tests dir on sys.path)."""

from __future__ import annotations

from rtfreporter.render import render_rtftable


def assert_valid_rtf(rtf: str) -> None:
    """Assert an RTF string is well-formed enough to open in a word processor."""
    assert rtf.startswith("{\\rtf1"), "RTF must start with {\\rtf1"
    assert rtf.rstrip().endswith("}"), "RTF must end with a closing brace"
    assert rtf.count("{") == rtf.count("}"), "unbalanced RTF group braces"
    assert all(ord(c) < 128 for c in rtf), "RTF must be ASCII-safe"
    assert rtf.count("\\trowd") == rtf.count("\\row"), "unbalanced \\trowd/\\row"


def render(tbl, writable: int = 12000, **kwargs) -> str:
    """Render an RtfTable to a single joined RTF string (no document chrome)."""
    return "".join(render_rtftable(tbl, writable, **kwargs))


# -- P5: R goldens of the ported R test files (data-raw/xcheck/p5_r.R) --------

def p5_dir(name: str):
    from pathlib import Path

    return Path(__file__).parent / "xcheck_golden" / "p5" / name


def p5_golden(name: str, id: str) -> str:
    """An RTF file R wrote, with its CRs dropped."""
    return (p5_dir(name) / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def p5_json(name: str, id: str):
    import json

    return json.loads((p5_dir(name) / f"{id}.json").read_text(encoding="utf-8"))


def p5_out(doc) -> str:
    """A document (or a page list, put on a default document) as RTF text."""
    import rtfreporter as rr

    if not isinstance(doc, rr.RtfDocument):
        doc = rr.rtf_document().rtf_tables(doc)
    return doc.generate_rtfreport().replace("\r\n", "\n")
