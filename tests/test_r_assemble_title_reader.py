"""Port of R tests/testthat/test-assemble-title-reader.R: the one reader of a
file's title for a contents entry (R #1021, #1030, #1046) --
assemble_rtf(toc="auto"), a toc row with no label and assemble_folder()'s
label read the title rows as the file shows them and join them, and a line
break inside a row, with two spaces.  The expected labels are R's.  A figure
here is R's fixture picture (validation/dot.png).  Fictional data only."""

import re
from pathlib import Path

import rtfreporter as rr

PNG = str(Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "footnote_placement"
          / "dot.png")
LEVEL1 = "{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 {\\field"


def _dir(tmp_path, name="tr"):
    d = tmp_path / name
    d.mkdir()
    return d


def _doc(d, name, titles, kind="table", header=None):
    doc = rr.rtf_document()
    if header is not None:
        doc = rr.rtf_section(doc, page=1, header=rr.rtf_header(header))
    if kind == "figure":
        doc = rr.rtf_figures(doc, PNG)
    else:
        doc = rr.rtf_tables(doc, {"Subject": ["S01", "S02"], "Value": ["1.0", "2.0"]})
    if titles is not None:
        doc = rr.rtf_titles(doc, [titles])
    f = Path(d) / f"{name}.rtf"
    rr.generate_rtfreport(doc, str(f), overwrite=True)
    return str(f)


def _asm(tmp_path, files, toc):
    out = tmp_path / "tr-book.rtf"
    rr.assemble_rtf(files, str(out), toc=toc, overwrite=True)
    lines = out.read_bytes().decode("ascii").replace("\r\n", "\n").split("\n")
    out.unlink()
    return lines


def _entries(lines):
    e = [ln for ln in lines if "HYPERLINK" in ln]
    return [re.sub(r"^.*\{\\fldrslt ((?:[^{}\\]|\\.)*)\}\}\\tab.*$", r"\1", x) for x in e]


def _outline(lines):
    o = [ln for ln in lines if re.search(r"\\outlinelevel[0-9] ", ln)]
    return [re.sub(r"^.*\\outlinelevel[0-9] (.*)\\par\}$", r"\1", x) for x in o]


def _table(files):
    return [{"file": f} for f in files]


def _labels(sp, files):
    by = {r["file"]: r["label"] for r in sp}
    return [by[f] for f in files]


def _read(f):
    return Path(f).read_text(encoding="ascii")


# R: FT-AS7001 [FR-AS250]
def test_line_break_in_a_title_joined_with_two_spaces(tmp_path):
    d = _dir(tmp_path)
    a = _doc(d, "t1", ["Table 1\nDemographics", "Safety Population"])
    b = _doc(d, "t2", ["Table 2", "Adverse Events"])
    assert "\\b Table 1\\line Demographics\\b0" in _read(a)
    want = ["Table 1  Demographics  Safety Population", "Table 2  Adverse Events"]
    x = _asm(tmp_path, [a, b], "auto")
    assert _entries(x) == want
    assert _outline(x) == want
    assert not any("\\line" in e for e in _entries(x))
    assert [r["label"] for r in rr.assemble_folder(str(d))] == want


# R: FT-AS7002 [FR-AS250 FR-AS112]
def test_auto_joins_every_title_row_blank_rows_passed_over(tmp_path):
    d = _dir(tmp_path)
    a = _doc(d, "t_14_1_1", ["Table 14.1.1", "Demographics", "Safety Population"])
    b = _doc(d, "t_14_1_2", ["Table 14.1.2", "", "Vital Signs"])
    x = _asm(tmp_path, [a, b], "auto")
    assert _entries(x) == ["Table 14.1.1  Demographics  Safety Population",
                           "Table 14.1.2  Vital Signs"]
    assert _outline(x) == _entries(x)
    assert all(e.startswith(LEVEL1) for e in x if "HYPERLINK" in e)


