"""Port of R tests/testthat/test-tm-gaps-g5.R (P5d batch b, part g5b):
rtf_border(), rtf_border_line(), col_cell() / col_key(), the help example of
rtftable(), the gt adapter and the argument checks of FT-TB3250..FT-TB3292.

Every expected value here is written literally in the R test (R at c5059b3),
translated to Python's terms: positions 0-based, None for NULL, True / False
for TRUE / FALSE.  R's NA has no Python value, so a case R makes of NA alone
has no Python case.  R-only blocks (old S3 class names, the classed-list
layout of rtf_border_line / col_cell, rtables, huxtable) and the ARD
cell_rows() block are not ported."""

import re

import pytest

import rtfreporter as rr
from rtfreporter.render import render_rtftable

STYLES = '"single", "double", "thick", "dash", "dot", "none"'
D4 = {"Item": ["a"], "g1": ["1"], "g2": ["2"], "g3": ["3"]}
NAMES4 = ["Item", "g1", "g2", "g3"]


def _one():
    # R .g5_one()
    return {"Item": ["a"], "A": ["1"], "B": ["2"]}


def _head(tbl) -> str:
    # R .render_rtftable(tbl, 9360L)[1L]: the header row
    return render_rtftable(tbl, 9360)[0]


def _doc_lines(tbl) -> list[str]:
    # R .g5_rtf(): the table as a whole document
    return rr.rtf_document().rtf_tables([tbl]).generate_rtfreport().splitlines()


def _cellx(row: str) -> list[int]:
    # R .g5_cellx()
    return [int(v) for v in re.findall(r"\\cellx([0-9]+)", row)]


# ------------------------------------------------------------- rtf_border

# R test-tm-gaps-g5.R: "FT-TB3250 [FR-TB473]: rtf_border has the six slots, unnamed ones unset"
def test_ft_tb3250_rtf_border_six_slots():
    b = rr.rtf_border(top=True)
    assert isinstance(b, rr.Border)
    slots = ["top", "bottom", "left", "right", "inside_h", "inside_v"]
    for s in slots[1:]:
        assert getattr(b, s) is None
    assert b.top == rr.rtf_border_line("single", 15)
    all_unset = rr.rtf_border()
    for s in slots:
        assert getattr(all_unset, s) is None
    # building one never changes another
    b2 = rr.rtf_border(bottom=True)
    assert b.bottom is None
    assert b2.top is None


# R test-tm-gaps-g5.R: "FT-TB3251 [FR-TB474]: each edge takes TRUE, FALSE, none, a style name, a line or NULL"
def test_ft_tb3251_edge_forms():
    b = rr.rtf_border(top=True, bottom=False, left="thick", right="dot")
    assert b.top == rr.rtf_border_line("single", 15, None)
    assert (b.top.style, b.top.width) == ("single", 15)
    assert b.top.color is None
    assert b.bottom.style == "none"
    assert rr.rtf_border(bottom="none").bottom.style == "none"
    assert b.left.style == "thick"
    assert b.right.style == "dot"
    assert rr.rtf_border(top="dash").top.style == "dash"
    assert rr.rtf_border(top="double").top.style == "double"
    assert rr.rtf_border(top="single").top.width == 15
    line = rr.rtf_border_line("double", 30, "#003366")
    assert rr.rtf_border(left=line).left == line
    assert rr.rtf_border(top=None).top is None


# R test-tm-gaps-g5.R: "FT-TB3252 [FR-TB475]: all is the four edges at once and a named side wins"
def test_ft_tb3252_all_and_named_side():
    all_on = rr.rtf_border(all=True)
    for s in ("top", "bottom", "left", "right"):
        assert getattr(all_on, s) == rr.rtf_border_line("single", 15)
    assert all_on.inside_h is None
    assert all_on.inside_v is None
    mix = rr.rtf_border(all="double", top="dot")
    assert mix.top.style == "dot"
    for s in ("bottom", "left", "right"):
        assert getattr(mix, s).style == "double"
    # all = False erases, rtf_border() says nothing
    off = rr.rtf_border(all=False)
    for s in ("top", "bottom", "left", "right"):
        assert getattr(off, s).style == "none"
    for s in ("top", "bottom", "left", "right", "inside_h", "inside_v"):
        assert getattr(rr.rtf_border(), s) is None


# R test-tm-gaps-g5.R: "FT-TB3253 [FR-TB476]: inside_h and inside_v are printed only when set"
def test_ft_tb3253_print_inside_only_when_set():
    assert str(rr.rtf_border(top=True)).splitlines() == [
        "<rtf_border>",
        "  top     : single, 15 twips",
        "  bottom  : none",
        "  left    : none",
        "  right   : none"]
    h = str(rr.rtf_border(inside_h=True)).splitlines()
    assert h[1:] == [
        "  top     : none",
        "  bottom  : none",
        "  left    : none",
        "  right   : none",
        "  inside_h: single, 15 twips"]
    v = str(rr.rtf_border(inside_v="dot")).splitlines()
    assert v[-1] == "  inside_v: dot, 15 twips"
    assert not any("inside_h" in line for line in v)


