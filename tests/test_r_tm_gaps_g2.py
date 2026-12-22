"""R tests/testthat/test-tm-gaps-g2.R, ported (P5d batch a).

The traceability-gap tests of assembling (FT-AS30xx), the document, its
sections, bands, titles, footnotes and styles (FT-DC30xx).  Blocks on R
plot classes, graphics devices, program discovery through source() /
Rscript / knitr, the AI manual and the validation kit are R-only.  Covered
rows whose Python test checks only part of the block are completed here.
"""

import csv
import os
import re
import sys

import pandas as pd
import pytest

import rtfreporter as rr


@pytest.fixture(autouse=True)
def _reset_options():
    rr.rtfreporter_reset_defaults()
    yield
    rr.rtfreporter_reset_defaults()


def _fake(path, tag, pre="{\\fonttbl}"):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(["{\\rtf1\\ansi", pre, "\\sectd", f"BODY-{tag}", "}"]) + "\n")
    return str(path)


def _demo(path, title=None, footer="Confidential"):
    doc = rr.rtf_document()
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header(rows=[
        {"l": "Protocol RTF-101", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}]),
        footer=rr.rtf_footer(footer))
    doc = rr.rtf_tables(doc, [pd.DataFrame({"A": [1, 2], "B": ["x", "y"]})],
                        titles=None if title is None else [[title]])
    rr.generate_rtfreport(doc, str(path), overwrite=True)
    return str(path)


def _hdr_file(path, cells):
    if isinstance(cells, str):
        cells = [cells]
    rows = " ".join(f"\\trowd\\pard\\intbl\\qc\\li0\\ri0 {x}\\cell\\row" for x in cells)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(["{\\rtf1\\ansi", f"{{\\header {rows}}}", "\\sectd", "BODY", "}"])
                 + "\n")
    return str(path)


