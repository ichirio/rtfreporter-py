"""R tests/testthat/test-validation-interactions.R, ported (P5d batch d).

The assembly and figure blocks (FT-IX031 .. FT-IX034); the other blocks of
the R file are ported in their own files.
"""

import inspect
import re
import struct
import zlib

import rtfreporter as rr


def _png(path, w=300, h=150):
    """A w x h PNG (R's vi_png())."""
    def chunk(t, data):
        return (struct.pack(">I", len(data)) + t + data
                + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return str(path)


def _pics(doc):
    """The \\picwgoal / \\pichgoal and the paragraph alignments of a rendered
    document (R's vi_pics())."""
    txt = rr.generate_rtfreport(doc)
    return {"w": [int(v) for v in re.findall(r"\\picwgoal([0-9]+)", txt)],
            "h": [int(v) for v in re.findall(r"\\pichgoal([0-9]+)", txt)],
            "q": re.findall(r"\\q[lcr]\{", txt)}


def _two(d, names, fmt):
    files = [str(d / n) for n in names]
    for i, f in enumerate(files, start=1):
        doc = rr.rtf_tables(rr.rtf_document(), [{"A": [1, 2], "B": ["x", "y"]}],
                            titles=[[fmt % i]])
        rr.generate_rtfreport(doc, f, overwrite=True)
    return files


def _read(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _pgn(f):
    return re.findall(r"\\pgn[a-z]+", _read(f))


def _cached(f):
    return [int(v) for v in re.findall(r"PAGEREF.{1,60}?fldrslt ([0-9]+)", _read(f))]


# R: FT-IX031 [FR-IX385]
def test_assemble_folder_numbers_the_pages_as_assemble_rtf_does(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    files = _two(d, ["t-14-1-1.rtf", "t-14-1-2.rtf"], "Table 14.1.%d")
    out_folder = str(o / "folder.rtf")
    out_rtf = str(o / "rtf.rtf")
    rr.assemble_folder(str(d), out_folder)
    rr.assemble_rtf(files, out_rtf, toc=["Table 14.1.1", "Table 14.1.2"])
    assert _pgn(out_folder) == []
    assert _pgn(out_rtf) == []
    assert _cached(out_folder) == [2, 3]
    assert _cached(out_rtf) == [2, 3]
    # neither takes a numbering argument any more
    assert "toc_page_numbering" not in inspect.signature(rr.assemble_folder).parameters
    assert "toc_page_numbering" not in inspect.signature(rr.assemble_rtf).parameters


# R: FT-IX032 [FR-IX387] (completes tests/test_figure.py::test_figure_explicit_width_derives_height)
def test_rtfplot_width_or_height_alone_derives_the_other_as_written(tmp_path):
    png = _png(tmp_path / "p.png")  # 2:1

    def one(**kw):
        p = _pics(rr.rtf_figures(rr.rtf_document(), rr.rtfplot(png, **kw)))
        return {"w": p["w"][0], "h": p["h"][0]}

    assert one(width_twips=6000) == {"w": 6000, "h": 3000}
    assert one(height_twips=1000) == {"w": 2000, "h": 1000}
    assert one(width_twips=6000, height_twips=6000) == {"w": 6000, "h": 6000}


# R: FT-IX033 [FR-IX391]
def test_rtf_figures_sizes_a_path_but_an_rtfplot_keeps_its_own(tmp_path):
    png = _png(tmp_path / "p.png")
    own = rr.rtfplot(png, width_twips=3000, align="left")
    p = _pics(rr.rtf_figures(rr.rtf_document(), [png, own],
                             width_twips=9000, height_twips=2000, align="right"))
    # the path takes the call's size and alignment; the rtfplot its own
    assert p["w"] == [9000, 3000]
    assert p["h"] == [2000, 1500]
    assert p["q"] == ["\\qr{", "\\ql{"]


# R: FT-IX034 [FR-IX383] (completes tests/test_assemble.py::test_assemble_rtf_cover_one_page_sequence)
def test_the_contents_cached_numbers_follow_one_sequence_a_cover_counted(tmp_path):
    d = tmp_path / "in"
    o = tmp_path / "out"
    d.mkdir()
    o.mkdir()
    files = _two(d, ["t-14-2-1.rtf", "t-14-2-2.rtf"], "Table 14.2.%d")
    cover = {"title": "Example Pharma STUDY-01"}

    def run(name, **kw):
        out = str(o / name)
        rr.assemble_rtf(files, out, toc=["Table 14.2.1", "Table 14.2.2"], **kw)
        return _cached(out)

    # one Arabic run from the first page: a cover is page 1, the contents next
    assert run("cover.rtf", cover=cover) == [3, 4]
    assert run("plain.rtf") == [2, 3]
    # assemble_folder() counts the same way
    out_folder = str(o / "folder.rtf")
    rr.assemble_folder(str(d), out_folder, cover=cover)
    assert _cached(out_folder) == [3, 4]
    assert _pgn(out_folder) == []
