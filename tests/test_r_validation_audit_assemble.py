"""R tests/testthat/test-validation-audit-assemble.R, ported (P5d batch d).

Each test names its R block.  The R block's expected values are literal in
the R test, so they are written here as R writes them (in Python's terms:
``None`` for ``NULL`` / ``NA``, ``True`` / ``False`` for ``TRUE`` /
``FALSE``).
"""

import csv
import os
import re
import struct

import pytest

import rtfreporter as rr


def _tbl(d, file, number, title):
    """A deliverable whose running header carries the "Table N" line and the
    title (R's .a7_tbl())."""
    doc = rr.rtf_tables(rr.rtf_document(), [{"Parameter": ["Age"], "Value": ["51.0"]}])
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header(
        [{"c": f"Table {number}"}, {"c": title}]))
    f = os.path.join(str(d), file)
    rr.generate_rtfreport(doc, f, overwrite=True)
    return f


def _png(path, dpm=None):
    """A PNG of 120 x 80 pixels: the signature, IHDR, a pHYs chunk when `dpm`
    (dots per metre) is given, and IEND (R's .a7_png())."""
    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + b"\x00\x00\x00\x00"
    b = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 120, 80, 8, 2, 0, 0, 0))
         + (chunk(b"pHYs", struct.pack(">IIB", dpm, dpm, 1)) if dpm is not None else b"")
         + chunk(b"IEND", b""))
    path.write_bytes(b)
    return str(path)


def _emf(path):
    """An EMF header record (type 1, " EMF" at byte 40) with a frame of
    5080 x 2540 (0.01 mm) -- R's fixtures/figure.emf stands in."""
    hdr = bytearray(88)
    struct.pack_into("<II", hdr, 0, 1, 88)
    struct.pack_into("<iiii", hdr, 24, 0, 0, 5080, 2540)
    hdr[40:44] = b" EMF"
    path.write_bytes(bytes(hdr) + struct.pack("<III", 14, 20, 0) + b"\x00" * 8)
    return str(path)


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if v is None else v for k, v in r.items()})


# ---- assemble_folder(), assemble_rtf() --------------------------------------


# R: FT-AS131 [FR-AS236]
def test_assemble_folder_keeps_one_table_numbers_files_in_file_name_order(tmp_path):
    _tbl(tmp_path, "t_b.rtf", "14.2.1", "Vital signs, second part")
    _tbl(tmp_path, "t_a.rtf", "14.2.1", "Vital signs, first part")
    _tbl(tmp_path, "t_c10.rtf", "14.1.1", "Demographics")
    _tbl(tmp_path, "t_c9.rtf", "14.1.1", "Demographics, continued")
    toc = rr.assemble_folder(str(tmp_path))
    assert [os.path.basename(r["file"]) for r in toc] == [
        "t_c9.rtf", "t_c10.rtf", "t_a.rtf", "t_b.rtf"]
    assert [r["table"] for r in toc] == ["14.1.1", "14.1.1", "14.2.1", "14.2.1"]
    assert [r["order"] for r in toc] == [1, 2, 3, 4]


