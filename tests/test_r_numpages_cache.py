"""Port of R tests/testthat/test-numpages-cache.R: assemble_rtf() leaves
every cached NUMPAGES result agreeing with the book (R #415).  The inputs and
the books are compared byte for byte with R's (data-raw/xcheck/p5_r.R)."""

import re

import pytest
from helpers import p5_dir

import rtfreporter as rr

N = "numpages_cache"


def _read(path):
    return open(path, "rb").read().decode("ascii").replace("\r\n", "\n")


def _np(tmp_path, tag, n, with_total=True, book_slot=False):
    right = "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}" if with_total else "Page {AUTO_PAGE}"
    doc = rr.rtf_document().rtf_section(
        page=1, header=rr.rtf_header([{"l": tag, "r": right}]),
        footer=rr.rtf_footer([{"c": "{BOOK_PAGE}"}]) if book_slot else None)
    doc = doc.rtf_tables([rr.rtftable({"A": [1]}) for _ in range(n)], titles=[[tag]])
    name = f"{tag}_{n}{'' if with_total else '_nototal'}{'_slot' if book_slot else ''}.rtf"
    f = str(tmp_path / name)
    rr.generate_rtfreport(doc, f)
    assert _read(f) == _read(p5_dir(N) / name)
    return f


def _caches(path):
    return re.findall(r"NUMPAGES\}\{\\fldrslt ([^{}]*)\}", _read(path))


@pytest.fixture
def books(tmp_path):
    return _np(tmp_path, "T1", 3), _np(tmp_path, "T2", 2)


def test_each_deliverable_bakes_its_own_page_count(books):
    assert _caches(books[0]) == ["3"]
    assert _caches(books[1]) == ["2"]


def test_assembling_retotals_every_cache_to_the_book(books, tmp_path):
    out = str(tmp_path / "book.rtf")
    rr.assemble_rtf(list(books), out, overwrite=True)
    assert _read(out) == _read(p5_dir(N) / "book.rtf")
    assert _caches(out) == ["5", "5"]


def test_the_retotal_counts_the_front_matter(books, tmp_path):
    out = str(tmp_path / "book_toc.rtf")
    rr.assemble_rtf(list(books), out, overwrite=True, toc=["T1", "T2"])
    assert _read(out) == _read(p5_dir(N) / "book_toc.rtf")
    assert set(_caches(out)) == {"6"}


def test_book_page_slot_and_the_inputs_fields_agree(tmp_path):
    f1 = _np(tmp_path, "T1", 3, book_slot=True)
    f2 = _np(tmp_path, "T2", 2, book_slot=True)
    out = str(tmp_path / "book_slot.rtf")
    rr.assemble_rtf([f1, f2], out, overwrite=True,
                    book_page="Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}")
    assert _read(out) == _read(p5_dir(N) / "book_slot.rtf")
    assert _caches(out) == ["5"] * 4


def test_a_book_without_page_tokens_is_untouched(tmp_path):
    f1 = _np(tmp_path, "T1", 2, with_total=False)
    f2 = _np(tmp_path, "T2", 2, with_total=False)
    out = str(tmp_path / "book_nototal.rtf")
    rr.assemble_rtf([f1, f2], out, overwrite=True)
    assert _read(out) == _read(p5_dir(N) / "book_nototal.rtf")
    assert _caches(out) == []


def test_the_retotal_rewrites_only_the_cache(books, tmp_path):
    out = str(tmp_path / "book.rtf")
    rr.assemble_rtf(list(books), out, overwrite=True)
    txt = _read(out)
    assert len(re.findall(r"\{\\field\{\\\*\\fldinst NUMPAGES\}", txt)) == 2
    assert "\\chpgn" in txt
