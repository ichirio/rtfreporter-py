"""Port of R tests/testthat/test-assemble-page-sequence.R: the page numbers of
an assembled file (R #1049) -- every page numbered in one Arabic sequence from
the first page, a cover and the table of contents included, and the total is
all pages -- through assemble_rtf() / assemble_folder(), read back from the
RTF written.  The books are compared byte for byte with R's
(data-raw/xcheck/p5b_assemble_r.R).  Fictional data only.

A misspelt or unknown argument is a TypeError here, not R's "unused argument"
error (docs/r-differences.md, "Where the shape of a call differs")."""

import re
from pathlib import Path

import pytest

import rtfreporter as rr

D = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "assemble_page_sequence"
MARKERS = ([f"14.1.1 row p{i}" for i in (1, 2, 3)] + [f"14.1.2 row p{i}" for i in (1, 2)]
           + [f"14.1.3 row p{i}" for i in (1, 2)])
COVER = {"title": "Study EX-1", "subtitle": "Tables"}


def _input(d, tag, n, band="header"):
    if band == "header":
        hdr = rr.rtf_header([{"l": f"Study EX-1 {tag}",
                              "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}])
        ftr = None
    else:
        hdr = rr.rtf_header([{"l": f"Study EX-1 {tag}"}])
        ftr = rr.rtf_footer([{"c": "{BOOK_PAGE}"}])
    doc = rr.rtf_section(rr.rtf_document(), page=1, header=hdr, footer=ftr)
    tbls = [rr.rtftable({"A": [f"{tag} row p{i}"]}) for i in range(1, n + 1)]
    doc = rr.rtf_tables(doc, tbls, titles=[[f"Table {tag}"]])
    f = d / f"t_{tag.replace('.', '_')}.rtf"
    rr.generate_rtfreport(doc, str(f), overwrite=True)
    return str(f)


def _inputs(d, band="header"):
    return [_input(d, "14.1.1", 3, band), _input(d, "14.1.2", 2, band),
            _input(d, "14.1.3", 2, band)]


def _read(f):
    return Path(f).read_bytes().decode("ascii").replace("\r\n", "\n").rstrip("\n")


def _golden(id):
    return _read(D / f"{id}.rtf")


def _page_at(txt, pos):
    head = txt[:pos]
    return (len(re.findall(r"\\sbkpage", head)) + len(re.findall(r"\\page(?![a-zA-Z])", head))
            + len(re.findall(r"\\pagebb", head)))


def _page_of(txt, text):
    pos = txt.index(text)
    return _page_at(txt, pos)


def _printed(txt, text, band, page):
    pos = txt.index(text)
    bands = [m for m in re.finditer(r"\{\\" + band + r"[^\n]*", txt) if m.start() < pos]
    b = bands[-1][0]
    b = re.sub(r"\{\\field\{\\\*\\fldinst NUMPAGES\}\{\\fldrslt ([0-9]+)\}\}", r"\1", b)
    b = b.replace("\\chpgn ", str(page))
    return re.search(r"(Page|Book) [0-9]+ of [0-9]+", b)[0]


def _pageref(txt):
    return [int(x) for x in re.findall(r"PAGEREF [^ ]+ \\\\h\}\{\\fldrslt ([0-9]+)", txt)]


def _bookmark_pages(txt):
    return [_page_at(txt, m.start()) for m in re.finditer(r"\{\\\*\\bkmkstart ", txt)]


def _numpages(txt):
    return [int(x) for x in re.findall(r"fldinst NUMPAGES\}\{\\fldrslt ([0-9]+)", txt)]


# R: FT-AS7201 [FR-AS130]
def test_cover_toc_and_seven_pages_are_1_to_9_of_9(tmp_path):
    f = _inputs(tmp_path)
    out = tmp_path / "book.rtf"
    rr.assemble_rtf(f, str(out), cover=COVER, toc="auto")
    txt = _read(out)
    assert txt == _golden("cover")
    assert re.findall(r"\\pgn[a-z]+", txt) == []
    assert _page_at(txt, len(txt)) == 9
    assert _page_of(txt, "\\fs44 Study EX-1") == 1
    assert _page_of(txt, "\\fs28 Table of Contents") == 2
    pages = [_page_of(txt, m) for m in MARKERS]
    assert pages == list(range(3, 10))
    assert [_printed(txt, m, "header", p) for m, p in zip(MARKERS, pages, strict=True)] == \
        [f"Page {i} of 9" for i in range(3, 10)]
    assert set(_numpages(txt)) == {9}
    assert _pageref(txt) == [3, 6, 8]
    assert _pageref(txt) == _bookmark_pages(txt)


# R: FT-AS7202 [FR-AS272 FR-AS138]
def test_book_page_slots_read_book_3_to_9_of_9(tmp_path):
    f = _inputs(tmp_path, band="slot")
    out = tmp_path / "book.rtf"
    rr.assemble_rtf(f, str(out), cover=COVER, toc="auto",
                    book_page="Book {AUTO_PAGE} of {AUTO_TOTAL_PAGES}")
    txt = _read(out)
    assert txt == _golden("book_page")
    assert re.findall(r"\\pgn[a-z]+", txt) == []
    assert "rtfreporterbookpage" not in txt
    pages = [_page_of(txt, m) for m in MARKERS]
    assert pages == list(range(3, 10))
    assert [_printed(txt, m, "footer", p) for m, p in zip(MARKERS, pages, strict=True)] == \
        [f"Book {i} of 9" for i in range(3, 10)]
    assert set(_numpages(txt)) == {9}
    assert _pageref(txt)[0] == 3
    assert _pageref(txt) == _bookmark_pages(txt)


# R: FT-AS7203 [FR-AS270]
def test_without_a_cover_toc_is_page_1_of_8_rtf_and_folder(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    f = _inputs(d)

    def check(out, id):
        txt = _read(out)
        assert txt == _golden(id)
        assert re.findall(r"\\pgn[a-z]+", txt) == []
        assert _page_at(txt, len(txt)) == 8
        assert _page_of(txt, "\\fs28 Table of Contents") == 1
        pages = [_page_of(txt, m) for m in MARKERS]
        assert pages == list(range(2, 9))
        assert [_printed(txt, m, "header", p) for m, p in zip(MARKERS, pages, strict=True)] == \
            [f"Page {i} of 8" for i in range(2, 9)]
        assert set(_numpages(txt)) == {8}
        assert _pageref(txt) == [2, 5, 7]
        assert _pageref(txt) == _bookmark_pages(txt)

    rr.assemble_rtf(f, str(o / "rtf.rtf"), toc="auto")
    check(o / "rtf.rtf", "no_cover")
    rr.assemble_folder(str(d), str(o / "folder.rtf"))
    check(o / "folder.rtf", "folder")


# R: FT-AS7204 [FR-AS271]
def test_toc_page_numbering_is_not_an_argument(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    f = _inputs(d)
    out = str(o / "book.rtf")
    for pn in ("roman", "decimal", "none", None):
        with pytest.raises(TypeError, match="toc_page_numbering"):
            rr.assemble_rtf(f, out, toc="auto", toc_page_numbering=pn)
        with pytest.raises(TypeError, match="toc_page_numbering"):
            rr.assemble_folder(str(d), out, toc_page_numbering=pn)
    assert list(o.iterdir()) == []


# R: FT-AS7205 [FR-AS158]
def test_assemble_folder_refuses_an_unknown_argument_first(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    _inputs(d)
    out = str(o / "book.rtf")
    sf = str(o / "spec.csv")
    with pytest.raises(TypeError, match="'cvoer'"):
        rr.assemble_folder(str(d), out, spec_file=sf, cvoer={"title": "X"})
    with pytest.raises(TypeError, match="'toc_page_numbering'"):
        rr.assemble_folder(str(d), out, spec_file=sf, toc_page_numbering="roman")
    with pytest.raises(TypeError, match="'book_pg', 'bookmark_prefx'"):
        rr.assemble_folder(str(d), out, spec_file=sf, book_pg=1, bookmark_prefx="t")
    with pytest.raises(TypeError, match="'cvoer'"):
        rr.assemble_folder(str(d), spec_file=sf, cvoer={"title": "X"})
    with pytest.raises(TypeError, match="'toc_page_numbering'"):
        rr.assemble_folder(str(d), spec_file=sf, toc_page_numbering="roman")
    assert list(o.iterdir()) == []
    rr.assemble_folder(str(d), out, spec_file=sf, cover={"title": "Study EX-1"})
    assert Path(out).exists()
    assert Path(sf).exists()
    assert "\\fs44 Study EX-1" in _read(out)