def _lines(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read().split("\n")[:-1]


def _txt(f):
    return "\n".join(_lines(f))


def _render(doc, tmp_path, name="t.rtf"):
    f = os.path.join(tmp_path, name)
    rr.generate_rtfreport(doc, f, overwrite=True)
    with open(f, encoding="utf-8") as fh:
        return fh.read()


# ---- assemble_rtf -------------------------------------------------------------


# FT-AS3000 [FR-AS101] (covered row: the exact lines and the return value added)
def test_ft_as3000_file_1_whole_file_2_from_its_sectd(tmp_path):
    f1 = _fake(tmp_path / "a.rtf", "A", pre="PRE-A")
    f2 = _fake(tmp_path / "b.rtf", "B", pre="PRE-B")
    out = str(tmp_path / "out.rtf")
    assert rr.assemble_rtf([f1, f2], out) == out
    assert _lines(out) == ["{\\rtf1\\ansi", "PRE-A", "\\sectd", "BODY-A", "\\sect",
                           "\\sectd", "BODY-B", "}"]


# FT-AS3001 [FR-AS102] (covered row: the given order and the csv path added)
def test_ft_as3001_order_given_and_a_toc_table_names_the_files(tmp_path):
    f1 = _fake(tmp_path / "a.rtf", "A")
    f2 = _fake(tmp_path / "b.rtf", "B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f2, f1], out)
    txt = _lines(out)
    assert txt.index("BODY-B") < txt.index("BODY-A")
    csvp = str(tmp_path / "toc.csv")
    pd.DataFrame({"file": [f1, f2], "label": ["First A", "Second B"]}).to_csv(csvp, index=False)
    out2 = str(tmp_path / "out2.rtf")
    rr.assemble_rtf(output_file=out2, toc=csvp)
    l2 = _lines(out2)
    assert l2.index("BODY-A") < l2.index("BODY-B")
    assert any("{\\fldrslt First A}}" in s for s in l2)
    assert any("{\\fldrslt Second B}}" in s for s in l2)
    out3 = str(tmp_path / "out3.rtf")
    rr.assemble_rtf(output_file=out3,
                    toc=pd.DataFrame({"file": [f2, f1], "label": ["Second B", "First A"]}))
    l3 = _lines(out3)
    assert l3.index("BODY-B") < l3.index("BODY-A")
    assert any("{\\fldrslt Second B}}" in s for s in l3)


# FT-AS3002 [FR-AS106]
def test_ft_as3002_cover_or_toc_with_a_first_file_without_sectd_stops(tmp_path):
    bad = str(tmp_path / "bad.rtf")
    with open(bad, "w") as fh:
        fh.write("{\\rtf1\\ansi\nno section here\n}\n")
    g = _fake(tmp_path / "g.rtf", "G")
    out = str(tmp_path / "out.rtf")
    with pytest.raises(ValueError, match=re.escape("File 1 has no \\sectd; cannot insert cover / TOC.")):
        rr.assemble_rtf([bad, g], out, cover={"title": "T"})
    with pytest.raises(ValueError, match=re.escape("File 1 has no \\sectd; cannot insert cover / TOC.")):
        rr.assemble_rtf([bad, g], out, toc=["A", "B"])


# FT-AS3003 [FR-AS109] (covered row: the escaping, the order and cover=None added)
def test_ft_as3003_cover_lines(tmp_path):
    f1 = _fake(tmp_path / "a.rtf", "A")
    f2 = _fake(tmp_path / "b.rtf", "B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc=["L1", "L2"],
                    cover={"title": "A{B}", "subtitle": "S\u00b5", "date": "D",
                           "version": "V", "meta": ["M1", "M\\2"]})
    lines = _lines(out)
    for s in ("{\\pard\\qc\\b\\fs44 A\\{B\\}\\par}", "{\\pard\\qc\\fs28 S\\u181?\\par}",
              "{\\pard\\qc\\fs22 D\\par}", "{\\pard\\qc\\fs22 V\\par}",
              "{\\pard\\qc\\fs20 M1\\par}", "{\\pard\\qc\\fs20 M\\\\2\\par}"):
        assert s in lines
    assert (lines.index("{\\pard\\qc\\fs20 M\\\\2\\par}")
            < lines.index("{\\pard\\qc\\b\\fs28 Table of Contents\\par}"))
    out0 = str(tmp_path / "out0.rtf")
    rr.assemble_rtf([f1, f2], out0, toc=["L1", "L2"], cover=None)
    l0 = _lines(out0)
    assert not any("\\fs44" in s for s in l0)
    assert not any("\\qc\\fs20" in s for s in l0)
    assert len(lines) > len(l0)

    def keep(x):
        return [s for s in x if "PAGEREF" not in s]

    assert set(keep(l0)) - set(keep(lines)) == set()


# FT-AS3004 [FR-AS110]
def test_ft_as3004_empty_cover_fields_are_skipped(tmp_path, recwarn):
    f1 = _fake(tmp_path / "a.rtf", "A")
    f2 = _fake(tmp_path / "b.rtf", "B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, cover={"title": "T", "subtitle": None, "date": None,
                                          "version": "", "meta": ["M", None]})
    assert len(recwarn) == 0
    lines = _lines(out)
    assert "{\\pard\\qc\\b\\fs44 T\\par}" in lines
    assert not any("\\qc\\fs28" in s for s in lines)
    assert not any("\\qc\\fs22" in s for s in lines)
    assert sum("\\qc\\fs20" in s for s in lines) == 1
    assert "{\\pard\\qc\\fs20 M\\par}" in lines
    assert not any("HYPERLINK" in s for s in lines)


# FT-AS3005 [FR-AS111] (covered row: R's byte check on hand-written inputs added)
def test_ft_as3005_no_toc_no_cover_is_the_plain_concatenation(tmp_path):
    f1 = _fake(tmp_path / "a.rtf", "A", pre="PRE-A")
    f2 = _fake(tmp_path / "b.rtf", "B", pre="PRE-B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc=None, cover=None)
    with open(out, "rb") as fh:
        got = fh.read().replace(b"\r\n", b"\n")  # the system's line ends
    assert got == ("\n".join(["{\\rtf1\\ansi", "PRE-A", "\\sectd", "BODY-A", "\\sect",
                              "\\sectd", "BODY-B", "}"]) + "\n").encode()
    txt = got.decode()
    assert "bkmkstart" not in txt and "outlinelevel" not in txt
    assert "Table of Contents" not in txt


# FT-AS3006 [FR-AS112]
def test_ft_as3006_toc_auto_decodes_the_title_and_falls_back_to_the_name(tmp_path):
    f1 = _demo(tmp_path / "t_one.rtf", "Lab \u00b5g/mL summary")
    f2 = _demo(tmp_path / "plain_two.rtf", None)
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc="auto")
    ent = [s for s in _lines(out) if "HYPERLINK" in s]
    assert len(ent) == 2
    assert all(s.startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 {\\field")
               for s in ent)
    assert "{\\fldrslt Lab \\u181?g/mL summary}}" in ent[0]
    assert "{\\fldrslt plain_two}}" in ent[1]


# FT-AS3007 [FR-AS115]
def test_ft_as3007_toc_table_headings_labels_levels_and_order(tmp_path):
    fs = [_fake(tmp_path / f"f{i}.rtf", i) for i in range(1, 5)]
    out = str(tmp_path / "out.rtf")
    tb = pd.DataFrame({"file": fs, "label": [f"Label {i}" for i in range(1, 5)],
                       "heading": ["HA", "HA", None, "HB"]})
    rr.assemble_rtf(toc=tb, output_file=out)
    lines = _lines(out)
    h = [i for i, s in enumerate(lines) if "\\b\\fs22" in s]
    assert [lines[i] for i in h] == ["{\\pard\\b\\fs22 HA\\par}", "{\\pard\\b\\fs22 HB\\par}"]
    e = [i for i, s in enumerate(lines) if "HYPERLINK" in s]
    assert len(e) == 4
    assert all(lines[i].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ") for i in e)
    for k in range(4):
        assert f"{{\\fldrslt Label {k + 1}}}}}" in lines[e[k]]
    assert h[0] == e[0] - 1
    assert h[1] == e[3] - 1

    g = [_demo(tmp_path / f"g{i}.rtf", f"Table {i} T{i}") for i in range(1, 4)]
    tb2 = [{"file": g[0], "label": None, "level": 1, "order": 3},
           {"file": g[1], "label": "Own two", "level": 3, "order": 1},
           {"file": g[2], "label": None, "level": None, "order": 2}]
    out2 = str(tmp_path / "out2.rtf")
    rr.assemble_rtf(toc=tb2, output_file=out2, toc_style={"indent": 600})
    l2 = _lines(out2)
    e2 = [s for s in l2 if "HYPERLINK" in s]
    assert len(e2) == 3
    assert e2[0].startswith("{\\pard\\li1200\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert e2[1].startswith("{\\pard\\li600\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert e2[2].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert "{\\fldrslt Own two}}" in e2[0]
    assert "{\\fldrslt Table 3 T3}}" in e2[1]
    assert "{\\fldrslt Table 1 T1}}" in e2[2]
    bm = re.findall(r"bkmkstart ([A-Za-z0-9_]+)\}", "\n".join(l2))
    assert bm == ["tfl_g2", "tfl_g3", "tfl_g1"]


# FT-AS3008 [FR-AS117] (covered row: the csv order and the missing-reader message)
def test_ft_as3008_xlsx_and_csv_toc_paths(tmp_path, monkeypatch):
    pytest.importorskip("openpyxl")
    f1 = _fake(tmp_path / "a.rtf", "A")
    f2 = _fake(tmp_path / "b.rtf", "B")
    x = str(tmp_path / "spec.xlsx")
    pd.DataFrame({"file": [f1, f2], "label": ["Xlsx one", "Xlsx two"]}).to_excel(x, index=False)
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf(output_file=out, toc=x)
    lines = _lines(out)
    assert any("{\\fldrslt Xlsx one}}" in s for s in lines)
    assert any("{\\fldrslt Xlsx two}}" in s for s in lines)
    assert lines.index("BODY-A") < lines.index("BODY-B")
    csvp = str(tmp_path / "spec.csv")
    pd.DataFrame({"file": [f2, f1], "label": ["Csv one", "Csv two"]}).to_csv(csvp, index=False)
    outc = str(tmp_path / "outc.rtf")
    rr.assemble_rtf(output_file=outc, toc=csvp)
    lc = _lines(outc)
    assert any("{\\fldrslt Csv one}}" in s for s in lc)
    assert lc.index("BODY-B") < lc.index("BODY-A")
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    with pytest.raises(ImportError, match=re.escape(
            "Reading an .xlsx spec needs the 'openpyxl' package; install it")):
        rr.assemble_rtf(output_file=str(tmp_path / "out2.rtf"), toc=x)


# FT-AS3009 [FR-AS125] (covered row: R's own extraction of the three lists added)
def test_ft_as3009_hyperlink_targets_are_the_bookmarks(tmp_path):
    f1 = _demo(tmp_path / "g2_a.rtf", "Table 1 A")
    f2 = _demo(tmp_path / "g2_b.rtf", "Table 2 B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc="auto")
    txt = _txt(out)
    links = re.findall(r'HYPERLINK \\\\l "([^"]+)"', txt)
    starts = re.findall(r"bkmkstart ([A-Za-z0-9_]+)", txt)
    assert links == ["tfl_g2_a", "tfl_g2_b"]
    assert starts == links
    assert re.findall(r"PAGEREF ([A-Za-z0-9_]+)", txt) == links
    assert re.findall(r"PAGEREF [^}]*\}\{\\fldrslt ([0-9]+)", txt) == ["2", "3"]


# FT-AS3010 [FR-AS127] (covered row: the right-aligned title added)
def test_ft_as3010_toc_title(tmp_path):
    f1 = _fake(tmp_path / "a.rtf", "A")
    f2 = _fake(tmp_path / "b.rtf", "B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([f1, f2], out, toc=["L1", "L2"], toc_title="My List")
    assert "{\\pard\\qc\\b\\fs28 My List\\par}" in _lines(out)
    rr.assemble_rtf([f1, f2], out, toc=["L1", "L2"], overwrite=True)
    assert "{\\pard\\qc\\b\\fs28 Table of Contents\\par}" in _lines(out)
    rr.assemble_rtf([f1, f2], out, toc=["L1", "L2"], toc_title={"l": "My List"},
                    overwrite=True)
    assert "{\\pard\\ql\\b\\fs28 My List\\par}" in _lines(out)
    rr.assemble_rtf([f1, f2], out, toc=["L1", "L2"], toc_title={"r": "My List"},
                    overwrite=True)
    assert "{\\pard\\qr\\b\\fs28 My List\\par}" in _lines(out)


# FT-AS3011 [FR-AS133]
def test_ft_as3011_bookmark_names(tmp_path):
    long = "abcdefghij" * 6
    fs = [_fake(tmp_path / "my file-1.2.rtf", "A"), _fake(tmp_path / "1abc.rtf", "B"),
          _fake(tmp_path / f"{long}.rtf", "C")]
    out = str(tmp_path / "out.rtf")

    def bk(**kw):
        rr.assemble_rtf(fs, out, toc=["a", "b", "c"], overwrite=True, **kw)
        return re.findall(r"bkmkstart ([A-Za-z0-9_]+)", _txt(out))

    assert bk() == ["tfl_my_file_1_2", "tfl_bk_1abc", "tfl_" + long[:32]]
    assert bk(bookmark_prefix="xx_") == ["xx_my_file_1_2", "xx_bk_1abc", "xx_" + long[:32]]


# FT-AS3012 [FR-AS135]
def test_ft_as3012_invisible_outline_paragraph_after_the_preamble(tmp_path):
    f1 = _demo(tmp_path / "one.rtf", "Table 1 A")
    f2 = _demo(tmp_path / "two.rtf", "Table 2 B")
    f3 = _demo(tmp_path / "three.rtf", "Table 3 C")
    out = str(tmp_path / "out.rtf")
    tb = pd.DataFrame({"file": [f1, f2], "label": ["Entry one", "Entry two"]})
    rr.assemble_rtf([f1, f2, f3], out, toc=tb)
    lines = _lines(out)
    sect = [i for i, s in enumerate(lines) if s.strip() == "\\sectd"]
    assert len(sect) == 3
    want = ["Entry one", "Entry two", "three"]
    for k in range(3):
        seg = lines[sect[k]:(sect[k + 1] + 1 if k < 2 else len(lines))]
        bm = [i for i, s in enumerate(seg) if s.startswith("{\\*\\bkmkstart ")]
        assert len(bm) == 1
        assert seg[bm[0] + 1] == ("{\\pard\\plain\\cf2\\fs2\\sl1\\slmult0\\sa0\\sb0"
                                  f"\\outlinelevel0 {want[k]}\\par}}")
        before = seg[:bm[0] + 1]
        assert any(s.startswith("{\\header") for s in before)
        assert any(s.startswith("{\\footer") for s in before)
        assert any(s.startswith("\\sbkpage") for s in before)
    assert any(s.startswith("{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;")
               for s in lines)


# FT-AS3013 [FR-AS140]
def test_ft_as3013_numpages_caches_count_the_cover_and_toc(tmp_path):
    g1 = _fake(tmp_path / "a.rtf", "A")
    g2 = _fake(tmp_path / "b.rtf", "B")
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([g1, g2], out, toc=["a", "b"], cover={"title": "T"})
    lines = _lines(out)
    assert not any("NUMPAGES" in s for s in lines)
    assert all(s in lines for s in ("{\\rtf1\\ansi", "{\\fonttbl}", "BODY-A", "BODY-B"))
    assert sum(s == "\\sectd" for s in lines) == 2

    f1 = _demo(tmp_path / "c.rtf", "Table 1 A")
    f2 = _demo(tmp_path / "d.rtf", "Table 2 B")
    out2 = str(tmp_path / "out2.rtf")
    rr.assemble_rtf([f1, f2], out2, cover={"title": "T"})
    caches = re.findall(r"NUMPAGES\}\{\\fldrslt ([0-9]+)", _txt(out2))
    assert len(caches) >= 2
    assert set(caches) == {"3"}

    def cache_of(**kw):
        o = str(tmp_path / "o.rtf")
        rr.assemble_rtf([f1, f2], o, overwrite=True, **kw)
        t = _txt(o)
        v = re.findall(r"NUMPAGES\}\{\\fldrslt ([0-9]+)", t)
        return t.count("NUMPAGES}{\\fldrslt "), sorted(set(v))

    assert cache_of()[1] == ["2"]
    assert cache_of(toc="auto")[1] == ["3"]
    assert cache_of(toc="auto", cover={"title": "T"})[1] == ["4"]
    assert cache_of(toc="auto")[0] == cache_of()[0]


# ---- assemble_folder ----------------------------------------------------------


# FT-AS3014 [FR-AS149]
def test_ft_as3014_assemble_folder_table(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _demo(d / "a.rtf", "Table 1 A")
    _demo(d / "b.rtf", "Table 2 B")
    sp = rr.assemble_folder(str(d))
    assert [r["heading"] for r in sp] == [None, None]
    assert [r["level"] for r in sp] == [2, 2]
    _hdr_file(d / "h.rtf", ["Table 14.1.1", "Demographics"])
    _demo(d / "c_plain.rtf", None)
    sp = rr.assemble_folder(str(d))
    assert list(sp[0]) == ["order", "file", "table", "heading", "label", "level", "pages"]
    assert [os.path.basename(r["file"]) for r in sp] == ["a.rtf", "b.rtf", "h.rtf",
                                                         "c_plain.rtf"]
    assert [r["table"] for r in sp] == ["1", "2", "14.1.1", None]
    assert [r["label"] for r in sp] == ["Table 1 A", "Table 2 B",
                                        "Table 14.1.1  Demographics", "c_plain"]
    assert [r["heading"] for r in sp] == [None] * 4
    assert [r["level"] for r in sp] == [2] * 4
    assert [sp[i]["pages"] for i in (0, 1, 3)] == [1, 1, 1]
    d2 = tmp_path / "in2"
    d2.mkdir()
    doc3 = rr.rtf_tables(rr.rtf_document(), pd.DataFrame({"A": [1]}),
                         titles=[["Table 3", "Demographics", "Safety Population"]])
    rr.generate_rtfreport(doc3, str(d2 / "t3.rtf"), overwrite=True)
    assert [r["label"] for r in rr.assemble_folder(str(d2))] == [
        "Table 3  Demographics  Safety Population"]


# FT-AS3015 [FR-AS150]
def test_ft_as3015_title_is_the_longest_centred_header_cell(tmp_path):
    _hdr_file(tmp_path / "a.rtf", [
        "Table 14.1.2", "Short title", "<A subtitle that is much longer than the others>",
        "Longest \\u181?g/mL \\u-10179?\\u-8704? \\u55357?\\u56832? a\\u160?b"])
    _hdr_file(tmp_path / "b.rtf", "Table 14.1.3 Inline title")
    sp = rr.assemble_folder(str(tmp_path))
    smile = "\U0001F600"
    assert [r["table"] for r in sp] == ["14.1.2", "14.1.3"]
    assert sp[0]["label"] == f"Table 14.1.2  Longest \u00b5g/mL {smile} {smile} a b"
    assert sp[1]["label"] == "Table 14.1.3  Inline title"


# FT-AS3016 [FR-AS153]
def test_ft_as3016_spec_file_written_before_assembling(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _demo(d / "a.rtf", "Table 1 A")
    _demo(d / "b.rtf", "Table 2 B")
    before = sorted(os.listdir(d))
    sp = rr.assemble_folder(str(d))
    assert sorted(os.listdir(d)) == before
    w = tmp_path / "w"
    w.mkdir()
    out = str(w / "book.rtf")
    with open(out, "w") as fh:
        fh.write("occupied\n")
    csvp = str(w / "spec.csv")
    with pytest.raises(FileExistsError, match="already exists"):
        rr.assemble_folder(str(d), out, spec_file=csvp)
    assert os.path.exists(csvp)
    with open(csvp, encoding="utf-8") as fh:
        got = list(csv.DictReader(fh))
    assert [r["file"] for r in got] == [r["file"] for r in sp]
    assert [r["label"] for r in got] == [r["label"] for r in sp]
    assert [int(r["level"]) for r in got] == [r["level"] for r in sp]
    assert [int(r["pages"]) for r in got] == [r["pages"] for r in sp]
    assert [r["table"] for r in got] == [r["table"] for r in sp]
    openpyxl = pytest.importorskip("openpyxl")
    xl = str(w / "spec.xlsx")
    with pytest.raises(FileExistsError, match="already exists"):
        rr.assemble_folder(str(d), out, spec_file=xl)
    assert os.path.exists(xl)
    ws = openpyxl.load_workbook(xl).active
    rows = list(ws.iter_rows(values_only=True))
    hdr = list(rows[0])
    assert [r[hdr.index("file")] for r in rows[1:]] == [r["file"] for r in sp]
    assert [r[hdr.index("label")] for r in rows[1:]] == [r["label"] for r in sp]


# FT-AS3017 [FR-AS154]
def test_ft_as3017_xlsx_spec_file_without_its_writer_stops(tmp_path, monkeypatch):
    _demo(tmp_path / "a.rtf", "Table 1 A")
    _demo(tmp_path / "b.rtf", "Table 2 B")
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    with pytest.raises(ImportError, match=re.escape(
            "Writing an .xlsx spec needs the 'openpyxl' package; install it")):
        rr.assemble_folder(str(tmp_path), spec_file=str(tmp_path / "x.xlsx"))
    assert not os.path.exists(tmp_path / "x.xlsx")
    with pytest.raises(ValueError, match=re.escape("`spec_file` must end in .xlsx or .csv.")):
        rr.assemble_folder(str(tmp_path), spec_file=str(tmp_path / "toc.txt"))
    assert not os.path.exists(tmp_path / "toc.txt")


# FT-AS3018 [FR-AS157]
def test_ft_as3018_assemble_folder_defaults(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _demo(d / "a.rtf", "Table 1 A")
    _demo(d / "b.rtf", "Table 2 B")
    w = tmp_path / "w"
    w.mkdir()
    out = str(w / "out.rtf")
    rr.assemble_folder(str(d), out)
    lines = _lines(out)
    assert "{\\pard\\qc\\b\\fs28 Table of Contents\\par}" in lines
    assert any("\\tqr\\tldot\\tx13680" in s for s in lines)
    assert "\\sectd\\sbkpage\\lndscpsxn" in lines
    assert not any("\\pgn" in s for s in lines)
    with pytest.raises(FileExistsError, match="already exists"):
        rr.assemble_folder(str(d), out)
    out2 = str(w / "out2.rtf")
    rr.assemble_folder(str(d), out2, toc_title="Contents", toc_leader="none")
    l2 = _lines(out2)
    assert "{\\pard\\qc\\b\\fs28 Contents\\par}" in l2
    assert not any("\\tldot" in s for s in l2)
    rr.assemble_folder(str(d), out, overwrite=True)


# FT-AS3019 [FR-AS158]
def test_ft_as3019_assemble_folder_passes_bookmark_prefix_book_page_cover(tmp_path):
    d = tmp_path / "in"
    d.mkdir()

    def slot(path, t):
        doc = rr.rtf_section(rr.rtf_document(), page=1,
                             footer=rr.rtf_footer(rows=[{"c": "{BOOK_PAGE}"}]))
        doc = rr.rtf_tables(doc, [pd.DataFrame({"A": [1]})], titles=[[t]])
        rr.generate_rtfreport(doc, str(path), overwrite=True)

    slot(d / "a.rtf", "Table 1 A")
    slot(d / "b.rtf", "Table 2 B")
    w = tmp_path / "w"
    w.mkdir()
    out = str(w / "out.rtf")
    rr.assemble_folder(str(d), out, bookmark_prefix="xx_", book_page="Book {AUTO_PAGE}")
    txt = _txt(out)
    assert re.findall(r"bkmkstart [A-Za-z0-9_]+", txt) == ["bkmkstart xx_a", "bkmkstart xx_b"]
    assert "BOOK_PAGE" not in txt
    assert len(re.findall(r"Book \\chpgn", txt)) == 2
    out2 = str(w / "out2.rtf")
    rr.assemble_folder(str(d), out2, cover={"title": "CVR"})
    assert "{\\pard\\qc\\b\\fs44 CVR\\par}" in _lines(out2)


# FT-AS3020 [FR-AS159]
def test_ft_as3020_an_edited_folder_table(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _demo(d / "a.rtf", "Table 1 Alpha")
    _demo(d / "b.rtf", "Table 2 Beta")
    _demo(d / "c.rtf", "Table 3 Gamma")
    sp = rr.assemble_folder(str(d))
    assert [r["label"] for r in sp] == ["Table 1 Alpha", "Table 2 Beta", "Table 3 Gamma"]
    ed = [dict(sp[0]), dict(sp[2])]
    ed[0]["label"] = "Edited first"
    ed[0]["level"] = 3
    ed[0]["order"], ed[1]["order"] = 2, 1
    ed[0]["heading"] = ed[1]["heading"] = "Group A"
    w = tmp_path / "w"
    w.mkdir()
    out = str(w / "out.rtf")
    rr.assemble_rtf(toc=ed, output_file=out, toc_style={"indent": 600})
    lines = _lines(out)
    ent = [s for s in lines if "HYPERLINK" in s]
    assert len(ent) == 2
    assert ent[0].startswith("{\\pard\\li600\\ri720\\keep\\fs20")
    assert "{\\fldrslt Table 3 Gamma}}" in ent[0]
    assert ent[1].startswith("{\\pard\\li1200\\ri720\\keep\\fs20")
    assert "{\\fldrslt Edited first}}" in ent[1]
    txt = "\n".join(lines)
    assert sum(s == "{\\pard\\b\\fs22 Group A\\par}" for s in lines) == 1
    assert "Beta" not in txt
    rest = txt.split("Table of Contents", 1)[1]
    assert rest.index("Gamma") < rest.index("Alpha")


# FT-AS3021 [FR-AS250]
def test_ft_as3021_contents_entry_drops_markup_and_decodes_text(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _demo(d / "a.rtf", "Table 1 H_{2}O at \u00b5g/mL")
    _demo(d / "b.rtf", "Table 2 Plain")
    sp = rr.assemble_folder(str(d))
    assert sp[0]["label"] == "Table 1 H2O at \u00b5g/mL"
    out = str(tmp_path / "out.rtf")
    rr.assemble_rtf([str(d / "a.rtf"), str(d / "b.rtf")], out, toc="auto")
    ent = [s for s in _lines(out) if "HYPERLINK" in s]
    assert "{\\fldrslt Table 1 H2O at \\u181?g/mL}}" in ent[0]
    assert "\\sub" not in ent[0]


# ---- rtf_figures / rtfplot ----------------------------------------------------


def _png(d, name="p.png", w=400, h=300, res=100):
    """A PNG of w x h pixels whose pHYs chunk says ``res`` dpi."""
    import struct
    import zlib

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ppm = round(res / 0.0254)
    raw = b"".join(b"\x00" + b"\xff" * w for _ in range(h))
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    f = os.path.join(str(d), name)
    with open(f, "wb") as fh:
        fh.write(data)
    return f


def _draw():
    import matplotlib.pyplot as plt

    plt.plot([1], [1], "o")


def _mpl():
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")


# FT-AS3022 [FR-AS179]
def test_ft_as3022_one_block_per_figure_in_order_with_its_page_flag(tmp_path):
    f1 = _png(tmp_path, "f1.png", 100, 100)
    f2 = _png(tmp_path, "f2.png", 200, 100)
    f3 = _png(tmp_path, "f3.png", 300, 100)
    doc = rr.rtf_tables(rr.rtf_document(), [pd.DataFrame({"A": [1]})])
    doc = rr.rtf_figures(doc, [f1, f2, f3], page_break=[True, False, True])
    b = doc._pages
    assert len(b) == 4
    assert isinstance(b[0]["content"], rr.RtfTable)
    assert [x["content"].path for x in b[1:]] == [f1, f2, f3]
    assert [x["content"].img_width for x in b[1:]] == [100, 200, 300]
    assert [x["page_break"] for x in b] == [True, True, False, True]


# FT-AS3023 [FR-AS180]
def test_ft_as3023_a_path_a_function_and_an_rtfplot_each_give_one_block(tmp_path):
    _mpl()
    f = _png(tmp_path)
    b1 = rr.rtf_figures(rr.rtf_document(), f)._pages
    assert len(b1) == 1
    assert isinstance(b1[0]["content"], rr.Figure)
    assert b1[0]["content"].path == f
    b2 = rr.rtf_figures(rr.rtf_document(), _draw, render_width=2, render_height=1,
                        render_dpi=50)._pages
    assert len(b2) == 1
    assert (b2[0]["content"].img_width, b2[0]["content"].img_height) == (100, 50)
    rp = rr.rtfplot(f)
    b3 = rr.rtf_figures(rr.rtf_document(), rp)._pages
    assert len(b3) == 1
    assert b3[0]["content"] is rp
    b4 = rr.rtf_figures(rr.rtf_document(), [f, _draw, rp], render_width=2, render_height=1,
                        render_dpi=50)._pages
    assert len(b4) == 3


# FT-AS3025 [FR-AS185]
def test_ft_as3025_display_size(tmp_path):
    _mpl()
    f = _png(tmp_path, "a.png", 400, 300, res=100)

    def rtf_of(*a, **kw):
        return rr.rtf_figures(rr.rtf_document(), *a, **kw).generate_rtfreport()

    assert "\\picwgoal2880\\pichgoal1440" in rtf_of(f, width_twips=2880, height_twips=1440)
    assert "\\picwgoal5760\\pichgoal4320" in rtf_of(f)
    assert "\\picwgoal4320\\pichgoal2880" in rtf_of(_draw, render_width=3, render_height=2,
                                                    render_dpi=100)
    rp = rr.rtfplot(f, width_twips=1440, height_twips=720)
    assert "\\picwgoal1440\\pichgoal720" in rtf_of(rp, width_twips=2880, height_twips=1440)
    wide = _png(tmp_path, "wide.png", 1000, 100, res=100)
    assert "\\picwgoal14400\\pichgoal1440" in rtf_of(wide)


# FT-AS3026 [FR-AS186] (covered row: rtf_figures(align="middle") and the block's
# align added here)
def test_ft_as3026_rtf_figures_align(tmp_path):
    f = _png(tmp_path)
    msg = "`align` must be 'left', 'center', or 'right'."
    with pytest.raises(ValueError, match=re.escape(msg)):
        rr.rtfplot(f, align="middle")
    with pytest.raises(ValueError, match=re.escape(msg)):
        rr.rtf_figures(rr.rtf_document(), f, align="middle")
    for given, want in ((None, "center"), ("left", "left"), ("right", "right")):
        kw = {} if given is None else {"align": given}
        assert rr.rtf_figures(rr.rtf_document(), f, **kw)._pages[0]["content"].align == want


# FT-AS3027 [FR-AS187]
def test_ft_as3027_titles_and_footnotes_per_figure(tmp_path):
    f1 = _png(tmp_path, "f1.png")
    f2 = _png(tmp_path, "f2.png")

    def blocks(**kw):
        return rr.rtf_figures(rr.rtf_document(), [f1, f2], **kw)._pages

    def ttl(**kw):
        return [b["title"] for b in blocks(**kw)]

    def fnt(**kw):
        return [b["footnote"] for b in blocks(**kw)]

    assert ttl() == [None, None]
    assert ttl(titles=[["a"], ["b"]]) == [["a"], ["b"]]
    assert ttl(titles=[["a", "b"]]) == [["a", "b"], ["a", "b"]]
    assert fnt(footnotes="x") == ["x", "x"]
    assert fnt(footnotes=[["x"], ["y"]]) == [["x"], ["y"]]
    assert fnt(footnotes=None) == [None, None]


# FT-AS3028 [FR-AS189]
def test_ft_as3028_page_break_flags_and_pages(tmp_path):
    a = rr.rtfplot(_png(tmp_path, "a.png"), width_twips=2000)
    b = rr.rtfplot(_png(tmp_path, "b.png"), width_twips=2000)

    def flags(pb):
        doc = rr.rtf_figures(rr.rtf_document(), [a, b], page_break=pb)
        return [x["page_break"] for x in doc._pages], len(doc._report().pages)

    assert flags(True) == ([True, True], 2)
    assert flags(False) == ([False, False], 1)
    assert flags([False, False])[0] == [False, False]
    assert flags([True, False]) == ([True, False], 1)
    # the first content begins a page whatever its flag
    assert flags([False, True]) == ([False, True], 2)


# FT-AS3029 [FR-AS190]
def test_ft_as3029_bad_page_break(tmp_path):
    f = _png(tmp_path)
    with pytest.raises(ValueError, match=re.escape(
            "rtf_figures(): `page_break` is True or False, one for every page or one each (1).")):
        rr.rtf_figures(rr.rtf_document(), f, page_break="yes")
    with pytest.raises(ValueError, match=re.escape(
            "rtf_figures(): `page_break` is True or False, one for every page or one each (2).")):
        rr.rtf_figures(rr.rtf_document(), [f, f], page_break=[True, False, True])
    with pytest.raises(ValueError, match=re.escape(
            "rtf_figures(): `page_break` is True or False, one for every page or one each (2).")):
        rr.rtf_figures(rr.rtf_document(), [f, f], page_break=None)


# FT-AS3031 [FR-AS195] (png_device: Python takes "auto" only)
def test_ft_as3031_a_refused_render_value_names_the_figure(tmp_path):
    _mpl()
    f = _png(tmp_path)
    doc = rr.rtf_document()
    with pytest.raises(ValueError, match="Item 1: `render_width`"):
        rr.rtf_figures(doc, _draw, render_width=-1)
    with pytest.raises(ValueError, match="Item 1: `render_height`"):
        rr.rtf_figures(doc, _draw, render_height=0)
    with pytest.raises(ValueError, match=re.escape(
            "Item 1: `render_dpi` must be a single positive number.")):
        rr.rtf_figures(doc, _draw, render_dpi=float("nan"))
    with pytest.raises(ValueError, match="Item 2: `render_width`"):
        rr.rtf_figures(doc, [f, _draw], render_width=-1)
    with pytest.raises(ValueError, match="Item 1: `render_height`"):
        rr.rtf_figures(doc, [_draw, _draw], render_height=-1)


# FT-AS3032 [FR-AS197]
def test_ft_as3032_upper_case_png_and_jfif_density(tmp_path):
    import shutil

    f = _png(tmp_path, "a.png", 400, 300, res=100)
    up = str(tmp_path / "UP.PNG")  # not A.PNG: a.png itself where case is ignored
    shutil.copy(f, up)
    rp = rr.rtfplot(up)
    assert rp.img_type == "png"
    assert (rp.img_width, rp.img_height) == (400, 300)
    assert rp.dpi_x == pytest.approx(100, abs=1e-3)
    assert rp.dpi_y == pytest.approx(100, abs=1e-3)
    PIL = pytest.importorskip("PIL.Image")
    jpg = str(tmp_path / "p.jpg")
    PIL.new("RGB", (200, 100), "white").save(jpg, "JPEG", dpi=(72, 72))
    with open(jpg, "rb") as fh:
        raw = bytearray(fh.read())
    assert raw[2:4] == b"\xff\xe0"
    assert raw[6:10] == b"JFIF"
    raw[13] = 2                      # dots per centimetre
    raw[14:16] = b"\x00\x76"         # 118
    raw[16:18] = b"\x00\x78"         # 120
    jpg2 = str(tmp_path / "q.JPG")
    with open(jpg2, "wb") as fh:
        fh.write(raw)
    rj = rr.rtfplot(jpg2)
    assert rj.img_type == "jpeg"
    assert (rj.img_width, rj.img_height) == (200, 100)
    assert (rj.dpi_x, rj.dpi_y) == pytest.approx((118 * 2.54, 120 * 2.54))
    raw[13] = 1
    raw[14:16] = b"\x00\x60"         # 96
    raw[16:18] = b"\x00\x48"         # 72
    jpg3 = str(tmp_path / "r.jpeg")
    with open(jpg3, "wb") as fh:
        fh.write(raw)
    r3 = rr.rtfplot(jpg3)
    assert r3.img_type == "jpeg"
    assert (r3.dpi_x, r3.dpi_y) == pytest.approx((96, 72))


# FT-AS3034 [FR-AS203] (covered row: the drawing function and the rendered
# sizes added here)
def test_ft_as3034_plot_object_default_size():
    _mpl()
    rp = rr.rtfplot(_draw)
    assert (rp.img_width, rp.img_height) == (1950, 1350)
    assert (rp.dpi_x, rp.dpi_y) == (300, 300)
    assert "\\picwgoal9360\\pichgoal6480" in rr.rtf_figures(
        rr.rtf_document(), rp).generate_rtfreport()
    rp2 = rr.rtfplot(_draw, width_twips=4680, height_twips=3240)
    assert "\\picwgoal4680\\pichgoal3240" in rr.rtf_figures(
        rr.rtf_document(), rp2).generate_rtfreport()
    rp3 = rr.rtfplot(_draw, render_width=3, render_height=2)
    assert (rp3.img_width, rp3.img_height) == (900, 600)
    assert "\\picwgoal4320\\pichgoal2880" in rr.rtf_figures(
        rr.rtf_document(), rp3).generate_rtfreport()


# FT-AS3036 [FR-AS210] (covered row: the "; got ..." endings added here)
def test_ft_as3036_not_one_path_or_plot_object():
    msg = "A figure is one file path, or one plot object."
    for bad in (["a.png", "b.png"], []):
        with pytest.raises((TypeError, ValueError), match=re.escape(msg)):
            rr.rtfplot(bad)
    with pytest.raises((TypeError, ValueError), match=re.escape(
            "A figure is one file path, or one plot object; got None.")):
        rr.rtfplot(None)


# ---- the document ---------------------------------------------------------------


def _tb():
    return pd.DataFrame({"A": ["1", "2"], "B": ["x", "y"]})


def _out(doc):
    return doc.generate_rtfreport()


def _shapes(txt):
    return txt.count("shpinst")


def _headers(txt):
    """Each ``{\\header ...}`` group of the text, braces balanced."""
    out = []
    for m in re.finditer(r"\{\\header", txt):
        depth, i = 0, m.start()
        while True:
            c = txt[i]
            if c == "\\":
                i += 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        out.append(txt[m.start():i + 1])
    return out


# FT-DC3000 [FR-DC101] (covered row: the empty document and the written font,
# page and colour table added; R's object names are R's)
def test_ft_dc3000_default_document():
    doc = rr.rtf_document()
    assert doc._pages == [] and doc._sections == []
    txt = _out(rr.rtf_tables(doc, _tb()))
    assert "{\\f0\\fnil\\fcharset0 Courier New;}" in txt
    assert "\\paperw15840\\paperh12240\\landscape" in txt
    assert "{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;}" in txt


# FT-DC3001 [FR-DC105]
def test_ft_dc3001_declared_colours_come_first():
    tbl = rr.rtftable(_tb(), col_spec=[{"col": 1, "color": "#FF0000"},
                                       {"col": 0, "color": "#1F4E79"}])
    hdr = rr.rtf_header(rows=[{"l": "H"}], border=rr.rtf_border(
        bottom=rr.rtf_border_line("single", 15, color="#00AA00")))
    doc = rr.rtf_tables(rr.rtf_section(rr.rtf_document(color_table=["#000000", "#1F4E79"]),
                                       page=1, header=hdr), tbl)
    txt = _out(doc)
    pal = re.search(r"\{\\colortbl[^}]*\}", txt).group(0)
    assert pal == ("{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;"
                   "\\red31\\green78\\blue121;\\red0\\green170\\blue0;\\red255\\green0\\blue0;}")
    assert "\\cf3 1\\cf1 \\cell" in txt
    assert "\\cf5 x\\cf1 \\cell" in txt
    assert "\\brdrcf4" in txt


# FT-DC3002 [FR-DC106]
def test_ft_dc3002_page_from_options_rtf_page_and_a_partial_dict():
    txt = _out(rr.rtf_tables(rr.rtf_document(), _tb()))
    assert ("\\paperw15840\\paperh12240\\landscape\\margl1080\\margr1080\\margt1080\\margb1080"
            in txt)
    rr.rtfreporter_options(**{"page.margin_left_in": 1, "page.paper_size": "a4"})
    txt = _out(rr.rtf_tables(rr.rtf_document(), _tb()))
    assert "\\paperw16838\\paperh11905\\landscape\\margl1440\\margr1080" in txt
    rr.rtfreporter_reset_defaults()
    txt = _out(rr.rtf_tables(rr.rtf_document(page=rr.rtf_page(paper_size="A4")), _tb()))
    assert "\\paperw16838\\paperh11905\\landscape\\margl1080" in txt
    part = rr.rtf_document(page={"orientation": "portrait"})
    txt = _out(rr.rtf_tables(part, _tb()))
    assert "\\paperw12240\\paperh15840" in txt
    assert "\\landscape" not in txt
    assert "\\margl1080\\margr1080\\margt1080\\margb1080" in txt


# FT-DC3003 [FR-DC109]
def test_ft_dc3003_watermark_object_string_and_none():
    def render(**kw):
        return _out(rr.rtf_tables(rr.rtf_document(**kw), _tb()))

    one = render(watermark=rr.rtf_watermark("DRAFT"))
    assert _shapes(one) == 1
    assert "{\\sn gtextUNICODE}{\\sv DRAFT}" in one
    assert render(watermark="DRAFT") == one
    assert _shapes(render(watermark=None)) == 0
    assert _shapes(render(watermark="")) == 0
    assert _shapes(render()) == 0


# FT-DC3004 [FR-DC111] (covered row: the four tokens on one line added; the
# program found by Rscript is R's)
def test_ft_dc3004_program_tokens(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def mk(**kw):
        doc = rr.rtf_section(rr.rtf_document(**kw), page=1, footer=rr.rtf_footer([
            {"l": "P=<{PROGRAM}> N=<{PROGRAM_NAME}> D=<{PROGRAM_DIR}> F=<{PROGRAM_FULL}>"}]))
        return _out(rr.rtf_tables(doc, _tb()))

    txt = mk(program="programs/t_dm.py")
    assert "P=<programs/t_dm.py> N=<t_dm.py> D=<programs> F=<" in txt
    full = os.path.join(os.path.realpath(os.getcwd()), "programs", "t_dm.py")
    assert f"F=<{full.replace(chr(92), chr(92) * 2)}>" in txt
    rr.rtfreporter_options(program="opt.py")
    assert "P=<opt.py> N=<opt.py>" in mk()


# FT-DC3005 [FR-DC132] (covered row: a watermark object, the kept one and the
# string form added; R's NA is "" here, as in the covered test)
def test_ft_dc3005_rtf_config_watermark():
    base = rr.rtf_tables(rr.rtf_document(), _tb())
    withx = rr.rtf_config(base, watermark=rr.rtf_watermark("XMARK"))
    txt = _out(withx)
    assert _shapes(txt) == 1
    assert "{\\sn gtextUNICODE}{\\sv XMARK}" in txt
    kept = rr.rtf_config(withx)
    assert kept.watermark == withx.watermark
    assert "{\\sn gtextUNICODE}{\\sv XMARK}" in _out(kept)
    viastr = rr.rtf_config(base, watermark="YMARK")
    assert viastr.watermark == rr.rtf_watermark("YMARK")
    assert "{\\sn gtextUNICODE}{\\sv YMARK}" in _out(viastr)
    cleared = rr.rtf_config(withx, watermark="")
    assert _shapes(_out(cleared)) == 0


# FT-DC3006 [FR-DC133]
def test_ft_dc3006_rtf_config_leaves_font_lang():
    doc = rr.rtf_document(font_lang={"east_asian": "ja"})
    kept = rr.rtf_config(doc)
    assert kept.font_lang == {"east_asian": "ja"}
    assert "\\deflangfe1041" in _out(rr.rtf_tables(kept, _tb()))
    none = rr.rtf_config(doc, font_lang=None)
    assert none.font_lang is None
    assert "\\deflangfe" not in _out(rr.rtf_tables(none, _tb()))
    replaced = rr.rtf_config(doc, font_lang={"east_asian": "ko"})
    assert replaced.font_lang == {"east_asian": "ko"}
    txt = _out(rr.rtf_tables(replaced, _tb()))
    assert "\\deflangfe1042" in txt and "\\deflangfe1041" not in txt


# FT-DC3007 [FR-DC137]
def test_ft_dc3007_rtf_config_font_lang_messages_are_rtf_documents():
    doc = rr.rtf_document()
    for bad in ({"east_asian": "zz"}, {"bad": "ja"}, "ja"):
        with pytest.raises(ValueError) as e0:
            rr.rtf_document(font_lang=bad)
        assert "font_lang" in str(e0.value)
        with pytest.raises(ValueError) as e1:
            rr.rtf_config(doc, font_lang=bad)
        assert str(e1.value) == str(e0.value)
    with pytest.raises(ValueError) as e:
        rr.rtf_config(doc, font_lang={"east_asian": "zz"})
    assert str(e.value) == ('`font_lang`: unknown language(s) "zz"; use ja, zh-Hans, '
                            'zh-Hant, ko, ar, he, en.')
    with pytest.raises(ValueError) as e:
        rr.rtf_config(doc, font_lang={"bad": "ja"})
    assert str(e.value) == ("`font_lang`: names must be distinct slots among latin, "
                            "east_asian, complex.")


# ---- sections -------------------------------------------------------------------


def _three():
    return rr.rtf_tables(rr.rtf_document(), [pd.DataFrame({"T1": ["one"]}),
                                             pd.DataFrame({"T2": ["two"]}),
                                             pd.DataFrame({"T3": ["three"]})])


# FT-DC3008 [FR-DC163]
def test_ft_dc3008_section_at_page_2():
    doc = rr.rtf_section(_three(), page=1, header=rr.rtf_header(rows=[{"l": "HDRONE"}]))
    doc = rr.rtf_section(doc, page=2, header=rr.rtf_header(rows=[{"l": "HDRTWO"}]))
    assert [s["from_page"] for s in doc._sections] == [1, 2]
    txt = _out(doc)
    assert txt.count("HDRONE") == 1 and txt.count("HDRTWO") == 1
    assert txt.index("HDRONE") < txt.index("one") < txt.index("HDRTWO")
    assert txt.index("HDRTWO") < txt.index("two") < txt.index("three")
    assert txt.replace("\r\n", "\n").count("\n\\sectd\n") == 2


# FT-DC3009 [FR-DC168] (secinfo is keyword arguments here)
def test_ft_dc3009_a_section_holds_its_header_footer_and_watermark():
    h = rr.rtf_header(rows=[{"l": "HH"}])
    f = rr.rtf_footer(rows=[{"l": "FF"}])
    doc = rr.rtf_tables(rr.rtf_document(), [pd.DataFrame({"A": ["a"]}),
                                            pd.DataFrame({"A": ["b"]})])
    d1 = rr.rtf_section(doc, page=1, header=h, footer=f, watermark="WM1")
    assert len(d1._sections) == 1
    s = d1._sections[0]
    assert s["from_page"] == 1
    assert s["header"] == h and s["footer"] == f
    assert s["watermark"].text == "WM1"
    assert "{\\sn gtextUNICODE}{\\sv WM1}" in _out(d1)
    h2 = rr.rtf_header(rows=[{"l": "H2"}])
    d2 = rr.rtf_section(doc, page=[1, 2], header=[h, h2], footer=[f, None])
    assert [s["from_page"] for s in d2._sections] == [1, 2]
    assert d2._sections[0]["header"] == h and d2._sections[1]["header"] == h2
    assert d2._sections[0]["footer"] == f and d2._sections[1]["footer"] is None


# FT-DC3010 [FR-DC169]
def test_ft_dc3010_a_section_watermark_is_in_that_section_only():
    two = [pd.DataFrame({"A": ["a1"]}), pd.DataFrame({"A": ["b2"]})]
    doc = rr.rtf_tables(rr.rtf_document(), two)
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header(rows=[{"l": "S1"}]))
    doc = rr.rtf_section(doc, page=2, header=rr.rtf_header(rows=[{"l": "S2"}]),
                         watermark="SECTION")
    txt = _out(doc)
    hdr = _headers(txt)
    assert len(hdr) == 2
    assert "shpinst" not in hdr[0]
    assert "{\\sn gtextUNICODE}{\\sv SECTION}" in hdr[1]
    assert _shapes(txt) == 1
    doc2 = rr.rtf_tables(rr.rtf_document(watermark="DOCWM"), two)
    doc2 = rr.rtf_section(doc2, page=1, header=rr.rtf_header(rows=[{"l": "S1"}]),
                          watermark=None)
    doc2 = rr.rtf_section(doc2, page=2, header=rr.rtf_header(rows=[{"l": "S2"}]),
                          watermark=rr.rtf_watermark("OBJWM"))
    hdr2 = _headers(_out(doc2))
    assert len(hdr2) == 2
    assert "shpinst" not in hdr2[0]
    assert "{\\sn gtextUNICODE}{\\sv OBJWM}" in hdr2[1]
    assert "DOCWM" not in "".join(hdr2)


# FT-DC3011 [FR-DC170]
def test_ft_dc3011_a_string_band_goes_on_every_page_named():
    doc = rr.rtf_tables(rr.rtf_document(), [pd.DataFrame({"A": [v]}) for v in "abc"])
    d = rr.rtf_section(doc, page=[1, 3], header="HSTR")
    assert [s["from_page"] for s in d._sections] == [1, 3]
    assert [s["header"] for s in d._sections] == ["HSTR", "HSTR"]
    dfoot = rr.rtf_section(doc, page=[1, 3], footer="FSTR")
    assert [s["footer"] for s in dfoot._sections] == ["FSTR", "FSTR"]
    assert _out(dfoot).count("FSTR") == 2
    assert _out(d).count("HSTR") == 2
    h = rr.rtf_header(rows=[{"l": "HO"}])
    f = rr.rtf_footer(rows=[{"l": "FO"}])
    d2 = rr.rtf_section(doc, page=1, header=h, footer=f)
    assert d2._sections[0]["header"] is h and d2._sections[0]["footer"] is f
    rows = [{"l": "R1"}, {"r": "R2"}]
    d3 = rr.rtf_section(doc, page=1, header=rows)
    assert d3._sections[0]["header"] == rows


def _rows(txt):
    return re.findall(r"\\trowd.*?\\row(?![A-Za-z])", txt, flags=re.S)


def _sides(row):
    """The border sides of each cell of a row, as letters (t, b, l, r)."""
    if isinstance(row, list):
        assert len(row) == 1
        row = row[0]
    defs = re.findall(r"(?:\\(?:cl|brdr)[A-Za-z0-9]*)*\\cellx[0-9]+", row)
    return ["".join(c for c, k in (("t", "\\clbrdrt"), ("b", "\\clbrdrb"), ("l", "\\clbrdrl"),
                                   ("r", "\\clbrdrr")) if k in m) for m in defs]


def _cellx(row):
    return [int(v) for v in re.findall(r"\\cellx([0-9]+)", row)]


def _rows_with(txt, text):
    return [r for r in _rows(txt) if text in r]


def _line(txt, key):
    return [ln for ln in txt.replace("\r\n", "\n").split("\n") if key in ln]


# FT-DC3013 [FR-DC175] (covered row: the message for a band that is no band)
def test_ft_dc3013_a_band_that_is_no_band_stops():
    doc = rr.rtf_tables(rr.rtf_document(), _tb())
    with pytest.raises(TypeError, match=re.escape(
            "`header` must be an rtf_header() or None, not a int.")):
        rr.rtf_section(doc, page=1, header=1)
    with pytest.raises(TypeError, match=re.escape(
            "`footer` must be an rtf_footer() or None, not a int.")):
        rr.rtf_section(doc, page=1, footer=1)


# FT-DC3014 [FR-DC184] (covered row: the named group after a table and the
# unnamed first group added; Python names the class RtfTable)
def test_ft_dc3014_combine_sections_names_the_bad_argument():
    t1 = rr.rtftable(_tb())
    for args, who in ((({"A": [1, 2]},), "'A'"), ((t1, {"B": [1]}), "'B'"),
                      (({"B": [t1]}, [1]), "#2"), (([1, 2],), "#1")):
        with pytest.raises(TypeError, match=re.escape(
                f"`combine_sections()` argument {who} must contain only RtfTable objects.")):
            rr.combine_sections(*args)


# FT-DC3015 [FR-DC220]
def test_ft_dc3015_each_section_holds_its_own_watermark():
    doc = rr.rtf_tables(rr.rtf_document(watermark="DOCMARK"),
                        [pd.DataFrame({"A": ["a1"]}), pd.DataFrame({"A": ["b2"]})])
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header(rows=[{"l": "S1"}]))
    doc = rr.rtf_section(doc, page=2, header=rr.rtf_header(rows=[{"l": "S2"}]),
                         watermark="SECMARK")
    txt = _out(doc)
    hdr = _headers(txt)
    assert len(hdr) == 2
    assert hdr[0].count("shpinst") == 1
    assert "{\\sv DOCMARK}" in hdr[0] and "SECMARK" not in hdr[0]
    assert hdr[1].count("shpinst") == 1
    assert "{\\sv SECMARK}" in hdr[1] and "DOCMARK" not in hdr[1]
    for h in hdr:
        assert "shpfblwtxt1" in h
        assert "fBehindDocument" in h
    assert txt.count("{\\header") == 2
    assert _shapes(txt) == 2


# FT-DC3016 [FR-DC221] (R's NA has no Python case)
def test_ft_dc3016_an_empty_watermark_writes_no_shape():
    assert rr.rtf_watermark("").text == ""
    assert "{\\sn gtextUNICODE}{\\sv W}" in _out(
        rr.rtf_tables(rr.rtf_document(watermark=rr.rtf_watermark("W")), _tb()))
    assert "shpinst" not in _out(
        rr.rtf_tables(rr.rtf_document(watermark=rr.rtf_watermark("")), _tb()))
    assert "shpinst" not in _out(rr.rtf_tables(
        rr.rtf_config(rr.rtf_document(), watermark=rr.rtf_watermark("")), _tb()))
    req = '`text` is required; give the word to draw, e.g. "DRAFT".'
    with pytest.raises(ValueError, match=re.escape(req)):
        rr.rtf_watermark([])
    with pytest.raises(ValueError, match=re.escape(req)):
        rr.rtf_watermark(None)


# FT-DC3017 [FR-DC223 FR-DC231 FR-DC229] (covered row: the box, the document
# font and the per-slot font added here)
def test_ft_dc3017_watermark_size_box_and_font():
    def shape(wm, **doc_args):
        return _out(rr.rtf_tables(rr.rtf_document(watermark=wm, **doc_args), _tb()))

    def box(txt):
        v = [int(x) for x in re.search(
            r"\\shpleft(-?[0-9]+)\\shptop(-?[0-9]+)\\shpright(-?[0-9]+)\\shpbottom(-?[0-9]+)",
            txt).groups()]
        return v[2] - v[0], v[3] - v[1]

    d = shape(rr.rtf_watermark("X"))
    assert "{\\sn gtextSize}{\\sv 1440}" in d
    assert box(d) == (8640, 2880)
    small = shape(rr.rtf_watermark("X", font_size_half_points=100, width_in=3, height_in=1))
    assert "{\\sn gtextSize}{\\sv 1000}" in small
    assert box(small) == (4320, 1440)
    arial = shape(rr.rtf_watermark("X"), font_table=[{"name": "Arial"}])
    assert "{\\sn gtextFont}{\\sv Arial}" in arial
    own = shape(rr.rtf_watermark("X", font="Verdana"), font_table=[{"name": "Arial"}])
    assert "{\\sn gtextFont}{\\sv Verdana}" in own
    slots = {"latin": "Verdana", "east_asian": "MS Mincho"}
    assert "{\\sn gtextFont}{\\sv Verdana}" in shape(rr.rtf_watermark("X", font=slots))
    ja = shape(rr.rtf_watermark("日本", font=slots))
    assert "{\\sn gtextFont}{\\sv MS Mincho}" in ja
    assert "Verdana" not in ja


# ---- titles and footnotes -------------------------------------------------------


# FT-DC3018 [FR-DC189]
def test_ft_dc3018_a_title_rows_own_border_in_the_table_form():
    doc = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(title_format="table")), _tb())
    doc = rr.rtf_titles(doc, [[{"text": "TBORDER", "border": rr.rtf_border(bottom=True)},
                               "TPLAIN"]])
    txt = _out(doc)
    with_b = _rows_with(txt, "TBORDER")
    assert len(with_b) == 1
    assert _sides(with_b) == ["b"]
    assert "\\clbrdrb\\brdrs\\brdrw15" in with_b[0]
    assert _sides(_rows_with(txt, "TPLAIN")) == [""]


# FT-DC3019 [FR-DC192] (covered row: R's exact lines added here)
def test_ft_dc3019_title_size_over_the_document_style():
    base = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(font_size_half_points=30)), _tb())
    assert _line(_out(rr.rtf_titles(base, "TitleX", font_size_half_points=20)), "TitleX") == [
        "\\pard\\qc\\li0\\ri0\\fs20 \\b TitleX\\b0 \\par"]
    inh = _out(rr.rtf_titles(base, "TitleX"))
    assert _line(inh, "TitleX") == ["\\pard\\qc\\li0\\ri0 \\b TitleX\\b0 \\par"]
    assert "\\widowctrl\\fs30" in inh


# FT-DC3020 [FR-DC194]
def test_ft_dc3020_title_markup():
    base = rr.rtf_tables(rr.rtf_document(), _tb())
    s = "MK x^{2} y>=1"

    def line(doc):
        return _line(_out(doc), "MK")

    assert line(rr.rtf_titles(base, s, markup="script")) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x{\\super 2} y>=1\\b0 \\par"]
    assert line(rr.rtf_titles(base, s, markup="relational")) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x^\\{2\\} y\\u8805?1\\b0 \\par"]
    assert line(rr.rtf_titles(base, s, markup="all")) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x{\\super 2} y\\u8805?1\\b0 \\par"]
    assert line(rr.rtf_titles(base, s, markup="none")) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x^\\{2\\} y>=1\\b0 \\par"]
    none_doc = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(markup="none")), _tb())
    assert line(rr.rtf_titles(none_doc, s)) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x^\\{2\\} y>=1\\b0 \\par"]
    assert line(rr.rtf_titles(base, s)) == [
        "\\pard\\qc\\li0\\ri0 \\b MK x{\\super 2} y>=1\\b0 \\par"]


# FT-DC3021 [FR-DC196] (covered row: the per-slot font and None added here)
def test_ft_dc3021_title_font():
    base = rr.rtf_tables(rr.rtf_document(), _tb())
    txt = _out(rr.rtf_titles(base, "TitleF", font="Arial"))
    assert ("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}{\\f1\\fnil\\fcharset0 Arial;}}"
            in txt)
    assert "\\pard\\qc\\li0\\ri0\\f1 \\b TitleF\\b0 \\par" in _line(txt, "TitleF")
    slots = _out(rr.rtf_titles(base, "TitleF", font={"latin": "Aaa", "east_asian": "Bbb"}))
    assert "{\\f1\\fnil\\fcharset0 Aaa;}{\\f2\\fnil\\fcharset0 Bbb;}}" in slots
    assert "\\dbch\\af2\\loch\\f1 \\b TitleF" in slots
    none = _out(rr.rtf_titles(base, "TitleF"))
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}}" in none
    assert "\\f1" not in none


# FT-DC3022 [FR-DC207 FR-DC363]
def test_ft_dc3022_footnote_block_border_sides():
    rows = [{"l": "a1", "c": "b1", "r": "c1"}, {"l": "a2", "c": "b2", "r": "c2"},
            {"l": "a3", "c": "b3", "r": "c3"}]

    def doc(border, rws=rows):
        return _out(rr.rtf_footnotes(rr.rtf_tables(rr.rtf_document(), _tb()), [rws],
                                     border=border))

    def sides(txt, key):
        return _sides(_rows_with(txt, key))

    t1 = doc(rr.rtf_border(left=True, right=True, inside_h=True, inside_v=True))
    assert sides(t1, "a1") == ["blr"] * 3
    assert sides(t1, "a2") == ["blr"] * 3
    assert sides(t1, "a3") == ["lr"] * 3
    t2 = doc(rr.rtf_border(left=True, right=True))
    for k in ("a1", "a2", "a3"):
        assert sides(t2, k) == ["l", "", "r"]
    t3 = doc(rr.rtf_border(inside_v=True))
    for k in ("a1", "a2", "a3"):
        assert sides(t3, k) == ["r", "lr", "l"]
    t4 = doc(rr.rtf_border(inside_h=True))
    assert sides(t4, "a1") == ["b"] * 3
    assert sides(t4, "a2") == ["b"] * 3
    assert sides(t4, "a3") == [""] * 3
    t5 = doc(rr.rtf_border(top=True))
    assert sides(t5, "a1") == ["t"] * 3
    assert sides(t5, "a2") == [""] * 3
    mixed = list(rows)
    mixed[1] = {"columns": {"l": "a2", "c": "b2", "r": "c2"},
                "border": rr.rtf_border(left="none", inside_v="dot")}
    t6 = doc(rr.rtf_border(left=True, right=True, inside_h=True), mixed)
    assert sides(t6, "a1") == ["bl", "b", "br"]
    assert sides(t6, "a2") == ["br", "blr", "blr"]
    r2 = _rows_with(t6, "a2")[0]
    assert "\\clbrdrr\\brdrdot" in r2
    assert "\\clbrdrl\\brdrs" not in r2.split("\\cellx")[0]


# FT-DC3023 [FR-DC208] (covered row: the inherited height and size added here)
def test_ft_dc3023_footnote_row_height():
    base = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(font_size_half_points=20)), _tb())

    def row_of(**kw):
        return _rows_with(_out(rr.rtf_footnotes(base, [["FootX"]], **kw)), "FootX")[0]

    both = row_of(font_size_half_points=14, row_height_twips=300)
    assert "\\trrh300" in both and "\\fs14 FootX" in both
    size_only = row_of(font_size_half_points=14)
    assert "\\trrh180" in size_only and "\\fs14 FootX" in size_only
    inherit = row_of()
    assert "\\fs" not in inherit
    assert "\\trrh250" in inherit
    assert "\\widowctrl\\fs20" in _out(base)


# FT-DC3024 [FR-DC210]
def test_ft_dc3024_footnote_markup_alone():
    doc = rr.rtf_tables(rr.rtf_document(), _tb(), titles=[["Ttl x^{2}"]])
    txt = _out(rr.rtf_footnotes(doc, [["Fn x^{2}"]], markup="none"))
    assert "Fn x^\\{2\\}\\cell" in txt
    assert "Fn x{\\super" not in txt
    assert "Ttl x{\\super 2}" in txt
    doc2 = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(markup="none")), _tb(),
                         titles=[["Ttl x^{2}"]])
    txt2 = _out(rr.rtf_footnotes(doc2, [["Fn x^{2}"]], markup="script"))
    assert "Fn x{\\super 2}\\cell" in txt2
    assert "Ttl x^\\{2\\}" in txt2