# R: FT-AS132 [FR-AS237]
def test_assemble_folder_spec_file_is_written_never_read_back(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _tbl(d, "t1.rtf", "14.1.1", "Demographics")
    _tbl(d, "t2.rtf", "14.2.1", "Adverse events")
    sf = str(tmp_path / "spec.csv")
    edited = rr.assemble_folder(str(d))
    edited[0]["label"], edited[1]["label"] = "EDITED ONE", "EDITED TWO"
    _write_csv(edited, sf)
    # without output_file: the edited file is replaced by the folder's table
    toc = rr.assemble_folder(str(d), spec_file=sf)
    assert [r["label"] for r in _read_csv(sf)] == [r["label"] for r in toc]
    assert not any("EDITED" in r["label"] for r in toc)
    # with output_file: the same, and the assembled file uses the folder's labels
    _write_csv(edited, sf)
    out = str(tmp_path / "out.rtf")
    res = rr.assemble_folder(str(d), output_file=out, spec_file=sf)
    assert [r["label"] for r in _read_csv(sf)] == [r["label"] for r in res["spec"]]
    assert "EDITED" not in open(out, encoding="utf-8").read()
    # an edited one is assembled through assemble_rtf(toc = )
    _write_csv(edited, sf)
    rr.assemble_rtf(toc=sf, output_file=out, overwrite=True)
    assert "EDITED TWO" in open(out, encoding="utf-8").read()


# R: FT-AS133 [FR-AS238]
def test_a_toc_rows_level_is_a_whole_number_from_1_to_3(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _tbl(d, "t1.rtf", "14.1.1", "Demographics")
    _tbl(d, "t2.rtf", "14.2.1", "Adverse events")
    toc = rr.assemble_folder(str(d))
    out = str(tmp_path / "out.rtf")
    toc[0]["level"], toc[1]["level"] = 1, 3
    # (the levels are indented 600 twips each with toc_style indent = 600)
    rr.assemble_rtf(toc=toc, output_file=out, toc_style={"indent": 600})
    txt = open(out, encoding="utf-8").read().split("\n")
    assert any("{\\pard\\ri720\\keep\\fs20\\tqr" in ln for ln in txt)         # level 1: no indent
    assert any("{\\pard\\li1200\\ri720\\keep\\fs20\\tqr" in ln for ln in txt)  # level 3
    # by default both levels start flush left: no \li on either entry
    rr.assemble_rtf(toc=toc, output_file=out, overwrite=True)
    txt = open(out, encoding="utf-8").read().split("\n")
    assert sum("{\\pard\\ri720\\keep\\fs20\\tqr" in ln for ln in txt) == 2
    for bad in (4, 0, 2.5):
        toc[0]["level"], toc[1]["level"] = 2, bad
        with pytest.raises(ValueError, match="^" + re.escape(
                "A TOC entry's `level` must be a whole number from 1 to 3.") + "$"):
            rr.assemble_rtf(toc=toc, output_file=out, overwrite=True)


# ---- rtf_figures(), rtfplot() ------------------------------------------------


# R: FT-AS134 [FR-AS239]
@pytest.mark.xfail(strict=True, reason="R: rtfplot() / rtf_figures() read an EMF path; "
                   "not in Python yet")
def test_rtf_figures_takes_an_emf_path_as_rtfplot_does(tmp_path):
    emf = _emf(tmp_path / "figure.emf")
    doc = rr.rtf_figures(rr.rtf_document(), [emf, emf], align="left")
    assert len(doc._pages) == 2
    fig = doc._pages[0]["content"]
    assert isinstance(fig, rr.Figure)
    assert fig.img_type == "emf"
    assert fig.align == "left"
    assert fig == rr.rtfplot(emf, align="left")


# R: FT-AS135 [FR-AS240]
def test_rtfplot_width_and_height_twips_are_none_or_one_positive_number(tmp_path):
    png = _png(tmp_path / "a7fig.png")
    for bad in (0, -10, float("nan"), "100", [100, 200]):
        with pytest.raises(ValueError, match="^" + re.escape(
                "`width_twips` must be None or a single positive number of twips.") + "$"):
            rr.rtfplot(png, width_twips=bad)
        with pytest.raises(ValueError, match="^" + re.escape(
                "`height_twips` must be None or a single positive number of twips.") + "$"):
            rr.rtfplot(png, height_twips=bad)
    assert rr.rtfplot(png, width_twips=1500.6).width_twips == 1500


# R: FT-AS136 [FR-AS241] (completes tests/test_r_print_methods.py::test_print_rtfplot[plot_native-kw1])
def test_print_of_an_rtfplot_with_a_resolution_and_its_alignment(tmp_path):
    out = str(rr.rtfplot(_png(tmp_path / "a7fig.png"), align="right")).split("\n")
    assert "Align:        right" in out[3]
    # 11811 dots per metre is 300 dpi
    out = str(rr.rtfplot(_png(tmp_path / "a7fig300.png", 11811))).split("\n")
    assert "Native size:  120 x 80 px  (300 x 300 dpi)" in out[1]
    assert "0.40 in (576 twips) wide x 0.27 in (384 twips)" in out[2]


# R: FT-AS137 [FR-AS242]
def test_assemble_folder_reads_the_title_block_when_the_header_has_no_table_line(tmp_path):
    def titled(file, titles, header=None):
        doc = rr.rtf_tables(rr.rtf_document(), [{"Parameter": ["Age"], "Value": ["51.0"]}])
        if header is not None:
            doc = rr.rtf_section(doc, page=1, header=rr.rtf_header([{"c": header}]))
        doc = rr.rtf_titles(doc, [titles])
        rr.generate_rtfreport(doc, str(tmp_path / file), overwrite=True)

    # the help's example: the number and the title written with rtf_titles()
    titled("t14_2_1.rtf", ["Table 14.2.1", "Safety Population"])
    titled("t14_1_1.rtf", ["Table 14.1.1", "Safety Population"])
    # a header-based file still sorts and reads as before
    _tbl(tmp_path, "a_hdr.rtf", "14.1.5", "Vital Signs")
    # the header's "Table N" wins over the title block for the number and the
    # order; the label is the file's title (#1030)
    titled("b_both.rtf", ["Table 99.9", "Body Title"], header="Table 14.1.3")
    # no "Table N" anywhere: ordered by file name, after the numbered files,
    # and labelled by its title (#1030)
    titled("l16_1.rtf", ["Listing 16.1", "Subject Listing"])
    spec = rr.assemble_folder(str(tmp_path))
    assert [os.path.basename(r["file"]) for r in spec] == [
        "t14_1_1.rtf", "b_both.rtf", "a_hdr.rtf", "t14_2_1.rtf", "l16_1.rtf"]
    assert [r["table"] for r in spec] == ["14.1.1", "14.1.3", "14.1.5", "14.2.1", None]
    assert [r["label"] for r in spec] == [
        "Table 14.1.1  Safety Population", "Table 99.9  Body Title",
        "Table 14.1.5  Vital Signs", "Table 14.2.1  Safety Population",
        "Listing 16.1  Subject Listing"]


# R: rtfplot() (R/rtfplot.R), no block of its own: the file's extension says
# what it is, and any but png / jpg / jpeg / emf is refused ("rtfplot supports
# PNG, JPEG and EMF files only."), whatever the bytes are.  (Python reads no
# EMF yet, so its message names PNG and JPEG.)
def test_rtfplot_refuses_a_gif_path_by_its_extension(tmp_path):
    gif = _png(tmp_path / "a7fig.gif")  # PNG bytes, a .gif name
    with pytest.raises(ValueError, match="^" + re.escape(
            "rtfplot supports PNG and JPEG files only.") + "$"):
        rr.rtfplot(gif)
