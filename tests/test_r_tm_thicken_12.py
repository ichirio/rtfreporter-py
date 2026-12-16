"""Port of R tests/testthat/test-tm-thicken-12.R (the part-only FRs of the
areas IX, AS and DC): one test per R block, named after it.  The table_plan
(PL) blocks and the AI-manual kit are out of scope; positions are 0-based in
Python; a nested toc_style key is named as Python has it
(``toc_style.entry.hanging``)."""

import contextlib
import re
import struct
import zlib
from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter import _run_tokens
from test_r_assemble_toc_title import _asm, _entries, _inputs, _pages, _paras, _read


@contextlib.contextmanager
def _opts(**kw):
    old = rr.rtfreporter_options(**kw)
    try:
        yield
    finally:
        rr.rtfreporter_options(**old)


def _render(doc, **kw):
    return doc.generate_rtfreport(**kw).replace("\r\n", "\n")


def _has(x, w):
    return w in x


# ---- AS ---------------------------------------------------------------------

# R: FT-AS6203 [FR-AS260]
def test_toc_style_sizes_and_boldness(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B"}, font="Arial")
    tab = [{"file": f[0], "label": "a", "heading": "H"}, {"file": f[1], "label": "b"}]
    p = _paras(_asm(f, toc=tab))
    assert p[0] == "{\\pard\\qc\\b\\fs28 Table of Contents\\par}"
    assert p[1] == "{\\pard\\fs18\\par}"
    assert p[2] == "{\\pard\\b\\fs22 H\\par}"
    assert p[3].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    st = {"title": {"size": 16, "bold": False}, "heading": {"size": 12, "bold": False},
          "entry": {"size": 9, "bold": True}, "gap": {"size": 6}}
    q = _paras(_asm(f, toc=tab, toc_style=st))
    assert q[0] == "{\\pard\\qc\\fs32 Table of Contents\\par}"
    assert q[1] == "{\\pard\\fs12\\par}"
    assert q[2] == "{\\pard\\fs24 H\\par}"
    assert q[3].startswith("{\\pard\\ri648\\keep\\b\\fs18\\tqr\\tldot\\tx13680 ")
    assert _entries(_asm(f, toc="auto", toc_style={"entry": {"size": 10.5}}))[0].startswith(
        "{\\pard\\ri756\\keep\\fs21\\tqr")
    p1 = _paras(_asm(f, toc=tab, toc_style={"entry": {"bold": True}}))
    assert p1[3].startswith("{\\pard\\ri720\\keep\\b\\fs20\\tqr")
    assert p1[0] == p[0]
    p2 = _paras(_asm(f, toc=tab, toc_style={"heading": {"size": 13}}))
    assert p2[2] == "{\\pard\\b\\fs26 H\\par}"
    assert _paras(_asm(f, toc=tab, toc_style={})) == p
    with _opts(toc_style={"title": {"size": 20}}):
        assert _paras(_asm(f, toc="auto"))[0] == "{\\pard\\qc\\b\\fs40 Table of Contents\\par}"
        assert _paras(_asm(f, toc="auto", toc_style={"title": {"size": 8}}))[0] == (
            "{\\pard\\qc\\b\\fs16 Table of Contents\\par}")
    assert "toc_style" in rr.rtfreporter_options()
    assert rr.rtfreporter_options()["toc_style"] is None
    x = _asm(f, toc=tab)
    assert "Arial" in x[1]
    assert not any(re.search(r"\\f[0-9]", s) for s in _paras(x))
    toc = [{"file": f[i % 2], "label": f"Entry {i + 1:02d}"} for i in range(30)]
    small = _asm(f, toc=toc)
    big = _asm(f, toc=toc, toc_style={"entry": {"size": 20}})
    assert not any("\\pagebb" in s for s in small)
    assert any("\\pagebb" in s for s in big)


# R: FT-AS6204 [FR-AS263]
def test_a_long_toc_is_split_and_numbered_in_one_sequence(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B"}, pages=[2, 1])
    n = 40
    toc = [{"file": f[i % 2], "label": f"Entry {i + 1:02d}",
            **({"heading": "Safety"} if i == 34 else {})} for i in range(n)]
    x = _asm(f, toc=toc)
    p = _paras(x)
    pb = [i for i, s in enumerate(p) if "\\pagebb" in s]
    assert len(pb) == 1
    assert p[pb[0]] == "{\\pard\\pagebb\\b\\fs22 Safety\\par}"
    assert "Entry 35" in p[pb[0] + 1]
    assert sum("PAGEREF" in s for s in p[:pb[0]]) == 34
    plain = _paras(_asm(f, toc=[{"file": e["file"], "label": e["label"]} for e in toc]))
    pb = [i for i, s in enumerate(plain) if "\\pagebb" in s]
    assert len(pb) == 1
    assert plain[pb[0]].startswith("{\\pard\\pagebb")
    assert "Entry 36" in plain[pb[0]]
    assert "\\sectd\\sbkpage\\lndscpsxn" in x
    assert not any(re.search("pgnlcrm|pgnrestart|pgndec", s) for s in x)
    assert _pages(x)[:2] == [3, 5]


def _long_label(number="14.3.2"):
    return (f"Table {number} Summary of treatment-emergent adverse events by system organ "
            "class, preferred term and maximum severity in the safety population, all "
            "randomised subjects who received at least one dose of study treatment, "
            "excluding those from site 99")


# R: FT-AS6205 [FR-AS265]
def test_a_long_label_stays_in_one_paragraph_and_the_estimate_wraps(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 Demographics",
                           "t_14_3_2": "Table 14.3.2 Adverse Events",
                           "t_14_3_3": "Table 14.3.3 Laboratory"})
    toc = [{"file": f[0], "label": "Table 14.1.1 Demographics", "level": 2},
           {"file": f[1], "label": _long_label(), "level": 2},
           {"file": f[2], "label": _long_label("14.3.2.1"), "level": 3}]
    e = _entries(_asm(f, toc=toc))
    assert len(e) == 3
    assert _long_label() in e[1]
    assert e[1].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert e[2].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert not any(re.search(r"\\fi[0-9-]", s) for s in e)
    assert sum(s.endswith("\\par}") for s in e) == 3
    g = _inputs(tmp_path / "g" if (tmp_path / "g").mkdir() is None else tmp_path,
                {"t_14_1_1": "A", "t_14_2_1": "B"})

    def pages_of(n, level):
        toc = [{"file": g[i % 2], "label": "x" if i < 34 else "y" * n,
                "level": 2 if i < 34 else level} for i in range(35)]
        return sum("\\pagebb" in s for s in _paras(_asm(g, toc=toc))) + 1
    assert pages_of(107, 2) == 1
    assert pages_of(108, 2) == 2
    assert pages_of(107, 3) == 1
    assert pages_of(108, 3) == 2


# R: FT-AS6206 [FR-AS269]
def test_toc_entry_hanging(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C"})
    toc = [{"file": f[0], "heading": "Efficacy", "label": "One", "level": 1},
           {"file": f[1], "label": "Two", "level": 2},
           {"file": f[2], "label": "Three", "level": 3}]
    x0 = _asm(f, toc=toc)
    e0 = _entries(x0)
    assert len(e0) == 3
    assert not any(re.search(r"\\fi[0-9-]", s) for s in e0)
    assert e0[1].startswith("{\\pard\\ri720\\keep\\fs20\\tqr")
    assert _asm(f, toc=toc, toc_style={"entry": {"hanging": False}}) == x0
    x1 = _asm(f, toc=toc, toc_style={"entry": {"hanging": True}})
    for s in _entries(x1):
        assert s.startswith("{\\pard\\li720\\fi-720\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    for s in _entries(_asm(f, toc=toc, toc_style={"entry": {"hanging": 360}})):
        assert s.startswith("{\\pard\\li360\\fi-360\\ri720\\keep\\fs20\\tqr")

    def noent(lines):
        return [s for s in _paras(lines) if "PAGEREF" not in s]
    assert noent(x1) == noent(x0)
    assert not any(re.search(r"\\fi[0-9-]", s) for s in noent(x1))
    (tmp_path / "g").mkdir()
    g = _inputs(tmp_path / "g", {"t_14_4_1": "D", "t_14_5_1": "E"})
    big = [{"file": g[i % 2], "label": "x" if i < 33 else "y" * 214, "level": 2}
           for i in range(34)]

    def npb(st):
        return sum("\\pagebb" in s for s in _paras(_asm(g, toc=big, toc_style=st)))
    assert npb(None) == 0
    assert npb({"entry": {"hanging": True}}) == 1
    assert npb({"entry": {"hanging": 720}}) == 1
    with _opts(toc_style={"entry": {"hanging": 360}}):
        assert _entries(_asm(f, toc=toc))[1].startswith(
            "{\\pard\\li360\\fi-360\\ri720\\keep\\fs20\\tqr")
        assert _entries(_asm(f, toc=toc, toc_style={"entry": {"hanging": True}}))[1].startswith(
            "{\\pard\\li720\\fi-720\\ri720\\keep\\fs20\\tqr")
        assert not any(re.search(r"\\fi[0-9-]", s) for s in _entries(
            _asm(f, toc=toc, toc_style={"entry": {"hanging": False}})))
    out = str(tmp_path / "bad.rtf")
    msg = "`toc_style.entry.hanging` must be True, False or a positive whole number of twips"
    for h in ("yes", -1, 0, 1.5, [1, 2], [True, False]):
        with pytest.raises(ValueError) as e:
            rr.assemble_rtf(f, out, toc="auto", toc_style={"entry": {"hanging": h}})
        assert msg in str(e.value), h
    for key, tail in (("heading", "; it takes size, bold"), ("title", ""), ("gap", "")):
        with pytest.raises(ValueError) as e:
            rr.assemble_rtf(f, out, toc="auto", toc_style={key: {"hanging": True}})
        assert f"`toc_style.{key}` has unknown key(s) 'hanging'{tail}" in str(e.value), key


# R: FT-AS6207 [FR-AS250]
def test_a_toc_entry_from_a_title_is_the_title_as_shown(tmp_path):
    def mk(name, title, tokens=None):
        f = str(tmp_path / name)
        doc = rr.rtf_document(tokens=tokens, program="prog_x.py").rtf_tables(
            {"A": [1, 2], "B": ["x", "x"]}, titles=[[title]])
        rr.generate_rtfreport(doc, f, overwrite=True)
        return f
    f1 = mk("t_14_1_1.rtf", "Table 14.1.1 {STUDY} {PROGRAM} p{PAGE}/{TOTAL_PAGES} "
                            "[{AUTO_PAGE}/{AUTO_TOTAL_PAGES}] {BOOK_PAGE} H_{2}O \u00b5g",
            tokens={"STUDY": "XY-1"})
    f2 = mk("t_14_2_1.rtf", "Table 14.2.1 Plain")
    src = "\n".join(_read(f1))
    assert "\\chpgn" in src
    assert "NUMPAGES" in src
    assert "{\\*\\rtfreporterbookpage}" in src
    assert "H{\\sub 2}O" in src
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc="auto")
    lines = _read(out)
    ent = [s for s in lines if "HYPERLINK" in s]
    want = "Table 14.1.1 XY-1 prog_x.py p1/1 [ / ] H2O \\u181?g"
    assert "{\\fldrslt " + want + "}}" in ent[0]
    assert "{\\fldrslt Table 14.2.1 Plain}}" in ent[1]
    assert not re.search(r"\\chpgn|NUMPAGES\}|rtfreporterbookpage|\\sub", ent[0])
    ol = [s for s in lines if "outlinelevel" in s]
    assert ol[0] == ("{\\pard\\plain\\cf2\\fs2\\sl1\\slmult0\\sa0\\sb0\\outlinelevel0 "
                     + want + "\\par}")
    Path(out).unlink()
    sp = rr.assemble_folder(str(tmp_path))
    lab = next(r["label"] for r in sp if "t_14_1_1" in r["file"])
    assert "XY-1 prog_x.py p1/1 [ / ] H2O \u00b5g" in lab
    assert "{" not in lab


# ---- DC ---------------------------------------------------------------------

def _rowdefs(txt, key):
    rows = re.findall(r"\\trowd.*?\\row(?![a-z])", txt, flags=re.S)
    r = next((x for x in rows if key in x), None)
    assert r is not None, f"no row holds {key}"
    n = r.count("\\cellx")
    body = re.sub(r"^.*?\\trowd(\\trrh[0-9]+)?(\\trq[cr])?", "", r, count=1, flags=re.S)
    defs = re.split(r"\\cellx[0-9]+", body)[:n]
    assert defs, f"no cells in the row of {key}"
    return defs


def _side(defs, side):
    return [f"\\clbrdr{side}" in d for d in defs]


def _band_doc(rows_for, border=None):
    d = rr.rtf_section(rr.rtf_document(), page=1,
                       header=rr.rtf_header(rows_for("H"), border=border),
                       footer=rr.rtf_footer(rows_for("F"), border=border))
    d = d.rtf_tables([rr.rtftable({"A": ["1"], "B": ["x"]})])
    return d.rtf_footnotes([rows_for("N")], border=border)


# R: FT-DC6201 [FR-DC359]
def test_a_token_value_is_written_as_it_is():
    held = {"OWN1": "{PAGE}", "OWN2": "{AUTO_PAGE}", "OWN3": "{PROGRAM}", "OWN4": "{DATETIME}",
            "OWN5": "{OWN1}"}
    text = "{OWN1}|{OWN2}|{OWN3}|{OWN4}|{OWN5}"
    want = "\\{PAGE\\}|\\{AUTO_PAGE\\}|\\{PROGRAM\\}|\\{DATETIME\\}|\\{OWN1\\}"

    def build(tokens=None):
        d = rr.rtf_document(tokens=tokens, program="prog/t_14.py")
        d = rr.rtf_section(d, page=1, header=rr.rtf_header([{"l": f"h[ {text} ]"}]),
                           footer=rr.rtf_footer([{"l": f"f[ {text} ]"}]))
        return d.rtf_tables({"A": ["1"], "B": ["x"]}, titles=[f"t[ {text} ]"],
                            footnotes=[[f"n[ {text} ]"]])

    def check(txt, info):
        for k in "hftn":
            assert f"{k}[ {want} ]" in txt, (info, k)
        assert "\\chpgn" not in txt, info
        assert "prog/t_14.py" not in txt, info
    check(_render(build(held)), "document")
    with _opts(tokens=held):
        check(_render(build()), "option")
    pages = rr.as_rtftables({"G": ["{PAGE}", "{AUTO_PAGE}"], "V": [1, 2]}, split="by_value",
                            group_col="G")
    doc2 = rr.rtf_section(rr.rtf_document(), page=1, header=None,
                          footer=rr.rtf_footer([{"l": "g[{G}]"}])).rtf_tables(pages)
    txt2 = _render(doc2)
    assert "g[\\{PAGE\\}]" in txt2
    assert "g[\\{AUTO_PAGE\\}]" in txt2
    assert "\\chpgn" not in txt2
    doc3 = rr.rtf_section(rr.rtf_document(program="a/{PAGE}.py"), page=1, header=None,
                          footer=rr.rtf_footer([{"l": "p[{PROGRAM}] [{PROGRAM_DIR}]"}]))
    assert "p[a/\\{PAGE\\}.py] [a]" in _render(doc3.rtf_tables({"A": ["1"]}))


# R: FT-DC6202 [FR-DC361]
def test_doubled_braces_in_bands_titles_and_footnotes():
    cases = [("a {{ b }} c", "a \\{ b \\} c"), ("{{PAGE}}", "\\{PAGE\\}"),
             ("{{STUDY}} {STUDY}", "\\{STUDY\\} EX-1"), ("{{PAGE}} {PAGE}", "\\{PAGE\\} 1"),
             ("{{x}}", "\\{x\\}"), ("{UNKNOWN}", "\\{UNKNOWN\\}"), ("a { b", "a \\{ b"),
             ("a } b", "a \\} b"), ("{{{{ and }}}}", "\\{\\{ and \\}\\}")]

    def mk(text, where, markup="none"):
        mark = f"Mk {text} kM"
        doc = rr.rtf_document(tokens={"STUDY": "EX-1"}).rtf_tables(
            [rr.rtftable({"A": [mark if where == "cell" else "x"]}, markup=markup)])
        if where == "title":
            doc = rr.rtf_titles(doc, [mark])
        if where == "footnote":
            doc = rr.rtf_footnotes(doc, [mark])
        if where == "header":
            doc = rr.rtf_section(doc, header=rr.rtf_header([{"l": mark}], markup=markup))
        if where == "footer":
            doc = rr.rtf_section(doc, footer=rr.rtf_footer([{"l": mark}], markup=markup))
        return _render(doc)

    def got(txt):
        line = next(x for x in txt.split("\n") if "Mk " in x)
        return re.sub(r"^.*?(Mk .*? kM).*$", r"\1", line)
    for where in ("header", "footer", "title", "footnote"):
        for text, want in cases:
            assert got(mk(text, where)) == f"Mk {want} kM", (where, text)
        assert "Mk {\\super EX-1} kM" in got(mk("^{{STUDY}}", where, "script")), where
    assert got(mk("{{PAGE}}", "cell")) == "Mk \\{\\{PAGE\\}\\} kM"


# R: FT-DC6203 [FR-DC362]
def test_band_border_as_a_whole():
    rows3 = [{"l": "Ra", "r": "Rb"}, {"l": "Sa", "c": "Sb", "r": "Sc"}, {"c": "Tc"}]
    for kind in ("header", "footer"):
        def mkdoc(rows, border, tokens=None, kind=kind, **kw):
            band = (rr.rtf_header if kind == "header" else rr.rtf_footer)(rows, border=border,
                                                                         **kw)
            d = rr.rtf_section(rr.rtf_document(tokens=tokens), page=1, **{kind: band})
            return d.rtf_tables([rr.rtftable({"A": ["1"], "B": ["x"]})])
        b = _render(mkdoc(rows3, rr.rtf_border(top=True, bottom="double", inside_h="dot")))
        assert all(_side(_rowdefs(b, "Ra"), "t")), kind
        assert not any(_side(_rowdefs(b, "Sa"), "t")), kind
        assert not any(_side(_rowdefs(b, "Tc"), "t")), kind
        assert all("\\clbrdrb\\brdrdot" in d for d in _rowdefs(b, "Ra")), kind
        assert all("\\clbrdrb\\brdrdot" in d for d in _rowdefs(b, "Sa")), kind
        assert all("\\clbrdrb\\brdrdb" in d for d in _rowdefs(b, "Tc")), kind
        v = _render(mkdoc(rows3, rr.rtf_border(left=True, right=True, inside_v="dot")))
        for key in ("Ra", "Sa"):
            d = _rowdefs(v, key)
            assert "\\clbrdrl\\brdrs" in d[0] and "\\clbrdrr\\brdrdot" in d[0], (kind, key)
            assert "\\clbrdrr\\brdrs" in d[-1] and "\\clbrdrl\\brdrdot" in d[-1], (kind, key)
        one = _rowdefs(v, "Tc")
        assert len(one) == 1
        assert "\\clbrdrl\\brdrs" in one[0] and "\\clbrdrr\\brdrs" in one[0]
        assert "brdrdot" not in one[0]
        a = _render(mkdoc(rows3[:2], rr.rtf_border(all=True)))
        assert all(_side(_rowdefs(a, "Ra"), "t"))
        assert not any(_side(_rowdefs(a, "Ra"), "b"))
        assert all(_side(_rowdefs(a, "Sa"), "b"))
        assert not any(_side(_rowdefs(a, "Sa"), "t"))
        assert _side(_rowdefs(a, "Ra"), "l")[0] and _side(_rowdefs(a, "Sa"), "l")[0]
        two = _render(mkdoc(rows3[:2], rr.rtf_border(bottom=True)))
        assert not any(_side(_rowdefs(two, "Ra"), "b"))
        assert all(_side(_rowdefs(two, "Sa"), "b"))
        o = _rowdefs(_render(mkdoc(rows3[:1], rr.rtf_border(bottom=True, left=True, right=True,
                                                             inside_v="dot"))), "Ra")
        assert all(_side(o, "b"))
        assert "\\clbrdrl\\brdrs" in o[0] and "\\clbrdrr\\brdrdot" in o[0]
        assert "\\clbrdrl\\brdrdot" in o[1] and "\\clbrdrr\\brdrs" in o[1]

        def tok(pop):
            return _render(mkdoc([{"l": "Ra", "r": "Rb"}, {"c": "{POP}"}],
                                 rr.rtf_border(bottom=True), tokens={"POP": pop},
                                 drop_empty_rows=True))
        kept = tok("Safety")
        assert not any(_side(_rowdefs(kept, "Ra"), "b"))
        assert all(_side(_rowdefs(kept, "Safety"), "b"))
        gone = tok("")
        assert all(_side(_rowdefs(gone, "Ra"), "b"))
    f = _render(rr.rtf_section(rr.rtf_document(), page=1, footer=rr.rtf_footer(rows3))
                .rtf_tables([rr.rtftable({"A": ["1"]})]))
    assert set(_rowdefs(f, "Ra")) == {"\\clbrdrt\\brdrs\\brdrw15"}
    assert set(_rowdefs(f, "Sa") + _rowdefs(f, "Tc")) == {""}


# R: FT-DC6204 [FR-DC363]
def test_a_band_or_footnote_row_border_merged_over_the_block():
    def own(cols, border):
        return {"columns": cols, "border": border}

    def s1(k):
        return [own({"l": f"{k}1a", "r": f"{k}1b"}, rr.rtf_border(bottom=True)),
                own({"l": f"{k}2a", "r": f"{k}2b"}, rr.rtf_border(bottom="none", left="double"))]
    t1 = _render(_band_doc(s1, rr.rtf_border(bottom="dot", left=True)))
    for k in "HFN":
        r1, r2 = _rowdefs(t1, f"{k}1a"), _rowdefs(t1, f"{k}2a")
        assert all("\\clbrdrb\\brdrs" in d for d in r1), k
        assert "\\clbrdrl\\brdrs" in r1[0], k
        assert not any(_side(r2, "b")), k
        assert "\\clbrdrl\\brdrdb" in r2[0], k

    def s2(k):
        return [{"l": f"{k}1"}, own({"l": f"{k}2"}, rr.rtf_border(top="double"))]

    def s4(k):
        return [own({"l": f"{k}1"}, rr.rtf_border(bottom=True)),
                own({"l": f"{k}2"}, rr.rtf_border(top="double"))]
    t2 = _render(_band_doc(s2, rr.rtf_border(inside_h=True)))
    t3 = _render(_band_doc(s2, None))
    t4 = _render(_band_doc(s4, None))
    for k in "HFN":
        assert "\\clbrdrb\\brdrdb" in _rowdefs(t2, f"{k}1")[0], k
        assert not _side(_rowdefs(t2, f"{k}2"), "t")[0], k
        assert not _side(_rowdefs(t3, f"{k}1"), "b")[0], k
        assert "\\clbrdrt\\brdrdb" in _rowdefs(t3, f"{k}2")[0], k
        assert "\\clbrdrb\\brdrs" in _rowdefs(t4, f"{k}1")[0], k
        assert not _side(_rowdefs(t4, f"{k}2"), "t")[0], k

    def s5(k):
        return [own({"l": f"{k}1a", "r": f"{k}1b"},
                    rr.rtf_border(left=True, right=True, inside_v="dot")),
                {"l": f"{k}2a", "r": f"{k}2b"}]
    t5 = _render(_band_doc(s5, None))
    for k in "HFN":
        d = _rowdefs(t5, f"{k}1a")
        assert "\\clbrdrl\\brdrs" in d[0] and "\\clbrdrr\\brdrdot" in d[0], k
        assert "\\clbrdrl\\brdrdot" in d[1] and "\\clbrdrr\\brdrs" in d[1], k
        assert not any(_side(_rowdefs(t5, f"{k}2a"), "r")), k

    def s6(k):
        return [own({"l": f"{k}1"}, rr.rtf_border(bottom=rr.rtf_border_line(color="#C00000")))]
    t6 = _render(_band_doc(s6, None))
    assert "\\red192\\green0\\blue0" in t6
    for k in "HFN":
        assert "\\clbrdrb\\brdrs\\brdrw15\\brdrcf" in _rowdefs(t6, f"{k}1")[0], k


def _png(path):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 0,
                                                                          0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"\x00" * 5 * 4)) + chunk(b"IEND", b""))
    return str(path)


