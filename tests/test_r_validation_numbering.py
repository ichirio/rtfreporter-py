"""R tests/testthat/test-validation-numbering.R, ported (P5d batch d).

The page numbering of an assembled document: assemble_rtf() /
assemble_folder() with a cover, a table of contents of one or two pages, and
inputs whose pages are page breaks or sections, checked on the RTF written.
"""

import itertools
import os
import re

import rtfreporter as rr


def _tok(x, rx):
    return re.findall(rx, x)


def _read(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _count(x, rx):
    return len(_tok(x, rx))


def _input(f, title, npg, static):
    """One input: `npg` pages, a footer with the static tokens or not (R's
    .vn_input())."""
    pages = [rr.rtftable({"Parameter": [f"{title} page {i}"], "Value": ["x"]})
             for i in range(1, npg + 1)]
    ft = {"r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}
    if static:
        ft = {"l": "Pg {PAGE} of {TOTAL_PAGES}", **ft}
    doc = rr.rtf_section(rr.rtf_document(), page=1, footer=rr.rtf_footer(ft))
    doc = rr.rtf_tables(doc, pages, titles=[title])
    rr.generate_rtfreport(doc, f, overwrite=True)
    return f


def _fixture(d):
    return {"t1": _input(os.path.join(d, "t-14-1.rtf"), "Table 14.1", 2, True),
            "t2": _input(os.path.join(d, "t-14-2.rtf"), "Table 14.2", 2, False),
            "t3": _input(os.path.join(d, "t-14-3.rtf"), "Table 14.3", 1, True)}


def _pgn(x):
    return _tok(x, r"\\pgn[a-z]+")


def _cached(x):
    return [int(v) for v in _tok(x, r"PAGEREF[^}]*\}\{\\fldrslt ([0-9]+)")]


def _numpages(x):
    return [int(v) for v in _tok(x, r"NUMPAGES\}\{\\fldrslt ([0-9]+)")]


def _static(x):
    return _tok(x, r"Pg [0-9]+ of [0-9]+")


def _key(f):
    return re.sub(r"^t-14-", "t", re.sub(r"[.]rtf$", "", os.path.basename(f)))


# R: FT-AS126 [FR-AS125 FR-AS126 FR-AS130 FR-AS140 FR-AS141 FR-IX111 FR-IX383 FR-IX384 FR-AS235 FR-IX396]
def test_decision_table_cover_x_contents_pages_x_inputs_one_page_sequence(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    fx = _fixture(str(d))
    inputs = {"two": [fx["t2"], fx["t3"]], "three": [fx["t1"], fx["t2"], fx["t3"]]}
    npages = {"t1": 2, "t2": 2, "t3": 1}
    src = {k: _read(f) for k, f in fx.items()}
    # the inputs as written: t1 and t3 a section a page, t2 a \page break
    assert {k: _count(s, r"\\sbkpage") for k, s in src.items()} == {"t1": 2, "t2": 1, "t3": 1}
    assert {k: _count(s, r"\\page(?![a-zA-Z])") for k, s in src.items()} == {
        "t1": 0, "t2": 1, "t3": 0}
    assert _static(src["t1"]) == ["Pg 1 of 2", "Pg 2 of 2"]
    long = "Example Pharma listing of adverse events by system organ class " * 36
    # (R's expand.grid(): cover varies fastest)
    dt = [{"cover": c, "toc": t, "inputs": i}
          for i, t, c in itertools.product(["two", "three"], ["none", "one", "two"],
                                           [False, True])]
    assert len(dt) == 12
    for i, r in enumerate(dt, start=1):
        label = f"{r['cover']} / {r['toc']} / {r['inputs']}"
        files = inputs[r["inputs"]]
        keys = [_key(f) for f in files]
        np_ = [npages[k] for k in keys]
        toc = {"none": None,
               "one": [f"Table {k}" for k in range(1, len(files) + 1)],
               "two": [long, long, "Table 3"][:len(files)]}[r["toc"]]
        tp = {"none": 0, "one": 1, "two": 2}[r["toc"]]
        out = str(o / f"book-{i:02d}.rtf")
        kw = {"toc": toc}
        if r["cover"]:
            kw["cover"] = {"title": "Example Pharma STUDY-01", "subtitle": "Tables"}
        rr.assemble_rtf(files, out, **kw)
        x = _read(out)
        total = sum(np_) + r["cover"] + tp
        # no page-number command: one sequence from the first page
        assert _pgn(x) == [], label
        # the cached numbers: the cover and the contents' pages come first
        front = r["cover"] + tp
        want = [] if r["toc"] == "none" else [
            front + 1 + sum(np_[:k]) for k in range(len(np_))]
        assert _cached(x) == want, label
        if r["toc"] == "none":
            assert "HYPERLINK" not in x, label
        # every total, the inputs' included
        n_tot = sum(len(_numpages(src[k])) for k in keys)
        assert _numpages(x) == [total] * n_tot, label
        # the pages: sections, page breaks and the contents' own breaks
        assert _count(x, r"\\pagebb") == max(tp - 1, 0), label
        assert (_count(x, r"\\sbkpage") + _count(x, r"\\page(?![a-zA-Z])")
                + _count(x, r"\\pagebb")) == total, label
        # the static numbers as the inputs wrote them; {AUTO_PAGE} still a field
        assert _static(x) == [v for k in keys for v in _static(src[k])], label
        assert _count(x, r"\\chpgn") == sum(_count(src[k], r"\\chpgn") for k in keys), label


# R: FT-AS127 [FR-IX383 FR-IX385]
def test_decision_table_assemble_folder_numbers_as_assemble_rtf_does(tmp_path):
    d = tmp_path / "fold"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    _input(str(d / "t-14-1.rtf"), "Table 14.1", 2, True)
    _input(str(d / "t-14-2.rtf"), "Table 14.2", 2, False)
    for i, cov in enumerate([False, True], start=1):
        label = f"cover {cov}"
        cover = {"title": "Example Pharma STUDY-01"} if cov else None
        of = str(o / f"folder-{i}.rtf")
        orr = str(o / f"rtf-{i}.rtf")
        res = rr.assemble_folder(str(d), of, cover=cover)
        rr.assemble_rtf(toc=res["spec"], output_file=orr, cover=cover)
        x = _read(of)
        y = _read(orr)
        front = cov + 1
        assert _cached(x) == [front + 1, front + 3], label
        assert _cached(x) == _cached(y), label
        assert _pgn(x) == [], label
        assert _pgn(y) == [], label
        assert _numpages(x) == [4 + cov + 1] * 3, label