# R test-tm-gaps-g5.R: "FT-TB3254 [FR-TB477]: a bad side stops naming the slot and what is accepted"
def test_ft_tb3254_bad_side_messages():
    for arg, bad in (("top", "not-a-side"), ("inside_h", "wavy"), ("inside_v", "wavy")):
        with pytest.raises(ValueError) as e:
            rr.rtf_border(**{arg: bad})
        assert str(e.value) == f'`{arg}` must be one of {STYLES}, not "{bad}".'
    kind = "must be True, False, a border style name, an rtf_border_line(), or None."
    for arg, bad in (("top", 5), ("left", [1]), ("inside_h", 5), ("inside_v", [])):
        with pytest.raises(TypeError) as e:
            rr.rtf_border(**{arg: bad})
        assert str(e.value) == f"`{arg}` {kind}"


# R test-tm-gaps-g5.R: "FT-TB3258 [FR-TB482]: printing an rtf_border gives style, width and colour per side"
def test_ft_tb3258_print_border():
    b = rr.rtf_border(top=rr.rtf_border_line("single", 30, "#00FF00"), bottom="double")
    assert str(b).splitlines() == [
        "<rtf_border>",
        "  top     : single, 30 twips, color=#00FF00",
        "  bottom  : double, 15 twips",
        "  left    : none",
        "  right   : none"]
    both = str(rr.rtf_border(inside_h=True, inside_v=True)).splitlines()
    assert both[5:7] == ["  inside_h: single, 15 twips", "  inside_v: single, 15 twips"]


# ------------------------------------------------------- rtf_border_line

# R test-tm-gaps-g5.R: "FT-TB3260 [FR-TB490]: every style is accepted, none erases, NULL keeps"
def test_ft_tb3260_styles_none_erases_null_keeps():
    for s in ("single", "double", "thick", "dash", "dot", "none"):
        assert rr.rtf_border_line(s).style == s
    with pytest.raises(ValueError, match="should be one of"):
        rr.rtf_border_line("wavy")
    base = rr.rtftable(_one())  # the default header has a top and a bottom rule
    assert base.border.header.top.style == "single"
    erased = rr.style_zone(base, header=rr.rtf_border(top=rr.rtf_border_line("none")))
    assert erased.border.header.top.style == "none"
    assert erased.border.header.bottom.style == "single"
    kept = rr.style_zone(base, header=rr.rtf_border(top=None, bottom="double"))
    assert kept.border.header.top.style == "single"
    assert kept.border.header.bottom.style == "double"
    # and in the RTF: no top rule on the header cells after "none"
    head = _head(erased)
    assert "clbrdrt" not in head
    assert "clbrdrb" in head
    assert "clbrdrt" in _head(base)


# R test-tm-gaps-g5.R: "FT-TB3261 [FR-TB492]: width is 15 twips by default, an integer, and ignored for none"
def test_ft_tb3261_width():
    assert rr.rtf_border_line().width == 15
    assert rr.rtf_border_line(width=20.7).width == 20
    assert isinstance(rr.rtf_border_line(width=20.7).width, int)
    assert rr.rtf_border_line("single", 40).width == 40
    # a none line with any width draws nothing, and may be given a width below 1
    assert isinstance(rr.rtf_border_line("none", width=0), rr.BorderSide)
    tbl = rr.style_zone(rr.rtftable(_one(), border="none"),
                        header=rr.rtf_border(top=rr.rtf_border_line("none", width=40)))
    assert "brdrw40" not in "".join(render_rtftable(tbl, 9360))
    thick = rr.style_zone(rr.rtftable(_one(), border="none"),
                          header=rr.rtf_border(top=rr.rtf_border_line("single", width=40)))
    assert "\\clbrdrt\\brdrs\\brdrw40" in _head(thick)
    with pytest.raises(ValueError) as e:
        rr.rtf_border_line("single", 0)
    assert str(e.value) == "`width` must be a positive integer (twips)."


# R test-tm-gaps-g5.R: "FT-TB3262 [FR-TB494]: the colour is black unless a 6-digit hex string is given"
def test_ft_tb3262_colour():
    assert rr.rtf_border_line().color is None
    assert rr.rtf_border_line(color="#003366").color == "#003366"
    plain = rr.style_zone(rr.rtftable(_one(), border="none"),
                          header=rr.rtf_border(top=rr.rtf_border_line()))
    coloured = rr.style_zone(rr.rtftable(_one(), border="none"),
                             header=rr.rtf_border(top=rr.rtf_border_line(color="#003366")))

    # colours are indexed in the document's colour table: render the whole document
    def head_of(tbl):
        return next(line for line in _doc_lines(tbl) if "Item\\cell" in line)

    assert "brdrcf" not in head_of(plain)
    assert "\\clbrdrt\\brdrs\\brdrw15\\brdrcf3" in head_of(coloured)
    with pytest.raises(ValueError, match=re.escape(
            "`color` must be None or a 6-digit hex color string")):
        rr.rtf_border_line(color="blue")