# R: FT-DC6205 [FR-DC383]
def test_a_footnote_table_is_placed_as_its_content(tmp_path):
    png = _png(tmp_path / "dot.png")

    def fig(align, style=None):
        d = rr.rtf_section(rr.rtf_document(style=style), page=1, header=None, footer=None)
        return d.rtf_figures([rr.rtfplot(png, width_twips=4320, height_twips=2880, align=align)],
                             titles="Figure 14.2.1", footnotes=["Note A", "Note B"])

    def tbl(align, style=None):
        d = rr.rtf_section(rr.rtf_document(style=style), page=1, header=None, footer=None)
        return d.rtf_tables([rr.rtftable({"A": [1], "B": ["x"]}, table_align=align,
                                         table_width_twips=6000)],
                            footnotes=[["Note A", "Note B"]])

    def rows(txt, text):
        return [r for r in re.findall(r"\\trowd[^\n]*", txt) if text in r]

    def last_cellx(rs):
        return [int(re.findall(r"cellx([0-9]+)", r)[-1]) for r in rs]
    word = {"center": "\\trqc", "right": "\\trqr", "left": ""}
    for al, w in word.items():
        for doc in (fig(al), tbl(al)):
            fn = rows(_render(doc), "Note ")
            assert len(fn) == 2
            if w:
                assert all(w in r for r in fn), al
            else:
                assert not any(re.search(r"\\trq[cr]", r) for r in fn), al
        assert last_cellx(rows(_render(fig(al)), "Note ")) == [4320, 4320], al
        assert last_cellx(rows(_render(tbl(al)), "Note ")) == [6000, 6000], al
        pg = rows(_render(fig(al, rr.rtf_style(footnote_width="page"))), "Note ")
        assert last_cellx(pg) == [13680, 13680], al
        if w:
            assert all(w in r for r in pg), al
        else:
            assert not any(re.search(r"\\trq[cr]", r) for r in pg), al
        pt = rows(_render(tbl(al, rr.rtf_style(footnote_width="page"))), "Note ")
        assert last_cellx(pt) == [13680, 13680], al
    doc = rr.rtf_section(rr.rtf_document(), page=1, header=rr.rtf_header([{"l": "HDR"}]),
                         footer=rr.rtf_footer([{"l": "FTR"}]))
    txt = _render(doc.rtf_figures([rr.rtfplot(png, width_twips=4320, height_twips=2880)],
                                  footnotes=["Note A"]))
    assert all("\\trqc" in r for r in rows(txt, "Note A"))
    assert not any(re.search(r"\\trq[cr]", r) for r in rows(txt, "HDR"))
    assert not any(re.search(r"\\trq[cr]", r) for r in rows(txt, "FTR"))
    tx = _render(fig("center", rr.rtf_style(footnote_format="text")))
    assert not any(re.search(r"\\trq[cr]", r) for r in rows(tx, "Note A"))
    assert "Note A" in tx


