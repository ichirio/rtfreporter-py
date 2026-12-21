"""The arguments #49 ported from R v0.9.0: R's names, order and defaults.

Every expected value below was produced by R v0.9.0 (the same call, read off
its output), and the whole files were compared byte for byte with R when the
arguments were ported: ``generate_rtfreport(doc=, overwrite=TRUE, report=)``,
``rtf_document(font_lang=, file=)``, ``rtf_config(font_lang=)``,
``rtf_header()`` / ``rtf_footer()``'s order, ``rtf_figures(render_*=,
png_device=, render_format=)``, ``rtfplot(png_device=, render_format=)``,
``rtf_table_style(border_group=)`` and ``fmt_value_paren(rounding=)``.
"""

from __future__ import annotations

import inspect
import re

import pytest

import rtfreporter as rr

DF = {"G": ["A", "A", "A", "B", "B", "C", "C", "C"],
      "V": [str(i) for i in range(1, 9)]}


def _doc(**kw):
    return rr.rtf_tables(rr.rtf_document(**kw), rr.rtftable({"A": ["x"]}))


# -- generate_rtfreport(doc, file_path = NULL, overwrite = TRUE, ..., report) --


def test_generate_rtfreport_takes_r_formals():
    ps = inspect.signature(rr.generate_rtfreport).parameters
    assert list(ps) == ["doc", "file_path", "overwrite", "program",
                        "program_fallback", "report"]
    assert ps["overwrite"].default is True
    assert ps["file_path"].default is None


def test_generate_rtfreport_writes_the_documents_own_file(tmp_path):
    out = tmp_path / "t_dm.rtf"
    rr.generate_rtfreport(_doc(file=str(out)))
    assert out.read_text().startswith("{\\rtf1")
    # a file_path given wins
    other = tmp_path / "other.rtf"
    rr.generate_rtfreport(_doc(file=str(out)), str(other))
    assert other.exists()


def test_generate_rtfreport_with_no_file_returns_the_rtf_text():
    # R 0.9.1 (rtfreporter#1174); the xcheck compares this text with R's files
    assert rr.generate_rtfreport(_doc()).startswith("{\\rtf1")


def test_generate_rtfreport_report_is_a_superseded_alias(tmp_path):
    doc = _doc()
    a, b = tmp_path / "a.rtf", tmp_path / "b.rtf"
    rr.generate_rtfreport(report=doc, file_path=str(a))
    # R: written by name with the file by position, the file came in as `doc`
    rr.generate_rtfreport(str(b), report=doc)
    assert a.read_text() == b.read_text()


def test_generate_rtfreport_overwrite_must_be_a_bool(tmp_path):
    with pytest.raises(ValueError, match="`overwrite` must be True or False"):
        rr.generate_rtfreport(_doc(), str(tmp_path / "x.rtf"), overwrite="yes")


# -- rtf_document(font_lang, file) / rtf_config(font_lang) --------------------


def test_rtf_document_and_rtf_config_take_rs_order():
    assert list(inspect.signature(rr.rtf_document).parameters) == [
        "font_table", "color_table", "page", "watermark", "program", "tokens",
        "program_fallback", "font_lang", "style", "file"]
    assert list(inspect.signature(rr.rtf_config).parameters) == [
        "doc", "font_table", "color_table", "page", "watermark", "font_lang", "style"]


def _head(doc) -> list[str]:
    return rr.generate_rtfreport(doc).split("\n")[:2]