# ------------------------------------------------ col_cell, col_key

# R test-tm-gaps-g5.R: "FT-TB3265 [FR-TB520]: positions are those of the data columns, not of the row above"
def test_ft_tb3265_gap_cells_by_data_column():
    hdr = rr.rtf_col_header(
        [rr.col_cell((0, 1), "G1"), rr.col_cell((2, 3), "G2")],
        [rr.col_cell(2, "c3")],
        NAMES4)
    tbl = rr.rtftable(D4, col_header=hdr)
    row2 = tbl.col_header[1].spans
    assert [c.start for c in row2] == [0, 2, 3]
    assert [c.end for c in row2] == [1, 2, 3]
    assert [c.label for c in row2] == ["", "c3", ""]


# R test-tm-gaps-g5.R: "FT-TB3266 [FR-TB521]: a range is inclusive, start <= end, values at least 1"
def test_ft_tb3266_range_checks():
    assert rr.col_cell(2).pos == 2
    assert tuple(rr.col_cell((1, 4)).pos) == (1, 4)
    assert tuple(rr.col_cell((2, 2)).pos) == (2, 2)
    with pytest.raises(ValueError, match=re.escape("`pos` start must be <= end.")):
        rr.col_cell((4, 1))
    # R's lowest position is 1, Python's 0
    for bad in (-1, (-1, 2)):
        with pytest.raises(ValueError, match=re.escape("`pos` values must be >= 0.")):
            rr.col_cell(bad)


# R test-tm-gaps-g5.R: "FT-TB3267 [FR-TB522]: a pos of the wrong kind or length stops with the full message"
def test_ft_tb3267_pos_kind_messages():
    msg = ("`pos` must be a number or a column name of length 1 or 2, "
           "or a selector function such as col_key().")
    # R NA, c(1, NA), list(1), TRUE, c(1, 2, 3), numeric(0)
    for bad in (None, (0, None), [[0]], True, (0, 1, 2), []):
        with pytest.raises(ValueError) as e:
            rr.col_cell(bad)
        assert str(e.value) == msg
    with pytest.raises(ValueError, match=re.escape("`pos` values must be >= 0.")):
        rr.col_cell((-1, 2))
    with pytest.raises(ValueError, match=re.escape("`pos` start must be <= end.")):
        rr.col_cell((3, 1))


# R test-tm-gaps-g5.R: "FT-TB3268 [FR-TB523]: a named span follows the named columns when data is reordered"
def test_ft_tb3268_named_span_follows_columns():
    d = {"Item": ["a", "b"], "g1": ["1", "2"], "g2": ["3", "4"], "g3": ["5", "6"]}
    hdr = rr.rtf_col_header([rr.col_cell(("g1", "g3"), "Drug")])

    def span_of(order):
        cells = rr.rtftable({k: d[k] for k in order}, col_header=hdr).col_header[0].spans
        c = next(c for c in cells if c.label == "Drug")
        return (c.start, c.end)

    assert span_of(["Item", "g1", "g2", "g3"]) == (1, 3)
    assert span_of(["g1", "g2", "g3", "Item"]) == (0, 2)
    assert span_of(["g1", "Item", "g2", "g3"]) == (0, 3)
    # one name is one column, wherever it lies
    one = rr.rtf_col_header([rr.col_cell("g2", "Two")])
    cells = rr.rtftable({k: d[k] for k in ["g3", "g2", "g1", "Item"]},
                        col_header=one).col_header[0].spans
    c = next(c for c in cells if c.label == "Two")
    assert (c.start, c.end) == (1, 1)


# R test-tm-gaps-g5.R: "FT-TB3269 [FR-TB525]: a selector matches adjacent columns and is resolved on attach"
def test_ft_tb3269_selector_resolved_on_attach():
    seen = []

    def sel(nm):
        seen.append(nm)
        return [1, 3]

    cell = rr.col_cell(sel, "x")
    assert seen == []  # not called when the cell is built
    hdr = rr.rtf_col_header([cell], NAMES4)
    assert seen == []  # nor when the header is
    with pytest.raises(ValueError) as e:
        rr.rtftable(D4, col_header=hdr)
    assert str(e.value) == ("The `pos` selector matched non-adjacent data columns (1, 3); "
                            "a header cell can only span a contiguous range.")
    assert seen[0] == NAMES4  # resolved against the data column names
    # an adjacent match resolves to its range
    adj = rr.rtf_col_header([rr.col_cell(lambda nm: [n in ("g1", "g2") for n in nm], "G")])
    g = next(c for c in rr.rtftable(D4, col_header=adj).col_header[0].spans if c.label == "G")
    assert (g.start, g.end) == (1, 2)


