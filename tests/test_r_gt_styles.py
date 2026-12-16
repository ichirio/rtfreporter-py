"""Port of R tests/testthat/test-gt-styles.R: the read_meta "styles" token
(#223) carries gt tab_style() borders and text styles into the table, and the
style verbs still override them.  The same tables are built with
great_tables.  R's tfrmt and gtsummary tests have no Python counterpart."""

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")
gt = pytest.importorskip("great_tables")
from great_tables import loc, px, style  # noqa: E402

DF = pd.DataFrame({"Item": ["Age", "Sex"], "P": ["1", "2"], "A": ["3", "4"], "B": ["5", "6"]})


def _gs_gt():
    return (gt.GT(DF, rowname_col="Item")
            .tab_spanner(label="(N = 254)", columns=["P", "A", "B"], id="n254")
            .tab_style(style=[style.borders(sides="top", style="solid", weight=px(1)),
                              style.borders(sides="bottom", style="hidden"),
                              style.text(weight="bold")],
                       locations=loc.spanner_labels(ids=["n254"]))
            .tab_style(style=style.text(weight="bold", align="center"),
                       locations=loc.column_labels(columns="P"))
            .tab_style(style=style.borders(sides="bottom", style="dashed", weight=px(2)),
                       locations=loc.body(columns="A", rows=[0]))
            .tab_style(style=style.text(color="#FF0000", style="italic"),
                       locations=loc.body(columns="B", rows=[1]))
            .tab_style(style=style.text(weight="bold"), locations=loc.stub(rows=[0])))


def _span_cell(tbl):
    return next(c for c in tbl.col_header[0].spans if c.label == "(N = 254)")


def _rtf(tbl):
    return rr.rtf_tables(rr.rtf_document(), [tbl]).generate_rtfreport()


# R: "spanner borders and bold are carried onto the header cell"
def test_spanner_borders_and_bold_are_carried():
    cell = _span_cell(rr.as_rtftable(_gs_gt(), read_meta=True))
    assert cell.border.top.style == "single"
    assert cell.border.top.width == 15
    assert cell.border.bottom.style == "none"
    assert cell.bold is True


# R: "the carried 'bottom hidden' erases the automatic group underline"
def test_bottom_hidden_erases_the_group_underline():
    def count_bot(tbl):
        rows = _rtf(tbl).split("\\trowd")[1:]
        return [r.count("\\clbrdrb\\brdrs") for r in rows]

    ctrl = rr.as_rtftable(_gs_gt(), read_meta=["col_header", "spanning"])
    pat = rr.as_rtftable(_gs_gt(), read_meta=True)
    assert count_bot(ctrl)[0] == 1  # tfl auto underline under the span
    assert count_bot(pat)[0] == 0   # carried "hidden" erased it


# R: "column-label text styles land in col_spec header_*"
def test_label_text_styles_land_in_col_spec():
    tbl = rr.as_rtftable(_gs_gt(), read_meta=True)
    j = tbl.column_names.index("P")
    assert tbl.col_spec[j].header_bold is True
    assert tbl.col_spec[j].header_align == "center"
    assert tbl.col_spec[j + 1].header_bold is not True
    # no border/underline on labels -> the labels row is NOT promoted
    assert tbl.col_header[1].kind == "labels"


# R: "a border on a column label promotes the labels row"
def test_a_label_border_promotes_the_labels_row():
    g = gt.GT(DF).tab_style(style=style.borders(sides="bottom", style="double"),
                            locations=loc.column_labels(columns="A"))
    tbl = rr.as_rtftable(g, read_meta=True)
    row = tbl.col_header[0]
    assert row.kind == "spanning"
    j = tbl.column_names.index("A")
    by_start = {c.start: c for c in row.spans}
    assert by_start[j].border.bottom.style == "double"
    assert by_start[j - 1].border is None
    # labels survived the promotion
    assert [c.label for c in row.spans] == ["Item", "P", "A", "B"]


# R: "body and stub styles land in cell_styles at the right cells"
def test_body_and_stub_styles_land_at_the_right_cells():
    tbl = rr.as_rtftable(_gs_gt(), read_meta=True)
    ja, jb = tbl.column_names.index("A"), tbl.column_names.index("B")
    b = tbl.cell_styles[0]["border"][ja]
    assert b.bottom.style == "dash"
    assert b.bottom.width == 30
    assert tbl.cell_styles[1]["italic"][jb] is True
    assert tbl.cell_styles[1]["color"][jb] == "#FF0000"
    assert tbl.cell_styles[0]["bold"][0] is True
    assert tbl.cell_styles[0]["bold"][jb] is None


# R: "grouped tables map _data rownum to the rendered row" (#650)
def test_grouped_rows_keep_their_styles():
    df = pd.DataFrame({"grp": ["G1", "G2", "G1"], "Item": ["a", "b", "c"], "P": [1, 2, 3]})
    g = gt.GT(df, groupname_col="grp").tab_style(style=style.text(weight="bold"),
                                                 locations=loc.body(columns="Item", rows=[2]))
    tbl = rr.as_rtftable(g, read_meta=True)
    nb2 = "  "
    j = tbl.column_names.index("Item")
    assert [r[j] for r in tbl.rows] == ["G1", nb2 + "a", nb2 + "c", "G2", nb2 + "b"]
    assert tbl.cell_styles[2]["bold"][j] is True
    assert tbl.cell_styles[1] is None
    assert tbl.cell_styles[0] is None


# R: "style_header() overrides what the adapter read (last writer wins)"
def test_style_header_overrides_what_was_read():
    tbl = rr.style_header(rr.as_rtftable(_gs_gt(), read_meta=True), row=0, cols=[1, 2, 3],
                          border=rr.rtf_border(top=rr.rtf_border_line("double")))
    cell = _span_cell(tbl)
    assert cell.border.top.style == "double"   # verb replaced the side
    assert cell.border.bottom.style == "none"  # untouched side survives


# R: "the styles token can be switched off"
def test_the_styles_token_can_be_switched_off():
    t1 = rr.as_rtftable(_gs_gt(), read_meta=["col_header", "spanning"])
    assert all(c.border is None for c in t1.col_header[0].spans)
    assert t1.cell_styles is None
    assert rr.as_rtftable(_gs_gt(), read_meta=False).cell_styles is None


# R: "transparent gt borders are invisible and therefore not carried" (#226)
def test_transparent_borders_are_not_carried():
    g = (gt.GT(DF)
         .tab_style(style=style.borders(sides="bottom", color="transparent"),
                    locations=loc.body(columns="A", rows=[0]))
         .tab_style(style=style.borders(sides="top", color="#FFFFFF00"),
                    locations=loc.column_labels(columns="B")))
    tbl = rr.as_rtftable(g, read_meta=True)
    assert tbl.cell_styles is None
    assert tbl.col_header[0].kind == "labels"  # labels row NOT promoted
