"""The five choices that were provisional, now final, byte for byte with R
(``data-raw/xcheck/final_choices_r.R`` writes ``tests/xcheck_golden/final_choices/``):

1. ``style_body(rows=)`` takes R's function of the whole frame, and a per-row
   predicate;
2. ``read_meta="labels"`` reads ``df.attrs["labels"]``;
3. ``combine_sections()`` takes named groups (a dict) at any position among
   unnamed ones, or keyword arguments;
6. an ``.xlsx`` spec / table of contents goes through openpyxl;
9. a list of great_tables ``GT`` objects is R's ``gt_group``: one table's pages.
"""

import csv
import os
import shutil
from pathlib import Path

import pytest

import rtfreporter as rr

GOLDEN = Path(__file__).parent / "xcheck_golden" / "final_choices"


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


def _out(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


DM = {"Statistic": ["n", "Mean", "SD", "Median"], "Value": ["60", "54.2", "11.3", "55.0"]}


# -- 1. style_body(rows = function) --------------------------------------------


def test_style_body_function_of_the_frame():
    pytest.importorskip("pandas")
    tbl = rr.style_body(rr.rtftable(DM), rows=lambda d: d["Statistic"] == "Mean", bold=True)
    assert _out(rr.rtf_document().rtf_tables(tbl)) == _golden("style_body_frame_fn")


def test_style_body_function_needing_the_whole_frame():
    pd = pytest.importorskip("pandas")

    def biggest(d):
        v = pd.to_numeric(d["Value"], errors="coerce")
        return (v == v.max()).fillna(False)

    tbl = rr.style_body(rr.rtftable(DM), rows=biggest, italic=True)
    assert _out(rr.rtf_document().rtf_tables(tbl)) == _golden("style_body_frame_max")


def test_style_body_row_predicate_still_works():
    # fails on a frame (str method of a Series), so it is called per row
    tbl = rr.style_body(rr.rtftable(DM), rows=lambda r: r["Statistic"].startswith("Mea"),
                        bold=True)
    assert _out(rr.rtf_document().rtf_tables(tbl)) == _golden("style_body_frame_fn")


def test_style_body_frame_function_of_wrong_length():
    pytest.importorskip("pandas")
    with pytest.raises(ValueError, match="length the number of body rows \\(4\\)"):
        rr.style_body(rr.rtftable(DM), rows=lambda d: [True, False], bold=True)


# -- 2. read_meta = "labels" ------------------------------------------------------


def test_labels_from_pandas_attrs():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"AGE": ["54", "61"], "SEX": ["F", "M"]})
    df.attrs["labels"] = {"AGE": "Age (years)"}
    assert _out(rr.rtf_document().rtf_tables(rr.as_rtftables(df))) == _golden("labels_read")
    assert (_out(rr.rtf_document().rtf_tables(rr.as_rtftables(df, read_meta=False)))
            == _golden("labels_off"))
    assert (_out(rr.rtf_document().rtf_tables(rr.as_rtftables(df, read_meta=["labels"])))
            == _golden("labels_read"))


# -- 3. combine_sections() ----------------------------------------------------------


def _secdoc(pages):
    hdr = rr.rtf_header([{"l": "Study XYZ-001 (fictional)"}])
    return rr.rtf_document().rtf_section(header=hdr).rtf_tables(pages, auto_section=True)


def test_combine_sections_named_group_at_any_position():
    a = rr.as_rtftables(DM)
    b = rr.as_rtftables(DM, split="rows", split_rows=[1])
    c = rr.as_rtftables(DM)
    pages = rr.combine_sections(a, {"Adverse Events": b}, c)
    assert [p.name for p in pages] == [None, "Adverse Events", None, None]
    assert _out(_secdoc(pages)) == _golden("combine_mixed")


def test_combine_sections_auto_sections_keep_the_running_footer():
    a = rr.as_rtftables(DM)
    b = rr.as_rtftables(DM, split="rows", split_rows=[1])
    doc = (rr.rtf_document()
           .rtf_section(header=rr.rtf_header([{"l": "Study XYZ-001 (fictional)"}]),
                        footer=rr.rtf_footer({"l": "Program: t.R"}))
           .rtf_tables(rr.combine_sections(a, {"Adverse Events": b}, rr.as_rtftables(DM)),
                       auto_section=True))
    assert _out(doc) == _golden("combine_mixed_footer")


def test_combine_sections_keywords_when_every_group_is_named():
    a = rr.as_rtftables(DM)
    b = rr.as_rtftables(DM, split="rows", split_rows=[1])
    pages = rr.combine_sections(Demographics=a, Labs=b)
    assert _out(_secdoc(pages)) == _golden("combine_named")
    assert [p.name for p in rr.combine_sections({"Demographics": a, "Labs": b})] == \
        [p.name for p in pages]


def test_combine_sections_names_the_bad_group():
    with pytest.raises(TypeError, match="argument #2 must contain only"):
        rr.combine_sections(rr.as_rtftables(DM), [1])
    with pytest.raises(TypeError, match="argument 'X' must contain only"):
        rr.combine_sections({"X": [1]})


# -- 6. an .xlsx spec ------------------------------------------------------------------


def _r_spec():
    with open(GOLDEN / "spec_r.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return [(int(r["order"]), os.path.basename(r["file"]), r["table"],
             None if r["heading"] == "NA" else r["heading"], r["label"],
             int(r["level"]), int(r["pages"])) for r in rows]


def _key(spec):
    return [(r["order"], os.path.basename(r["file"]), r["table"], r["heading"], r["label"],
             r["level"], r["pages"]) for r in spec]


def test_xlsx_spec_written_by_r_is_read():
    pytest.importorskip("openpyxl")
    from rtfreporter.assemble import _read_spec

    assert _key(_read_spec(str(GOLDEN / "spec.xlsx"))) == _r_spec()


def test_xlsx_spec_written_and_used(tmp_path):
    pytest.importorskip("openpyxl")
    from rtfreporter.assemble import _read_spec

    d = tmp_path / "in"
    shutil.copytree(GOLDEN / "spec_inputs", d)
    spec_file = str(tmp_path / "spec.xlsx")
    rr.assemble_folder(str(d), spec_file=spec_file)
    assert _key(_read_spec(spec_file)) == _r_spec()
    # the path of the sheet is a table of contents
    out = rr.assemble_rtf(toc=spec_file, output_file=str(tmp_path / "book.rtf"))
    assert "Table 14.2.1  Vital Signs" in Path(out).read_text(encoding="ascii")


def test_spec_file_must_be_xlsx_or_csv(tmp_path):
    with pytest.raises(ValueError, match="`spec_file` must end in .xlsx or .csv."):
        rr.assemble_folder(str(GOLDEN / "spec_inputs"), spec_file=str(tmp_path / "s.txt"))


# -- 9. a list of GT objects is a gt_group -------------------------------------------------


def test_list_of_gt_objects_is_one_tables_pages():
    gt = pytest.importorskip("great_tables")
    pd = pytest.importorskip("pandas")
    d = pd.DataFrame(DM)
    g1 = gt.GT(d).tab_header(title="Table 1")
    g2 = gt.GT(d).tab_header(title="Table 2")
    assert _out(rr.rtf_document().rtf_tables([g1, g2])) == _golden("gt_group_pages")
