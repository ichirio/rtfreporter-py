"""Port of R tests/testthat/test-coverage-edges.R (P5d batch b, part edges):
argument checks and their wording, print methods, and empty / one-row /
one-column edges.  What R prints or renders is compared with R's output
(data-raw/xcheck/p5d_b/edges.R); a message or value written in the R test is
used as written, in Python's terms (0-based positions, None for NULL).

Not ported: the table_plan / ARD blocks (out of scope), rtfreporter_ai_manual()
and the PNG-device check (R-only), and R internals with no Python form (named
at each test)."""

import json
import re
import struct
import warnings
from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter.table import HeaderRow, SpanCell

pd = pytest.importorskip("pandas")

G = Path(__file__).parent / "xcheck_golden" / "p5d" / "b" / "edges"
R = json.loads((G / "printed.json").read_text(encoding="utf-8"))


def _r(key):
    """R's printed lines; no trailing empty line, ``Row title`` 0-based (as
    test_r_print_methods.py)."""
    v = R[key]
    v = v if isinstance(v, list) else [v]
    while v and v[-1] == "":
        v = v[:-1]
    return [re.sub(r"Row title:  col (\d+)", lambda m: f"Row title:  col {int(m[1]) - 1}", x)
            for x in v]


def _golden(id):
    return (G / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _out(doc):
    if not isinstance(doc, rr.RtfDocument):
        doc = rr.rtf_document().rtf_tables(doc)
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _lines(x):
    return str(x).split("\n")


def _ascii(on=True):
    saved = rr.rtfreporter_options()
    rr.rtfreporter_options(print_ascii=on)
    return saved


# R test-coverage-edges.R: "rtf_page() rejects a malformed paper_size and prints its geometry"
def test_rtf_page_paper_size_and_print():
    with pytest.raises(ValueError, match="`paper_size` must be a single preset name"):
        rr.rtf_page(paper_size=["A4", "letter"])
    with pytest.raises(ValueError, match="`paper_size` must be a single preset"):
        rr.rtf_page(paper_size=4)
    assert _lines(rr.rtf_page(width_in=8.5, height_in=11)) == _r("page_wh")
    assert _lines(rr.rtf_page(paper_size="A4", orientation="portrait")) == _r("page_a4")
    assert _lines(rr.rtf_page(width_in=8.5)) == _r("page_w")
    out = _lines(rr.rtf_page(margin_top_in=1))
    assert out == _r("page_top")
    assert out[0].startswith("<rtf_page>")
    assert re.match(r"  margins \(in\): top 1,", out[1])


# R test-coverage-edges.R: "rtf_watermark() validates every argument and prints a summary"
def test_rtf_watermark_checks_and_print():
    # R's rtf_watermark() with no text names `text`; Python's own TypeError
    with pytest.raises(TypeError, match="text"):
        rr.rtf_watermark()
    for bad in (None, []):
        with pytest.raises(ValueError, match="`text` is required"):
            rr.rtf_watermark(bad)
    with pytest.raises(ValueError, match="`font_size_half_points` must be one positive number"):
        rr.rtf_watermark("X", font_size_half_points=0)
    with pytest.raises(ValueError, match='must be one "#RRGGBB"'):
        rr.rtf_watermark("X", color="red")
    with pytest.raises(ValueError, match="`angle` must be one number"):
        rr.rtf_watermark("X", angle=[1, 2])
    with pytest.raises(ValueError, match="`width_in` must be one positive"):
        rr.rtf_watermark("X", width_in=0)
    with pytest.raises(ValueError, match="`height_in` must be one positive"):
        rr.rtf_watermark("X", height_in=-1)
    with pytest.raises(ValueError, match="`font` must be None or one font-family name"):
        rr.rtf_watermark("X", font=["A", "B"])
    # a missing text becomes the empty string rather than "NA"
    assert rr.rtf_watermark(float("nan")).text == ""
    out = _lines(rr.rtf_watermark("DRAFT", font="Arial"))
    assert out == _r("wm_font")
    assert out[0] == "<rtf_watermark>"
    assert "  text  : DRAFT" in out and "  font  : Arial" in out
    plain = _lines(rr.rtf_watermark("DRAFT"))
    assert plain == _r("wm_plain")
    assert not any("font  :" in x for x in plain)


# R test-coverage-edges.R: "print.rtf_stub_spec() shows the optional label and label_span lines"
def test_stub_spec_print():
    out = _lines(rr.stub_spec(vars=["SOC", "PT"], label="Term", label_span=True))
    assert out == _r("stub_label")
    assert any(re.match(r"^  label      : Term *$", x) for x in out)
    assert any(re.match(r"^  label_span : TRUE *$", x) for x in out)
    plain = _lines(rr.stub_spec(vars="PT"))
    assert plain == _r("stub_plain")
    assert not any("label" in x for x in plain)
    with pytest.raises(TypeError, match="vars"):   # R: "`vars` is required"
        rr.stub_spec()
    with pytest.raises(ValueError, match="`vars` is required"):
        rr.stub_spec(None)


# R test-coverage-edges.R: "footnote rows are strings or named vectors, never lists"
def test_footnote_rows_forms():
    from rtfreporter.footnote_band import footnote_rows as fr

    assert fr(None) == []
    assert fr([]) == []
    with pytest.raises(ValueError, match="A footnote row is a string or a named vector"):
        fr([{"text": "a"}])
    with pytest.raises(ValueError, match="A footnote row must be one string, or a named vector"):
        fr([["a", "b"]])
    assert fr([None], format="text") == [""]
    one = fr("note", align="right")
    assert list(one[0]) == ["r"]


# R test-coverage-edges.R: ".resolve_drop_cols() returns nothing for NULL and refuses to drop every column"
# (R's internal, through as_rtftables(drop_cols = ), which calls it)
def test_drop_cols_resolution():
    df = pd.DataFrame({"a": [1], "b": [2], "c": [3]})
    assert rr.as_rtftables(df, drop_cols=None)[0].column_names == ["a", "b", "c"]
    assert rr.as_rtftables(df, drop_cols=[])[0].column_names == ["a", "b", "c"]
    assert rr.as_rtftables(df, drop_cols=["c", "a", "c"])[0].column_names == ["b"]
    with pytest.raises(ValueError, match="must leave at least one column"):
        rr.as_rtftables(df, drop_cols=["a", "b", "c"])
    with pytest.raises(ValueError, match="zzz"):
        rr.as_rtftables(df, drop_cols="zzz")


# R test-coverage-edges.R: ".apply_col_drop() reindexes every positional argument"
# (Python's _drop_positional_args() and _reindex_header(); the blank-row
# attribute of R's data frame has no Python form)
def test_col_drop_reindexes_positional_arguments():
    from rtfreporter.adapters import _drop_positional_args, _reindex_header

    names = ["a", "b", "c"]
    ca = {"col_rel_width": [1, 2, 3], "column_widths_twips": [100, 200, 300],
          "col_header_align": ["left", "center", "right"],
          "col_spec": [{"col": 0, "bold": True}, {"col": "b", "italic": True},
                       {"col": 2, "align": "right"}, {"bold": True}],
          "row_title": [0, 2],
          "cell_styles": [None, {"bold": [True, False, True], "other": "x"}]}
    out = _drop_positional_args(ca, names, [1])
    assert out["col_rel_width"] == [1, 3]
    assert out["column_widths_twips"] == [100, 300]
    assert out["col_header_align"] == ["left", "right"]
    # integer `col` is remapped, the dropped name is gone, a col-less spec stays
    assert [s.get("col") for s in out["col_spec"]] == [0, 1, None]
    assert out["row_title"] == [0, 1]
    assert out["cell_styles"][1] == {"bold": [True, True], "other": "x"}
    assert out["cell_styles"][0] is None
    hdr = _reindex_header([HeaderRow(kind="spanning", spans=[SpanCell(1, 2, "BC"),
                                                             SpanCell(0, 0, "A")]),
                           HeaderRow(kind="labels", labels=["A", "B", "C"])], [0, 2])
    assert hdr[1].labels == ["A", "C"]
    # the spanning cell over columns 1-2 shrinks to the surviving column 2 -> 1
    assert [(s.start, s.end, s.label) for s in hdr[0].spans] == [(1, 1, "BC"), (0, 0, "A")]
    # nothing to drop -> unchanged
    assert _drop_positional_args(ca, names, []) == ca


# R test-coverage-edges.R: "the col_header / col_spec / row_title reindexers handle the odd shapes"
# (the col_spec and row_title parts; R's header shapes -- pipe strings, bare
# vectors, legacy from/to cells -- have no Python form)
def test_col_spec_and_row_title_reindexers():
    from rtfreporter.adapters import _drop_positional_args, _reindex_col_spec

    keep = [0, 2]
    assert _reindex_col_spec([{"col": "b", "bold": True}], keep, ["b"]) is None
    assert _reindex_col_spec([{"col": 1, "bold": True}], keep, ["b"]) is None

    def rt(x):
        return _drop_positional_args({"row_title": x}, ["a", "b", "c"], [1])["row_title"]

    assert rt(None) is None
    assert rt(["a", "b"]) == ["a"]
    assert rt("b") is None
    assert rt(1) is None
    assert rt([0, 1, 2]) == [0, 1]


# R test-coverage-edges.R: "as_rtftables(drop_cols = ) hides a column and keeps the others"
def test_as_rtftables_drop_cols():
    d = pd.DataFrame({"g": ["a", "a", "b"], "x": [1, 2, 3], "y": [4, 5, 6]})
    assert rr.as_rtftables(d, drop_cols="g")[0].column_names == ["x", "y"]
    with pytest.raises(ValueError, match="must leave at least one column"):
        rr.as_rtftables(d, drop_cols=["g", "x", "y"])


# R test-coverage-edges.R: "the stub style helpers carry spans and skip inserted label rows"
# (Python's _stub_reindex_style(), one row's style; R's row remapping and span
# marking of inserted label rows are done in other places here)
def test_stub_style_reindex():
    from rtfreporter.adapters import _stub_reindex_style as rm

    assert rm(None, 3, [1, 2], True) is None
    # a leading empty entry for the stub, the hierarchy columns gone
    assert rm({"bold": [True, False, True]}, 3, [1, 2], True) == {"bold": [None, False, True]}
    # layout = "columns": untouched
    assert rm({"bold": [True, False, True]}, 3, [1, 2], False) == {"bold": [True, False, True]}
    # a style that is not a per-column vector is left alone
    assert rm({"bold": True}, 3, [1, 2], True) == {"bold": True}


# R test-coverage-edges.R: ".prepend_stub_header() puts the stub label on the leaf row only"
# (R's NULL / legacy from-to / selector / non-header shapes have no Python form)
def test_prepend_stub_header():
    from rtfreporter.adapters import _prepend_stub_header as ph

    one = ph([HeaderRow(kind="labels", labels=["A", "B"])], "Term")
    assert one[0].labels == ["Term", "A", "B"]
    two = ph([HeaderRow(kind="spanning", spans=[SpanCell(0, 1, "Both")]),
              HeaderRow(kind="labels", labels=["A", "B"])], "Term")
    assert two[1].labels == ["Term", "A", "B"]
    assert (two[0].spans[0].start, two[0].spans[0].end, two[0].spans[0].label) == (0, 0, "")
    assert (two[0].spans[1].start, two[0].spans[1].end) == (1, 2)


# R test-coverage-edges.R: "collapse_repeats() works on a multi-table rtftable and on one table"
def test_collapse_repeats_multi_table():
    d1 = {"g": ["a", "a", "b"], "v": [1, 2, 3]}
    d2 = {"g": ["c", "c"], "v": [4, 5]}
    out = rr.collapse_repeats(rr.rtftable([d1, d2]), cols="g")
    assert [r[0] for r in out.rows] == ["a", None, "b", "c", None]
    single = rr.collapse_repeats(rr.rtftable(d1), cols="g")
    assert [r[0] for r in single.rows] == ["a", None, "b"]
    with pytest.raises(ValueError):
        rr.collapse_repeats(rr.rtftable(d1), cols="nope")


# R test-coverage-edges.R: "font helpers cope with empty and odd font tables"
# (the check_font() and font-table parts; R's .collect_fonts(),
# .build_font_index_map() and the rtfreport object have no Python form)
def test_font_helpers():
    from rtfreporter._fonts import check_font
    from rtfreporter.document import _font_names

    assert _font_names(["Arial", "", "Courier"]) == ["Arial", "Courier"]
    assert _font_names(["Arial", {"name": "Cambria"}, {"name": ""}]) == ["Arial", "Cambria"]
    with pytest.raises(ValueError, match="`font` must be a single font family name"):
        check_font(["A", "B"], "font")
    with pytest.raises(ValueError, match="single font family name"):
        check_font("", "font")
    assert check_font(None, "font") is None


# R test-coverage-edges.R: "listing_col() and listing_spec() refuse malformed arguments"
# (the checks tests/test_listing_args.py does not make, with R's words)
def test_listing_col_and_spec_refusals():
    with pytest.raises(ValueError, match="`sep` must be a single string"):
        rr.listing_col("a", sep=[",", ";"])
    with pytest.raises(ValueError, match="`name` must be a single non-empty string"):
        rr.listing_col("a", name="")
    with pytest.raises(ValueError, match="`name` must be a single"):
        rr.listing_col("a", name=["x", "y"])
    with pytest.raises(ValueError, match="`vars` must be one or more"):
        rr.listing_col([])
    with pytest.raises(ValueError, match="`vars` must be one or more"):
        rr.listing_col(["a", None])
    with pytest.raises(ValueError, match="`width` must be a single positive"):
        rr.listing_col("a", width=0)
    with pytest.raises(ValueError, match="`rel_width` must be a single positive"):
        rr.listing_col("a", rel_width=-1)
    with pytest.raises(ValueError, match="`collapse_repeats` must be True or False"):
        rr.listing_col("a", collapse_repeats=None)
    col = rr.listing_col("a")
    with pytest.raises(ValueError, match="`cols` is required"):
        rr.listing_spec(None)
    with pytest.raises(ValueError, match="`cols` must be a non-empty list"):
        rr.listing_spec([])
    with pytest.raises(ValueError, match=r"`cols\[0\]` must be a listing_col"):
        rr.listing_spec([1])
    with pytest.raises(ValueError, match="`type` must be a single listing-template name"):
        rr.listing_spec(col, type=["a", "b"])
    with pytest.raises(ValueError, match="`spacer` must be True or False"):
        rr.listing_spec(col, spacer="yes")
    # (R's blank_row = NA: Python has no NA, and None is the template's default)
    with pytest.raises(ValueError, match="`spacer_rel_width` must be a single positive"):
        rr.listing_spec(col, spacer_rel_width=0)
    with pytest.raises(ValueError, match="`wrap` must be a function"):
        rr.listing_spec(col, wrap="not a function")
    with pytest.raises(ValueError, match="`record` must be True, False, or a single column name"):
        rr.listing_spec(col, record=3)
    # a single column object and bare names are both accepted
    assert len(rr.listing_spec(col).cols) == 1
    assert [c.name for c in rr.listing_spec(["a", "b"]).cols] == ["a", "b"]
    # two columns built from the same variable get distinct names
    twin = rr.listing_spec([rr.listing_col("a"), rr.listing_col("a")])
    assert [c.name for c in twin.cols] == ["a", "a_1"]
    assert rr.listing_spec(col, record=False).record_col is None
    assert rr.listing_spec(col, record="rec").record_col == "rec"


LISTING = {"USUBJID": ["S1", "S2"], "AGE": [30, None],
           "TERM": ["a very long adverse event term that wraps", None]}


# R test-coverage-edges.R: "listing specs and columns print what they will do"
def test_listing_prints():
    sp = rr.listing_spec([rr.listing_col("USUBJID", label=["Subject", "ID"]),
                          rr.listing_col(["AGE", "TERM"], width=20, sep=" / ")])
    out = _lines(sp)
    assert out == _r("listing_spec")
    assert out[0] == "<rtf_listing_spec>"
    assert any("AGE  <- AGE / TERM  [wrap 20]" in x for x in out)
    assert _lines(rr.listing_spec("a", record=False)) == _r("listing_norec")
    cl = _lines(sp.cols[0])
    assert cl == _r("listing_col")
    assert cl[0] == "<rtf_listing_col>"
    assert _lines(rr.listing_col("z")) == _r("listing_col_z")
    fo = _lines(rr.fit_listing_widths(pd.DataFrame(LISTING), sp, total_width=60))
    assert fo == _r("listing_fitted")
    assert any(re.search(r"fitted  : \d+ \+ 1 gutter of 60 characters", x) for x in fo)


# R test-coverage-edges.R: "build_listing() copes with empty, one-row and missing data and says what it refuses"
def test_build_listing_edges():
    sp = rr.listing_spec([rr.listing_col("USUBJID"),
                          rr.listing_col(["AGE", "TERM"], width=20, sep=" / ")])
    d = pd.DataFrame(LISTING)
    both = rr.build_listing(d, sp)
    empty = rr.build_listing(d.iloc[0:0], sp)
    assert len(empty.rows) == 0
    assert ".rtf_record" in empty.column_names
    assert empty.column_names == both.column_names
    one = rr.build_listing(d.iloc[0:1], sp)
    rec = one.column_names.index(".rtf_record")
    assert all(r[rec] == 1 for r in one.rows)
    assert len(one.rows) > 1                       # the long term wrapped
    assert sorted({r[rec] for r in both.rows}) == [1, 2]
    # R: "`data` must be a data.frame or tibble" (Python's inputs are its own)
    with pytest.raises(TypeError, match="`data` must be"):
        rr.build_listing(3, sp)
    with pytest.raises(ValueError, match="`spec` must be a listing_spec"):
        rr.build_listing(d, [])
    with pytest.raises(ValueError, match="already been through build_listing"):
        rr.build_listing(both, sp)
    clash = rr.listing_spec([rr.listing_col("USUBJID")], record="USUBJID")
    with pytest.raises(ValueError, match="collides with a printed column"):
        rr.build_listing(d, clash)


def _tfl_dir(tmp_path):
    d = tmp_path / "tfl"
    d.mkdir()
    for t in ("14.1.1", "14.2.1"):
        doc = (rr.rtf_document()
               .rtf_tables(pd.DataFrame({"Parameter": ["Age"], "Value": ["75.1"]}))
               .rtf_titles([[f"Table {t}", "Safety Population"]]))
        doc.generate_rtfreport(str(d / f"t{t.replace('.', '_')}.rtf"), overwrite=True)
    return d


# R test-coverage-edges.R: "assemble_folder() names a missing or empty folder and a bad spec file"
# (the parts not in tests/test_final_choices_vs_r.py / test_assemble_extra.py)
def test_assemble_folder_csv_spec(tmp_path):
    import csv

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(Exception, match="No RTF files found"):
        rr.assemble_folder(str(empty))
    d = _tfl_dir(tmp_path)
    spec_csv = d / "toc.csv"
    toc = rr.assemble_folder(str(d), spec_file=str(spec_csv))
    assert spec_csv.exists()
    assert len(toc) == 2
    with open(spec_csv, newline="", encoding="utf-8") as f:
        assert [r["file"] for r in csv.DictReader(f)] == [r["file"] for r in toc]
    # the folder scan ignores the .csv it just wrote and is in natural order
    toc = rr.assemble_folder(str(d))
    assert [Path(r["file"]).name for r in toc] == ["t14_1_1.rtf", "t14_2_1.rtf"]


# R test-coverage-edges.R: "assemble_rtf(toc = ) checks the table before it assembles"
# (the parts not in tests/test_assemble_toc_table.py)
def test_assemble_rtf_toc_checks(tmp_path):
    d = _tfl_dir(tmp_path)
    toc = rr.assemble_folder(str(d))
    out = str(tmp_path / "book.rtf")
    gone = [dict(r) for r in toc]
    gone[0]["file"] = str(d / "gone.rtf")
    with pytest.raises(FileNotFoundError, match=r"names missing file\(s\):"):
        rr.assemble_rtf(toc=gone, output_file=out)
    with pytest.raises(ValueError, match="needs the column `file`"):
        rr.assemble_rtf(toc=[{k: v for k, v in r.items() if k != "file"} for r in toc],
                        output_file=out)
    assert not Path(out).exists()
    assert rr.assemble_rtf(toc=toc, output_file=out) == out
    assert Path(out).exists()
    with pytest.raises(FileExistsError, match="already exists. Set overwrite=True"):
        rr.assemble_rtf(toc=toc, output_file=out)
    assert rr.assemble_rtf(toc=toc, output_file=out, overwrite=True) == out
    # the `order` column decides the sequence
    rev = [dict(r, order=o) for r, o in zip(toc, (2, 1), strict=True)]
    out2 = str(tmp_path / "book2.rtf")
    rr.assemble_rtf(toc=rev, output_file=out2)
    txt = Path(out2).read_text(encoding="ascii")
    assert txt.index("14.2.1") < txt.index("14.1.1")


def _edge_tbl():
    d = pd.DataFrame({"a": ["x", "y", "z"], "b": [1, 2, 3], "c": [1.5, 2.5, 3.5]})
    return rr.set_col_header(rr.rtftable(d), ["A", "B", "C"])


def _bold_rows(t):
    return [i for i, r in enumerate(t.cell_styles or [])
            if r is not None and r.get("bold") is not None and any(r["bold"])]


# R test-coverage-edges.R: "style_body(rows = ) accepts every selector and names a bad one"
# (the parts not in tests/test_style_verbs.py::test_style_body_rows; R's
# formula selectors are R-only)
def test_style_body_selectors_and_refusals():
    t1 = _edge_tbl()
    assert _bold_rows(rr.style_body(t1, rows=lambda df: df["b"] == 2, bold=True)) == [1]
    # an unsorted vector of positions
    assert _bold_rows(rr.style_body(t1, rows=[2, 0], bold=True)) == [0, 2]
    # R: "predicate must return a logical vector of length nrow(data) (3); got
    # logical of length 2", in Python's words
    with pytest.raises(ValueError, match=r"predicate must return a list of bools of length "
                                         r"the number of body rows \(3\); got one of length 2"):
        rr.style_body(t1, rows=lambda df: [True, False], bold=True)
    with pytest.raises(ValueError, match="list of bools must have length 3 .*got 2"):
        rr.style_body(t1, rows=[True, False], bold=True)
    for bad in ([8], [-1]):
        with pytest.raises(ValueError, match=r"positions must be in 0\.\.2"):
            rr.style_body(t1, rows=bad, bold=True)
    with pytest.raises(ValueError, match="must be None, 0-based row positions, a list of bools, "
                                         "or a predicate function"):
        rr.style_body(t1, rows="x", bold=True)


# R test-coverage-edges.R: "style_body(rows = ) selects across the tables of a multi-table rtftable"
def test_style_body_multi_table():
    m = rr.rtftable([{"g": ["a", "b"], "v": [1, 2]}, {"g": ["c", "d", "e"], "v": [3, 4, 5]}])
    out = rr.style_body(m, rows=lambda r: r["v"] % 2 == 0, bold=True)
    assert isinstance(out, rr.RtfTable)
    assert _bold_rows(out) == [1, 3]
    with pytest.raises(ValueError, match=r"positions must be in 0\.\.4"):
        rr.style_body(m, rows=[0, 5], bold=True)


# R test-coverage-edges.R: "style_header() promotes, patches and warns where it must"
def test_style_header_promotes_patches_and_warns():
    t1 = _edge_tbl()
    # no header of its own: the columns' names are made its header (#749)
    styled = rr.style_header(rr.rtftable({"a": [1]}), bold=True)
    assert [r.labels for r in styled.col_header] == [["a"]]
    with pytest.raises(ValueError, match=r"`style_header\(row=\)` must be in 0\.\.0"):
        rr.style_header(t1, row=4, bold=True)
    with pytest.raises(ValueError, match="bold"):
        rr.style_header(t1, bold="yes")
    # a border on a labels row turns it into cells; the label is recycled
    b = rr.style_header(t1, cols=1, border=rr.rtf_border(bottom=True), label="Bee")
    cells = b.col_header[0]
    assert cells.kind == "spanning"
    assert [c.label for c in cells.spans] == ["A", "Bee", "C"]
    assert cells.spans[1].border is not None
    # text styling on a labels row lives on the column, shared by all label rows
    two = rr.set_col_header(t1, rr.rtf_col_header(["a1", "b1", "c1"], ["a", "b", "c"]))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        rr.style_header(two, bold=True)
    assert w and all("shared by ALL label rows" in str(x.message) for x in w)
    one = rr.style_header(t1, cols=0, bold=True, italic=True, align="left")
    assert one.col_spec[0].header_bold is True
    assert one.col_spec[0].header_italic is True
    assert one.col_spec[0].header_align == "left"
    # a cell row: only intersecting cells change; none -> a warning, no change
    sp = rr.rtftable(pd.DataFrame({"a": ["x"], "b": [1], "c": [1.5]}))
    sp.col_header = [HeaderRow(kind="spanning", spans=[SpanCell(0, 0, "One")])]
    with pytest.warns(UserWarning, match="no header cells intersect the requested columns"):
        none = rr.style_header(sp, row=0, cols=2, bold=True)
    assert none.col_header == sp.col_header
    hit = rr.style_header(sp, row=0, cols=0, label="Uno", bold=True, italic=True,
                          underline=True, align="right", border=rr.rtf_border(top=True))
    cell = hit.col_header[0].spans[0]
    assert cell.label == "Uno"
    assert cell.bold and cell.italic and cell.underline
    assert cell.align == "right"


# R test-coverage-edges.R: "style_cols() validates and records the column's look"
def test_style_cols_records_the_look():
    t1 = _edge_tbl()
    with pytest.raises(ValueError, match='must be "left", "center", or "right"'):
        rr.style_cols(t1, cols="a", header_align="middle")
    out = rr.style_cols(t1, cols="b", header_align="right", header_bold=True,
                        header_italic=True, border=rr.rtf_border(bottom=True),
                        underline=True, indent_twips=100)
    assert out.col_spec[1].header_align == "right"
    assert out.col_spec[1].header_bold is True
    assert out.col_spec[1].header_italic is True
    assert out.col_spec[1].border is not None
    # the other columns keep their defaults
    assert out.col_spec[0].header_align == t1.col_spec[0].header_align
    with pytest.raises(ValueError, match="nope"):
        rr.style_cols(t1, cols="nope", bold=True)


# R test-coverage-edges.R: "set_col_header() and rtf_columns() say what is wrong with their input"
# (the parts not in the tests the inventory names)
def test_set_col_header_align_and_rtf_columns():
    t1 = _edge_tbl()
    with pytest.raises(ValueError, match="the label row has 2 labels but the table has 3 "
                                         "printed columns"):
        rr.set_col_header(t1, ["A", "B"])
    with pytest.raises(ValueError, match=r"`set_col_header\(align=\)` must have length 1 or 3"):
        rr.set_col_header(t1, ["A", "B", "C"], align=["left", "right"])
    with pytest.raises(ValueError, match='values must be "left", "center", or "right"'):
        rr.set_col_header(t1, ["A", "B", "C"], align="mid")
    aligned = rr.set_col_header(t1, ["A", "B", "C"], align=["left", "center", "right"])
    assert aligned.col_spec[2].header_align == "right"
    added = rr.add_header_row(t1, ["X", "Y", "Z"])
    assert added.col_header[0].labels == ["X", "Y", "Z"]
    assert added.col_header[1].labels == ["A", "B", "C"]
    assert rr.rtf_columns(t1) == ["a", "b", "c"]
    assert rr.rtf_columns([]) == []
    assert rr.rtf_columns([t1, t1]) == ["a", "b", "c"]
    with pytest.raises((TypeError, ValueError), match="expects"):
        rr.rtf_columns(["a"])
    with pytest.raises(ValueError, match="`pos` start must be <= end"):
        rr.col_cell((2, 0), "x")


# R test-coverage-edges.R: "a multi-table rtftable renders every constituent table with its header"
def test_multi_table_renders_each_table():
    tbl = rr.rtftable([pd.DataFrame({"a": ["x1", "x2"], "b": [1, 2]}),
                       pd.DataFrame({"a": ["y1"], "b": [3]})], col_header=["AAA", "BBB"])
    txt = _out(tbl)
    assert txt == _golden("multi_table")
    assert all(s in txt for s in ("x1", "x2", "y1", "AAA", "BBB"))
    assert txt.count("AAA") >= 2


# R test-coverage-edges.R: "section templates, per-page sections and watermarks reach the file"
# (the parts not in tests/test_sections_vs_r.py: auto sections with no
# template, a template with plain content, the watermark)
def test_section_templates_reach_the_file():
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2]})

    def hdr(s):
        return rr.rtf_header(rows=[{"l": s}])

    doc = (rr.rtf_document()
           .rtf_section(page=None, header=hdr("StudyHdr"), watermark=rr.rtf_watermark("DRAFTMARK"))
           .rtf_section(page=2, header=hdr("SecondHdr"), watermark=None)
           .rtf_tables({"Table A": d, "Table B": d}, auto_section=True))
    txt = _out(doc)
    assert "StudyHdr" in txt and "SecondHdr" in txt and "DRAFTMARK" in txt
    assert "Table B" not in txt
    assert txt.count("sectd") == 2
    assert "OnlyOne" in _out(rr.rtf_document().rtf_tables({"OnlyOne": d}, auto_section=True))
    plain = rr.rtf_document().rtf_section(page=None, header=hdr("TemplateOnly")).rtf_tables([d])
    assert "TemplateOnly" in _out(plain)