@pytest.mark.parametrize(("font_lang", "head", "charset"), [
    # read off R's output for rtf_document(font_table = list(list(name =
    # "Arial")), font_lang = ...) and a table in "Times New Roman" (0.9.0, with
    # the default font's \adeff / \stshf* words since #1110)
    (None, r"{\rtf1\ansi\ansicpg1252\deff0\deflang1033\adeff0\stshfdbch0\stshfloch0\stshfhich0\stshfbi0\uc1", 0),
    ({"east_asian": "ja"}, r"{\rtf1\ansi\ansicpg1252\deff0\deflang1033\adeff0\stshfdbch0\stshfloch0\stshfhich0\stshfbi0\deflangfe1041\uc1", 0),
    ({"latin": "ja"}, r"{\rtf1\ansi\ansicpg1252\deff0\deflang1041\adeff0\stshfdbch0\stshfloch0\stshfhich0\stshfbi0\uc1", 128),
    ({"complex": "ar", "east_asian": "zh-Hans", "latin": "en"},
     r"{\rtf1\ansi\ansicpg1252\deff0\deflang1033\adeff0\stshfdbch0\stshfloch0\stshfhich0\stshfbi0\deflangfe2052\adeflang1025\uc1", 0),
])
def test_font_lang_writes_rs_header(font_lang, head, charset):
    doc = rr.rtf_tables(
        rr.rtf_document(font_table=[{"name": "Arial"}], font_lang=font_lang),
        rr.rtftable({"A": ["x"]}, font="Times New Roman"))
    assert _head(doc) == [
        head,
        rf"{{\fonttbl{{\f0\fnil\fcharset{charset} Arial;}}"
        rf"{{\f1\fnil\fcharset{charset} Times New Roman;}}}}"]


def test_rtf_config_replaces_or_removes_font_lang():
    doc = _doc(font_lang={"east_asian": "ja"})
    assert r"\deflangfe1041" in _head(doc)[0]
    assert rr.rtf_config(doc).font_lang == {"east_asian": "ja"}
    assert r"\deflangfe1042" in _head(rr.rtf_config(doc, font_lang={"east_asian": "ko"}))[0]
    # None removes it (R's NA)
    assert r"\deflangfe" not in _head(rr.rtf_config(doc, font_lang=None))[0]


def test_font_lang_option():
    old = rr.rtfreporter_options(font_lang={"east_asian": "ja"})
    try:
        assert r"\deflangfe1041" in _head(_doc())[0]
        assert r"\deflangfe1042" in _head(_doc(font_lang={"east_asian": "ko"}))[0]
    finally:
        rr.rtfreporter_options(**old)


@pytest.mark.parametrize(("bad", "msg"), [
    ("ja", "a dict of languages per font slot"),
    ({"hansi": "ja"}, "names must be distinct slots"),
    ({"east_asian": "jp"}, 'unknown language\\(s\\) "jp"'),
])
def test_font_lang_is_checked(bad, msg):
    with pytest.raises(ValueError, match=msg):
        rr.rtf_document(font_lang=bad)


# -- rtf_header() / rtf_footer(): R's order ------------------------------------


@pytest.mark.parametrize("fn", [rr.rtf_header, rr.rtf_footer])
def test_header_footer_take_rs_order(fn):
    assert list(inspect.signature(fn).parameters) == [
        "rows", "border", "width_twips", "width", "row_height_twips",
        "font_size_half_points", "font", "markup", "cell_padding_left_twips",
        "cell_padding_right_twips", "cell_padding_top_twips",
        "cell_padding_bottom_twips", "drop_empty_rows", "color"]
    band = fn([{"l": "x"}], None, 9000, None, 300)
    assert (band.width_twips, band.row_height_twips) == (9000, 300)


# -- rtf_table_style(border_group) ---------------------------------------------


def _row_rules(rtf: str) -> list[tuple[str, str]]:
    """(the row's first cell text, the bottom rule it draws) per table row."""
    out = []
    for row in re.findall(r"\\trowd.*?\\row", rtf, flags=re.S):
        rule = re.search(r"\\clbrdrb\\(brdr[a-z]+)", row)
        text = re.search(r"\\cell", row) and re.findall(r" ([^\\ ]+)\\cell", row)[0]
        out.append((text, rule.group(1) if rule else ""))
    return out