# R: FT-AS7003 [FR-AS149 FR-AS250]
def test_figure_and_listing_labelled_by_their_titles(tmp_path):
    d = _dir(tmp_path)
    _doc(d, "t_dm", ["Table 1", "Demographics"])
    _doc(d, "f_figure", ["Figure 1", "Plot of Values"], kind="figure")
    _doc(d, "l_ae", ["Listing 1", "Adverse Events"])
    sp = rr.assemble_folder(str(d))
    assert [Path(r["file"]).name for r in sp] == ["t_dm.rtf", "f_figure.rtf", "l_ae.rtf"]
    assert [r["table"] for r in sp] == ["1", None, None]
    want = ["Table 1  Demographics", "Figure 1  Plot of Values", "Listing 1  Adverse Events"]
    assert [r["label"] for r in sp] == want
    assert _entries(_asm(tmp_path, [r["file"] for r in sp], "auto")) == want


# R: FT-AS7004 [FR-AS250 FR-AS112 FR-AS149 FR-AS258]
def test_no_title_file_name_header_table_line_every_route(tmp_path):
    d = _dir(tmp_path)
    a = _doc(d, "t_14_1_1", ["Table 14.1.1", "Demographics"])
    b = _doc(d, "t_14_2_1", None, header=[{"c": "Table 14.2.1"}, {"c": "Adverse Events"}])
    u = _doc(d, "untitled_listing", None)
    want = ["Table 14.1.1  Demographics", "Table 14.2.1  Adverse Events", "untitled_listing"]
    files = [a, b, u]
    assert _entries(_asm(tmp_path, files, "auto")) == want
    assert _entries(_asm(tmp_path, files, _table(files))) == want
    assert _labels(rr.assemble_folder(str(d)), files) == want


# R: FT-AS7005 [FR-AS250 FR-AS258]
def test_every_route_gives_the_same_text(tmp_path):
    d = _dir(tmp_path)
    files = [
        _doc(d, "t_14_1_1", ["Table 14.1.1\nH_{2}O at \u00b5g/mL", "Safety Population"]),
        _doc(d, "t_14_2_1", ["Table 14.2.1", "Caf\u00e9 {Visit}", "Week 4\nWeek 8"]),
        _doc(d, "f_14_3_1", ["Figure 14.3.1", "Mean \u2265 65"], kind="figure")]
    auto = _asm(tmp_path, files, "auto")
    none = _asm(tmp_path, files, _table(files))
    sp = rr.assemble_folder(str(d))
    assert _labels(sp, files) == ["Table 14.1.1  H2O at \u00b5g/mL  Safety Population",
                                  "Table 14.2.1  Caf\u00e9 {Visit}  Week 4  Week 8",
                                  "Figure 14.3.1  Mean \u2265 65"]
    assert _entries(none) == _entries(auto)
    assert _outline(none) == _outline(auto)
    folder = _asm(tmp_path, [r["file"] for r in sp], sp)
    order = [[r["file"] for r in sp].index(f) for f in files]
    assert [_entries(folder)[i] for i in order] == _entries(auto)
    assert _entries(auto)[1] == "Table 14.2.1  Caf\\u233? \\{Visit\\}  Week 4  Week 8"
    assert not any("\\line" in e for e in _entries(auto))
    assert not any("\\sub" in e for e in _entries(auto))