# ---- rtf_header_source (Python source; R writes R source) -------------------------


# FT-DC3025 [FR-DC234]
def test_ft_dc3025_header_source_of_a_page_list_is_the_first_pages():
    tab1 = rr.rtftable(pd.DataFrame({"A": ["x"], "B": ["y"]}), col_header=["First A", "First B"])
    tab2 = rr.rtftable(pd.DataFrame({"A": ["x"], "B": ["y"]}),
                       col_header=["Second A", "Second B"])
    from_list = rr.rtf_header_source([tab1, tab2])
    assert from_list == rr.rtf_header_source(tab1)
    assert "First A" in from_list and "Second" not in from_list
    assert (rr.rtf_header_source([tab1, tab2], snippet=False)
            == rr.rtf_header_source(tab1, snippet=False))


# FT-DC3026 [FR-DC237 FR-DC239]
def test_ft_dc3026_header_source_levels_and_snippet():
    from rtfreporter.borders import TableBorder

    df5 = pd.DataFrame({"Item": ["x"], "A_N": [1], "A_M": [2.5], "B_N": [3], "B_M": [4.5]})
    hdr = rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell((1, 4), "Treatment", border=rr.rtf_border(bottom=True))],
        ["Item", "N", "Mean", "N", "Mean"])
    tbl = rr.rtftable(df5, col_header=hdr, border=TableBorder(
        header=rr.rtf_border(bottom=True), spanning=rr.rtf_border(bottom=True)))
    ex = rr.rtf_header_source(tbl, level="explicit", snippet=False)
    de = rr.rtf_header_source(tbl, level="default", snippet=False)
    al = rr.rtf_header_source(tbl, level="all", snippet=False)
    w = 'rtf_border(bottom=rtf_border_line("single", 15))'
    assert "rtf_border(bottom=True)" in ex and w not in ex
    assert w in de and "align=" in de and "bold=False" not in de
    assert w in al and "bold=False" in al
    assert ex.startswith("rtf_col_header(")
    assert "set_col_header(" not in ex and "style_zone" not in ex
    sn = rr.rtf_header_source(tbl)
    # (Python statements on a table named tbl: r-differences.md)
    assert sn.startswith("tbl = set_col_header(")
    assert "align=[" in rr.rtf_header_source(tbl, level="default")
    assert ("style_zone(tbl, header=rtf_border(bottom=True), spanning=rtf_border(bottom=True))"
            in sn)


