"""Port of R tests/testthat/test-assemble-toc-books.R: the two table of
contents books a person checked in Word (R #1056, #1068) -- a cover, a TOC of
more than one page and 36 reports, past 100 pages -- assembled here from the
same 36 reports R wrote (data-raw/xcheck/p5_r.R runs R's helper) and compared
byte for byte with R's books.  As in R, each picture's data is masked: the
three figures are PNGs of 960 x 504 pixels.  The 36 reports themselves come
from R's random numbers, so they are R's files, not rebuilt here."""

import csv
import re

import pytest

import rtfreporter as rr
from helpers import p5_dir

D = p5_dir("toc_books")
PICT = re.compile(r"(\\pict[^\n]*\n)[0-9A-Fa-f\n]+\}")


def _bytes(path):
    txt = open(path, "rb").read().replace(b"\r", b"").decode("latin-1")
    return PICT.sub(r"\1<picture>}", txt)


def _pictures(path):
    txt = open(path, "rb").read().replace(b"\r", b"").decode("latin-1")
    out = []
    for m in re.finditer(r"(\\pict[^\n]*)\n([0-9A-Fa-f\n]+)\}", txt):
        hexs = re.sub(r"[^0-9A-Fa-f]", "", m[2])
        ihdr = re.search("49484452([0-9A-Fa-f]{16})", hexs)[1]
        out.append((m[1], hexs.upper().startswith("89504E470D0A1A0A"),
                    int(ihdr[:8], 16), int(ihdr[8:], 16)))
    return out


def _toc():
    with open(D / "toc.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return [{"file": str(D / "inputs" / r["file"]), "heading": r["heading"],
             "level": int(r["level"])} for r in rows]


COVER = {"title": "Study EX-2026-01", "subtitle": "Tables, Figures and Listings",
         "date": "13 November 2026",
         "version": "Table of contents check book (fictional data)",
         "meta": ["Example Pharma", "Confidential"]}


@pytest.mark.parametrize("book,style", [("default", None),
                                        ("hanging", {"entry": {"hanging": True}})])
def test_word_check_books_byte_for_byte(book, style, tmp_path):
    out = tmp_path / f"toc-book-{book}.rtf"
    kw = {} if style is None else {"toc_style": style}
    rr.assemble_rtf(toc=_toc(), output_file=str(out), cover=COVER, overwrite=True,
                    book_page="Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}", **kw)
    fx = D / f"toc-book-{book}.rtf"
    assert _bytes(out) == _bytes(fx)
    p = _pictures(out)
    assert len(p) == 3
    assert p == _pictures(fx)
    assert all(h == "\\pict\\pngblip\\picw960\\pich504\\picwgoal11520\\pichgoal6048"
               and png and (w, ht) == (960, 504) for h, png, w, ht in p)
