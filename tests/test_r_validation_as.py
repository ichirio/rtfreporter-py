"""R tests/testthat/test-validation-as.R, ported (P5d batch d).

Each test names its R block.  The R block's expected values are literal in
the R test, so they are written here as R writes them (in Python's terms:
``None`` for ``NULL``, ``True`` / ``False`` for ``TRUE`` / ``FALSE``).
"""

import re
import struct
import zlib

import pytest

import rtfreporter as rr


def _as_rtf(title, d, name):
    """A one-table file titled `title` (R's .as_rtf())."""
    doc = rr.rtf_tables(rr.rtf_document(), [{"A": [1, 2], "B": ["x", "y"]}],
                        titles=[[title]])
    f = str(d / name)
    rr.generate_rtfreport(doc, f, overwrite=True)
    return f


def _png(path, w=4, h=4):
    """A small PNG (R's fixtures/validation/dot.png stands in)."""
    def chunk(t, data):
        return (struct.pack(">I", len(data)) + t + data
                + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return str(path)


# R: FT-AS118 [FR-AS106]
def test_a_cover_or_contents_before_a_first_file_with_no_sectd_is_refused(tmp_path):
    f = tmp_path / "plain.rtf"
    f.write_text("{\\rtf1\\ansi\n\\pard plain text\\par\n}\n")
    g = _as_rtf("Table 14.2.1", tmp_path, "g.rtf")
    with pytest.raises(ValueError, match="^" + re.escape(
            "File 1 has no \\sectd; cannot insert cover / TOC.") + "$"):
        rr.assemble_rtf([str(f), g], str(tmp_path / "out.rtf"), toc=["A", "B"],
                        overwrite=True)


# R: FT-AS119 [FR-AS123 FR-AS124 FR-AS129]
def test_a_toc_of_another_kind_and_an_unlisted_toc_leader_are_refused(tmp_path):
    f = [_as_rtf("Table 14.1.1", tmp_path, "a.rtf"), _as_rtf("Table 14.2.1", tmp_path, "b.rtf")]
    out = str(tmp_path / "out.rtf")
    # a list whose element is neither a heading nor an entry (Python's words
    # for R's character vector and data.frame: a list of labels, a table of rows)
    with pytest.raises(TypeError, match="^" + re.escape(
            '`toc` must be "auto", a list of labels, a table (rows with the keys '
            "file, label, heading, level) or the path of one (.xlsx / .csv).") + "$"):
        rr.assemble_rtf(f, out, toc=[1], overwrite=True)
    # a number, a logical, a function
    msg = ('`toc` must be None, "auto", a list of labels, a table (rows with the keys '
           "file, label, heading, level) or the path of one (.xlsx / .csv).")
    for bad in (1, True, lambda x: x):
        with pytest.raises(TypeError, match="^" + re.escape(msg) + "$"):
            rr.assemble_rtf(f, out, toc=bad, overwrite=True)
    with pytest.raises(ValueError, match="should be one of"):
        rr.assemble_rtf(f, out, toc="auto", toc_leader="dash", overwrite=True)


# R: FT-AS120 [FR-AS155 FR-AS158]
def test_assemble_folder_recursive_reaches_sub_folders_and_passes_kwargs_on(tmp_path):
    d = tmp_path / "asf"
    (d / "sub").mkdir(parents=True)
    _as_rtf("Table 14.1.1", d, "a.rtf")
    _as_rtf("Table 14.2.1", d / "sub", "b.rtf")
    assert len(rr.assemble_folder(str(d))) == 1
    assert len(rr.assemble_folder(str(d), recursive=True)) == 2
    out = str(d / "all.rtf")
    rr.assemble_folder(str(d), out, recursive=True, cover={"title": "STUDY-01"})
    assert "STUDY-01" in open(out, encoding="utf-8").read()
    # an argument assemble_rtf() does not have is refused there
    with pytest.raises(TypeError, match="nope"):
        rr.assemble_folder(str(d), str(d / "x.rtf"), nope=1)


# R: FT-AS121 [FR-AS183]
def test_a_table_given_to_rtf_figures_is_refused_naming_the_item(tmp_path):
    pd = pytest.importorskip("pandas")
    png = _png(tmp_path / "dot.png")
    # (R's class names in Python's: a pandas DataFrame, an RtfTable)
    with pytest.raises(ValueError, match="^" + re.escape(
            "Item 2: a 'DataFrame' is not a figure; a table goes in rtf_tables().") + "$"):
        rr.rtf_figures(rr.rtf_document(), [png, pd.DataFrame({"a": [1]})])
    with pytest.raises(ValueError, match="^" + re.escape(
            "Item 1: a 'RtfTable' is not a figure; a table goes in rtf_tables().") + "$"):
        rr.rtf_figures(rr.rtf_document(), [rr.rtftable({"a": [1]})])


# R: FT-AS122 [FR-AS191 FR-AS192]
def test_rtf_figures_space_before_is_whole_lines_zero_or_more(tmp_path):
    png = _png(tmp_path / "dot.png")
    base = rr.rtf_tables(rr.rtf_document(), [{"a": [1]}])
    doc0 = rr.rtf_figures(base, png, page_break=False)
    doc2 = rr.rtf_figures(base, png, page_break=False, space_before=2)
    assert doc0._pages[1]["space_before"] == 0
    assert doc2._pages[1]["space_before"] == 2

    def lines(doc):
        return rr.generate_rtfreport(doc).replace("\r\n", "\n").split("\n")

    assert len(lines(doc2)) - len(lines(doc0)) == 2
    msg = "rtf_figures(): `space_before` is a whole number of empty lines, 0 or more."
    for bad in (-1, 1.5, None, "2", [1, 2]):
        with pytest.raises(ValueError, match="^" + re.escape(msg) + "$"):
            rr.rtf_figures(base, png, page_break=False, space_before=bad)
