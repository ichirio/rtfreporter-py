"""Port of R tests/testthat/test-auto-title.R: ``rtf_tables(auto_title=True)``
-- the page name as the last title row (R #310) -- and the ``{PAGE_HEADING}``
row that says where the heading goes in the title block (R #922).  The
rendered documents are compared byte for byte with R's
(data-raw/xcheck/p5b_assemble_r.R).

Not ported: "plan_paginate_rows(heading =, heading_at = ) goes the same way"
(table_plan() is not in this release)."""

import copy
import re
from pathlib import Path

import pytest

import rtfreporter as rr

D = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "auto_title"
PNG = str(D / "dot.png")


def _golden(id):
    return (D / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _pages():
    d = {"G": ["Cohort A", "Cohort A", "Cohort B"], "Stat": ["n", "Mean", "n"],
         "Value": ["24", "1.5", "18"]}
    return rr.as_rtftables(d, split="by_value", group_col="G", border="tfl")


def _title(doc, i):
    return doc._pages[i]["title"]


def _texts(doc, i):
    t = _title(doc, i)
    t = [t] if isinstance(t, (str, dict)) else (t or [])
    return [r["text"] if isinstance(r, dict) else str(r) for r in t]


def _render_txt(doc, fmt):
    doc = copy.copy(doc)
    doc.style = rr.rtf_style(title_format=fmt)
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _render(doc, fmt, id=None):
    txt = _render_txt(doc, fmt)
    if id is not None:
        assert txt == _golden(id)
    return txt.split("\n")


def _unnamed(pages):
    out = []
    for p in pages:
        p = p.copy()
        p.name = None
        out.append(p)
    return out


# -- the label ------------------------------------------------------------------

# R: "the page name becomes the title of an untitled table"
def test_page_name_becomes_the_title():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True)
    assert _texts(doc, 0) == ["Cohort A"]
    assert _texts(doc, 1) == ["Cohort B"]


# R: "an existing title keeps its place and the name goes last"
def test_existing_title_first_name_last():
    doc = rr.rtf_document().rtf_tables(_pages(), titles=["Table 14.1.1", "Table 14.1.2"],
                                       auto_title=True)
    assert _texts(doc, 0) == ["Table 14.1.1", "Cohort A"]
    assert _texts(doc, 1) == ["Table 14.1.2", "Cohort B"]


# R: "a multi-row existing title keeps every row"
def test_multi_row_title_keeps_every_row():
    doc = rr.rtf_document().rtf_tables(
        _pages(), titles=[["Table 14.1.1", "Demographics"], ["Table 14.1.2", "Demographics"]],
        auto_title=True)
    assert _texts(doc, 0) == ["Table 14.1.1", "Demographics", "Cohort A"]


# R: "the label is left-aligned by default"
def test_label_left_by_default():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True)
    assert _title(doc, 0)[0]["align"] == "left"


# R: "title_label_align moves it"
def test_title_label_align_moves_it():
    for a in ("left", "center", "right"):
        doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True, title_label_align=a)
        assert _title(doc, 0)[0]["align"] == a


# R: "an invalid alignment is rejected"
def test_invalid_alignment_rejected():
    for bad in ("middle", ["left", "right"]):
        with pytest.raises(ValueError, match='must be "left", "center", or "right"'):
            rr.rtf_document().rtf_tables(_pages(), auto_title=True, title_label_align=bad)


# -- both title formats ---------------------------------------------------------

# R: "the label renders under either title_format"
def test_label_renders_under_either_format():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True)
    for fmt in ("text", "table"):
        txt = "\n".join(_render(doc, fmt, f"label_{fmt}"))
        assert "Cohort A" in txt and "Cohort B" in txt