# ---- IX ---------------------------------------------------------------------

def _grp5():
    return {"Grp": ["A", "A", "B", "B", "C"], "Val": [1, 2, 3, 4, 5]}


# R: FT-IX6203 [FR-IX327] (positions as stored: R's "after row k" counts)
def test_explicit_blank_rows_win_over_set_blank_rows():
    df = rr.set_blank_rows(_grp5(), blank_rows=[rr.BEFORE_FIRST, rr.AFTER_LAST])
    assert rr.rtftable(df, blank_rows=1).blank_rows == [2]
    assert rr.rtftable(df, blank_rows=1, read_attributes=False).blank_rows == [2]
    assert rr.rtftable(df).blank_rows == [0, 5]
    assert rr.rtftable(df, read_attributes=True).blank_rows == [0, 5]
    assert rr.rtftable(df, read_attributes=False).blank_rows == []
    out = rr.set_blank_rows(_grp5(), blank_rows="between_groups", group_col="Grp")
    assert out.blank_rows == [1, 3]
    assert rr.rtftable(out).blank_rows == [2, 4]
    assert rr.rtftable(out, blank_rows=2).blank_rows == [3]
    assert rr.rtftable(out, read_attributes=False).blank_rows == []


# R: FT-IX6204 [FR-IX328]
def test_blank_rows_list_is_a_union():
    df = _grp5()
    by_change = rr.blank_rows_by_change("Grp", include_before_first=False,
                                        include_after_last=False)
    by_rule = rr.blank_rows_by_rule("Grp", "^C", "before")
    assert rr.rtftable(df, blank_rows=[rr.AFTER_LAST, by_change, by_rule]).blank_rows == [2, 4, 5]
    assert rr.rtftable(df, blank_rows=[1, 1, by_change, by_rule]).blank_rows == [2, 4]
    out = rr.set_blank_rows(df, blank_rows=[0, 1, "between_groups", by_change, by_rule],
                            group_col="Grp", blank_row_first=True, blank_row_end=True)
    assert rr.rtftable(out).blank_rows == [0, 1, 2, 4, 5]
    out2 = rr.set_blank_rows(df, blank_rows=[0, 1, "between_groups", by_change, by_rule],
                             group_col="Grp")
    assert rr.rtftable(out2).blank_rows == [1, 2, 4]
    tb = rr.as_rtftables(df, blank_rows=[0, 1, by_change, by_rule], blank_row_first=True,
                         blank_row_end=True, read_meta=False)[0]
    assert tb.blank_rows == [0, 1, 2, 4, 5]