# R test-tm-gaps-g5.R: "FT-TB3270 [FR-TB526]: the label is a scalar, NULL is empty, longer uses first"
def test_ft_tb3270_label_forms():
    assert rr.col_cell(1, "").label == ""
    assert rr.col_cell(1, None).label == ""
    assert rr.col_cell(1, ["a", "b"]).label == "a"
    assert rr.col_cell(1).label == ""


# R test-tm-gaps-g5.R: "FT-TB3271 [FR-TB527]: align NULL inherits the leftmost covered column's header_align"
def test_ft_tb3271_span_align_from_leftmost_column():
    def mk(**kw):
        return rr.rtftable(D4, col_header=rr.rtf_col_header(
            [rr.col_cell(0, ""), rr.col_cell((1, 3), "X", **kw)], NAMES4))

    def align_of(tbl):
        # the span's own cell is the second \cell of the row
        return re.sub(r".*\\cell\\(q[lrc])\\li0\\ri0 X\\cell.*", r"\1", _head(tbl))

    assert align_of(mk()) == "qc"
    assert align_of(rr.style_cols(mk(), cols=1, header_align="right")) == "qr"
    # a column that is not the leftmost covered one does not decide
    assert align_of(rr.style_cols(mk(), cols=2, header_align="right")) == "qc"
    # an explicit align sets the cell, whatever the column says
    assert align_of(rr.style_cols(mk(align="left"), cols=1, header_align="right")) == "ql"
    assert align_of(mk(align="center")) == "qc"
    assert align_of(mk(align="right")) == "qr"


# R test-tm-gaps-g5.R: "FT-TB3272 [FR-TB530]: a NULL border inherits the zone border, an rtf_border overrides"
def test_ft_tb3272_cell_border_overrides_zone():
    hdr = rr.rtf_col_header(
        [rr.col_cell(0, "I"), rr.col_cell(1, "W"), rr.col_cell(2, "X"),
         rr.col_cell(3, "Y", border=rr.rtf_border(top="double"))],
        NAMES4)
    row = _head(rr.rtftable(D4, col_header=hdr))
    cell_defs = re.split(r"\\cellx[0-9]+", row)
    assert "\\trowd\\trrh230\\clbrdrt\\brdrs\\brdrw15\\clvertalb" in cell_defs[0]
    assert cell_defs[1].startswith("\\clbrdrt\\brdrs\\brdrw15\\clvertalb")
    assert cell_defs[2].startswith("\\clbrdrt\\brdrs\\brdrw15\\clvertalb")
    assert cell_defs[3].startswith("\\clbrdrt\\brdrdb\\brdrw15\\clvertalb")
    assert row.count("brdrdb") == 1


# R test-tm-gaps-g5.R: "FT-TB3273 [FR-TB532]: printing a col_cell shows position, label, alignment and flags"
def test_ft_tb3273_print_col_cell():
    assert str(rr.col_cell((1, 4), "Treatment", align="center", bold=True)) == \
        '<col_cell pos=1..4 label="Treatment", align=center [b]>'
    assert str(rr.col_cell((1, 4), "Treatment", align="center", bold=True, italic=True,
                           underline=True)) == \
        '<col_cell pos=1..4 label="Treatment", align=center [biu]>'
    assert str(rr.col_cell(2, "One")) == '<col_cell pos=2 label="One">'
    assert str(rr.col_cell(("g1", "g3"), "Drug")) == '<col_cell pos=g1..g3 label="Drug">'
    assert str(rr.col_cell(rr.col_key("Placebo"), "T")) == \
        '<col_cell pos=col_key("Placebo") label="T">'


# R test-tm-gaps-g5.R: "FT-TB3274 [FR-TB536]: col_key picks the separator that occurs, or uses the given one"
def test_ft_tb3274_col_key_separator():
    # "____" first
    sel = rr.col_key("Placebo")
    assert sel(["Placebo____Day 1", "Active____Day 1", "Placebo"]) == [True, False, True]
    # then tfrmt's delimiter
    assert sel(["Placebo___tlang_delim___Day 1", "Active___tlang_delim___Day 1"]) == \
        [True, False]
    assert rr.col_key("Day 1", part=1)(["Placebo___tlang_delim___Day 1",
                                        "Active___tlang_delim___Day 2"]) == [True, False]
    # a single string is the separator: "____" is then not one
    pipe = rr.col_key("Placebo", sep="|")
    assert pipe(["Placebo|Day 1", "Active|Day 1", "Placebo____Day 1"]) == [True, False, False]
    assert rr.col_key("Day 1", sep="|", part=1)(["Placebo|Day 1", "Placebo|Day 2"]) == \
        [True, False]