# R: "the label carries \\ql in the rendered output"
def test_label_carries_ql():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True)
    for fmt in ("text", "table"):
        hit = [ln for ln in _render(doc, fmt) if "Cohort A" in ln]
        hit = [ln for ln in hit if not re.search(r"cellx[0-9]+\\?[a-z]*\\cellx", ln)]
        assert any("\\ql" in ln for ln in hit)


# R: "a right-aligned label carries \\qr"
def test_right_label_carries_qr():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_title=True, title_label_align="right")
    hit = [ln for ln in _render(doc, "text", "label_right") if "Cohort A" in ln]
    assert any("\\qr" in ln for ln in hit)


# -- gating ---------------------------------------------------------------------

# R: "the default leaves titles untouched"
def test_default_leaves_titles_untouched():
    doc = rr.rtf_document().rtf_tables(_pages())
    assert _title(doc, 0) is None
    assert _title(doc, 1) is None


# R: "an unnamed list is a no-op"
def test_unnamed_list_is_a_no_op():
    doc = rr.rtf_document().rtf_tables(_unnamed(_pages()), auto_title=True)
    assert _title(doc, 0) is None
    assert _title(doc, 1) is None


# R: "only the named elements of a partly named list get a label"
def test_partly_named_only_named_get_a_label():
    p = _pages()
    doc = rr.rtf_document().rtf_tables({"Cohort A": p[0], "": p[1]}, auto_title=True)
    assert _texts(doc, 0) == ["Cohort A"]
    assert _title(doc, 1) is None


# -- composition ----------------------------------------------------------------

# R: "auto_title composes with auto_section"
def test_auto_title_with_auto_section():
    doc = rr.rtf_document().rtf_tables(_pages(), auto_section=True, auto_title=True)
    assert _texts(doc, 0) == ["Cohort A"]
    assert _texts(doc, 1) == ["Cohort B"]
    assert sum(p.get("section") is not None for p in doc._pages) == 2


# R: "a title carried on the object as an attribute is kept"
def test_title_carried_on_the_object_is_kept():
    p = _pages()
    p[0].titles = "From the source object"
    doc = rr.rtf_document().rtf_tables(p, auto_title=True)
    assert _texts(doc, 0) == ["From the source object", "Cohort A"]


# R: "the document renders end to end"
def test_renders_end_to_end(tmp_path):
    doc = rr.rtf_document().rtf_tables(_pages(), titles=["Table 14.1.1", "Table 14.1.2"],
                                       auto_title=True)
    f = tmp_path / "o.rtf"
    rr.generate_rtfreport(doc, str(f), overwrite=True)
    assert f.exists()
    assert f.read_bytes().decode("ascii").replace("\r\n", "\n") == _golden("titled")


# R: "a page that opens an auto section keeps the title carried on it (as_rtftables)"
def test_auto_section_page_keeps_its_carried_title():
    p = _pages()
    p[0].titles = "Title of cohort A"
    p[1].footnotes = "Footnote of cohort B"
    doc = rr.rtf_document().rtf_tables(p, auto_section=True)
    assert _texts(doc, 0) == ["Title of cohort A"]
    x = " ".join(_render(doc, None, "section_carried"))
    assert "Title of cohort A" in x
    assert "Footnote of cohort B" in x


# R: "rtf_titles() keeps the page's heading under the titles it sets (#748)"
def test_rtf_titles_keeps_the_heading():
    doc = (rr.rtf_document().rtf_tables(_pages(), titles=["Table 14.1.1"], auto_title=True)
           .rtf_titles([["Table 14.1.1", "Demographics"]]))
    assert _texts(doc, 0) == ["Table 14.1.1", "Demographics", "Cohort A"]
    assert _texts(doc, 1) == ["Table 14.1.1", "Demographics", "Cohort B"]
    doc2 = rr.rtf_titles(doc, ["Only"])
    assert _texts(doc2, 0) == ["Only", "Cohort A"]
    doc3 = (rr.rtf_document().rtf_tables(_pages(), titles=["T"], auto_title=False)
            .rtf_titles(["New"]))
    assert _texts(doc3, 0) == ["New"]
    assert _texts(doc3, 1) == ["New"]