def _bw(defs, side):
    out = []
    for d in defs:
        m = re.search(rf"\\clbrdr{side}\\brdr([a-z]+)", d)
        out.append(m.group(1) if m else "")
    return out


def _3x3():
    return {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"], "C": ["c1", "c2", "c3"]}


def _tbl_rtf(tbl):
    return _render(rr.rtf_document().rtf_tables([tbl]))


# R: FT-IX6205 [FR-IX331]
def test_style_body_border_merges_per_side_over_the_zone():
    thick = rr.rtf_border(bottom="thick")
    t0 = rr.rtftable(_3x3(), border="none").style_zone(last_row=thick)

    def rows(tbl, key):
        return _rowdefs(_tbl_rtf(tbl), key)
    assert _bw(rows(t0, "a3"), "b") == ["th", "th", "th"]
    er = t0.style_body(rows=2, cols=1, border=rr.rtf_border(bottom="none"))
    assert _bw(rows(er, "a3"), "b") == ["th", "", "th"]
    wins = t0.style_body(rows=2, cols=0, border=rr.rtf_border(bottom="double"))
    assert _bw(rows(wins, "a3"), "b") == ["db", "th", "th"]
    keep = t0.style_body(rows=2, cols=2, border=rr.rtf_border(top="dot"))
    assert _bw(rows(keep, "a3"), "b") == ["th", "th", "th"]
    assert _bw(rows(keep, "a3"), "t") == ["", "", "dot"]
    assert _bw(rows(er, "a1"), "b") == ["", "", ""]
    assert _bw(rows(er, "a2"), "b") == ["", "", ""]
    both = (rr.rtftable(_3x3(), border="none")
            .style_zone(body=rr.rtf_border(inside_h="dot"), last_row=thick)
            .style_body(rows=[1, 2], cols=0, border=rr.rtf_border(bottom="none")))
    assert _bw(rows(both, "a1"), "b") == ["dot", "dot", "dot"]
    assert _bw(rows(both, "a2"), "b") == ["", "dot", "dot"]
    assert _bw(rows(both, "a3"), "b") == ["", "th", "th"]
    lay = (rr.rtftable(_3x3(), border="none")
           .style_body(rows=0, cols=1, border=rr.rtf_border(bottom="single"))
           .style_body(rows=0, cols=1, border=rr.rtf_border(top="double")))
    assert _bw(rows(lay, "a1"), "b") == ["", "s", ""]
    assert _bw(rows(lay, "a1"), "t") == ["", "db", ""]
    lay2 = lay.style_body(rows=0, cols=1, border=rr.rtf_border(bottom="dot"))
    assert _bw(rows(lay2, "a1"), "b") == ["", "dot", ""]
    assert _bw(rows(lay2, "a1"), "t") == ["", "db", ""]


# R: FT-IX6206 [FR-IX334]
def test_style_body_background_overrides_the_column_fill():
    def fill(defs):
        out = []
        for d in defs:
            m = re.search(r"\\clcbpat([0-9]+)", d)
            out.append(m.group(1) if m else "")
        return out

    def rows(tbl, key):
        return _rowdefs(_tbl_rtf(tbl), key)
    h = rr.rtftable(_3x3()).style_cols(cols=1, header_background="#D6E4F0")
    assert [bool(x) for x in fill(rows(h, "A\\cell"))] == [False, True, False]
    for k in ("a1", "a2", "a3"):
        assert fill(rows(h, k)) == ["", "", ""], k
    c3 = rr.rtftable(_3x3()).style_cols(cols=2, background="#EFEFEF")
    assert [bool(x) for x in fill(rows(c3, "A\\cell"))] == [False, False, False]
    same = [fill(rows(c3, k))[2] for k in ("a1", "a2", "a3")]
    assert all(same) and len(set(same)) == 1
    o = c3.style_body(rows=1, cols=2, background="#F8D7DA")
    got = [fill(rows(o, k))[2] for k in ("a1", "a2", "a3")]
    assert all(got)
    assert got[0] == got[2] == same[0]
    assert got[1] != got[0]
    assert [bool(x) for x in fill(rows(o, "A\\cell"))] == [False, False, False]
    txt = _tbl_rtf(o)
    assert "\\red239\\green239\\blue239" in txt
    assert "\\red248\\green215\\blue218" in txt


# R: FT-IX6207 [FR-IX301] (Python's finders: the script Python runs, then the
# notebook; R's source() / Rscript / knitr / RStudio have no Python form)
def test_the_program_source_precedence(monkeypatch, capsys):
    def fb(**kw):
        d = rr.rtf_section(rr.rtf_document(**kw), page=1, header=None,
                           footer=rr.rtf_footer([{"l": "P={PROGRAM}"}]))
        return d.rtf_tables(rr.as_rtftables({"A": ["a"]}))

    def run(doc, **kw):
        out = _render(doc, **kw)
        return out, capsys.readouterr().err
    monkeypatch.setattr(_run_tokens, "_find_program",
                        lambda: ("found/s.py", "the script Python runs"))
    with _opts(program="opt.py"):
        out, err = run(fb(program="doc.py", program_fallback="fb_doc"), program="call.py",
                       program_fallback="fb_call")
        assert "P=call.py" in out and err == ""
        out, err = run(fb(program="doc.py", program_fallback="fb_doc"))
        assert "P=doc.py" in out and err == ""
        out, err = run(fb(program_fallback="fb_doc"))
        assert "P=opt.py" in out and err == ""
        assert "found/" not in out
    out, err = run(fb(program_fallback="fb_doc"))
    assert "the script Python runs" in err
    assert "P=found/s.py" in out
    monkeypatch.setattr(_run_tokens, "_find_program", lambda: None)
    out, err = run(fb(program_fallback="doc_fb"), program_fallback="call_fb.py")
    assert "no file name was found: program_fallback" in err
    assert "P=call_fb.py" in out
    assert "doc_fb" not in out
    out, err = run(fb(program_fallback="doc_fb.py"))
    assert "no file name was found: program_fallback" in err
    assert "P=doc_fb.py" in out
    out, err = run(fb(program="said.py", program_fallback="doc_fb.py"))
    assert "P=said.py" in out and err == ""
    with pytest.raises(ValueError, match="no program is known"):
        _render(fb())


# R: FT-IX6208 [FR-IX313] (a Python page carries its section name as .name)
def test_combine_sections_and_auto_section():
    def one(v):
        return rr.as_rtftable({"a": [v]})

    def pages(k, tag="p"):
        return [one(f"{tag}{i}") for i in range(1, k + 1)]

    def doc(tabs):
        d = rr.rtf_section(rr.rtf_document(), header=rr.rtf_header([{"l": "Study"}]))
        return _render(d.rtf_tables(tabs, auto_section=True))

    def n_sect(tabs):
        return doc(tabs).count("\\sectd")
    s = rr.combine_sections({"Demographics": pages(3, "d"), "Adverse Events": pages(2, "e")})
    assert [p.name for p in s] == ["Demographics", None, None, "Adverse Events", None]
    assert n_sect(s) == 2
    txt = doc(s)
    brk = [m.start() for m in re.finditer(re.escape("\\sectd"), txt)]
    d1, d3, e1 = txt.find("d1"), txt.find("d3"), txt.find("e1")
    assert d1 > 0 and d3 > 0 and e1 > 0
    assert not any(d1 < b < d3 for b in brk)
    assert any(d3 < b < e1 for b in brk)

    def named(names):
        ps = pages(len(names))
        for p, n in zip(ps, names, strict=True):
            p.name = n
        return ps
    assert n_sect(named(["A", "A", "B", "B"])) == 2
    assert n_sect(named(["A", "B", "A", "B"])) == 4
    assert n_sect(named(["A", None, "B", None])) == 2
    assert n_sect(named(["A", None, "A"])) == 1


# R: FT-IX6209 [FR-IX343]
def test_listing_col_label_wraps_to_the_width():
    d = {"AEDECOD": ["Headache", "Nausea"]}

    def lab(**kw):
        spec = rr.listing_spec([rr.listing_col("AEDECOD", **kw)])
        return rr.build_listing(d, spec).listing.cols[0].label
    text = "Preferred term of the event"
    assert lab(width=16, label=text) == "Preferred term\nof the event"
    assert lab(label=text) == "Preferred term of the event"
    assert lab(width=8, label="Preferred term\nof the event") == "Preferred term\nof the event"
    assert lab(width=4, label=["A", "BBBB CCCC"]) == "A\nBBBB CCCC"
    assert lab(width=15, label=["Unique", "Subject ID"]) == "Unique\nSubject ID"