# R test-coverage-edges.R: "a table's own width settings size the title block and the cells"
# (through a document with titles and footnotes; tests/test_page.py checks the
# cell edges alone)
def test_table_width_settings_in_a_document():
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2]})

    def doc(tbl):
        return (rr.rtf_document().rtf_tables(tbl).rtf_titles(["A title"])
                .rtf_footnotes(["A footnote"]))

    fixed = _out(doc(rr.rtftable(d, column_widths_twips=[2000, 2000])))
    assert "\\cellx2000" in fixed and "\\cellx4000" in fixed
    total = _out(doc(rr.rtftable(d, table_width_twips=5000)))
    assert "\\cellx5000" in total
    half = _out(doc(rr.rtftable(d, table_width_pct=50)))
    assert half != total
    assert "A footnote" in half


# R test-coverage-edges.R: "empty tables and tables with no columns still produce a file"
def test_empty_tables_produce_a_file():
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2]})
    no_rows = _out(rr.rtftable(d.iloc[0:0]))
    assert no_rows == _golden("no_rows")
    assert no_rows.startswith("{\\rtf1")
    assert _out(rr.rtftable(d[[]])).startswith("{\\rtf1")
    one_row = _out(rr.rtftable(d.iloc[0:1]))
    assert one_row == _golden("one_row")
    one_col = _out(rr.rtftable(d[["a"]]))
    assert one_col == _golden("one_col")
    assert "\\cellx3" not in one_col