# -- {PAGE_HEADING}: where the heading goes in the title block (#922) -------------

def _named_data():
    return {"Heading Alpha": {"Item": ["row a1", "row a2"], "Val": ["1", "2"]},
            "Heading Beta": {"Item": ["row b1", "row b2"], "Val": ["3", "4"]}}


def _named():
    return {k: rr.rtftable(v) for k, v in _named_data().items()}


def _mk():
    return {"text": "{PAGE_HEADING}", "align": "right", "italic": True}


def _shell(marker=None):
    return ["Table 14.3.4.2", "Shift Table", marker or _mk(), "(Safety Analysis Set)"]


def _in_order(lines, texts):
    p = [next((i for i, ln in enumerate(lines) if t in ln), None) for t in texts]
    assert None not in p
    assert p == sorted(p)


# R: "{PAGE_HEADING} via rtf_titles() puts the heading at the marker's place, with its align"
def test_marker_via_rtf_titles():
    doc = rr.rtf_document().rtf_tables(_named(), auto_title=True).rtf_titles([_shell()])
    for i, nm in enumerate(["Heading Alpha", "Heading Beta"]):
        assert _texts(doc, i) == ["Table 14.3.4.2", "Shift Table", nm, "(Safety Analysis Set)"]
        row = _title(doc, i)[2]
        assert row["align"] == "right"
        assert row.get("italic") is True
        assert row.get("heading") is True
    for fmt in ("text", "table"):
        x = _render(doc, fmt, f"marker_{fmt}")
        _in_order(x, ["Table 14.3.4.2", "Shift Table", "Heading Alpha",
                      "(Safety Analysis Set)", "row a1"])
        hit = next(ln for ln in x if "Heading Alpha" in ln)
        assert "\\qr" in hit
        assert not any("PAGE_HEADING" in ln for ln in x)


# R: "{PAGE_HEADING} given to rtf_tables(titles = ), and carried as the rtf_titles attribute"
def test_marker_in_rtf_tables_titles_and_carried():
    doc = rr.rtf_document().rtf_tables(_named(), titles=[_shell()], auto_title=True)
    assert _texts(doc, 1) == ["Table 14.3.4.2", "Shift Table", "Heading Beta",
                              "(Safety Analysis Set)"]
    assert _title(doc, 1)[2]["align"] == "right"
    pages = []
    for name, d in _named_data().items():
        p = rr.as_rtftables(d)[0]
        p.name = name
        p.titles = _shell()
        pages.append(p)
    doc2 = rr.rtf_document().rtf_tables(pages, auto_title=True)
    assert _texts(doc2, 0) == ["Table 14.3.4.2", "Shift Table", "Heading Alpha",
                               "(Safety Analysis Set)"]
    doc3 = rr.rtf_document().rtf_tables(_named(), titles=[["T", "{PAGE_HEADING}", "U"]],
                                        auto_title=True, title_label_align="center")
    assert _texts(doc3, 0) == ["T", "Heading Alpha", "U"]
    assert _title(doc3, 0)[1]["align"] == "center"
    assert _title(doc3, 0)[1].get("heading") is True


# R: "a title block without the marker keeps the heading last, as before"
def test_no_marker_heading_last():
    doc = rr.rtf_document().rtf_tables(_named(), titles=[["T1", "T2"]], auto_title=True)
    assert _texts(doc, 0) == ["T1", "T2", "Heading Alpha"]
    assert _title(doc, 0)[2] == {"text": "Heading Alpha", "align": "left", "heading": True}
    doc2 = rr.rtf_document().rtf_tables(_named(), auto_title=True).rtf_titles([["T1", "T2"]])
    assert [p["title"] for p in doc2._pages] == [p["title"] for p in doc._pages]
    assert _render(doc2, "text") == _render(doc, "text")