# FT-DC3027 [FR-DC240 FR-DC241]
def test_ft_dc3027_header_source_span_scaffold():
    tbl = rr.rtftable(pd.DataFrame({"Item": ["x"], "A": [1], "B": [2], "C": [3]}),
                      col_header=["Item", "A", "B", "C"])
    dflt = rr.rtf_header_source(tbl, snippet=False)
    assert dflt == rr.rtf_header_source(tbl, snippet=False, add_span_level=False)
    assert 'col_cell("Item", "")' not in dflt
    assert '""' not in dflt
    first = rr.rtf_header_source(tbl, snippet=False, add_span_level=True)
    assert '[col_cell("Item", ""), col_cell(("A", "C"), "")]' in first
    second = rr.rtf_header_source(tbl, snippet=False, add_span_level=True, stub=1)
    assert 'col_cell("A", "")' in second
    assert '[col_cell("Item", ""), col_cell(("A", "C"), "")]' not in second
    assert rr.rtf_header_source(tbl, snippet=False, add_span_level=True, stub="A") == second


# ---- tokens, replacing text, options --------------------------------------------


# FT-DC3028 [FR-DC245] (covered row: every token filled when the file is
# written added here)
def test_ft_dc3028_every_listed_token_is_filled():
    tk = rr.rtf_text_tokens()
    fill = [r["token"] for r in tk if r["when"] != "compose"]
    assert all(r["example"] for r in tk if r["token"] != "{BOOK_PAGE}")
    rr.rtfreporter_options(render_time="2026-09-25T10:05:00")
    doc = rr.rtf_section(rr.rtf_document(program="work/tfl/t_dm.py"), page=1,
                         header=rr.rtf_header(rows=[{"l": f"<{x}>"} for x in fill]))
    out = _out(rr.rtf_tables(doc, _tb()))
    for x in fill:
        esc = x.replace("{", "\\{").replace("}", "\\}")
        assert f"<{esc}>" not in out, x
    assert "<25Sep2026  10:05>" in out
    assert "<t_dm.py>" in out