# R test-coverage-edges.R: "print.rtf_document() shows the layout: contents, pages and sizes"
def test_document_print_layout():
    d = pd.DataFrame({"a": ["x"]})
    out = _lines(rr.rtf_document().rtf_tables([d, d]))
    assert out == _r("doc_two")
    assert out[0] == "rtf_document: 2 blocks on 2 pages (letter landscape, 9 pt)"
    assert out[1] == " page 1  [sec 1]  rtftable 1 row"
    assert re.match(r"^ page 2 +rtftable 1 row$", out[2])
    sized = _lines(rr.rtf_document(page=rr.rtf_page(width_in=8.5, height_in=11)))
    assert sized == _r("doc_sized") == ["rtf_document: no contents yet (8.5 x 11 in, 9 pt)"]


def _jpeg(units=None, xd=300, yd=300, extra=b"", rst=False):
    """R's edge_jpeg(): SOI, an optional JFIF APP0, an optional extra segment,
    SOF0 (height 7, width 9), EOI."""
    app0 = b"" if units is None else (
        b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + bytes([1, 1, units])
        + struct.pack(">HH", xd, yd) + b"\x00\x00")
    sof = (b"\xff\xc0" + struct.pack(">H", 17) + bytes([8]) + struct.pack(">HH", 7, 9)
           + bytes([3, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1]))
    return b"\xff\xd8" + (b"\xff\xd3" if rst else b"") + extra + app0 + sof + b"\xff\xd9"