# R: "a second rtf_titles() moves the heading to its marker, or puts it last"
def test_second_rtf_titles_moves_the_heading():
    doc = rr.rtf_document().rtf_tables(_named(), auto_title=True).rtf_titles([_shell()])
    moved = rr.rtf_titles(doc, [[{"text": "{PAGE_HEADING}", "bold": False}, "Other", "Last"]])
    assert _texts(moved, 0) == ["Heading Alpha", "Other", "Last"]
    assert _title(moved, 0)[0].get("bold") is not True
    assert _texts(moved, 1) == ["Heading Beta", "Other", "Last"]
    last = rr.rtf_titles(doc, [["Other", "Last"]])
    assert _texts(last, 0) == ["Other", "Last", "Heading Alpha"]
    again = rr.rtf_titles(doc, [_shell()])
    assert _texts(again, 1) == _texts(doc, 1)


# R: "a page with no heading loses the {PAGE_HEADING} row, on every path"
def test_page_without_heading_loses_the_marker_row():
    def chk(doc, n_rows):
        for i in range(len(doc._pages)):
            assert len(_title(doc, i) or []) == n_rows
            assert not any("PAGE_HEADING" in t for t in _texts(doc, i))
        for fmt in ("text", "table"):
            assert not any("PAGE_HEADING" in ln for ln in _render(doc, fmt))

    plain = rr.rtf_document().rtf_tables([_named()["Heading Alpha"]], titles=[_shell()])
    chk(plain, 3)
    assert _texts(plain, 0) == ["Table 14.3.4.2", "Shift Table", "(Safety Analysis Set)"]
    off = rr.rtf_document().rtf_tables(_named(), titles=[_shell()], auto_title=False)
    chk(off, 3)
    off2 = rr.rtf_document().rtf_tables(_named(), auto_title=False).rtf_titles([_shell()])
    chk(off2, 3)
    half = dict(zip(["Heading Alpha", ""], _named().values(), strict=True))
    mixed = rr.rtf_document().rtf_tables(half, titles=[_shell()], auto_title=True)
    assert len(_title(mixed, 0)) == 4
    assert len(_title(mixed, 1)) == 3
    assert not any("PAGE_HEADING" in ln for ln in _render(mixed, "text", "marker_mixed"))
    only = rr.rtf_document().rtf_tables([_named()["Heading Alpha"]], titles=["{PAGE_HEADING}"])
    assert len(_title(only, 0) or []) == 0
    assert not any("PAGE_HEADING" in ln for ln in _render(only, "text", "marker_only"))
    sec = rr.rtf_document().rtf_tables(_named(), titles=[_shell()], auto_title=False,
                                       auto_section=True)
    chk(sec, 3)


# R: "{PAGE_HEADING} must be a row's whole text, once per block"
def test_marker_must_be_a_whole_row_once():
    d = rr.rtf_document()
    with pytest.raises(ValueError, match="cannot share a row with other text"):
        d.rtf_tables(_named(), titles=["Parameter: {PAGE_HEADING}"], auto_title=True)
    with pytest.raises(ValueError, match="multi-line string"):
        d.rtf_tables(_named(), titles=[["T", "Line 1\n{PAGE_HEADING}"]], auto_title=True)
    with pytest.raises(ValueError, match="cannot share a row"):
        d.rtf_tables(_named(), titles=[[{"text": "x {PAGE_HEADING}"}]], auto_title=False)
    with pytest.raises(ValueError, match="2 rows of one title block"):
        d.rtf_tables(_named(), titles=[["{PAGE_HEADING}", "T", "{PAGE_HEADING}"]],
                     auto_title=True)
    doc = d.rtf_tables(_named(), auto_title=True)
    with pytest.raises(ValueError, match="cannot share a row"):
        rr.rtf_titles(doc, [["A: {PAGE_HEADING}"]])
    with pytest.raises(ValueError, match="2 rows"):
        rr.rtf_titles(doc, [["{PAGE_HEADING}", "{PAGE_HEADING}"]])
    with pytest.raises(ValueError, match="multi-line"):
        rr.rtf_titles(d.rtf_tables(_named()), ["a\n{PAGE_HEADING}"])