# R test-tm-gaps-g5.R: "FT-TB3275 [FR-TB537]: a sep that is not NULL or one non-empty string stops"
def test_ft_tb3275_col_key_sep_checked():
    msg = "`sep` must be None or a single non-empty string."
    for bad in ("", 1, ["|", ";"], []):
        with pytest.raises(ValueError) as e:
            rr.col_key("a", sep=bad)
        assert str(e.value) == msg


# R test-tm-gaps-g5.R: "FT-TB3276 [FR-TB539]: a name with too few segments gives NA and does not match"
# (part 0 is the first segment here, so R's part = 0 error has no Python case;
# R's .name_segment() is internal)
def test_ft_tb3276_too_few_segments_do_not_match():
    sel = rr.col_key("x", part=1)
    assert sel(["x", "a____x", "x____a"]) == [False, True, False]
    # counting from the end
    assert rr.col_key("x", part=-1)(["x", "a____b____x"]) == [True, True]
    assert rr.col_key("x", part=-2)(["x", "x____a"]) == [False, True]


# R test-tm-gaps-g5.R: "FT-TB3277 [FR-TB541]: a bad selector result is reported under the selector's name"
# (R's .resolve_col_sel(sel, NULL) is internal: a Python selector is always
# resolved against the table's names)
def test_ft_tb3277_selector_errors_named():
    def attach_with(fun):
        fun.rtf_sel_label = "my_sel"
        return rr.rtftable(D4, col_header=rr.rtf_col_header([rr.col_cell(fun, "x")], NAMES4))

    cases = [
        (lambda nm: [True], "my_sel returned 1 logical values for 4 data columns."),
        (lambda nm: ["zz"], 'my_sel returned unknown column name(s): "zz".'),
        (lambda nm: [9], "my_sel matched positions outside the data column range 0..3."),
        (lambda nm: [[1]], "my_sel must return a logical, integer or character vector."),
        (lambda nm: [False] * 4, "my_sel matched no data columns."),
    ]
    for fun, msg in cases:
        with pytest.raises(ValueError, match=re.escape(msg)):
            attach_with(fun)
    # a col_key selector names itself
    with pytest.raises(ValueError, match=re.escape('col_key("Placebo") matched no data columns.')):
        rr.rtftable(D4, col_header=rr.rtf_col_header(
            [rr.col_cell(rr.col_key("Placebo"), "x")], NAMES4))


# --------------------------------------------- rtftable, as_rtftables, adapters

# R test-tm-gaps-g5.R: "FT-TB3278 [FR-TB573]: the help example is one page and Treatment spans the two arms"
def test_ft_tb3278_help_example(tmp_path):
    dm = {"Parameter": ["Age (years)", "  Mean (SD)", "  Median"],
          "Placebo": ["", "75.1 (8.2)", "76.0"], "Active": ["", "74.3 (7.9)", "75.0"]}
    tbl = rr.rtftable(
        dm,
        col_header=[[{"from": 1, "to": 2, "label": "Treatment", "underline": True}],
                    ["Parameter", "Placebo", "Active"]],
        col_spec=[{"col": 0, "align": "left"}],
        col_rel_width=[2, 1, 1],
        border="tfl")
    assert isinstance(tbl, rr.RtfTable)
    # R: tbl$col_header[[1]][[1]] -- a legacy from/to row is kept as it is
    # (rtfreporter-py#109), so Treatment is the row's first and only cell
    span = tbl.col_header[0].spans[0]
    assert (span.start, span.end, span.label) == (1, 2, "Treatment")
    doc = rr.rtf_section(rr.rtf_document().rtf_tables([tbl]), page=1, header=None, footer=None)
    f = tmp_path / "t.rtf"
    rr.generate_rtfreport(doc, f, overwrite=True)
    lines = f.read_text(encoding="ascii").splitlines()
    assert sum("\\sbkpage" in line for line in lines) == 1  # one page
    rows = [line for line in lines if "\\trowd" in line]
    assert len(rows) == 5  # spanner, labels, three rows
    label_x = _cellx(rows[1])
    widths = [b - a for a, b in zip([0] + label_x, label_x, strict=False)]
    # the row-label column is twice as wide as an arm
    assert widths[0] == 2 * widths[1]
    # the spanner is one cell over the two arm columns
    assert _cellx(rows[0]) == [label_x[0], label_x[2]]
    assert "\\ul Treatment\\ulnone \\cell\\row" in rows[0]