# R test-coverage-edges.R: "JPEG density comes from the JFIF segment, in dpi or dots per cm"
# (the parts not in tests/test_figure.py)
def test_jpeg_density_and_dims():
    from rtfreporter.figure import _read_jpeg_density as rd
    from rtfreporter.figure import _read_jpeg_dims

    assert rd(_jpeg(units=1)) == (300, 300)
    assert rd(_jpeg(units=2, xd=100, yd=200)) == pytest.approx((254, 508))
    assert rd(_jpeg(units=0)) is None
    assert rd(_jpeg(units=None)) is None
    assert rd(_jpeg(units=1, rst=True)) == (300, 300)
    # another APP segment before the JFIF one is skipped by its length
    assert rd(_jpeg(units=None, extra=b"\xff\xe1\x00\x06" + bytes([1, 2, 3, 4]))) is None
    assert _read_jpeg_dims(_jpeg(units=1)) == (9, 7)
    with pytest.raises(ValueError, match="SOF"):
        _read_jpeg_dims(bytes([0xFF, 0xD8, 0xFF, 0xD9, 1, 2, 3, 4, 5, 6]))


def _png(phys=None, truncated=False):
    """R's edge_png(): IHDR 4 x 3, a tEXt chunk, an optional pHYs, IDAT, IEND
    (CRCs zero, as R writes them)."""
    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + b"\x00\x00\x00\x00"

    ihdr = chunk(b"IHDR", struct.pack(">II", 4, 3) + bytes([8, 2, 0, 0, 0]))
    if phys is None:
        p = b""
    elif truncated:
        p = struct.pack(">I", 9) + b"pHYs" + struct.pack(">I", 1)
    else:
        p = chunk(b"pHYs", struct.pack(">II", phys[0], phys[1]) + bytes([phys[2]]))
    return (b"\x89PNG\r\n\x1a\n" + ihdr + chunk(b"tEXt", b"Comment\x00hi") + p
            + chunk(b"IDAT", b"\x00") + chunk(b"IEND", b""))


