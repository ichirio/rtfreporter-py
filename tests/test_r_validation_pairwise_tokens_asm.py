"""R tests/testthat/test-validation-pairwise-tokens.R, ported (P5d batch d).

The page tokens through assembly (FT-AS147, FT-AS148); the other blocks of
the R file are ported in their own files.
"""

import itertools
import os
import re

import pytest

import rtfreporter as rr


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


def _pairs(levels: dict) -> set:
    """Every pair of levels of two factors, as _allpairs() spells them (R's .tk_pairs())."""
    return {f"{a}|{x}|{b}|{y}" for a, b in itertools.combinations(levels, 2)
            for y in levels[b] for x in levels[a]}


def _read(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _marked(txt):
    """The texts between the markers, in order."""
    return re.findall(r"Mk .*? kM", txt)


def _numpages(n):
    return f"{{\\field{{\\*\\fldinst NUMPAGES}}{{\\fldrslt {n}}}}}"


_SLOT = "{\\*\\rtfreporterbookpage}"

_NAMES_B = {"auto_page": "AUTO_PAGE", "auto_total": "AUTO_TOTAL_PAGES", "page": "PAGE",
            "total": "TOTAL_PAGES", "book": "BOOK_PAGE", "doc": "OUTPUT_LABEL"}


def _input(path, k, tok, where, sections):
    """An input file: Table 14.1.<k>, two pages, the token in `where` (R's .tk_input())."""
    mark = "Mk {" + _NAMES_B[tok] + "} kM"
    hdr = rr.rtf_header({"l": "Example Pharma", "r": mark if where == "header" else "Fr"})
    ttl = f"Table 14.1.{k} Ages" + (f" {mark}" if where == "title" else "")
    df = rr.rtftable({"Param": ["Age"], "Value": ["51"]})
    doc = rr.rtf_tables(rr.rtf_document(tokens={"OUTPUT_LABEL": "Lbl-1"}), [df, df])
    doc = rr.rtf_titles(doc, [ttl])
    if where == "footnote":
        doc = rr.rtf_footnotes(doc, [mark])
    if sections == "2":
        doc = rr.rtf_section(doc, page=1, header=hdr)
        doc = rr.rtf_section(doc, page=2, header=hdr)
    else:
        doc = rr.rtf_section(doc, header=hdr)
    rr.generate_rtfreport(doc, path)
    return path


def _label(tok, where, k):
    """A title's text as a contents label: a dynamic page token and the slot
    left out (R's .tk_label())."""
    base = f"Table 14.1.{k} Ages"
    if where != "title":
        return base
    v = {"page": " 1", "total": " 2", "doc": " Lbl-1"}.get(tok, "")
    return f"{base} Mk{v} kM"


# R: FT-AS147 [FR-AS138 FR-AS140 FR-AS141 FR-IX111 FR-IX384 FR-AS250]
def test_pairwise_page_token_x_where_x_sections_x_cover_x_assembler_x_book_page(tmp_path):
    levels = {"token": list(_NAMES_B), "where": ["header", "title", "footnote"],
              "sections": ["1", "2"], "cover": ["no", "yes"],
              "assemble": ["rtf", "auto", "folder"], "book": ["none", "given"]}
    cand = _expand_grid(**levels)
    assert len(cand) == 432
    rows, need, covered = _allpairs(cand)
    assert need == _pairs(levels)
    assert covered == need
    for i, cs in enumerate(rows, start=1):
        info = " ".join(f"{k}={v}" for k, v in cs.items())
        src = tmp_path / f"in{i}"
        src.mkdir()
        f = [_input(str(src / f"t_14_1_{k}.rtf"), k, cs["token"], cs["where"], cs["sections"])
             for k in (1, 2)]
        out = str(tmp_path / f"book{i:02d}.rtf")
        cover = {"title": "Example Pharma Study EX-1"} if cs["cover"] == "yes" else None
        book = "Bk {AUTO_PAGE} of {AUTO_TOTAL_PAGES}" if cs["book"] == "given" else None
        if cs["assemble"] == "folder":
            rr.assemble_folder(str(src), out, cover=cover, book_page=book)
        else:
            rr.assemble_rtf(f, out, cover=cover,
                            toc="auto" if cs["assemble"] == "auto" else None, book_page=book)
        ins = [_read(p) for p in f]
        txt = _read(out)
        # the book's pages: the contents entries and outline lines left out
        body = "\n".join(ln for ln in txt.split("\n")
                         if not re.search("HYPERLINK|outlinelevel", ln))
        has_toc = cs["assemble"] != "rtf"
        total = 4 + (cs["cover"] == "yes") + has_toc
        # the inputs' texts, each cache the book's total, each slot filled
        want = [m for s in ins for m in _marked(s)]
        want = [re.sub(r"\{\\fldrslt [0-9]+\}", f"{{\\\\fldrslt {total}}}", m) for m in want]
        fill = f"Bk \\chpgn  of {_numpages(total)}" if book is not None else _SLOT
        want = [m.replace(_SLOT, fill) for m in want]
        assert _marked(body) == want, info
        # \chpgn as often as in the inputs, and the slots filled
        n_slot = sum(s.count(_SLOT) for s in ins)
        n_chpgn = sum(s.count("\\chpgn") for s in ins) + (n_slot if book is not None else 0)
        assert txt.count("\\chpgn") == n_chpgn, info
        # every NUMPAGES field a field, with the book's total
        caches = re.findall(r"\\fldinst NUMPAGES\}\{\\fldrslt [0-9]+\}", txt)
        assert all(f"fldrslt {total}}}" in c for c in caches), info
        # the numbering: one sequence, no restart
        assert txt.count("\\pgnrestart") == 0, info
        # the contents entries
        if has_toc:
            labels = re.findall(r'HYPERLINK \\\\l "[^"]*"\}\{\\fldrslt ([^}]*)\}', txt)
            # (assemble_folder() labels as toc = "auto" does, the title as written: #1030)
            assert labels == [_label(cs["token"], cs["where"], k) for k in (1, 2)], info
            assert not re.search(r"\\chpgn|\\field|rtfreporterbookpage", " ".join(labels))


# R: FT-AS148 [FR-AS138 FR-AS139 FR-AS140 FR-AS141 FR-IX111 FR-IX384]
def test_decision_table_page_tokens_after_assembly_cached_numbers_fields_stay_fields(tmp_path):
    src = tmp_path / "in"
    src.mkdir()

    def mk(k):
        df = rr.rtftable({"Param": ["Age"], "Value": ["51"]})
        doc = rr.rtf_tables(rr.rtf_document(), [df, df])
        doc = rr.rtf_titles(doc, [f"Table 14.1.{k} Ages"])
        doc = rr.rtf_footnotes(doc, ["Fn {AUTO_TOTAL_PAGES}"])
        doc = rr.rtf_section(doc, header=rr.rtf_header({
            "l": "Example Pharma",
            "r": "Mk {AUTO_PAGE} {AUTO_TOTAL_PAGES} {PAGE} {TOTAL_PAGES} [{BOOK_PAGE}] kM"}))
        f = str(src / f"t_14_1_{k}.rtf")
        rr.generate_rtfreport(doc, f)
        return f

    f = [mk(1), mk(2)]
    ins = [_read(p) for p in f]
    n_chpgn = sum(s.count("\\chpgn") for s in ins)
    n_fields = sum(s.count("\\fldinst NUMPAGES") for s in ins)
    cases = [
        ("-", "no", "-", 4, _SLOT),
        ("-", "yes", "-", 5, _SLOT),
        ("auto", "no", "Bk {AUTO_PAGE}", 5, "Bk \\chpgn "),
        ("auto", "yes", "{AUTO_TOTAL_PAGES}", 6, _numpages(6)),
        ("folder", "no", "{OUTPUT_TITLE}", 5, "\\{OUTPUT_TITLE\\}"),
        ("auto", "no", "{PAGE}", None, "<error>"),
        ("auto", "no", "p {TOTAL_PAGES}", None, "<error>"),
    ]
    for i, (toc, cov, bk, total, slot) in enumerate(cases, start=1):
        info = f"toc={toc} cover={cov} book={bk}"
        out = str(tmp_path / f"e{i:02d}.rtf")
        cover = {"title": "Example Pharma Study EX-1"} if cov == "yes" else None
        book = None if bk == "-" else bk

        def run(toc=toc, out=out, cover=cover, book=book):
            if toc == "folder":
                rr.assemble_folder(str(src), out, cover=cover, book_page=book)
            else:
                rr.assemble_rtf(f, out, cover=cover, toc="auto" if toc == "auto" else None,
                                book_page=book)

        if slot == "<error>":
            with pytest.raises(ValueError, match="cannot use the static"):
                run()
            continue
        run()
        txt = _read(out)
        # the static numbers stay the input's; the dynamic ones stay fields
        hdr = [f"Mk \\chpgn  {_numpages(total)} {p} 2 [{slot}] kM" for p in (1, 2)]
        assert _marked(txt) == hdr * 2, info
        assert f"Fn {_numpages(total)}" in txt, info
        slot_fields = 4 if "NUMPAGES" in slot else 0
        slot_chpgn = 4 if "chpgn" in slot else 0
        assert txt.count("\\chpgn") == n_chpgn + slot_chpgn, info
        assert txt.count("\\fldinst NUMPAGES") == n_fields + slot_fields, info
        caches = re.findall(r"fldinst NUMPAGES\}\{\\fldrslt [0-9]+", txt)
        assert all(c.endswith(f" {total}") for c in caches), info
        assert txt.count("\\pgnrestart") == 0, info
    assert os.path.exists(str(tmp_path / "e05.rtf"))