# R test-tm-gaps-g5.R: "FT-TB3279 [FR-TB576]: a dropped group_col hides the group_safe continuation marker"
def test_ft_tb3279_dropped_group_col_hides_cont():
    gd = {"grp": ["G1"] * 5 + ["G2"], "lab": list("abcdef")}
    shown = rr.as_rtftables(gd, split="group_safe", max_rows=3, group_col="grp",
                            min_group_rows=0)
    assert shown[1].rows[0][0] == "G1 (Cont.)"  # on a printed group_col
    p = rr.as_rtftables(gd, split="group_safe", max_rows=3, group_col="grp",
                        drop_cols="grp", min_group_rows=0)
    assert len(p) == 3
    for pg in p:
        assert pg.column_names == ["lab"]
    assert not any("Cont." in (r[0] or "") for pg in p for r in pg.rows)
    assert [r[0] for r in p[0].rows] == ["a", "b", "c"]
    assert [r[0] for r in p[1].rows] == ["", "d", "e"]


def _gt():
    return pytest.importorskip("great_tables")


def _pd():
    return pytest.importorskip("pandas")


def _cars(pd, cols=("mpg", "cyl", "disp")):
    # two rows of a fictional car table (R: head(mtcars, 2))
    d = pd.DataFrame({"mpg": [21.0, 22.8], "cyl": [6, 4], "disp": [160.0, 108.0]})
    return d[list(cols)]


# R test-tm-gaps-g5.R: "FT-TB3280 [FR-TB577]: a gt spanner and pct widths are read"
def test_ft_tb3280_gt_spanner_and_pct_widths():
    gt, pd = _gt(), _pd()
    g = gt.GT(_cars(pd)).tab_spanner(label="Engine", columns=["cyl", "disp"])
    g = g.cols_width({"mpg": "10%", "cyl": "30%", "disp": "60%"})
    tbl = rr.as_rtftables(g)[0]
    assert len(tbl.col_header) == 2
    spans = tbl.col_header[0].spans
    assert [(s.start, s.end) for s in spans] == [(0, 0), (1, 2)]
    assert [s.label for s in spans] == ["", "Engine"]
    assert tbl.col_header[1].labels == ["mpg", "cyl", "disp"]
    assert tbl.col_rel_width == [10, 30, 60]


# R test-tm-gaps-g5.R: "FT-TB3281 [FR-TB578]: gt italic, underline, align on spanners and labels carried"
def test_ft_tb3281_gt_spanner_and_label_styles():
    gt, pd = _gt(), _pd()
    from great_tables import loc, style

    g = gt.GT(_cars(pd)).tab_spanner(label="Engine", columns=["cyl", "disp"])
    g = g.tab_style(style.text(style="italic", align="left", decorate="underline"),
                    loc.spanner_labels(ids=["Engine"]))
    g = g.tab_style(style.text(style="italic", weight="bold", align="right",
                               decorate="underline"),
                    loc.column_labels(columns="cyl"))
    tbl = rr.as_rtftables(g)[0]
    sp = tbl.col_header[0].spans[1]
    assert sp.label == "Engine"
    assert sp.italic is True
    assert sp.underline is True
    assert sp.align == "left"
    lab = tbl.col_header[1].spans[1]
    assert lab.label == "cyl"
    assert lab.italic is True
    assert lab.underline is True
    assert lab.bold is True
    assert tbl.col_spec[1].header_align == "right"
    assert tbl.col_spec[1].header_italic is True
    assert tbl.col_header[1].spans[0].italic is not True


# R test-tm-gaps-g5.R: "FT-TB3282 [FR-TB578]: the other verbs override what was read from gt"
def test_ft_tb3282_verbs_override_gt():
    gt, pd = _gt(), _pd()
    from great_tables import loc, style

    g = gt.GT(_cars(pd, ("mpg", "cyl")))
    g = g.tab_style(style.text(weight="bold"), loc.body(rows=[0], columns="mpg"))
    g = g.tab_style(style.text(style="italic", align="right"), loc.column_labels(columns="cyl"))
    g = g.cols_align("right", columns=["mpg", "cyl"])
    tbl = rr.as_rtftables(g)[0]
    assert tbl.cell_styles[0]["bold"] == [True, None]  # R c(TRUE, NA)
    assert rr.style_body(tbl, rows=[0], cols=[0], bold=False).cell_styles[0]["bold"] == \
        [False, None]
    assert tbl.col_spec[0].align == "right"
    assert rr.style_cols(tbl, cols=0, align="left").col_spec[0].align == "left"
    assert tbl.col_spec[1].header_italic is True
    over = rr.style_cols(tbl, cols="cyl", header_italic=False, header_align="left")
    assert over.col_spec[1].header_italic is False
    assert over.col_spec[1].header_align == "left"