# R test-coverage-edges.R: "PNG density comes from the pHYs chunk when it counts dots per metre"
# (the parts not in tests/test_figure.py)
def test_png_density_and_dims():
    from rtfreporter.figure import _read_png_density as rd
    from rtfreporter.figure import _read_png_dims

    assert rd(_png((11811, 11811, 1))) == pytest.approx((11811 * 0.0254, 11811 * 0.0254))
    assert rd(_png((1, 1, 0))) is None
    assert rd(_png((0, 5, 1))) is None
    assert rd(_png(None)) is None
    assert rd(_png((1,), truncated=True)) is None
    assert _read_png_dims(_png((11811, 11811, 1))) == (4, 3)


# R test-coverage-edges.R: "plot objects are drawn into a PNG, and the options are checked"
# (the parts not in tests/test_rtfplot_objects.py / test_figure.py)
def test_rtfplot_records_dpi_and_refuses(tmp_path):
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = rr.rtfplot(lambda: plt.plot([1, 2, 3]), render_width=2, render_height=2,
                     render_dpi=100)
    assert fig.dpi_x == 100
    assert (fig.img_width, fig.img_height) == (200, 200)
    with pytest.raises(ValueError, match="`render_width` must be a single positive number"):
        rr.rtfplot(lambda: None, render_width=0)
    with pytest.raises(FileNotFoundError, match="Image file not found"):
        rr.rtfplot(str(tmp_path / "missing.png"))
    gif = tmp_path / "x.gif"
    gif.write_bytes(bytes(range(1, 11)))
    with pytest.raises(ValueError, match="rtfplot supports PNG and JPEG files only"):
        rr.rtfplot(str(gif))