def test_border_group_rules_each_groups_last_row():
    """R 0.9.0, as_rtftables(group_col = 1, split = "group_safe", max_rows = 5):
    a double rule under A's last row; B and C end their pages, where
    border_last_row's single rule wins."""
    st = rr.rtf_table_style(border_header=rr.rtf_border(top=True, bottom=True),
                            border_group=rr.rtf_border(bottom="double"),
                            border_last_row=rr.rtf_border(bottom=True))
    pages = rr.as_rtftables(DF, group_col=0, style=st, split="group_safe", max_rows=5)
    rtf = rr.generate_rtfreport(rr.rtf_tables(rr.rtf_document(), pages))
    assert _row_rules(rtf) == [
        ("G", "brdrs"), ("A", ""), ("A", ""), ("A", "brdrdb"), ("B", ""), ("B", "brdrs"),
        ("G", "brdrs"), ("C", ""), ("C", ""), ("C", "brdrs")]


def test_border_group_needs_groups_and_a_cells_own_border_wins():
    st = rr.rtf_table_style(border_group=rr.rtf_border(bottom=True))
    assert rr.rtf_table_style().border_group is None
    # no group_col / group_by: no groups, no rule (R)
    plain = rr.as_rtftables(DF, style=st)[0]
    assert plain.cell_styles is None
    cs = [None] * 8
    cs[2] = {"border": [None, rr.rtf_border(bottom="dot")]}
    tbl = rr.as_rtftables(DF, group_col=0, style=st, cell_styles=cs)[0]
    rows = [i for i, c in enumerate(tbl.cell_styles) if c and c.get("border")]
    assert rows == [2, 4, 7]
    assert [b.bottom.style for b in tbl.cell_styles[2]["border"]] == ["single", "dot"]


def test_border_group_within_each_page_by_partition():
    st = rr.rtf_table_style(border_group=rr.rtf_border(bottom=True))
    df = {"P": list("xxxxyyy"), "G": list("AABBCCD"), "V": list("1234567")}
    pages = rr.as_rtftables(df, page_by="P", group_col="G", style=st)
    assert [[i for i, c in enumerate(p.cell_styles or []) if c] for p in pages] == [
        [1, 3], [1, 2]]


# -- fmt_value_paren(rounding) -------------------------------------------------


def test_fmt_value_paren_rounding():
    x = ["1 (100.5)", "2 (101.5)", "3 (50.0)"]
    # R 0.9.0
    assert rr.fmt_value_paren(x, nbsp=" ") == ["1  (100)", "2  (102)", "3 (50.0)"]
    assert rr.fmt_value_paren(x, nbsp=" ", rounding="sas") == [
        "1  (101)", "2  (102)", "3 (50.0)"]


# -- rtf_figures(render_*, png_device, render_format) / rtfplot() ---------------


def test_rtf_figures_takes_rs_draw_arguments(tmp_path):
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([1, 2], [2, 1])
    doc = rr.rtf_figures(rr.rtf_document(), fig, render_width=4, render_height=3,
                         render_dpi=100, png_device="auto", render_format="png")
    f = doc._pages[0]["content"]
    assert (f.img_width, f.img_height) == (400, 300)
    # a file path ignores them (a file has its size already)
    png = tmp_path / "f.png"
    fig.savefig(png, dpi=50)
    rr.rtf_figures(rr.rtf_document(), str(png), render_width=4, png_device="auto")
    plt.close(fig)


def test_only_the_values_python_can_draw_are_taken():
    """Case 1 of the ground rule: png_device is "auto" only and render_format
    "png" only; R's ragg / png devices and devEMF are not offered."""
    def draw():
        pass

    for kw, msg in [({"png_device": "ragg"}, '`png_device` must be "auto".'),
                    ({"png_device": "png"}, '`png_device` must be "auto".'),
                    ({"render_format": "emf"}, '`render_format` must be "png".'),
                    ({"render_format": "svg"}, '`render_format` must be "png".')]:
        with pytest.raises(ValueError, match=re.escape(msg)):
            rr.rtfplot(draw, **kw)
    with pytest.raises(ValueError, match="a file already has a size"):
        rr.rtfplot("f.png", png_device="auto")
