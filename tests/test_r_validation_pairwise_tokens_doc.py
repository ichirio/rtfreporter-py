"""R tests/testthat/test-validation-pairwise-tokens.R, ported (P5d batch d):
the blocks FT-DC293, FT-IX035, FT-DC294, FT-DC295 and FT-IX036 (FT-AS147 /
FT-AS148, the page tokens through assembly, are another part's).

The {TOKEN}s of a header, footer, title, footnote and table cell: a pairwise
set (R's .allpairs()) and decision tables, every case checked on the RTF
written.  R's options(rtfreporter.x = ) is rtfreporter_options(x=); R's
rtf_section(page = c(1, 2), secinfo = ) is rtf_section(page=[1, 2],
header=[...]) (page numbers, 1-based, as R's).
"""

import datetime as dt
import itertools
import os
import re

import pytest

import rtfreporter as rr

TK_TIME = dt.datetime(2026, 1, 2, 3, 4)


def _allpairs(cand: list[dict]) -> tuple[list[dict], set, set]:
    """R's helper-allpairs.R .allpairs(): greedy pairwise cover, the row
    covering most uncovered pairs first (the first such row on a tie)."""
    keys = list(cand[0])
    prs = list(itertools.combinations(keys, 2))
    lab = [[f"{a}|{r[a]}|{b}|{r[b]}" for a, b in prs] for r in cand]
    need = {x for row in lab for x in row}
    left = set(need)
    pick = []
    while left:
        i = max(range(len(cand)), key=lambda k: (sum(x in left for x in lab[k]), -k))
        pick.append(i)
        left -= set(lab[i])
    covered = {x for i in pick for x in lab[i]}
    return [cand[i] for i in pick], need, covered


def _expand_grid(**axes) -> list[dict]:
    """R's expand.grid(): the first axis varies fastest."""
    names = list(axes)
    out = []
    for combo in itertools.product(*[axes[n] for n in reversed(names)]):
        out.append(dict(zip(reversed(names), combo, strict=True)))
    return [{n: r[n] for n in names} for r in out]


def _tk_pairs(levels):
    """Every pair of levels of two factors, as .allpairs() spells them."""
    return {f"{a}|{x}|{b}|{y}" for a, b in itertools.combinations(levels, 2)
            for x in levels[a] for y in levels[b]}


