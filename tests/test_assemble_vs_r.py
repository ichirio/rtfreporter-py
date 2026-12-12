"""assemble_rtf(), compared byte-for-byte with the R package.

The expected files are what R assembled from the same two deliverables -- R
v0.9.0 (``data-raw/xcheck/assemble_r.R`` writes
``tests/xcheck_golden/assemble/``).
The port renders its own inputs; the table xcheck already holds those equal.
"""

from pathlib import Path

import pytest

import rtfreporter as rr

GOLDEN = Path(__file__).parent / "xcheck_golden" / "assemble"


def _one(tmp_path, ident, rows):
    data = {"Item": [f"{ident}-{i + 1}" for i in range(rows)],
            "N": [str(i + 1) for i in range(rows)]}
    doc = rr.rtf_tables(rr.rtf_document(), rr.as_rtftables(data))
    doc = rr.rtf_titles(doc, [[f"Table {ident}"]])
    doc = rr.rtf_section(
        doc, page=1,
        header=rr.rtf_header([{"l": "Study X", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}]),
        footer=rr.rtf_footer([{"c": "{BOOK_PAGE}"}]),
    )
    path = tmp_path / f"{ident}.rtf"
    rr.generate_rtfreport(doc, str(path))
    return str(path)


def _norm(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


@pytest.mark.parametrize("name, book_page", [
    ("book_page", "Book page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"),
    ("book_page_none", None),
])
def test_assemble_matches_r(tmp_path, name, book_page):
    inputs = [_one(tmp_path, "T1", 3), _one(tmp_path, "T2", 2)]
    out = tmp_path / f"{name}.rtf"
    rr.assemble_rtf(inputs, str(out), book_page=book_page)
    expected = _norm((GOLDEN / f"{name}.rtf").read_text(encoding="ascii"))
    assert _norm(out.read_text(encoding="utf-8")) == expected


def test_toc_table_matches_r(tmp_path):
    """``assemble_rtf(toc=<table>)`` with no ``input_files`` (R 0.8.2.9014)."""
    inputs = [_one(tmp_path, "T1", 3), _one(tmp_path, "T2", 2)]
    toc = [{"file": inputs[0], "heading": "EFFICACY", "label": "Table T1  First", "level": 2},
           {"file": inputs[1], "heading": None, "label": "Table T2  Second", "level": 1}]
    out = tmp_path / "toc_table.rtf"
    rr.assemble_rtf(toc=toc, output_file=str(out))
    expected = _norm((GOLDEN / "toc_table.rtf").read_text(encoding="ascii"))
    assert _norm(out.read_text(encoding="utf-8")) == expected


def test_book_page_refuses_static_tokens(tmp_path):
    inputs = [_one(tmp_path, "T1", 1), _one(tmp_path, "T2", 1)]
    with pytest.raises(ValueError, match="static"):
        rr.assemble_rtf(inputs, str(tmp_path / "x.rtf"), book_page="Page {PAGE}")


# -- The table of contents' own layout (R 0.9.0) -------------------------------


def _mini(tmp_path, ident, title=None):
    doc = rr.rtf_tables(rr.rtf_document(), rr.as_rtftables({"Item": [ident], "N": ["1"]}))
    doc = rr.rtf_titles(doc, [title or [f"Table {ident}"]])
    path = tmp_path / f"{ident}.rtf"
    rr.generate_rtfreport(doc, str(path))
    return str(path)


def _same_as_r(out, name):
    expected = _norm((GOLDEN / f"{name}.rtf").read_text(encoding="ascii"))
    assert _norm(Path(out).read_text(encoding="utf-8")) == expected


def test_toc_longer_than_one_page_matches_r(tmp_path):
    m = [_mini(tmp_path, "M1"), _mini(tmp_path, "M2")]
    files = [m[i % 2] for i in range(45)]
    toc = [{"file": f, "heading": f"GROUP {i // 9 + 1}" if i % 9 == 0 else None,
            "label": f"Table 14.{i + 1}.1  Entry number {i + 1}", "level": 2}
           for i, f in enumerate(files)]
    out = tmp_path / "o.rtf"
    rr.assemble_rtf(toc=toc, output_file=str(out), cover={"title": "Study X"})
    assert "\\pagebb" in out.read_text(encoding="utf-8")
    _same_as_r(out, "toc_pages")


def test_toc_style_matches_r(tmp_path):
    m = [_mini(tmp_path, "M1"), _mini(tmp_path, "M2")]
    toc = [{"file": m[0], "heading": "EFFICACY", "label": "Table M1  First", "level": 2},
           {"file": m[1], "heading": None, "label": "Table M2  Second", "level": 3}]
    out = tmp_path / "o.rtf"
    rr.assemble_rtf(toc=toc, output_file=str(out), toc_style={
        "title": {"size": 12, "bold": False}, "heading": {"size": 12},
        "entry": {"size": 9, "bold": True}, "gap": {"size": 12}, "indent": 600})
    _same_as_r(out, "toc_style")


@pytest.mark.parametrize("name, style", [
    ("toc_hanging", {"entry": {"hanging": True}}),
    ("toc_hanging_twips", {"entry": {"hanging": 360}}),
    ("toc_auto", None),
])
def test_toc_hanging_indent_matches_r(tmp_path, name, style):
    long = ", ".join(["Summary of treatment-emergent adverse events by system organ class"] * 3)
    h = [_mini(tmp_path, "H1", ["Table 14.1.1", long]),
         _mini(tmp_path, "H2", ["Table 14.2.10", "A short title"])]
    out = tmp_path / "o.rtf"
    rr.assemble_rtf(h, str(out), toc="auto", toc_style=style)
    _same_as_r(out, name)


@pytest.mark.parametrize("name, title", [
    ("toc_title", "Contents of {STUDY}\nas of {DATETIME:%d%b%Y}"),
    ("toc_title_left", {"l": "Contents of {STUDY}"}),
])
def test_toc_title_matches_r(tmp_path, name, title):
    m = [_mini(tmp_path, "M1"), _mini(tmp_path, "M2")]
    out = tmp_path / "o.rtf"
    old = rr.rtfreporter_options(tokens={"STUDY": "ABC-123"},
                                 render_time="2026-03-04 05:06:07")
    try:
        rr.assemble_rtf(m, str(out), toc=["First", "Second"], toc_title=title)
    finally:
        rr.rtfreporter_options(**old)
    _same_as_r(out, name)


def test_toc_style_is_checked(tmp_path):
    m = [_mini(tmp_path, "M1"), _mini(tmp_path, "M2")]
    out = str(tmp_path / "o.rtf")
    with pytest.raises(ValueError, match="unknown key"):
        rr.assemble_rtf(m, out, toc="auto", toc_style={"nope": 1})
    with pytest.raises(ValueError, match="positive number of points"):
        rr.assemble_rtf(m, out, toc="auto", toc_style={"entry": {"size": 0}})


NATURAL_NAMES = [
    "t10.rtf", "t2.rtf", "t02a.rtf", "T2.rtf", "t2-b.rtf", "t2.1.rtf",
    "t2_1.rtf", "t001.rtf", "t1.rtf", "a-1.rtf", "a1.rtf", "a.1.rtf",
    "a 1.rtf", "x20240101123045678901.rtf", "x9.rtf", "x20240101123045678900.rtf",
    "b00.rtf", "b0.rtf", "b000x.rtf", "b1.rtf", "10.rtf", "9.rtf", "_1.rtf",
    "z.rtf", "Z.rtf", "n9999999999999999.rtf", "n10000000000000000.rtf",
]


def test_natural_order_matches_r():
    """The file-name order is R's ``.natural_order()`` (data-raw/xcheck/natural_order_r.R)."""
    from rtfreporter.assemble import _natural_order

    expected = (GOLDEN / "natural_order.txt").read_text(encoding="ascii").splitlines()
    got = [NATURAL_NAMES[i] for i in _natural_order(NATURAL_NAMES)]
    assert got == expected