# R test-coverage-edges.R: "rtf_header_source() refuses what is not a table and a bad stub"
# (list(1) and list() -- the rest is in tests/test_post_hoc.py)
def test_rtf_header_source_refuses_non_tables():
    msg = r"`rtf_header_source\(\)` expects an RtfTable or a list of RtfTable pages"
    for bad in (1, [1], []):
        with pytest.raises(TypeError, match=msg):
            rr.rtf_header_source(bad)
    t1 = rr.rtftable({"a": [1], "b": [2]})
    with pytest.raises(ValueError, match="`stub` must be valid column name"):
        rr.rtf_header_source(t1, add_span_level=True, stub="zz")


def _hs_table():
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "c": [1.5, 2.5]})
    red = rr.rtf_border(bottom=rr.rtf_border_line("double", 30, color="#FF0000"))
    t = rr.rtftable(d, col_header=rr.rtf_col_header(
        [rr.col_cell(0, "One", align="right", bold=True, italic=True, underline=True,
                     border=red),
         rr.col_cell((1, 2), "Two")],
        ["a", "b", "c"]))
    return rr.style_zone(t, header=rr.rtf_border(bottom=True))


# R test-coverage-edges.R: "rtf_header_source() writes cells, borders and levels of detail"
# (R's fragments, in the Python code the function writes)
def test_rtf_header_source_fragments():
    t1 = _hs_table()
    explicit = rr.rtf_header_source(t1)
    assert explicit.startswith("tbl = set_col_header(")
    assert ('col_cell("a", "One", align="right", bold=True, italic=True, underline=True'
            in explicit)
    assert 'rtf_border_line("double", 30, color="#FF0000")' in explicit
    assert 'col_cell(("b", "c"), "Two")' in explicit
    assert "style_zone(tbl, header=rtf_border(" in explicit
    all_lvl = rr.rtf_header_source(t1, level="all")
    assert 'col_cell(("b", "c"), "Two", align="center", bold=False' in all_lvl
    assert 'align=["left", "center", "center"]' in all_lvl
    assert 'rtf_border_line("single", 15)' in all_lvl
    bare = rr.rtf_header_source(t1, snippet=False, level="default")
    assert bare.startswith("rtf_col_header(")
    assert "set_col_header" not in bare
    assert '"Two", align="center"' in bare
    scaffold = rr.rtf_header_source(t1, snippet=False, add_span_level=True, stub="a")
    assert 'col_cell("a", ""), col_cell(("b", "c"), "")' in scaffold
    # the original rows follow the scaffold row
    assert scaffold.index('"One"') > scaffold.index('col_cell(("b", "c"), "")')


# R test-coverage-edges.R: "rtf_header_source() handles tables without an explicit header or with header_align"
def test_rtf_header_source_fallbacks():
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "c": [1.5, 2.5]})
    none = rr.rtf_header_source(rr.rtftable(d), snippet=False)
    assert '{"a": "a", "b": "b", "c": "c"}' in none
    # a multi-table rtftable shows its first table's header
    multi = rr.rtf_header_source(rr.rtftable([d, d], col_header=["A", "B", "C"]), snippet=False)
    assert '{"a": "A", "b": "B", "c": "C"}' in multi
    # a header alignment that differs from the data alignment is written out
    al = rr.rtf_header_source(rr.rtftable(d, col_header=["A", "B", "C"], col_header_align="left"))
    assert 'align=["left", "left", "left"]' in al
    # a list of pages reads the first page
    assert rr.rtf_header_source(rr.as_rtftables(d), snippet=False).startswith("rtf_col_header(")


# R test-coverage-edges.R: "gt colours become #RRGGBB, or NA when they cannot"
# (a vector of two colours and "" -- the rest is in tests/test_gt_adapter.py)
def test_gt_normalize_color_edges():
    from rtfreporter.gt_adapter import _normalize_color as nc

    assert nc(["red", "blue"]) is None
    assert nc("") is None
    assert nc("#ff0000") == "#FF0000"


def _span_tbl():
    d = pd.DataFrame({"a": ["x", "y", "z"], "b": [1, 2, 3], "c": [1.5, 2.5, 3.5]})
    return rr.rtftable(d, col_header=rr.rtf_col_header(
        [rr.col_cell(0, "One"), rr.col_cell((1, 2), "Two and a very long spanner label")],
        ["a", "b", "c\nline2"]))


# R test-coverage-edges.R: "print(rtftable) previews a spanning header, a split label and 'n' rows"
# (n = 0, n = NA (None here) and n = 1 against R's text; the rest is in
# tests/test_r_print_methods.py)
def test_print_n_rows():
    t1 = _span_tbl()

    def preview(key):
        # R's print(n = ) is the preview, then the metadata block that
        # format(n=) leaves out
        v = _r(key)
        return v[:v.index("")]

    saved = _ascii()
    try:
        assert _lines(t1) == _r("span_default")
        few = t1.format(n=1)
        assert few == preview("span_n1")
        assert any("(2 more rows)" in x for x in few)
        assert t1.format(n=None) == preview("span_na")
        none = t1.format(n=0)
        assert none == preview("span_n0")
        assert any("(3 more rows)" in x for x in none)
    finally:
        rr.rtfreporter_options(**saved)


# R test-coverage-edges.R: "the console preview draws the rule styles, and nothing for no columns"
def test_console_rule_styles():
    from rtfreporter._print import _rule_char

    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2]})

    def rule(style):
        t = rr.style_zone(rr.rtftable(d, col_header=["A", "B"]),
                          header=rr.rtf_border(bottom=rr.rtf_border_line(style)))
        return _lines(t)

    for ascii in (True, False):
        saved = _ascii(ascii)
        try:
            for s in ("double", "thick", "single", "none"):
                assert rule(s) == _r(f"rule_{s}{'_ascii' if ascii else ''}"), s
        finally:
            rr.rtfreporter_options(**saved)
    saved = _ascii()
    try:
        assert re.fullmatch("=+", rule("double")[2])
        assert re.fullmatch("-+", rule("single")[2])
        assert rule("none")[2].startswith("x")
    finally:
        rr.rtfreporter_options(**saved)
    assert _rule_char(None, True) is None
    assert _rule_char(rr.rtf_border_line("none"), False) is None
    assert _rule_char(rr.rtf_border_line("double"), False) == "="
    assert _lines(rr.rtftable(d[[]])) == _r("zero_cols")
    zero_rows = _lines(rr.rtftable(d.iloc[0:0]))
    assert zero_rows == _r("zero_rows")
    assert any("0 rows x 2 columns" in x for x in zero_rows)
    multi = _lines(rr.rtftable([d, d.iloc[0:1]], col_header=["A", "B"]))
    assert multi == _r("two_tables")
    assert any("2 tables" in x for x in multi)