# R test-tm-gaps-g5.R: "FT-TB3284 [FR-TB584]: a gt label reads as text, <br> is a line break, fills dropped"
def test_ft_tb3284_gt_label_text_and_fills_dropped():
    gt, pd = _gt(), _pd()
    from great_tables import html, loc, md, px, style

    d = pd.DataFrame({"a": [1], "b": [2], "c": [3]})
    g = gt.GT(d).cols_label(a=html("W<sub>t</sub>"), b=html("A<br>B"), c=md("**Age**"))
    g = g.tab_style([style.fill(color="#FF0000"), style.text(font="Arial", size=px(20))],
                    loc.body())
    tbl = rr.as_rtftables(g)[0]
    assert [lab for row in tbl.col_header for lab in row.labels] == ["Wt", "A\nB", "Age"]
    txt = _doc_lines(tbl)
    head_row = [line for line in txt if "Wt\\cell" in line]
    assert len(head_row) == 1
    assert ("\\qr\\li0\\ri0 Wt\\cell\\qr\\li0\\ri0 A\\line B\\cell\\qr\\li0\\ri0 Age\\cell"
            in head_row[0])
    all_txt = "\n".join(txt)
    assert "\\red255\\green0\\blue0" not in all_txt  # the fill
    assert "Arial" not in all_txt  # the font
    assert "\\fs30" not in all_txt  # 20 px
    assert "cbpat" not in all_txt


# R test-tm-gaps-g5.R: "FT-TB3286 [FR-TB591]: the flat stub arguments were removed and are an error"
# (the one-column stub_spec() part is FT-TB769's, ported with that block)
def test_ft_tb3286_flat_stub_arguments_removed():
    h = {"SOC": ["Gastro", "Gastro", "Nerv"], "PT": ["Nausea", "Vomit", "Headache"],
         "N": ["1", "2", "3"]}
    for arg, val in (("stub_indent", 2), ("stub_group_summary", "empty"),
                     ("stub_vars", "SOC"), ("stub_label", "Term")):
        with pytest.raises(TypeError, match=f"unexpected keyword argument '{arg}'"):
            rr.as_rtftables(h, **{arg: val})


# R test-tm-gaps-g5.R: "FT-TB3287 [FR-TB592]: table_align and cell_valign of length 0, 2, NULL, case stop"
def test_ft_tb3287_align_args_checked():
    d = {"Item": ["a", "b"], "V": ["1", "2"]}
    va = "`cell_valign` must be 'top', 'center', or 'bottom'."
    ta = "`table_align` must be 'left', 'center', or 'right'."
    for bad in (None, [], ["top", "bottom"], "Center", "cent", "TOP", ""):
        with pytest.raises(ValueError) as e:
            rr.rtftable(d, cell_valign=bad)
        assert str(e.value) == va
    for bad in (None, [], ["left", "right"], "Center", "cent", "LEFT", ""):
        with pytest.raises(ValueError) as e:
            rr.rtftable(d, table_align=bad)
        assert str(e.value) == ta
    for ok in ("top", "center", "bottom"):
        assert isinstance(rr.rtftable(d, cell_valign=ok), rr.RtfTable)
    for ok in ("left", "center", "right"):
        assert isinstance(rr.rtftable(d, table_align=ok), rr.RtfTable)


# R test-tm-gaps-g5.R: "FT-TB3288 [FR-TB603]: rtf_tables(first_rows = ) not a whole number of rows stops"
def test_ft_tb3288_first_rows_checked():
    d = {"Item": ["a", "b"], "V": ["1", "2"]}
    msg = "rtf_tables(): `first_rows` is a whole number of rows, 1 or more."
    for bad in (float("inf"), 0, -1, 1.5, "2", True, [1, 2], []):
        with pytest.raises(ValueError) as e:
            rr.rtf_tables(rr.rtf_document(), d, page_break=False, first_rows=bad)
        assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.rtf_tables(rr.rtf_document(), [rr.rtftable(d)], page_break=False,
                      first_rows=float("inf"))
    assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, first_rows=float("inf"))
    assert str(e.value) == "as_rtftables(): `first_rows` is a whole number of rows, 1 or more."


H3 = {"SOC": ["Gastro", "Gastro", "Nerv"], "PT": ["Nausea", "Vomit", "Headache"],
      "N": ["1", "2", "3"]}


# R test-tm-gaps-g5.R: "FT-TB3289 [FR-TB605]: a folding stub's indent must be a single non-negative integer"
# (the one-column stub_cols() part is FT-TB769's, ported with that block)
def test_ft_tb3289_indent_checked():
    msg = "`indent` must be a single non-negative integer."
    for bad in (True, 1.5, "2", -1, [1, 2]):
        with pytest.raises(ValueError) as e:
            rr.stub_cols(H3, vars=["SOC", "PT"], indent=bad)
        assert str(e.value) == msg
        with pytest.raises(ValueError) as e:
            rr.as_rtftables(H3, stub=rr.stub_spec(["SOC", "PT"], indent=bad))
        assert str(e.value) == msg