# FT-DC3029 [FR-DC250]
def test_ft_dc3029_replacements_one_after_the_other(tmp_path):
    p = str(tmp_path / "t.rtf")

    def run(text, target, repl):
        with open(p, "w") as fh:
            fh.write(text + "\n")
        rr.rtf_replace_text(p, target, repl)
        with open(p) as fh:
            return fh.read().rstrip("\n")

    assert run("a", ["a", "b"], ["b", "c"]) == "c"
    assert run("a b", ["a", "b"], ["b", "c"]) == "c c"
    assert run("a b", ["b", "a"], ["c", "b"]) == "b c"
    assert run("DRAFT vX.Y", ["DRAFT", "vX.Y"], ["FINAL", "v1.0"]) == "FINAL v1.0"
    assert run("a b c a", ["a", "b"], "_") == "_ _ c _"


# FT-DC3030 [FR-DC254]
def test_ft_dc3030_replace_text_is_case_sensitive_by_default(tmp_path):
    p = str(tmp_path / "t.rtf")

    def run(text, *a, **kw):
        with open(p, "w") as fh:
            fh.write(text + "\n")
        rr.rtf_replace_text(p, *a, **kw)
        with open(p) as fh:
            return fh.read().rstrip("\n")

    assert run("Draft DRAFT draft", "draft", "X") == "Draft DRAFT X"
    assert run("Draft DRAFT draft", "draft", "X", case_insensitive=False) == "Draft DRAFT X"
    assert run("Draft DRAFT draft", "draft", "X", case_insensitive=True) == "X X X"
    assert run("A.B a.b axb", "a.b", "Z", case_insensitive=True) == "Z Z axb"


