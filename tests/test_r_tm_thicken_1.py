"""Port of R tests/testthat/test-tm-thicken-1.R (assemble_folder, rtfplot,
rtf_figures): one test per R block, named after it."""

import os
import struct
import zlib

import pytest

import rtfreporter as rr


def _png(path, w, h, dpi=None):
    """A minimal PNG of w x h pixels, with a pHYs chunk when dpi is given."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
    if dpi is not None:
        ppm = round(dpi / 0.0254)
        out += chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
    out += chunk(b"IDAT", zlib.compress(b"\x00" * ((w + 1) * h)))
    out += chunk(b"IEND", b"")
    path.write_bytes(out)
    return str(path)


def _jpeg(path, w, h):
    """Minimal JPEG bytes: SOI, SOF0, EOI."""
    sof = struct.pack(">BHHB", 8, h, w, 1) + b"\x01\x11\x00"
    path.write_bytes(b"\xff\xd8\xff\xc0" + struct.pack(">H", len(sof) + 2) + sof + b"\xff\xd9")
    return str(path)


def _hdr_file(path, cells):
    rows = " ".join(f"\\trowd\\pard\\intbl\\qc\\li0\\ri0 {x}\\cell\\row" for x in cells)
    path.write_text("\n".join(["{\\rtf1\\ansi", "{\\header " + rows + "}", "\\sectd",
                               "BODY", "}"]) + "\n")


def _rtf(doc):
    return doc.generate_rtfreport().replace("\r", "").replace("\n", "")


# R: FT-AS5001 [FR-AS148]
def test_assemble_folder_returns_the_toc_and_writes_nothing(tmp_path):
    _hdr_file(tmp_path / "t10.rtf", ["Table 14.1.2", "Two"])
    _hdr_file(tmp_path / "t2.rtf", ["Table 14.1.10", "Ten"])
    _hdr_file(tmp_path / "b10.rtf", ["Listing B ten"])
    _hdr_file(tmp_path / "b9.rtf", ["Listing B nine"])
    (tmp_path / "notes.txt").write_text("not an rtf file\n")
    before = sorted(os.listdir(tmp_path))
    sp = rr.assemble_folder(str(tmp_path))
    assert all(list(r) == ["order", "file", "table", "heading", "label", "level", "pages"]
               for r in sp)
    assert [os.path.basename(r["file"]) for r in sp] == ["t10.rtf", "t2.rtf", "b9.rtf",
                                                         "b10.rtf"]
    assert [r["order"] for r in sp] == [1, 2, 3, 4]
    assert [r["table"] for r in sp] == ["14.1.2", "14.1.10", None, None]
    assert sorted(os.listdir(tmp_path)) == before


# R: FT-AS5002 [FR-AS201]
def test_rtfplot_align_sets_the_paragraph_alignment(tmp_path):
    f = _png(tmp_path / "p.png", 40, 30, 100)
    assert rr.rtfplot(f).align == "center"
    for a, cmd in {"left": "\\ql", "center": "\\qc", "right": "\\qr"}.items():
        rp = rr.rtfplot(f, align=a)
        assert rp.align == a
        assert cmd + "{\\pict" in _rtf(rr.rtf_document().rtf_figures(rp)), a


# R: FT-AS5003 [FR-AS211] (R's message names EMF too: docs/r-differences.md)
def test_rtfplot_missing_path_and_other_extension(tmp_path):
    nf = str(tmp_path / "nope.png")
    with pytest.raises(FileNotFoundError) as e:
        rr.rtfplot(nf)
    assert str(e.value) == f"Image file not found: {nf}"
    for nm in ["x.gif", "x.svg", "x", "x.png.txt"]:
        p = tmp_path / nm
        p.write_text("x\n")
        with pytest.raises(ValueError) as e:
            rr.rtfplot(str(p))
        assert str(e.value) == "rtfplot supports PNG and JPEG files only.", nm


# R: FT-AS5004 [FR-AS212]
def test_rtfplot_short_png_and_jpeg_without_sof(tmp_path):
    short = tmp_path / "short.png"
    short.write_bytes(bytes(range(1, 24)))
    with pytest.raises(ValueError) as e:
        rr.rtfplot(str(short))
    assert str(e.value) == "File too short to be a valid PNG."
    ok = _png(tmp_path / "ok.png", 20, 10, 100)
    assert os.path.getsize(ok) >= 24
    assert isinstance(rr.rtfplot(ok), rr.Figure)
    nosof = tmp_path / "nosof.jpg"
    nosof.write_bytes(bytes([0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x02, 0xFF, 0xD9]))
    with pytest.raises(ValueError) as e:
        rr.rtfplot(str(nosof))
    assert str(e.value) == "Could not locate SOF marker to read JPEG dimensions."


# R: FT-AS5005 [FR-AS214]
def test_png_and_jpeg_are_embedded_with_sizes_and_hex(tmp_path):
    def hx(f):
        with open(f, "rb") as fh:
            return fh.read().hex().upper()
    png_f = _png(tmp_path / "a.png", 400, 300, 100)
    txt = _rtf(rr.rtf_document().rtf_figures(png_f))
    assert "\\pict\\pngblip\\picw400\\pich300\\picwgoal5760\\pichgoal4320" in txt
    assert hx(png_f) in txt
    assert "\\jpegblip" not in txt
    jpg = _jpeg(tmp_path / "b.jpg", 200, 100)
    txt = _rtf(rr.rtf_document().rtf_figures(jpg, width_twips=2880, height_twips=1440))
    assert "\\pict\\jpegblip\\picw200\\pich100\\picwgoal2880\\pichgoal1440" in txt
    assert hx(jpg) in txt
    assert "\\pngblip" not in txt