# R test-tm-gaps-g5.R: "FT-TB3290 [FR-TB605]: a group_summary that is not a character vector stops"
def test_ft_tb3290_group_summary_type_checked():
    head = ('`group_summary` must be a subset of c("empty", "parent") '
            '(or "all" / "none" / None); got: ')
    # R list("empty") -> a list of lists here; R 1 -> 1
    for bad, got in (([["empty"]], "a list"), (1, "a numeric")):
        with pytest.raises(ValueError) as e:
            rr.stub_cols(H3, vars=["SOC", "PT"], group_summary=bad)
        assert str(e.value) == head + got
        with pytest.raises(ValueError) as e:
            rr.as_rtftables(H3, stub=rr.stub_spec(["SOC", "PT"], group_summary=bad))
        assert str(e.value) == head + got
    # R NA -> None
    for bad in ([None], ""):
        with pytest.raises(ValueError, match=re.escape("`group_summary` must be a subset of")):
            rr.stub_cols(H3, vars=["SOC", "PT"], group_summary=bad)


# R test-tm-gaps-g5.R: "FT-TB3291 [FR-TB606]: a column position is a whole number wherever a column is taken"
def test_ft_tb3291_whole_positions():
    wide = {"P": ["ALT"], "D1": ["1"], "D8": ["2"], "D15": ["3"]}
    num = {"g": ["a", "b"], "v": [1.234, 2.5]}
    t1 = rr.rtftable(H3)

    def whole(arg, shown, n):
        return (f"`{arg}` must be a column name or a whole position (0..{n - 1}), "
                f"not {shown}.")

    def check(call, msg):
        with pytest.raises(ValueError) as e:
            call()
        assert str(e.value) == msg

    check(lambda: rr.as_rtftables(H3, split="by_value", page_by=1.5),
          whole("page_by", "1.5", 3))
    check(lambda: rr.fmt_numeric(num, cols=1.5), whole("fmt_numeric(cols)", "1.5", 2))
    rule = {".default": {"digits": 1}}
    check(lambda: rr.fmt_numeric(num, cols=1, by=True, formats=rule),
          whole("fmt_numeric(by)", "True", 2))
    check(lambda: rr.fmt_numeric(num, cols=1, by=1.5, formats=rule),
          whole("fmt_numeric(by)", "1.5", 2))
    pages = rr.as_rtftables(wide)
    # R cut_by = list(1.5): a list of column blocks
    check(lambda: rr.paginate_cols(pages, cut_by=[[1.5]]),
          whole("paginate_cols(cut_by)", "1.5", 4))
    check(lambda: rr.paginate_cols(pages, cut_by=[[True]]),
          whole("paginate_cols(cut_by)", "True", 4))
    check(lambda: rr.paginate_cols(pages, at=2, keep=1.5),
          whole("paginate_cols(carry)", "1.5", 4))
    check(lambda: rr.paginate_cols(pages, at=2, keep=True),
          whole("paginate_cols(carry)", "True", 4))
    check(lambda: rr.style_cols(t1, cols=True, bold=True), whole("style_cols(cols)", "True", 3))
    check(lambda: rr.style_body(t1, cols=1.5, bold=True), whole("style_body(cols)", "1.5", 3))
    check(lambda: rr.style_header(t1, cols=True, bold=True),
          whole("style_header(cols)", "True", 3))
    check(lambda: rr.set_decimal_split(t1, cols=1.5),
          whole("set_decimal_split(cols)", "1.5", 3))


# R test-tm-gaps-g5.R: "FT-TB3292 [FR-TB608]: by_value gathers a returning value and applies min_group_rows"
def test_ft_tb3292_by_value_gathers_and_min_group_rows():
    df = {"grp": list("AAABBAAAB"), "lab": [f"lab{i}" for i in range(1, 10)]}

    def cut(m):
        return rr.as_rtftables(df, split="by_value", max_rows=4, min_group_rows=m,
                               group_col="grp")

    def labs(p):
        return [r[1] for r in p.rows]

    # min_group_rows = 1: page 1 is full (four of the group's six rows)
    p1 = cut(1)
    assert labs(p1[0]) == ["lab1", "lab2", "lab3", "lab6"]
    assert labs(p1[1]) == ["", "lab7", "lab8"]
    # min_group_rows = 3: the cut is pulled back so three rows go on to the next page
    p3 = cut(3)
    assert len(p3) == 3
    assert labs(p3[0]) == ["lab1", "lab2", "lab3"]
    assert p3[1].rows[0][0] == "A (Cont.)"
    assert labs(p3[1]) == ["", "lab6", "lab7", "lab8"]
    assert labs(p3[2]) == ["lab4", "lab5", "lab9"]
    assert [p.name for p in p3] == ["A", "A", "B"]