_OPTION_NAMES = [
    "page.paper_size", "page.orientation", "page.margin_top_in", "page.margin_bottom_in",
    "page.margin_left_in", "page.margin_right_in", "page.header_dist_in",
    "page.footer_dist_in", "font", "font_size_half_points", "font_lang",
    "row_height_twips", "cell_padding_left_twips", "cell_padding_right_twips",
    "cell_padding_top_twips", "cell_padding_bottom_twips", "markup", "title_format",
    "footnote_format", "title_width", "footnote_width", "figure.default_dpi",
    "rounding", "toc_style", "program", "datetime_format", "render_time", "tokens",
    "print_ascii"]


# FT-DC3031 [FR-DC263] (covered row: R's order and the unchanged rest added;
# R's png_device and ard_pipe options have no Python form)
def test_ft_dc3031_options_in_rs_order():
    base = rr.rtfreporter_options()
    assert list(base) == _OPTION_NAMES
    rr.rtfreporter_options(font="Arial", rounding="sas")
    got = rr.rtfreporter_options()
    assert list(got) == _OPTION_NAMES
    assert got["font"] == "Arial" and got["rounding"] == "sas"
    for n in _OPTION_NAMES:
        if n not in ("font", "rounding"):
            assert got[n] == base[n], n
    rr.rtfreporter_reset_defaults()
    unset = rr.rtfreporter_options()
    assert unset["font"] == "Courier New"
    assert unset["page.margin_left_in"] == 0.75


# FT-DC3032 [FR-DC264]
def test_ft_dc3032_factory_baseline():
    assert rr.rtfreporter_options() == {
        "page.paper_size": "letter", "page.orientation": "landscape",
        "page.margin_top_in": 0.75, "page.margin_bottom_in": 0.75,
        "page.margin_left_in": 0.75, "page.margin_right_in": 0.75,
        "page.header_dist_in": None, "page.footer_dist_in": None,
        "font": "Courier New", "font_size_half_points": 18, "font_lang": None,
        "row_height_twips": None, "cell_padding_left_twips": None,
        "cell_padding_right_twips": None, "cell_padding_top_twips": None,
        "cell_padding_bottom_twips": None, "markup": "script", "title_format": "text",
        "footnote_format": "table", "title_width": None, "footnote_width": None,
        "figure.default_dpi": 96, "rounding": "r", "toc_style": None, "program": None,
        "datetime_format": "%d%b%Y  %H:%M", "render_time": None, "tokens": None,
        "print_ascii": False}


# FT-DC3033 [FR-DC267] (covered row: the value is the options now in force)
def test_ft_dc3033_reset_returns_the_factory_list():
    rr.rtfreporter_options(font="Arial")
    v = rr.rtfreporter_reset_defaults()
    assert v == rr.rtfreporter_options()
    assert v["font"] == "Courier New"