def _rs(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _marked(txt):
    """The texts between the markers, in order."""
    return re.findall(r"Mk .*? kM", txt)


def _numpages(n):
    return "{\\field{\\*\\fldinst NUMPAGES}{\\fldrslt " + str(n) + "}}"


@pytest.fixture
def opts():
    """Set rtfreporter options for one test, restored after it."""
    saved = []

    def set_(**kw):
        saved.append(rr.rtfreporter_options(**kw))
    yield set_
    for old in reversed(saved):
        rr.rtfreporter_options(**old)


TK_NAMES = {"page": "PAGE", "total": "TOTAL_PAGES", "auto_page": "AUTO_PAGE",
            "auto_total": "AUTO_TOTAL_PAGES", "book": "BOOK_PAGE", "program": "PROGRAM",
            "program_full": "PROGRAM_FULL", "datetime": "DATETIME", "doc": "OUTPUT_LABEL",
            "option": "OUTPUT_POPULATION", "unknown": "OUTPUT_TITLE"}


def _tk_value(tok, k, n, prog):
    """What a filled token writes on page k of n."""
    def esc(s):
        return s.replace("\\", "\\\\")
    return {"page": str(k), "total": str(n), "auto_page": "\\chpgn ",
            "auto_total": _numpages(n), "book": "{\\*\\rtfreporterbookpage}",
            "program": esc(prog), "program_full": esc(os.path.abspath(prog)),
            "datetime": "02Jan2026  03:04", "doc": "Lbl-1", "option": "Safety",
            "unknown": "\\{OUTPUT_TITLE\\}"}[tok]


def _tk_case_a(cs, prog):
    """One case of (A): the problems found (R's .tk_case_a())."""
    tok = cs["token"]
    pre = "a" if cs["text"] == "ascii" else "é"
    post = "z" if cs["text"] == "ascii" else "日"
    txt = f"Mk {pre} {{{TK_NAMES[tok]}}} {post} H_{{2}}O kM"
    n = 1 if cs["doc"] == "one" else 3
    slots = {"l": "Fl", "c": "Fc", "r": "Fr"}
    slots[cs["slot"]] = txt
    first = {"one": None, "three": "Rowfirst", "drop": "<{POP}>"}[cs["rows"]]
    last = "Rowlast" if cs["rows"] != "one" else None

    def band(footer=False):
        rows = ([{"l": first}] if first is not None else []) + [dict(slots)] + (
            [{"r": last}] if last is not None else [])
        f = rr.rtf_footer if footer else rr.rtf_header
        return f(rows, markup=cs["markup"], drop_empty_rows=cs["rows"] == "drop")
    k = "lcr".index(cs["slot"])
    cols = {"A": ["Fl"], "B": ["Fc"], "C": ["Fr"]}
    cols[list(cols)[k]] = [txt if cs["where"] == "cell" else "Fx"]
    if cs["where"] == "cell" and cs["rows"] != "one":
        cols = {"A": [first] + cols["A"] + [""], "B": [""] + cols["B"] + [""],
                "C": [""] + cols["C"] + [last]}
    tbls = [rr.rtftable(cols, markup=cs["markup"]) for _ in range(n)]
    doc = rr.rtf_tables(rr.rtf_document(program=prog,
                                        tokens={"OUTPUT_LABEL": "Lbl-1", "POP": ""}), tbls)
    if cs["where"] == "title":
        align = {"l": "left", "c": "center", "r": "right"}[cs["slot"]]
        blk = ([first] if first is not None else []) + [{"text": txt, "align": align}] + (
            [last] if last is not None else [])
        doc = rr.rtf_titles(doc, [blk], markup=cs["markup"])
    if cs["where"] == "footnote":
        blk = ([first] if first is not None else []) + [dict(slots)] + (
            [last] if last is not None else [])
        doc = rr.rtf_footnotes(doc, [blk], markup=cs["markup"])
    hf = cs["where"] in ("header", "footer")

    def sec(i):
        if hf:
            return {"header": band()} if cs["where"] == "header" else {"footer": band(True)}
        return {"header": rr.rtf_header({"l": f"Sec{i}"})}
    if cs["doc"] == "sections":
        s1, s2 = sec(1), sec(2)
        key = next(iter(s1))
        doc = rr.rtf_section(doc, page=[1, 2], **{key: [s1[key], s2[key]]})
    else:
        doc = rr.rtf_section(doc, **sec(1))
    out = _rs(doc)
    bad = []
    times = ((2 if cs["doc"] == "sections" else 1) if hf and tok != "page" else n)
    pre_rtf = "a" if cs["text"] == "ascii" else "\\u233?"
    post_rtf = "z" if cs["text"] == "ascii" else "\\u26085?"
    h2o = "H{\\sub 2}O" if cs["markup"] == "script" else "H_\\{2\\}O"
    want = []
    for kk in range(1, times + 1):
        v = (f"\\{{{TK_NAMES[tok]}\\}}" if cs["where"] == "cell"
             else _tk_value(tok, kk, n, prog))
        want.append(f"Mk {pre_rtf} {v} {post_rtf} {h2o} kM")
    if _marked(out) != want:
        bad.append("text")
    # the cell the token is in
    if cs["where"] == "title":
        q = re.findall(r"\\q[lcr]\\li0\\ri0 \\b Mk", out)
        if not q or any(x[2] != cs["slot"] for x in q):
            bad.append("align")
    else:
        chunks = [ch for ch in out.split("\\row") if "Mk " in ch]
        at = []
        for ch in chunks:
            cells = re.split(r"\\cell(?!x)", ch)
            at.append(next(i for i, c in enumerate(cells) if "Mk " in c))
        if not at or any(a != k for a in at):
            bad.append("cell")
    # the other rows
    if cs["rows"] == "three" and (out.count("Rowfirst") != times or out.count("Rowlast") != times):
        bad.append("rows")
    if cs["rows"] == "drop":
        gone = out.count("<>") + out.count("<\\{POP\\}>")
        kept = 0 if hf else n
        if gone != kept or out.count("Rowlast") != times:
            bad.append("drop")
        if cs["where"] == "cell" and out.count("<\\{POP\\}>") != n:
            bad.append("drop cell")
    return bad


_LEVELS = {"token": list(TK_NAMES), "where": ["header", "footer", "title", "footnote", "cell"],
           "slot": ["l", "c", "r"], "rows": ["one", "three", "drop"],
           "doc": ["one", "pages", "sections"], "markup": ["none", "script"],
           "text": ["ascii", "nonascii"]}
_FULL = _expand_grid(**_LEVELS)
_CAND = _FULL[::23]
_CASES, _NEED, _COVERED = _allpairs(_CAND)


# R: FT-DC293 (the set: the candidates hold every pair, the rows picked cover them)
def test_pairwise_tokens_set_covers_every_pair():
    assert len(_FULL) == 5940
    assert _NEED == _tk_pairs(_LEVELS)
    assert _COVERED == _NEED


# R: FT-DC293 [FR-DC282 FR-DC283 FR-DC285 FR-DC281 FR-DC111 FR-DC115 FR-DC116
# FR-TB176 FR-IX304 FR-IX396 FR-DC331 FR-DC360 FR-IX401]
@pytest.mark.parametrize("cs", _CASES, ids=["/".join(c.values()) for c in _CASES])
def test_token_where_cell_rows_document_markup_text_pairwise(cs, opts, tmp_path):
    opts(render_time=TK_TIME, tokens={"OUTPUT_POPULATION": "Safety"})
    prog = str(tmp_path / "t_tok.R")
    with open(prog, "w") as fh:
        fh.write("# fictional program\n")
    assert _tk_case_a(cs, prog) == []


def _tk_kv(x):
    if x == "-":
        return None
    out = {}
    for p in x.split(";"):
        k, _, v = p.partition("=")
        out[k] = v
    return out


# R: FT-IX035 [FR-IX304 FR-DC115 FR-DC331 FR-DC118 FR-DC359 FR-IX314 FR-IX402]
@pytest.mark.parametrize("opt, doc, text, want", [
    ("OUTPUT_POPULATION=Safety", "-", "{OUTPUT_POPULATION}", "Safety"),
    ("-", "OUTPUT_LABEL=Lbl-1", "{OUTPUT_LABEL}", "Lbl-1"),
    ("STUDY=Opt", "STUDY=Doc", "{STUDY}", "Doc"),
    ("STUDY=Opt", "STUDY=", "<{STUDY}>", "<dropped>"),
    ("STUDY=", "-", "<{STUDY}>", "<dropped>"),
    ("STUDY=", "STUDY=Doc", "<{STUDY}>", "<Doc>"),
    ("-", "PAGE=x", "{PAGE}", "<error:rtfreporter's own token>"),
    ("DATETIME=x", "-", "{DATETIME}",
     r"<error:\{DATETIME\} is rtfreporter's own>"),
    ("-", "A={PAGE} {AUTO_PAGE} {OUTPUT_POPULATION} {PROGRAM} {A}", "{A}",
     "{PAGE} {AUTO_PAGE} {OUTPUT_POPULATION} {PROGRAM} {A}"),
    ("PAGE_NOTE={DATETIME}", "-", "{PAGE_NOTE}", "{DATETIME}"),
])
def test_a_token_of_ones_own_document_option_and_rtfreporters_own(opt, doc, text, want, opts):
    opts(render_time=TK_TIME, tokens=_tk_kv(opt))
    err = want[len("<error:"):-1] if want.startswith("<error:") else None

    def build():
        d = rr.rtf_document(program="prog/t_own.R", tokens=_tk_kv(doc))
        d = rr.rtf_titles(rr.rtf_tables(d, [{"A": ["x"]}]), [f"Mk {text} kM"])
        return rr.rtf_section(d, header=rr.rtf_header([{"l": text}, {"l": "Rowlast"}],
                                                      drop_empty_rows=True))
    if err is not None and "own token" in err and doc != "-":
        with pytest.raises(ValueError, match=err):
            build()
        return
    if err is not None:
        with pytest.raises(ValueError, match=err):
            _rs(build())
        return
    out = _rs(build())
    hdr = re.search(r"\{\\header[^\n]*", out).group(0)
    # a token's value is RTF-escaped: { } as \{ \}
    w = want.replace("{", "\\{").replace("}", "\\}")
    if want == "<dropped>":
        # the title keeps "<>", the header leaves the row out
        assert _marked(out) == ["Mk <> kM"]
        assert "<" not in hdr
        assert "Rowlast" in hdr
    else:
        assert _marked(out) == [f"Mk {w} kM"]
        assert f"\\ql\\li0\\ri0 {w}\\cell" in hdr


# R: FT-IX035 (rtf_text_tokens(doc) lists a name both set once, the document's value)
def test_rtf_text_tokens_lists_a_name_both_set_once_with_the_documents_value(opts):
    opts(tokens={"STUDY": "Opt"})
    tt = rr.rtf_text_tokens(rr.rtf_document(tokens={"STUDY": "Doc"}))
    assert [t["example"] for t in tt if t["token"] == "{STUDY}"] == ["Doc"]


# R: FT-DC294 [FR-DC283 FR-DC331 FR-DC360 FR-DC284 FR-DC286]
@pytest.mark.parametrize("where, text, want", [
    ("header", "{OUTPUT_TITLE}", "\\{OUTPUT_TITLE\\}"),
    ("footer", "{NUMPAGES}", "\\{NUMPAGES\\}"),
    ("title", "{SECTIONPAGES}", "\\{SECTIONPAGES\\}"),
    ("footnote", "{study}", "\\{study\\}"),
    ("drop", "<{OUTPUT_TITLE}>", "<\\{OUTPUT_TITLE\\}>"),
    ("cell", "{OUTPUT_TITLE}", "\\{OUTPUT_TITLE\\}"),
    ("colhdr", "{OUTPUT_TITLE}", "\\{OUTPUT_TITLE\\}"),
    ("footnote", "{SECTION_PAGES}", "<error>"),
])
def test_an_unknown_token_is_printed_as_written_section_pages_stops(where, text, want):
    mark = f"Mk {text} kM"
    df = {"A": [mark if where == "cell" else "x"]}
    tbl = rr.rtftable(df, col_header=[mark]) if where == "colhdr" else rr.rtftable(df)
    doc = rr.rtf_tables(rr.rtf_document(tokens={"STUDY": "EX-1", "POP": ""}), [tbl])
    if where == "title":
        doc = rr.rtf_titles(doc, [mark])
    if where == "footnote":
        doc = rr.rtf_footnotes(doc, [mark])
    if where == "header":
        doc = rr.rtf_section(doc, header=rr.rtf_header({"l": mark}))
    if where == "drop":
        doc = rr.rtf_section(doc, header=rr.rtf_header([{"l": "<{POP}>"}, {"l": mark}],
                                                       drop_empty_rows=True))
    if where == "footer":
        doc = rr.rtf_section(doc, footer=rr.rtf_footer({"l": mark}))
    if want == "<error>":
        with pytest.raises(ValueError, match=r"`\{SECTION_PAGES\}` was removed"):
            _rs(doc)
        return
    out = _rs(doc)
    assert _marked(out) == [f"Mk {want} kM"]
    assert "\\fldinst SECTIONPAGES" not in out
    assert "\\fldinst NUMPAGES" not in out
    if where == "drop":
        assert "<>" not in out


_BRACES = [
    ("{{PAGE}}", "none", "\\{PAGE\\}"),
    ("{{STUDY}} {STUDY}", "none", "\\{STUDY\\} EX-1"),
    ("a {{x}} b", "none", "a \\{x\\} b"),
    ("{{{{ and }}}}", "none", "\\{\\{ and \\}\\}"),
    ("{{PAGE}} {PAGE}", "none", "\\{PAGE\\} 1"),
    ("^{{STUDY}}", "script", "{\\super EX-1}"),
    ("{{OUTPUT_TITLE}}", "none", "\\{OUTPUT_TITLE\\}"),
]


def _in_doc(where, mark, markup, tbl_markup=None):
    tbl = rr.rtftable({"A": [mark if where == "cell" else "x"]}, markup=tbl_markup)
    doc = rr.rtf_tables(rr.rtf_document(tokens={"STUDY": "EX-1"}), [tbl])
    if where == "title":
        doc = rr.rtf_titles(doc, [mark], markup=markup)
    if where == "footnote":
        doc = rr.rtf_footnotes(doc, [mark], markup=markup)
    if where == "header":
        doc = rr.rtf_section(doc, header=rr.rtf_header({"l": mark}, markup=markup))
    if where == "footer":
        doc = rr.rtf_section(doc, footer=rr.rtf_footer({"l": mark}, markup=markup))
    return _marked(_rs(doc))


# R: FT-DC295 [FR-DC361 FR-DC283 FR-DC360 FR-IX401]
@pytest.mark.parametrize("where", ["header", "footer", "title", "footnote", "cell"])
@pytest.mark.parametrize("text, markup, want", _BRACES)
def test_doubled_braces_are_literal_braces_in_a_band(where, text, markup, want):
    mark = f"Mk {text} kM"
    if where == "cell":
        # a cell prints the text as written (FR-DC360)
        if markup == "script":
            return
        got = _in_doc(where, mark, None, tbl_markup=markup)
        assert got == ["Mk " + re.sub(r"([{}])", r"\\\1", text) + " kM"]
        return
    # (a title / footnote is given no markup: the document's, as in R)
    got = _in_doc(where, mark, markup if where in ("header", "footer") else None,
                  tbl_markup=markup)
    assert got == [f"Mk {want} kM"]


# R: FT-IX036 [FR-IX403 FR-IX401 FR-DC361]
@pytest.mark.parametrize("where", ["header", "footer", "title", "footnote"])
@pytest.mark.parametrize("text, markup, want", [
    ("Ref^{STUDY}", "script", "Ref{\\super STUDY}"),
    ("Ref^{{STUDY}}", "script", "Ref{\\super EX-1}"),
    ("p_{{PAGE}}", "script", "p{\\sub 1}"),
    ("Ref^{n={STUDY}}", "script", "Ref{\\super n=EX-1}"),
    ("H_{2}O {STUDY}", "script", "H{\\sub 2}O EX-1"),
    ("Ref^{{STUDY}}", "none", "Ref^\\{STUDY\\}"),
    ("Ref^{STUDY}", "none", "Ref^EX-1"),
])
def test_a_token_and_the_braces_of_script_markup(where, text, markup, want):
    assert _in_doc(where, f"Mk {text} kM", markup) == [f"Mk {want} kM"]