# R test-coverage-edges.R: "as_rtftables() names a split or collapse column that is not there"
def test_as_rtftables_names_a_missing_column():
    d = pd.DataFrame({"g": ["a", "a", "b", "b", "c"], "v": [1, 2, 3, 4, 5]})
    with pytest.raises(ValueError, match='`split_rows` is required when split = "rows"'):
        rr.as_rtftables(d, split="rows")
    with pytest.raises(ValueError, match='`max_rows` is required when split = "group_safe"'):
        rr.as_rtftables(d, split="group_safe")
    with pytest.raises(ValueError, match=r"`group_col` index 8 out of range \(0\.\.1\)"):
        rr.as_rtftables(d, split="by_value", group_col=8)
    with pytest.raises(ValueError, match="nope"):
        rr.as_rtftables(d, split="by_value", group_col="nope")
    with pytest.raises(ValueError, match=r"`collapse_repeats` index 8 out of range \(0\.\.1\)"):
        rr.as_rtftables(d, collapse_repeats=8)
    with pytest.raises(ValueError, match="`collapse_repeats` column 'nope' not found in the table"):
        rr.as_rtftables(d, collapse_repeats="nope")
    # R: "`as_rtftables()` supports gt_tbl, gt_group, ..." (Python's inputs are its own)
    with pytest.raises(TypeError, match=r"as_rtftables\(\) input must be"):
        rr.as_rtftables(5)


# R test-coverage-edges.R: "as_rtftables() makes one page of an empty, one-row or one-column data frame"
def test_as_rtftables_small_frames():
    d = pd.DataFrame({"g": ["a", "a", "b"], "v": [1, 2, 3]})
    for x in (d.iloc[0:0], d.iloc[0:1], d[["g"]]):
        pages = rr.as_rtftables(x)
        assert len(pages) == 1
        assert isinstance(pages[0], rr.RtfTable)
        assert len(pages[0].rows) == len(x)
    txt = _out(rr.as_rtftables(d.iloc[0:1]))
    assert txt == _golden("one_row_pages")
    # a long text cell goes into the file whole
    long = pd.DataFrame({"t": ["long words " * 60]})
    assert "long words " * 60 in _out(rr.as_rtftables(long))


# R test-coverage-edges.R: "paginate_cols() explains a bad `cut_by`, an unknown `at` and an empty cut"
def test_paginate_cols_refusals_and_edges():
    d = pd.DataFrame({"id": ["s1", "s2"], "P____D1": [1, 2], "P____D2": [3, 4],
                      "Q____D1": [5, 6], "Q____D2": [7, 8]})
    t1 = rr.rtftable(d, col_header=["ID", "D1", "D2", "D1", "D2"])
    with pytest.raises(ValueError, match=r"`cut_by` must be a list of column blocks, a single "
                                         r"separator found in the column names, or one key per "
                                         r"column \(5\)"):
        rr.paginate_cols(t1, cut_by=["a", "b"])
    with pytest.raises(ValueError, match="`cut_by` left no columns to split: every column is "
                                         "a kept column"):
        rr.paginate_cols(t1, cut_by="____", keep=[0, 1, 2, 3, 4])
    with pytest.raises(ValueError, match=r"`paginate_cols\(at\)` index 8 out of range \(0\.\.4\)"):
        rr.paginate_cols(t1, at=8)
    with pytest.raises(ValueError, match=r"One of `at` \(the columns to cut before\), `cut_by` "
                                         r"or `every` is required"):
        rr.paginate_cols(t1)
    # one key per column is accepted, and the kept column is on every page
    pages = rr.paginate_cols(t1, cut_by=[None, "P", "P", "Q", "Q"])
    assert [p.column_names for p in pages] == [["id", "P____D1", "P____D2"],
                                               ["id", "Q____D1", "Q____D2"]]
    # absolute column widths follow their columns onto each page
    cut = rr.paginate_cols(rr.rtftable(d, column_widths_twips=[1000] * 5), at=2)
    assert cut[1].column_widths_twips == [1000] * 4
    # a wider second block is said, not hidden
    with pytest.warns(UserWarning, match="column block 2 totals more than block 1"):
        rr.paginate_cols(t1, at=2)


# R test-coverage-edges.R: "a named header row says which column it could not place"
# (Python's dict rows name every label, so R's mixed rows -- "matches 2
# columns", "label #4", "targeted twice" -- have no Python form, see
# docs/r-differences.md; R's .int_runs_text() is internal)
def test_header_names_that_cannot_be_placed():
    d = pd.DataFrame({"a": [1, 2], "b": [3, 4], "b2": [5, 6]})
    with pytest.raises(ValueError, match='col_header: unknown column name "zzz". Available: '
                                         '"a", "b", "b2"'):
        rr.rtftable(d, col_header={"a": "A", "zzz": "Z"})

    def hdr(pos, data=d):
        return rr.rtftable(data, col_header=rr.rtf_col_header([rr.col_cell(pos, "Z")],
                                                              list(data.columns)))

    with pytest.raises(ValueError, match='`pos` column name "zzz" not found in data columns. '
                                         'Available: "a", "b", "b2"'):
        hdr("zzz")
    dup = pd.DataFrame([[1, 2, 3]], columns=["a", "x", "x"])
    with pytest.raises(ValueError, match=r'`pos` column name "x" is ambiguous \(matches 2 '
                                         r'columns\)'):
        hdr("x", dup)
    span = hdr(("a", "b")).col_header[0].spans[0]
    assert (span.start, span.end) == (0, 1)
    sel = hdr(lambda nm: [n == "b" for n in nm]).col_header[0].spans
    assert [(s.start, s.end, s.label) for s in sel if s.label == "Z"] == [(1, 1, "Z")]
    for bad in (None, [0, 1, 2]):
        with pytest.raises(ValueError, match="`pos` must be a number or a column name of "
                                             "length 1 or 2"):
            rr.col_cell(bad, "x")