# FT-DC3035 [FR-DC274] (covered row: overwrite=True and the new content added)
def test_ft_dc3035_generate_overwrites_by_default(tmp_path):
    f = str(tmp_path / "t.rtf")
    with open(f, "w") as fh:
        fh.write("OLD CONTENT\n")
    rr.generate_rtfreport(rr.rtf_tables(rr.rtf_document(), pd.DataFrame({"Newvalue": ["n"]})), f)
    with open(f) as fh:
        txt = fh.read()
    assert "OLD CONTENT" not in txt and txt.startswith("{\\rtf1")
    assert "Newvalue\\cell" in txt
    rr.generate_rtfreport(rr.rtf_tables(rr.rtf_document(), pd.DataFrame({"Third": ["n"]})), f,
                          overwrite=True)
    with open(f) as fh:
        assert "Third\\cell" in fh.read()


# FT-DC3037 [FR-DC280]
def test_ft_dc3037_program_token_with_no_program_known(monkeypatch):
    from rtfreporter import _run_tokens

    monkeypatch.setattr(_run_tokens, "_find_program", lambda: None)
    msg = ("A header, footer, title or footnote uses {PROGRAM}, {PROGRAM_FULL}, "
           "{PROGRAM_NAME} or {PROGRAM_DIR}, but no program is known.")
    how = ('Say which with rtf_document(program="path/to/prog.py"), or run the program '
           "as a script (python prog.py).")
    doc = rr.rtf_tables(rr.rtf_document(), _tb())

    def place(where, text):
        if where == "header":
            return rr.rtf_section(doc, page=1, header=rr.rtf_header({"l": text}))
        if where == "footer":
            return rr.rtf_section(doc, page=1, footer=rr.rtf_footer({"l": text}))
        if where == "title":
            return rr.rtf_titles(doc, [[text]])
        return rr.rtf_footnotes(doc, [[text]])

    for where in ("header", "footer", "title", "footnote"):
        for tok in ("{PROGRAM}", "{PROGRAM_FULL}", "{PROGRAM_NAME}", "{PROGRAM_DIR}"):
            with pytest.raises(ValueError) as e:
                _out(place(where, f"x {tok}"))
            assert str(e.value) == f"{msg}\n  {how}", (where, tok)


# FT-DC3038 [FR-DC281] (the locale part: Python's month names are English
# whatever the locale)
def test_ft_dc3038_datetime_once_per_file(monkeypatch):
    import datetime as dt

    from rtfreporter import _run_tokens

    calls = [0]

    def clock():
        calls[0] += 1
        return dt.datetime(2026, 9, 25, 10, 5, 0) + dt.timedelta(seconds=calls[0])

    monkeypatch.setattr(_run_tokens, "_resolve_render_time", clock)
    doc = rr.rtf_tables(rr.rtf_document(), [pd.DataFrame({"A": ["p1"]}),
                                            pd.DataFrame({"A": ["p2"]})],
                        titles=[["T {DATETIME} # {DATETIME:%H%M%S}"]])
    t_lines = _line(_out(doc), "\\b T ")
    assert len(t_lines) == 2 and t_lines[0] == t_lines[1]
    assert "T 25Sep2026  10:05 # 1005" in t_lines[0]
    monkeypatch.setattr(_run_tokens, "_resolve_render_time",
                        lambda: dt.datetime(2026, 9, 25, 10, 5, 0))
    rr.rtfreporter_options(datetime_format="%Y")
    doc = rr.rtf_tables(rr.rtf_document(), _tb(), titles=[["A {DATETIME} B {DATETIME:%Y-%m}"]])
    assert "A 2026 B 2026-09" in _out(doc)


# FT-DC3039 [FR-DC293]
def test_ft_dc3039_a_named_label_row_is_matched_by_name():
    tb = rr.rtftable(pd.DataFrame({"a": [1], "b": [2]}),
                     col_header=rr.rtf_col_header({"b": "B", "a": "A"}))
    assert [r.labels for r in tb.col_header] == [["A", "B"]]
    rev = rr.rtftable(pd.DataFrame({"a": [1], "b": [2], "c": [3]}),
                      col_header=rr.rtf_col_header({"c": "C", "a": "A", "b": "B"}))
    assert [r.labels for r in rev.col_header] == [["A", "B", "C"]]
    one = rr.rtftable(pd.DataFrame({"a": [1]}), col_header=rr.rtf_col_header({"a": "Only"}))
    assert [r.labels for r in one.col_header] == [["Only"]]
    assert "A\\cell\\qc\\li0\\ri0 B\\cell" in _out(rr.rtf_tables(rr.rtf_document(), tb))


# ---- rtf_style --------------------------------------------------------------------


# FT-DC3040 [FR-DC308] (Python's rtf_style() keeps the shared keys in .shared)
def test_ft_dc3040_rtf_style_holds_what_is_given():
    st = rr.rtf_style(font="Arial", font_size_half_points=20, row_height_twips=300,
                      cell_padding_left_twips=1, cell_padding_right_twips=2,
                      cell_padding_top_twips=3, cell_padding_bottom_twips=4,
                      markup="relational", color="#FF0000", title_format="table",
                      footnote_format="text", title_width=0.5, footnote_width=0.25,
                      titles={"font": "Arial", "row_height_twips": None},
                      footnotes={"markup": "relational"},
                      footer={"row_height_twips": 300, "font_size_half_points": 16})
    shared = dict(st.shared)
    # (markup is kept resolved, as the set of its kinds)
    assert shared.pop("markup") in ("relational", frozenset({"relational"}))
    assert shared == {
        "font": "Arial", "font_size_half_points": 20, "row_height_twips": 300,
        "cell_padding_left_twips": 1, "cell_padding_right_twips": 2,
        "cell_padding_top_twips": 3, "cell_padding_bottom_twips": 4,
        "color": "#FF0000", "title_format": "table", "footnote_format": "text",
        "title_width": 0.5, "footnote_width": 0.25}
    assert list(st.shared) == ["font", "font_size_half_points", "row_height_twips",
                               "cell_padding_left_twips", "cell_padding_right_twips",
                               "cell_padding_top_twips", "cell_padding_bottom_twips",
                               "markup", "color", "title_format", "footnote_format",
                               "title_width", "footnote_width"]
    assert st.titles == {"font": "Arial"}
    assert st.footnotes in ({"markup": "relational"}, {"markup": frozenset({"relational"})})
    assert st.footer == {"row_height_twips": 300, "font_size_half_points": 16}
    assert st.header == {} and st.table == {}
    none = rr.rtf_style()
    assert none.shared == {} or all(v is None for v in none.shared.values())


# FT-DC3041 [FR-DC309]
def test_ft_dc3041_shared_style_reaches_every_module():
    def mk(top):
        st = rr.rtf_style(row_height_twips=300, cell_padding_top_twips=top,
                          cell_padding_bottom_twips=20, cell_padding_left_twips=50,
                          markup="none", font="Arial", title_format="table")
        doc = rr.rtf_section(rr.rtf_document(style=st), page=1,
                             header=rr.rtf_header({"l": "H^{2}"}),
                             footer=rr.rtf_footer({"l": "F^{2}"}))
        return _out(rr.rtf_tables(doc, _tb(), titles=[["T^{2}"]], footnotes=[["N^{2}"]]))

    txt = mk(0)
    rows = _rows(txt)
    assert len(rows) == 7
    assert all("\\trrh300" in r for r in rows)
    assert all("\\clpadb20\\clpadfb3" in r for r in rows)
    assert all("\\li50" in r for r in rows)
    assert "\\clpadl" not in txt
    for k in ("H^\\{2\\}", "F^\\{2\\}", "T^\\{2\\}", "N^\\{2\\}"):
        row = _rows_with(txt, k)
        assert len(row) == 1
        assert "\\f1 " in row[0], k
    assert "{\\f1\\fnil\\fcharset0 Arial;}" in txt
    assert all("\\clpadl30\\clpadfl3" in r for r in _rows(mk(30)))
    fs = _out(rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(font_size_half_points=24)), _tb()))
    assert "\\widowctrl\\fs24" in fs
    mk_txt = pd.DataFrame({"A": ["1"], "B": ["y_{ab}"]})
    for m in ("script", "all"):
        out = _out(rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(markup=m)), mk_txt))
        assert "y{\\sub ab}\\cell" in out, m
    for m in ("relational", "none"):
        out = _out(rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(markup=m)), mk_txt))
        assert "y_\\{ab\\}\\cell" in out and "\\sub" not in out, m


# FT-DC3042 [FR-DC312]
def test_ft_dc3042_table_style_reaches_every_content_table():
    t1 = rr.rtftable(_tb(), blank_rows=[0])
    doc = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(table={
        "font": "Arial", "row_height_twips": 300, "blank_row_height_twips": 100,
        "cell_padding_right_twips": 5, "cell_padding_top_twips": 6,
        "cell_padding_bottom_twips": 7, "row_height_exact": True})), [t1, t1])
    txt = _out(doc)
    rows = _rows(txt)
    assert len(rows) == 8
    blank = ["trrh-100" in r for r in rows]
    assert sum(blank) == 2
    body = [r for r, b in zip(rows, blank, strict=True) if not b]
    assert all("\\trrh-300" in r for r in body)
    assert all("\\clpadl6\\clpadfl3\\clpadb7\\clpadfb3" in r for r in body)
    assert all("\\ri5\\f1 " in r for r in body)
    assert "{\\f1\\fnil\\fcharset0 Arial;}" in txt
    doc2 = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(table={
        "font_size_half_points": 26, "cell_valign": "center", "table_align": "center",
        "header_row_height_twips": 400, "cell_padding_left_twips": 40, "markup": "none"})),
        pd.DataFrame({"A": ["1"], "B": ["y_{ab}"]}))
    rows2 = _rows(_out(doc2))
    assert len(rows2) == 2
    assert "\\trrh400" in rows2[0] and "\\trrh400" not in rows2[1]
    assert all("\\trqc" in r for r in rows2)
    assert all("\\clvertalc" in r for r in rows2)
    assert all("\\li40\\ri0\\fs26 " in r for r in rows2)
    assert "y_\\{ab\\}\\cell" in rows2[1]


# FT-DC3043 [FR-DC313]
def test_ft_dc3043_titles_and_footnotes_style():
    doc = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(
        title_format="table",
        titles={"font": "Arial", "row_height_twips": 300, "align": "left", "markup": "none",
                "border": rr.rtf_border(bottom=True)},
        footnotes={"font": "Verdana", "row_height_twips": 310, "align": "right",
                   "markup": "none", "border": rr.rtf_border(top=True)})),
        _tb(), titles=[["T^{2}"]], footnotes=[["N^{2}"]])
    txt = _out(doc)
    ti = _rows_with(txt, "T^\\{2\\}")
    fn = _rows_with(txt, "N^\\{2\\}")
    assert len(ti) == 1 and len(fn) == 1
    assert "\\trrh300" in ti[0]
    assert "\\ql\\li0\\ri0\\f1 \\b T^\\{2\\}" in ti[0]
    assert _sides(ti) == ["b"]
    assert "\\trrh310" in fn[0]
    assert "\\qr\\li0\\ri0\\f2 N^\\{2\\}" in fn[0]
    assert _sides(fn) == ["t"]
    assert "{\\f1\\fnil\\fcharset0 Arial;}{\\f2\\fnil\\fcharset0 Verdana;}" in txt
    sz = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(
        title_format="table", titles={"font_size_half_points": 22},
        footnotes={"font_size_half_points": 26})), _tb(), titles=[["TT"]], footnotes=[["NN"]])
    out = _out(sz)
    assert "\\fs22 \\b TT" in out
    assert "\\fs26 NN\\cell" in out