# R: FT-AS7006 [FR-AS250 FR-AS112]
def test_one_level_1_entry_per_file_read_one_way(tmp_path):
    d = _dir(tmp_path)
    t1 = str(d / "t_14_1_1.rtf")
    doc = (rr.rtf_document(tokens={"STUDY": "XY-1"}, program="prog_x.R")
           .rtf_tables({"A": [1, 2], "B": ["x", "x"]})
           .rtf_titles([["Table 14.1.1\nDemographics", "",
                         "{STUDY} {PROGRAM} p{PAGE}/{TOTAL_PAGES} "
                         "[{AUTO_PAGE}/{AUTO_TOTAL_PAGES}] {BOOK_PAGE} H_{2}O \u00b5g"]]))
    rr.generate_rtfreport(doc, t1, overwrite=True)
    f1 = _doc(d, "f_14_2_1", ["Figure 14.2.1", "Mean Values"], kind="figure")
    l1 = _doc(d, "l_16_1", ["Listing 16.1", "Subject Listing"])
    h1 = _doc(d, "t_14_3_1", None, header=[{"c": "Table 14.3.1"}, {"c": "Vital Signs"}])
    u1 = _doc(d, "untitled", None)
    files = [t1, f1, l1, h1, u1]
    src = _read(t1)
    assert "\\b Table 14.1.1\\line Demographics\\b0" in src
    assert "\\chpgn" in src
    assert "NUMPAGES" in src
    assert "{\\*\\rtfreporterbookpage}" in src
    assert "H{\\sub 2}O" in src
    want = ["Table 14.1.1  Demographics  XY-1 prog_x.R p1/1 [ / ] H2O \u00b5g",
            "Figure 14.2.1  Mean Values", "Listing 16.1  Subject Listing",
            "Table 14.3.1  Vital Signs", "untitled"]
    want_rtf = list(want)
    want_rtf[0] = "Table 14.1.1  Demographics  XY-1 prog_x.R p1/1 [ / ] H2O \\u181?g"
    x = _asm(tmp_path, files, "auto")
    e = [ln for ln in x if "HYPERLINK" in ln]
    assert len(e) == 5
    assert all(s.startswith(LEVEL1) for s in e)
    assert _entries(x) == want_rtf
    assert _outline(x) == want_rtf
    assert not any(re.search(r"\\line|\\chpgn|NUMPAGES|rtfreporterbookpage|\\sub|\{STUDY\}", s)
                   for s in e)
    assert _labels(rr.assemble_folder(str(d)), files) == want

    d2 = _dir(tmp_path, "tr2")
    pv = {"PARAM": ["ALT", "ALT", "AST", "AST"], "Value": ["1", "2", "3", "4"]}
    p1 = str(d2 / "t_14_4_1.rtf")
    rr.generate_rtfreport(
        rr.rtf_document().rtf_tables(rr.as_rtftables(pv, page_by="PARAM", drop_cols=["PARAM"]),
                                     titles=[["Table 14.4.1", "Summary of {PARAM}"]]),
        p1, overwrite=True)
    p2 = _doc(d2, "t_14_4_2", ["Table 14.4.2", "Other"])
    assert "Summary of AST" in _read(p1)
    want_pv = ["Table 14.4.1  Summary of ALT", "Table 14.4.2  Other"]
    assert _entries(_asm(tmp_path, [p1, p2], "auto")) == want_pv
    assert [r["label"] for r in rr.assemble_folder(str(d2))] == want_pv


# -- #1046: a running header's "Table N" line keeps the title written on it --

def _hdr(d, name, lines):
    return _doc(d, name, None,
                header=[{"l": "Study XYZ-001", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}]
                + [{"c": x} for x in lines])


def _raw_hdr(path, cells):
    rows = [f"\\trowd\\pard\\intbl\\qc\\li0\\ri0 {c}\\cell\\row" for c in cells]
    Path(path).write_text("\n".join(["{\\rtf1\\ansi", "{\\header " + " ".join(rows) + "}",
                                     "\\sectd", "BODY", "}"]) + "\n", encoding="ascii")
    return str(path)


# R: FT-AS7101 [FR-AS150]
def test_title_from_a_running_header(tmp_path):
    d = _dir(tmp_path)
    a = _hdr(d, "t_14_1_1", ["Table 14.1.1 Demographic Characteristics", "Safety Population"])
    b = _hdr(d, "t_14_1_2", ["Table 14.1.2 Vital Signs", "Full Analysis Set", "Draft"])
    c3 = _doc(d, "t_14_1_3", ["Table 14.1.3", "Demo"])
    files = [a, b, c3]
    want = ["Table 14.1.1  Demographic Characteristics", "Table 14.1.2  Vital Signs",
            "Table 14.1.3  Demo"]
    assert _entries(_asm(tmp_path, files, "auto")) == want
    assert _outline(_asm(tmp_path, files, "auto")) == want
    assert _entries(_asm(tmp_path, files, _table(files))) == want
    sp = rr.assemble_folder(str(d))
    assert _labels(sp, files) == want
    by = {r["file"]: r["table"] for r in sp}
    assert [by[f] for f in files] == ["14.1.1", "14.1.2", "14.1.3"]

    d2 = _dir(tmp_path, "tr2")
    _raw_hdr(d2 / "a.rtf", [
        "Table 14.6.1", "Short title", "<A subtitle that is much longer than the others>",
        "Longest \\u181?g/mL \\u-10179?\\u-8704? \\u55357?\\u56832? a\\u160?b"])
    _raw_hdr(d2 / "b.rtf", [
        "Table 14.6.2 Inline \\u181?g/mL\\u160?title",
        "A population line much longer than the title on the number's line"])
    sp2 = rr.assemble_folder(str(d2))
    smile = "\U0001F600"
    assert [r["table"] for r in sp2] == ["14.6.1", "14.6.2"]
    assert [r["label"] for r in sp2] == [
        f"Table 14.6.1  Longest \u00b5g/mL {smile} {smile} a b",
        "Table 14.6.2  Inline \u00b5g/mL title"]