# R test-coverage-edges.R: "fit_listing_widths() refuses a bad page, width or font and writes pasteable code"
# (listing_code() writes Python here, docs/r-differences.md; the fitted widths
# are R's)
def test_fit_listing_widths_refusals_and_code():
    d = pd.DataFrame({"USUBJID": ["S1", "S2"], "AGE": [30, None],
                      "TERM": ["a very long adverse event term that wraps again", "short"]})
    sp = rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col(["AGE", "TERM"], sep=" / "),
                          rr.listing_col("AGE", label=["A", "B"], width=6, rel_width=2,
                                         align="right", layout="flow", collapse_repeats=True)],
                         sep=", ", spacer=False, record="REC",
                         wrap=lambda text, width, sep, layout: [text])
    with pytest.raises(ValueError, match=r"`page` must be an rtf_page\(\) object or a dict of "
                                         r"page settings"):
        rr.fit_listing_widths(d, sp, page=3)
    for bad in (-1, [1, 2]):
        with pytest.raises(ValueError, match="`total_width` must be a single positive number "
                                             "of characters"):
            rr.fit_listing_widths(d, sp, total_width=bad)
    with pytest.raises(ValueError, match=r"leaves 7 for the 2 column\(s\) to be fitted, which "
                                         r"cannot each be 6 wide"):
        rr.fit_listing_widths(d, sp, page=rr.rtf_page(margin_left_in=5, margin_right_in=5))
    fitted = rr.fit_listing_widths(d, sp, total_width=40)
    want = json.loads((G / "fit.json").read_text(encoding="utf-8"))
    assert [c.width for c in fitted.cols] == want["width"]
    assert [c.rel_width for c in fitted.cols] == want["rel_width"]
    assert [c.label for c in fitted.cols] == want["label"]
    code = rr.listing_code(fitted)
    assert "custom `wrap` function, which cannot be" in code
    assert "listing_col('USUBJID', width=" in code
    assert "label='A\\nB'" in code
    assert "collapse_repeats=True" in code
    assert "record='REC'" in code
    assert "spacer=False" in code
    assert "listing_spec([" in code.split("\n")
    # the code of an unfitted spec leaves the widths alone
    plain = rr.listing_code(sp)
    assert f"rel_width={want['rel_width'][0]:g}" not in plain
    with pytest.raises(ValueError, match=r"`spec` must be a listing_spec\(\); got 'list'"):
        rr.listing_code([])


# R test-coverage-edges.R: "set_col_header(values = ) matches pages to rows and says when it falls back"
def test_set_col_header_values_by_page(capsys):
    d = pd.DataFrame({"a": ["x"], "b": [1]})
    pages = rr.as_rtftables({"A": d, "B": d})
    hdr = ["Item", "N={n}"]
    by_name = rr.set_col_header(pages, hdr, by="name",
                                values=pd.DataFrame({"name": ["A", "B"], "n": [10, 20]}))
    assert by_name[0].col_header[0].labels == ["Item", "N=10"]
    assert by_name[1].col_header[0].labels == ["Item", "N=20"]
    # R: "`values` must be a data.frame: one row per page key, one column per token"
    with pytest.raises(ValueError, match="`values` must be a .*one row per page key, one "
                                         "column per token"):
        rr.set_col_header(pages, hdr, values={"n": 1})
    with pytest.raises(ValueError, match="`values` has no key column `bogus`.  Name the key "
                                         "column after the axis it matches: `group`, `rows`, "
                                         "`name`"):
        rr.set_col_header(pages, hdr, by="bogus", values=pd.DataFrame({"n": [1]}))
    with pytest.raises(ValueError, match=r'`by`: "bogus" is not a page axis \(group, rows, '
                                         r'name\)'):
        rr.set_col_header(pages, hdr, by="bogus",
                          values=pd.DataFrame({"bogus": ["A", "B"], "n": [1, 2]}))
    # pages with no group of their own match "group" on the page name, and say so
    capsys.readouterr()
    got = rr.set_col_header(pages, hdr, values=pd.DataFrame({"group": ["A", "B"], "n": [1, 2]}))
    assert 'no group axis, so `by = "group"` matches on the page name instead' \
        in capsys.readouterr().err
    assert got[1].col_header[0].labels == ["Item", "N=2"]


# R test-coverage-edges.R: "border sides map to line types, weights and colours"
# (Python's _side_spec() gives matplotlib's line styles for R's lty; a missing
# side is never passed to it)
def test_border_side_line_styles():
    from rtfreporter._print import _side_spec as sl

    assert sl(rr.rtf_border_line("dash")) == {"ls": "--", "lw": 1, "color": "black"}
    assert sl(rr.rtf_border_line("dot", color="#FF0000")) == {"ls": ":", "lw": 1,
                                                               "color": "#FF0000"}
    assert sl(rr.rtf_border_line("thick"))["lw"] == 3
    assert sl(rr.rtf_border_line("double"))["lw"] == 2
    assert sl(rr.rtf_border_line("single"))["ls"] == "-"


# R test-coverage-edges.R: "plot(rtftable) draws a header with spanning cells and a last-row rule"
def test_plot_spanning_header_and_rules():
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from rtfreporter._print import _draw_side, _draw_vside

    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "c": [1.5, 2.5]})
    tbl = rr.style_zone(
        rr.rtftable(d, col_header=rr.rtf_col_header([rr.col_cell(0, "One"),
                                                     rr.col_cell((1, 2), "Two")],
                                                    ["a", "b", "c"])),
        header=rr.rtf_border(top=True, bottom=True), last_row=rr.rtf_border(bottom=True))
    ax = tbl.plot()
    assert ax is not None
    # vertical and horizontal rules, plain and double, are drawn without error
    _, ax2 = plt.subplots()
    _draw_vside(ax2, rr.rtf_border_line("double"), 0, 1, 0.5)
    _draw_vside(ax2, rr.rtf_border_line("single"), 0, 1, 0.5)
    _draw_vside(ax2, None, 0, 1, 0.5)
    _draw_side(ax2, rr.rtf_border_line("double"), 0, 1, 0.5)
    assert _draw_side(ax2, None, 0, 1, 0.5) is None
    plt.close("all")


# R test-coverage-edges.R: "print(rtf_document()) names a preset page by its size and orientation (#547)"
def test_document_print_names_the_page():
    out = _lines(rr.rtf_document())
    assert out == _r("doc_default")
    assert any("(letter landscape, 9 pt)" in x for x in out)
    out2 = _lines(rr.rtf_document(page=rr.rtf_page(width_in=8.5, height_in=11)))
    assert any("(8.5 x 11 in, 9 pt)" in x for x in out2)


# R test-coverage-edges.R: "the console preview draws dash and dot rules as such (#550)"
def test_console_dash_and_dot_rules():
    from rtfreporter._commands import VALID_BORDER_STYLES
    from rtfreporter._print import _rule_char as rc

    assert rc(rr.rtf_border_line("dash"), True) == "┄"
    assert rc(rr.rtf_border_line("dot"), True) == "┈"
    assert rc(rr.rtf_border_line("single"), True) == "─"
    assert set(VALID_BORDER_STYLES) <= {"single", "double", "thick", "dash", "dot"}
    # and in the preview, as R draws them
    d = pd.DataFrame({"a": ["x", "y"], "b": [1, 2]})
    saved = _ascii(False)
    try:
        for s in ("dash", "dot"):
            t = rr.style_zone(rr.rtftable(d, col_header=["A", "B"]),
                              header=rr.rtf_border(bottom=rr.rtf_border_line(s)))
            assert _lines(t) == _r(f"rule_{s}")
    finally:
        rr.rtfreporter_options(**saved)