# FT-DC3044 [FR-DC314]
def test_ft_dc3044_header_and_footer_style_reach_every_section():
    doc = rr.rtf_document(style=rr.rtf_style(
        header={"font": "Arial", "row_height_twips": 300, "markup": "none",
                "cell_padding_right_twips": 5, "cell_padding_top_twips": 6,
                "cell_padding_bottom_twips": 7, "border": rr.rtf_border(bottom=True),
                "color": "#FF0000"},
        footer={"font": "Verdana", "row_height_twips": 310, "markup": "none",
                "cell_padding_right_twips": 8, "cell_padding_top_twips": 9,
                "cell_padding_bottom_twips": 11}))
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header({"l": "H1^{2}"}),
                         footer=rr.rtf_footer({"l": "F1^{2}"}))
    doc = rr.rtf_section(doc, page=2, header={"l": "H2^{2}"},
                         footer=rr.rtf_footer({"l": "F2^{2}"}))
    txt = _out(rr.rtf_tables(doc, [_tb(), _tb()]))
    for k in ("H1", "H2"):
        row = _rows_with(txt, k + "^")
        assert len(row) == 1, k
        r = row[0]
        assert "\\trrh300" in r
        assert "\\clpadl6\\clpadfl3\\clpadb7\\clpadfb3" in r
        assert "\\ri5\\f1 \\cf3 " in r
        assert k + "^\\{2\\}\\cf1 \\cell" in r
        assert _sides(row) == ["b"]
    for k in ("F1", "F2"):
        row = _rows_with(txt, k + "^")
        assert len(row) == 1, k
        r = row[0]
        assert "\\trrh310" in r
        assert "\\clpadl9\\clpadfl3\\clpadb11\\clpadfb3" in r
        assert "\\ri8\\f2 " in r
        assert k + "^\\{2\\}\\cell" in r
    sz = rr.rtf_section(rr.rtf_document(style=rr.rtf_style(
        header={"font_size_half_points": 22}, footer={"font_size_half_points": 26})),
        page=1, header=rr.rtf_header({"l": "HH"}), footer=rr.rtf_footer({"l": "FF"}))
    out = _out(rr.rtf_tables(sz, _tb()))
    assert "\\fs22 HH\\cell" in out
    assert "\\fs26 FF\\cell" in out


# FT-DC3045 [FR-DC328]
def test_ft_dc3045_band_row_height_wins_over_its_size():
    def doc(**kw):
        d = rr.rtf_section(rr.rtf_document(style=rr.rtf_style(font_size_half_points=20)),
                           page=1, header=rr.rtf_header({"l": "H"}, **kw),
                           footer=rr.rtf_footer({"l": "F"}, **kw))
        return _out(rr.rtf_tables(d, _tb()))

    txt = doc(font_size_half_points=24, row_height_twips=500)
    assert ("{\\header \\f0\\fs20\\trowd\\trrh500\\cellx13680\\ql\\li0\\ri0\\fs24 H\\cell\\row}"
            in txt)
    assert "\\trrh500" in _rows_with(txt, "F\\cell")[0]
    assert "\\fs24 F\\cell" in txt
    inh = doc()
    assert "{\\header \\f0\\fs20\\trowd\\trrh250\\cellx13680\\ql\\li0\\ri0 H\\cell\\row}" in inh
    assert "{\\footer \\f0\\fs20\\trowd\\trrh250" in inh
    assert "\\trrh290" in _rows_with(doc(font_size_half_points=24), "F\\cell")[0]


# FT-DC3046 [FR-DC354]
def test_ft_dc3046_a_width_above_1_must_be_whole_twips():
    msg = 'must be "content", "page", a fraction in (0, 1], or twips.'
    for w in (1.01, 1.5, float("inf")):
        with pytest.raises(ValueError, match=re.escape(f"`width` {msg}")):
            rr.rtf_header([{"l": "a"}], width=w)
        with pytest.raises(ValueError, match=re.escape(f"`width` {msg}")):
            rr.rtf_footer([{"l": "a"}], width=w)
        with pytest.raises(ValueError, match=re.escape(f"`rtf_style(title_width)` {msg}")):
            rr.rtf_style(title_width=w)
        with pytest.raises(ValueError, match=re.escape(f"`rtf_style(footnote_width)` {msg}")):
            rr.rtf_style(footnote_width=w)
    rr.rtf_header([{"l": "a"}], width=5000)
    rr.rtf_style(title_width=0.5)


# FT-DC3047 [FR-DC358] (covered row: the footer and the footnote rows added)
def test_ft_dc3047_three_cells_divide_the_width_evenly():
    doc = rr.rtf_section(rr.rtf_document(style=rr.rtf_style(footnote_width=5000)), page=1,
                         header=rr.rtf_header([{"l": "a", "c": "b", "r": "c"}], width=5000),
                         footer=rr.rtf_footer([{"l": "d", "c": "e", "r": "f"}], width=5000))
    txt = _out(rr.rtf_tables(doc, _tb(), footnotes=[[{"l": "g", "c": "h", "r": "i"},
                                                     {"l": "j", "r": "k"}]]))
    for k in ("a\\cell", "d\\cell", "g\\cell"):
        assert _cellx(_rows_with(txt, k)[0]) == [1666, 3332, 5000], k
    assert _cellx(_rows_with(txt, "j\\cell")[0]) == [2500, 5000]


# FT-DC3048 [FR-DC359]
def test_ft_dc3048_a_token_inside_a_value_prints_with_its_braces():
    doc = rr.rtf_section(rr.rtf_document(tokens={"OWN": "{PAGE}", "OWN2": "{AUTO_PAGE}"}),
                         page=1, header=rr.rtf_header({"l": "h[{OWN}]"}),
                         footer=rr.rtf_footer({"l": "f[{OWN}] {OWN2}"}))
    txt = _out(rr.rtf_tables(doc, _tb(), titles=[["t[{OWN}]"]],
                             footnotes=[["n[{OWN}] {OWN2}"]]))
    assert "h[\\{PAGE\\}]" in txt
    assert "f[\\{PAGE\\}] \\{AUTO_PAGE\\}" in txt
    assert "t[\\{PAGE\\}]" in txt
    assert "n[\\{PAGE\\}] \\{AUTO_PAGE\\}" in txt
    assert "\\chpgn" not in txt
    pages = rr.as_rtftables(pd.DataFrame({"G": ["{PAGE}", "{AUTO_PAGE}"], "V": [1, 2]}),
                            split="by_value", group_col="G")
    doc2 = rr.rtf_section(rr.rtf_document(), page=1, footer=rr.rtf_footer([{"l": "g[{G}]"}]))
    txt2 = _out(rr.rtf_tables(doc2, pages))
    assert "g[\\{PAGE\\}]" in txt2 and "g[\\{AUTO_PAGE\\}]" in txt2
    doc3 = rr.rtf_section(rr.rtf_document(program="a/{PAGE}.py"), page=1,
                          footer=rr.rtf_footer([{"l": "p[{PROGRAM}] [{PROGRAM_DIR}]"}]))
    assert "p[a/\\{PAGE\\}.py] [a]" in _out(rr.rtf_tables(doc3, _tb()))


def _footer_group(txt):
    return re.search(r"\{\\footer [^\n]*", txt).group(0)


# FT-DC3049 [FR-DC362] (covered row: R's two-row band in a header and a
# footer added here)
def test_ft_dc3049_band_border_all_on_two_rows():
    rows = [{"l": "r1a", "r": "r1b"}, {"l": "r2a", "c": "r2b", "r": "r2c"}]
    doc = rr.rtf_section(rr.rtf_document(), page=1,
                         header=rr.rtf_header(rows, border=rr.rtf_border(all=True)),
                         footer=rr.rtf_footer(rows, border=rr.rtf_border(all=True)))
    txt = _out(rr.rtf_tables(doc, _tb()))
    hdr = "".join(_headers(txt))
    assert _sides(_rows_with(hdr, "r1a")) == ["tl", "tr"]
    assert _sides(_rows_with(hdr, "r2a")) == ["bl", "b", "br"]
    ftr = _footer_group(txt)
    assert _sides(_rows_with(ftr, "r1a")) == ["tl", "tr"]
    assert _sides(_rows_with(ftr, "r2a")) == ["bl", "b", "br"]


# FT-DC3050 [FR-DC363]
def test_ft_dc3050_a_rows_own_inside_v_dot():
    rows = [{"columns": {"l": "r1a", "r": "r1b"}, "border": rr.rtf_border(inside_v="dot")},
            {"l": "r2a", "r": "r2b"}]
    doc = rr.rtf_section(rr.rtf_document(), page=1, header=rr.rtf_header(rows),
                         footer=rr.rtf_footer(rows, border=None))
    txt = _out(rr.rtf_tables(doc, _tb(), footnotes=[rows]))
    hdr = "".join(_headers(txt))
    r1 = _rows_with(hdr, "r1a")
    assert _sides(r1) == ["r", "l"]
    assert r1[0].count("\\clbrdrr\\brdrdot") == 1
    assert r1[0].count("\\clbrdrl\\brdrdot") == 1
    assert _sides(_rows_with(hdr, "r2a")) == ["", ""]
    ftr = _footer_group(txt)
    assert _sides(_rows_with(ftr, "r1a")) == ["r", "l"]
    assert _sides(_rows_with(ftr, "r2a")) == ["", ""]
    body = txt.split("\\pard\\qc\\li0\\ri0\\par")[-1]
    fn = [r for r in _rows(body) if "r1a" in r]
    assert _sides(fn[-1]) == ["r", "l"]


# FT-DC3051 [FR-DC365]
def test_ft_dc3051_title_block_border_in_the_table_form():
    tb = _tb()

    def doc(*a, **kw):
        d = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(title_format="table")), tb)
        return rr.rtf_titles(d, *a, **kw)

    b = rr.rtf_border(inside_h=True, left=True, right=True)
    txt = _out(doc([["T1x", "T2x", "T3x"]], border=b))
    assert _sides(_rows_with(txt, "T1x")) == ["blr"]
    assert _sides(_rows_with(txt, "T2x")) == ["blr"]
    assert _sides(_rows_with(txt, "T3x")) == ["lr"]
    tb2 = _out(doc([["T1x", "T2x", "T3x"]], border=rr.rtf_border(top=True, bottom=True)))
    assert _sides(_rows_with(tb2, "T1x")) == ["t"]
    assert _sides(_rows_with(tb2, "T2x")) == [""]
    assert _sides(_rows_with(tb2, "T3x")) == ["b"]
    own = [["T1x", {"text": "T2x", "border": rr.rtf_border(left="none", top=True)}, "T3x"]]
    txt2 = _out(doc(own, border=b))
    assert _sides(_rows_with(txt2, "T2x")) == ["br"]
    assert _sides(_rows_with(txt2, "T1x")) == ["blr"]
    assert _out(doc([["T1x", "T2x"]])) == _out(doc([["T1x", "T2x"]], border=None))
    st = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(title_format="table",
                                                          titles={"border": b})),
                       tb, titles=[["S1x", "S2x"]])
    txt3 = _out(st)
    assert _sides(_rows_with(txt3, "S1x")) == ["blr"]
    assert _sides(_rows_with(txt3, "S2x")) == ["lr"]
    for bad in ("x", True):
        with pytest.raises((TypeError, ValueError), match=re.escape(
                "`rtf_titles(border=)` must be None or an rtf_border() object.")):
            doc([["T1x"]], border=bad)


# FT-DC3052 [FR-DC276] (covered row: program=None and the other tokens added)
def test_ft_dc3052_generate_program_overrides_the_documents(tmp_path, monkeypatch):
    doc = rr.rtf_section(rr.rtf_document(program="doc/own.py"), page=1,
                         footer=rr.rtf_footer([{"l": "P=<{PROGRAM}> N=<{PROGRAM_NAME}> "
                                                     "D=<{PROGRAM_DIR}>"}]))
    doc = rr.rtf_tables(doc, _tb())

    def go(d=doc, **kw):
        f = str(tmp_path / "g.rtf")
        rr.generate_rtfreport(d, f, **kw)
        with open(f) as fh:
            return fh.read()

    assert "P=<doc/own.py> N=<own.py> D=<doc>" in go(program=None)
    assert "P=<doc/own.py> N=<own.py> D=<doc>" in go()
    out = go(program="work/tfl/t_dm.py")
    assert "P=<work/tfl/t_dm.py> N=<t_dm.py> D=<work/tfl>" in out
    assert "own.py" not in out
    doc2 = rr.rtf_tables(rr.rtf_section(rr.rtf_document(program="doc/own.py"), page=1,
                                        footer=rr.rtf_footer([{"l": "F=<{PROGRAM_FULL}>"}])),
                         _tb())
    monkeypatch.chdir(tmp_path)
    full = os.path.join(os.path.realpath(os.getcwd()), "work", "tfl", "t_dm.py")
    assert f"F=<{full.replace(chr(92), chr(92) * 2)}>" in go(doc2, program="work/tfl/t_dm.py")