# R: FT-AS7102 [FR-AS150]
def test_number_alone_takes_the_longest_other_line(tmp_path):
    d = _dir(tmp_path)
    a = _hdr(d, "t_14_2_1", ["Table 14.2.1", "Vital Signs Summary by Visit",
                             "Safety Population"])
    b = _doc(d, "t_14_2_2", ["Table 14.2.2", "Other"])
    files = [a, b]
    want = ["Table 14.2.1  Vital Signs Summary by Visit", "Table 14.2.2  Other"]
    assert _entries(_asm(tmp_path, files, "auto")) == want
    assert _entries(_asm(tmp_path, files, _table(files))) == want
    assert [r["label"] for r in rr.assemble_folder(str(d))] == want


# R: FT-AS7103 [FR-AS150]
def test_angle_bracket_subtitle_is_never_the_title(tmp_path):
    d = _dir(tmp_path)
    a = _hdr(d, "t_14_3_1", ["Table 14.3.1", "Lab Values",
                             "<Safety Population of all treated subjects>"])
    b = _hdr(d, "t_14_3_2", ["Table 14.3.2 Lab Shifts",
                             "<Safety Population of all treated subjects>"])
    files = [a, b]
    want = ["Table 14.3.1  Lab Values", "Table 14.3.2  Lab Shifts"]
    assert _entries(_asm(tmp_path, files, "auto")) == want
    assert _entries(_asm(tmp_path, files, _table(files))) == want
    assert [r["label"] for r in rr.assemble_folder(str(d))] == want


# R: FT-AS7104 [FR-AS250]
def test_titles_that_change_by_page_one_entry_from_page_1(tmp_path):
    d = _dir(tmp_path)
    pv = {"PARAM": ["ALT", "ALT", "AST", "AST", "BILI", "BILI"],
          "Value": [str(i) for i in range(1, 7)]}
    pages = rr.as_rtftables(pv, page_by="PARAM", drop_cols=["PARAM"])
    a = str(d / "t_14_5_1.rtf")
    rr.generate_rtfreport(rr.rtf_document().rtf_tables(
        pages, titles=[["Table 14.5.1", "Summary of {PARAM}"]]), a, overwrite=True)
    b = str(d / "t_14_5_2.rtf")
    rr.generate_rtfreport(
        rr.rtf_document()
        .rtf_section(header=rr.rtf_header([{"c": "Table 14.5.2 Lab {PARAM}"},
                                           {"c": "Safety Population"}]))
        .rtf_tables(pages), b, overwrite=True)
    for v in ("ALT", "AST", "BILI"):
        assert f"Summary of {v}" in _read(a)
        assert f"Lab {v}" in _read(b)
    files = [a, b]
    want = ["Table 14.5.1  Summary of ALT", "Table 14.5.2  Lab ALT"]
    x = _asm(tmp_path, files, "auto")
    assert sum("HYPERLINK" in ln for ln in x) == 2
    assert _entries(x) == want
    assert _entries(_asm(tmp_path, files, _table(files))) == want
    sp = rr.assemble_folder(str(d))
    assert len(sp) == 2
    assert [r["label"] for r in sp] == want
    assert [r["pages"] for r in sp] == [3, 3]
