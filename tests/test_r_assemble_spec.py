"""Port of R tests/testthat/test-assemble-spec.R: assemble_folder() and its
table of contents.  The R tests Python already had are not repeated: the
natural order of the files (test_assemble.py, test_assemble_vs_r.py), the
toc table and its .csv (test_assemble_toc_table.py) and the whole folder
with a spec file (test_assemble.py)."""

import os
import re
from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter.assemble import TocEntry, TocHeading, _rtf_table_label, _spec_to_toc


def _make_tbl_rtf(d, file, table_no, title):
    doc = rr.rtf_section(
        rr.rtf_document(), page=1,
        header=rr.rtf_header([{"l": "Co", "r": "Page {PAGE} of {TOTAL_PAGES}"},
                              {"c": f"Table {table_no}"}, {"c": title}]),
        footer=rr.rtf_footer([{"c": "Confidential"}]))
    doc = rr.rtf_tables(doc, [rr.rtftable({"A": [1, 2], "B": ["x", "y"]})])
    f = Path(d) / file
    rr.generate_rtfreport(doc, str(f), overwrite=True)
    return str(f)


def _demo_dir(tmp_path):
    d = tmp_path / "asm"
    d.mkdir()
    _make_tbl_rtf(d, "t_14_3_1.rtf", "14.3.1", "Adverse Events")
    _make_tbl_rtf(d, "t_14_1_1.rtf", "14.1.1", "Demographics")
    return d


# R: "assemble_folder reads table number + title from the header, ordered by table"
def test_folder_reads_the_header_ordered_by_table(tmp_path):
    sp = rr.assemble_folder(str(_demo_dir(tmp_path)))
    assert isinstance(sp, list)
    assert set(sp[0]) == {"order", "file", "table", "heading", "label", "level", "pages"}
    assert [r["table"] for r in sp] == ["14.1.1", "14.3.1"]
    assert "Table 14.1.1  Demographics" in sp[0]["label"]
    assert [r["pages"] for r in sp] == [1, 1]


# R: "assemble_folder headings become heading rows of the toc"
def test_folder_headings_become_heading_rows(tmp_path):
    sp = rr.assemble_folder(str(_demo_dir(tmp_path)))
    for r in sp:
        r["heading"] = "DEMOG" if r["table"].startswith("14.1") else "SAFETY"
    kinds = [type(e) for e in _spec_to_toc(sp)]
    assert kinds == [TocHeading, TocEntry, TocHeading, TocEntry]


# R: "the table of contents reads back a title's non-ASCII characters"
def test_title_non_ascii_read_back(tmp_path):
    d = tmp_path / "asm-u"
    d.mkdir()
    f = _make_tbl_rtf(d, "t1.rtf", "14.1.1", "Age ≥ 65 years, µg/L, Café")
    assert "\\u8805?" in Path(f).read_text(encoding="ascii")
    lab = _rtf_table_label(f)
    assert lab["title"] == "Age ≥ 65 years, µg/L, Café"
    doc = (rr.rtf_document()
           .rtf_section(header=rr.rtf_header([{"c": "Table 14.2.1  Vital Signs"}]))
           .rtf_tables({"A": [1]}))
    f2 = str(d / "t2.rtf")
    rr.generate_rtfreport(doc, f2)
    lab2 = _rtf_table_label(f2)
    assert lab2["table"] == "14.2.1"
    assert lab2["title"] == "Vital Signs"
    assert lab2["label"] == "Table 14.2.1  Vital Signs"


# R: FT-AS130 [FR-AS151 FR-AS148 FR-AS149] "assemble_folder() orders numbered
# files by number, then the others by file name, the same in every locale
# (#827)" (Python's order does not read the locale: one run checks it)
def test_folder_orders_by_number_then_file_name(tmp_path):
    d = tmp_path / "asm-ord"
    d.mkdir()

    def mk_unnumbered(file, title):
        doc = rr.rtf_section(rr.rtf_document(), page=1,
                             header=rr.rtf_header([{"c": title}]))
        doc = rr.rtf_tables(doc, [rr.rtftable({"A": ["1"]})])
        rr.generate_rtfreport(doc, str(d / file), overwrite=True)

    _make_tbl_rtf(d, "z_t14_1_2.rtf", "14.1.2", "Demographics")
    _make_tbl_rtf(d, "Y_t14_1_10.rtf", "14.1.10", "Disposition")
    _make_tbl_rtf(d, "a_t14_3_1.rtf", "14.3.1", "Adverse Events")
    mk_unnumbered("l16_2_1.rtf", "Listing 16.2.1b")
    mk_unnumbered("l16-2-1.rtf", "Listing 16.2.1a")
    mk_unnumbered("L16_2_10.rtf", "Listing 16.2.10")
    mk_unnumbered("L16_2_9.rtf", "Listing 16.2.9")
    mk_unnumbered("0_figure.rtf", "Figure 14.2.1")
    sp = rr.assemble_folder(str(d))
    assert [os.path.basename(r["file"]) for r in sp] == [
        "z_t14_1_2.rtf", "Y_t14_1_10.rtf", "a_t14_3_1.rtf", "0_figure.rtf",
        "L16_2_9.rtf", "L16_2_10.rtf", "l16-2-1.rtf", "l16_2_1.rtf"]
    assert [r["table"] for r in sp] == ["14.1.2", "14.1.10", "14.3.1"] + [None] * 5
    assert [r["order"] for r in sp] == list(range(1, 9))


# R: "a title's markup group keeps its text in the contents label"
def test_markup_group_keeps_its_text_in_the_label(tmp_path):
    d = tmp_path / "asm"
    d.mkdir()

    def mk(f, ttl):
        doc = rr.rtf_document().rtf_tables({"A": [1, 2]}).rtf_titles([["Table 14.1.1", ttl]])
        rr.generate_rtfreport(doc, str(d / f), overwrite=True)

    mk("a.rtf", "Water H_{2}O study")
    mk("b.rtf", "Plain study")
    assert "H{\\sub 2}O" in (d / "a.rtf").read_text(encoding="ascii")
    labels = [r["label"] for r in rr.assemble_folder(str(d))]
    assert "Table 14.1.1  Water H2O study" in labels
    assert "Table 14.1.1  Plain study" in labels


# R: "an .xlsx spec file is written by assemble_folder() and read back by assemble_rtf()"
def test_xlsx_spec_written_and_read_back(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    d = _demo_dir(tmp_path)
    xl = tmp_path / "spec.xlsx"
    out = tmp_path / "o.rtf"
    sp = rr.assemble_folder(str(d), spec_file=str(xl))
    assert xl.exists()
    ws = openpyxl.load_workbook(str(xl)).active
    assert ws.max_row - 1 == len(sp)
    rr.assemble_rtf(toc=str(xl), output_file=str(out))
    assert out.exists()
    txt = out.read_text(encoding="ascii")
    assert "Demographics" in txt
    assert "Adverse Events" in txt
    assert re.search("PAGEREF", txt)