# R: "cont_title comes after the block; a paginated table's later pages keep the heading"
def test_cont_title_after_the_block_and_heading_kept():
    big = {"Item": [f"row {i:02d}" for i in range(1, 61)], "Val": [str(i) for i in range(1, 61)]}
    pages = rr.as_rtftables(big, split="rows", split_rows=[24])  # R split_rows = 25 (1-based)
    for p in pages:
        p.name = "Heading Alpha"
    doc = rr.rtf_document().rtf_tables(pages, titles=[_shell()], auto_title=True,
                                       cont_title="(continued)")
    assert len(doc._pages) > 1
    pg = rr.rtf_layout(doc).pages
    block = ["Table 14.3.4.2", "Shift Table", "Heading Alpha", "(Safety Analysis Set)"]
    for k, p in enumerate(pg):
        got = [r["text"] if isinstance(r, dict) else r for r in p["segments"][0]["title"]]
        assert got == (block if k == 0 else block + ["(continued)"])
    x = _render(doc, "text", "cont_title")
    _in_order(x, ["Table 14.3.4.2", "Heading Alpha", "(Safety Analysis Set)", "(continued)"])
    assert not any("PAGE_HEADING" in ln for ln in x)


# R: "a heading with C_{max} prints its subscript at the marker"
def test_heading_markup_at_the_marker():
    nm = {"Parameter: C_{max} (ng/mL)": _named()["Heading Alpha"]}
    doc = rr.rtf_document().rtf_tables(nm, titles=[_shell()], auto_title=True)
    for fmt in ("text", "table"):
        x = _render(doc, fmt, f"cmax_{fmt}")
        assert any("{\\sub max}" in ln for ln in x), fmt
        assert not any("PAGE_HEADING" in ln for ln in x)


# R: "the marker is listed in rtf_text_tokens(), and a header or column header does not fill it"
def test_marker_listed_in_text_tokens():
    tk = rr.rtf_text_tokens()
    row = [r for r in tk if r["token"] == "{PAGE_HEADING}"]
    assert len(row) == 1
    assert row[0]["kind"] == "title"
    from rtfreporter import _run_tokens

    assert "PAGE_HEADING" not in getattr(_run_tokens, "_RENDER_TOKENS", ())


# R: "a marker row that reaches the renderer is not printed: rtf_figures(titles = ), a block by hand"
def test_marker_row_reaching_the_renderer_is_not_printed():
    from rtfreporter.render import _normalize_text_block as norm

    rows = norm(["A", "{PAGE_HEADING}", {"text": "{PAGE_HEADING}", "align": "left"}, "B"], False)
    assert [r["text"] for r in rows] == ["A", "B"]
    assert norm("{PAGE_HEADING}", True)[0]["text"] == "{PAGE_HEADING}"
    doc = rr.rtf_document().rtf_figures(PNG, titles=[["Figure 1", "{PAGE_HEADING}"]])
    rtf = doc.generate_rtfreport().replace("\r\n", "\n")
    assert rtf == _golden("figure_marker")
    assert "Figure 1" in rtf
    assert "PAGE_HEADING" not in rtf


# R: "figure titles: a marker left in a figure page's title is dropped by rtf_titles()"
def test_marker_in_figure_title_dropped_by_rtf_titles():
    doc = rr.rtf_document().rtf_figures(PNG).rtf_titles([_shell()])
    assert len(_title(doc, 0)) == 3
    assert not any("PAGE_HEADING" in ln for ln in _render(doc, "text", "figure_rtf_titles"))
