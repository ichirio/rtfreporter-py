"""Port of R tests/testthat/test-assemble-toc-title.R (and its helper
helper-assemble-toc.R): the table of contents of assemble_rtf() -- its
labels, headings, title (line breaks, tokens, alignment), text styles and
layout (page numbers, wrapped labels, several pages, a cover).  The books R
keeps as fixtures (toc-*.rtf) are compared byte for byte
(data-raw/xcheck/p5b_assemble_r.R copies them); the other expected text is
R's, from the R tests.

Messages name a nested key as Python has it (``toc_style.title.size``, R
``toc_style$title$size``); R's NA has no Python value (None is "not given"),
so R's NA cases of a check are not repeated.  Not ported: FT-AS4034, the
same check as the end of FT-AS4033."""

import re
from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter.assemble import (
    _normalize_toc,
    _toc_entry_pages,
    _toc_label_lines,
    _toc_style,
    _toc_title_lines,
)

FX = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "assemble_toc_title"
LEVEL = "{\\pard\\ri720\\keep\\fs20\\tqr"


# -- helper-assemble-toc.R ------------------------------------------------------

def _input(d, name, title=None, pages=1, rows=2, tokens=None, font=None):
    f = Path(d) / name
    old = rr.rtfreporter_options(font=font) if font is not None else None
    try:
        doc = rr.rtf_document(tokens=tokens)
        doc = rr.rtf_tables(doc, {"A": list(range(1, rows + 1)), "B": ["x"] * rows},
                            titles=[[title]] if title is not None else None)
        rr.generate_rtfreport(doc, str(f), overwrite=True)
    finally:
        if old is not None:
            rr.rtfreporter_options(**old)
    if pages > 1:
        x = f.read_bytes().decode("ascii").replace("\r\n", "\n").split("\n")
        if x[-1] == "":
            x = x[:-1]
        x = x[:-1] + ["\\page"] * (pages - 1) + x[-1:]
        f.write_bytes(("\n".join(x) + "\n").encode("ascii"))
    return str(f)


def _inputs(d, titles, pages=1, **kw):
    pages = pages if isinstance(pages, list) else [pages] * len(titles)
    return [_input(d, f"{n}.rtf", t, p, **kw) for (n, t), p in zip(titles.items(), pages, strict=True)]


def _read(path):
    return Path(path).read_bytes().decode("ascii").replace("\r\n", "\n").split("\n")[:-1]


def _asm(files, **kw):
    out = Path(files[0]).parent / "assembled.rtf"
    rr.assemble_rtf(files, str(out), overwrite=True, **kw)
    return _read(out)


def _paras(lines):
    return [p for p in lines if p.startswith("{\\pard") and not p.startswith("{\\pard\\plain")]


def _entries(lines):
    return [p for p in _paras(lines) if "PAGEREF" in p]


def _pages(lines):
    return [int(re.sub(r".*PAGEREF [^ ]+ \\\\h\}\{\\fldrslt ([0-9]+)\}\}.*$", r"\1", e))
            for e in _entries(lines)]


def _labels(lines):
    return [re.sub(r"^.*\{\\fldrslt ((?:[^{}\\]|\\.)*)\}\}\\tab.*$", r"\1", e)
            for e in _entries(lines)]


def _headings(lines):
    return [re.sub(r"^.*\\fs22 (.*)\\par\}$", r"\1", p) for p in _paras(lines)
            if "\\b\\fs22 " in p]


def _bytes(path):
    return Path(path).read_bytes().replace(b"\r", b"")


COVER = {"title": "Study XYZ-101", "subtitle": "Final Analysis", "date": "2026-11-12",
         "version": "v1.0", "meta": ["Confidential", "Prepared by Example Pharma"]}


def _case_baseline(d):
    f = _inputs(d, {"t_14_1_1": "Table 14.1.1 Demographics",
                    "t_14_2_1": "Table 14.2.1 Adverse Events",
                    "l_16_1_1": "Listing 16.1.1 Adverse events"})
    toc = [{"file": f[i], "heading": h, "label": lab, "level": lv} for i, (h, lab, lv) in
           enumerate([("Efficacy", "Table 14.1.1 Demographics", 2),
                      ("Safety", "Table 14.2.1 Adverse Events", 2),
                      ("Safety", "Listing 16.1.1 Adverse events", 3)])]
    out = Path(d) / "assembled.rtf"
    rr.assemble_rtf(f, str(out), cover=COVER, toc=toc)
    return out, f, toc


def _case_digits(d):
    f = _inputs(d, {"t_14_1_1": "Table 14.1.1 Demographics",
                    "t_14_1_2": "Table 14.1.2 Disposition",
                    "t_14_2_1": "Table 14.2.1 Adverse Events",
                    "t_14_2_2": "Table 14.2.2 Laboratory",
                    "t_14_3_1": "Table 14.3.1 Vital Signs", "t_14_3_2": "Table 14.3.2 ECG"},
                pages=[7, 1, 88, 1, 1, 1])
    out = Path(d) / "assembled.rtf"
    rr.assemble_rtf(f, str(out), toc="auto")
    return out


def _long_label(number="14.3.2"):
    return " ".join(["Table", number, "Summary of treatment-emergent adverse events by system",
                     "organ class, preferred term and maximum severity in the safety",
                     "population, all randomised subjects who received at least one dose",
                     "of study treatment, excluding those from site 99"])


def _longlabel_toc(d):
    f = _inputs(d, {"t_14_1_1": "Table 14.1.1 Demographics",
                    "t_14_3_2": "Table 14.3.2 Adverse Events",
                    "t_14_3_3": "Table 14.3.3 Laboratory"})
    labs = ["Table 14.1.1 Demographics", _long_label(), _long_label("14.3.2.1")]
    return f, [{"file": fi, "label": la, "level": lv} for fi, la, lv in zip(f, labs, [2, 2, 3], strict=True)]


def _case_longlabel(d, **kw):
    f, toc = _longlabel_toc(d)
    out = Path(d) / "assembled.rtf"
    rr.assemble_rtf(f, str(out), toc=toc, **kw)
    return out


def _multipage_toc(f):
    return [{"file": f[i % 3], "label": f"Table 14.{i + 1}.1 Summary {i + 1}",
             "heading": "Safety" if i == 34 else None, "level": 2} for i in range(40)]


def _case_multipage(d):
    f = _inputs(d, {"t_14_1_1": "Table 14.1.1 Demographics",
                    "t_14_2_1": "Table 14.2.1 Adverse Events",
                    "t_14_3_1": "Table 14.3.1 Laboratory"})
    out = Path(d) / "assembled.rtf"
    rr.assemble_rtf(f, str(out), toc=_multipage_toc(f))
    return out, f


def _case_cover(d):
    f = _inputs(d, {"t_14_1_1": "Table 14.1.1 Demographics",
                    "t_14_2_1": "Table 14.2.1 Adverse Events",
                    "t_14_3_1": "Table 14.3.1 Laboratory"}, pages=[2, 1, 3])
    out = Path(d) / "assembled.rtf"
    rr.assemble_rtf(f, str(out), cover=COVER, toc="auto")
    return out


@pytest.fixture
def opts():
    """Set options for one test; put them back after."""
    saved = []

    def set_(**kw):
        saved.append(rr.rtfreporter_options(**kw))

    yield set_
    for old in reversed(saved):
        rr.rtfreporter_options(**old)


AB = {"t_14_1_1": "A", "t_14_2_1": "B"}
TWO = {"t_14_1_1": "Table 14.1.1 Demographics", "t_14_2_1": "Table 14.2.1 Adverse Events"}


# -- labels -----------------------------------------------------------------------

# R: FT-AS4001 [FR-AS112]
def test_auto_one_level_1_entry_per_file(tmp_path):
    f = _inputs(tmp_path, TWO)
    x = _asm(f, toc="auto")
    assert _labels(x) == list(TWO.values())
    e = _entries(x)
    assert len(e) == 2
    assert not any(re.search(r"\\li[0-9]", s) for s in e)
    assert 'HYPERLINK \\\\l "tfl_t_14_1_1"' in e[0]
    assert "PAGEREF tfl_t_14_2_1 " in e[1]


# R: FT-AS4002 [FR-AS113]
def test_character_vector_labels_in_order(tmp_path):
    f = _inputs(tmp_path, TWO)
    assert _labels(_asm(f, toc=["First label", "Second label"])) == ["First label",
                                                                     "Second label"]


# R: FT-AS4003 [FR-AS115]
def test_table_labels_used_not_titles(tmp_path):
    f = _inputs(tmp_path, TWO)
    x = _asm(f, toc=[{"file": f[0], "label": "Demog"}, {"file": f[1], "label": "AEs"}])
    assert _labels(x) == ["Demog", "AEs"]
    assert not any(re.search(r"Table 14\.", e) for e in _entries(x))


# R: FT-AS4004 [FR-AS258 FR-AS115]
def test_table_without_label_reads_titles(tmp_path):
    f = _inputs(tmp_path, TWO)
    x = _asm(f, toc=[{"file": g} for g in f])
    auto = _asm(f, toc="auto")
    assert _labels(x) == list(TWO.values())
    assert _labels(x) == _labels(auto)
    assert all(e.startswith("{\\pard\\ri720") for e in _entries(x))
    assert _labels(_asm(f, toc=[{"file": f[0], "label": "a"},
                                {"file": f[1], "label": "b"}])) == ["a", "b"]


# R: FT-AS4005 [FR-AS258]
def test_some_missing_labels_read_from_titles(tmp_path):
    f = _inputs(tmp_path, {**TWO, "t_14_3_1": "Table 14.3.1 Laboratory"})
    x = _asm(f, toc=[{"file": g, "label": la} for g, la in zip(f, [None, "Safety AEs", None], strict=True)])
    assert _labels(x) == ["Table 14.1.1 Demographics", "Safety AEs", "Table 14.3.1 Laboratory"]
    assert any(re.search(r"outlinelevel0 Safety AEs\\par", ln) for ln in x)
    assert any(re.search(r"outlinelevel0 Table 14\.1\.1 Demographics\\par", ln) for ln in x)


# R: FT-AS4006 [FR-AS258 FR-AS112]
def test_unreadable_title_labelled_by_file_name(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 Demographics"})
    f.append(_input(tmp_path, "untitled_listing.rtf", None))
    auto = _asm(f, toc="auto")
    tab = _asm(f, toc=[{"file": g, "label": None} for g in f])
    assert _labels(auto)[1] == "untitled_listing"
    assert _labels(tab) == _labels(auto)


def _write_csv_as_r(path, cols):
    """A table as R's write.csv(row.names = FALSE) writes it: quoted strings,
    NA unquoted."""
    names = list(cols)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        fh.write(",".join(f'"{n}"' for n in names) + "\n")
        for row in zip(*cols.values(), strict=True):
            fh.write(",".join("NA" if v is None else f'"{v}"' for v in row) + "\n")


# R: FT-AS4007 [FR-AS258 FR-AS117]
def test_csv_without_label_or_with_na_reads_titles(tmp_path):
    f = _inputs(tmp_path, TWO)
    csv1 = tmp_path / "toc1.csv"
    _write_csv_as_r(csv1, {"file": f})
    assert _labels(_asm(f, toc=str(csv1))) == list(TWO.values())
    csv2 = tmp_path / "toc2.csv"
    _write_csv_as_r(csv2, {"file": f, "label": ["Own", None]})
    assert _labels(_asm(f, toc=str(csv2))) == ["Own", "Table 14.2.1 Adverse Events"]


# R: FT-AS4008 [FR-AS118]
def test_table_needs_file_not_label(tmp_path):
    f = _inputs(tmp_path, AB)
    out = str(tmp_path / "assembled.rtf")
    with pytest.raises(ValueError, match="^A table of contents needs the column `file`"):
        rr.assemble_rtf(f, out, toc=[{"label": "a"}, {"label": "b"}])
    rr.assemble_rtf(f, out, toc=[{"file": g} for g in f])


# -- headings ---------------------------------------------------------------------

# R: FT-AS4009 [FR-AS267 FR-AS116]
def test_no_heading_column_no_heading(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 A", "t_14_2_1": "Table 14.2.1 B"})
    x = _asm(f, toc=[{"file": g} for g in f])
    assert _headings(x) == []
    assert len(_paras(x)) == 2 + 2


# R: FT-AS4010 [FR-AS267]
def test_one_heading_amid_missing_printed_once(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 A", "t_14_2_1": "Table 14.2.1 B",
                           "t_14_3_1": "Table 14.3.1 C"})
    n = 100
    toc = [{"file": f[i % 3], "label": f"Entry {i + 1:03d}",
            "heading": "Pharmacokinetics" if i == 70 else None} for i in range(n)]
    x = _asm(f, toc=toc)
    assert _headings(x) == ["Pharmacokinetics"]
    assert len(_entries(x)) == n
    p = _paras(x)
    h = [i for i, s in enumerate(p) if "Pharmacokinetics" in s]
    assert h == [2 + 70]
    assert "Entry 071" in p[h[0] + 1]
    assert "Entry 070" in p[h[0] - 1]


# R: FT-AS4011 [FR-AS267]
def test_missing_and_empty_headings_print_nothing(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C",
                           "t_14_4_1": "D", "t_14_5_1": "E"})
    toc = [{"file": g, "label": la, "heading": h}
           for g, la, h in zip(f, "ABCDE", ["Part 1", None, "", "Part 2", None], strict=True)]
    x = _asm(f, toc=toc)
    assert _headings(x) == ["Part 1", "Part 2"]
    assert _labels(x) == list("ABCDE")


# R: FT-AS4012 [FR-AS267]
def test_same_heading_once_and_again_when_it_comes_back(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C",
                           "t_14_4_1": "D"})
    x = _asm(f, toc=[{"file": g, "label": la, "heading": "Same"} for g, la in zip(f, "ABCD", strict=True)])
    assert _headings(x) == ["Same"]
    y = _asm(f, toc=[{"file": g, "label": la, "heading": h}
                     for g, la, h in zip(f, "ABCD", ["X", "X", "Y", "X"], strict=True)])
    assert _headings(y) == ["X", "Y", "X"]


# R: FT-AS4013 [FR-AS267 FR-AS116]
def test_heading_bold_flush_left_no_page_number(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C"})
    x = _asm(f, toc=[{"file": g, "label": la, "heading": h}
                     for g, la, h in zip(f, "abc", ["Efficacy", "Safety", "Safety"], strict=True)])
    p = _paras(x)
    assert p[2] == "{\\pard\\b\\fs22 Efficacy\\par}"
    assert p[3].startswith("{\\pard\\ri720\\keep\\fs20")
    assert p[4] == "{\\pard\\b\\fs22 Safety\\par}"
    assert not any(re.search("PAGEREF|tqr", p[i]) for i in (2, 4))


# -- levels -----------------------------------------------------------------------

# R: FT-AS4014 [FR-AS116 FR-AS238]
def test_every_level_flush_left_by_default(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C"})
    x = _asm(f, toc=[{"file": g, "label": la, "heading": h, "level": lv}
                     for g, la, h, lv in zip(f, "abc", ["H", None, None], [1, 2, 3], strict=True)])
    assert all(e.startswith(LEVEL) for e in _entries(x))
    p = _paras(x)
    assert p[2] == "{\\pard\\b\\fs22 H\\par}"
    assert p[0] == "{\\pard\\qc\\b\\fs28 Table of Contents\\par}"


# -- the title --------------------------------------------------------------------

def _title(f, t):
    return _paras(_asm(f, toc="auto", toc_title=t))[0]


# R: FT-AS4015 [FR-AS127]
def test_default_title(tmp_path):
    p = _paras(_asm(_inputs(tmp_path, AB), toc="auto"))
    assert p[0] == "{\\pard\\qc\\b\\fs28 Table of Contents\\par}"
    assert p[1] == "{\\pard\\fs18\\par}"


# R: FT-AS4016 [FR-AS254]
def test_newline_in_title_is_a_line_break(tmp_path):
    p = _paras(_asm(_inputs(tmp_path, AB), toc="auto",
                    toc_title="Table of Contents\nStudy XYZ-101"))
    assert p[0] == "{\\pard\\qc\\b\\fs28 Table of Contents\\line Study XYZ-101\\par}"
    assert p[1] == "{\\pard\\fs18\\par}"


# R: FT-AS4017 [FR-AS254]
def test_two_trailing_and_lone_newlines(tmp_path):
    f = _inputs(tmp_path, AB)
    assert _title(f, "Contents\n\nXYZ") == "{\\pard\\qc\\b\\fs28 Contents\\line \\line XYZ\\par}"
    assert _title(f, "Contents\n") == "{\\pard\\qc\\b\\fs28 Contents\\line \\par}"
    assert _title(f, "\n") == "{\\pard\\qc\\b\\fs28 \\line \\par}"
    assert _title(f, "") == "{\\pard\\qc\\b\\fs28 \\par}"
    assert _paras(_asm(f, toc="auto", toc_title="a\nb\nc"))[1] == "{\\pard\\fs18\\par}"


# R: FT-AS4018 [FR-AS255]
def test_session_tokens_filled_in_toc_title(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    opts(tokens={"STUDY_ID": "XYZ-101", "ANALYSIS_TYPE": "Final Analysis", "ODD": "a{b}c"})
    assert _title(f, "Table of Contents\n\n{STUDY_ID} ({ANALYSIS_TYPE})") == (
        "{\\pard\\qc\\b\\fs28 Table of Contents\\line \\line XYZ-101 (Final Analysis)\\par}")
    assert _title(f, "{ODD}") == "{\\pard\\qc\\b\\fs28 a\\{b\\}c\\par}"


# R: FT-AS4019 [FR-AS255]
def test_document_token_unknown_at_assembly(tmp_path, opts):
    f = [_input(tmp_path, "t_14_1_1.rtf", "Table 14.1.1 {STUDY} Demographics",
                tokens={"STUDY": "DOC-7"}),
         _input(tmp_path, "t_14_2_1.rtf", "Table 14.2.1 B")]
    x = _asm(f, toc="auto", toc_title="Contents {STUDY}")
    assert _labels(x)[0] == "Table 14.1.1 DOC-7 Demographics"
    assert _paras(x)[0] == "{\\pard\\qc\\b\\fs28 Contents \\{STUDY\\}\\par}"
    opts(tokens={"STUDY": "SESSION"})
    assert _title(f, "Contents {STUDY}") == "{\\pard\\qc\\b\\fs28 Contents SESSION\\par}"


# R: FT-AS4020 [FR-AS255]
def test_unknown_token_stays_as_text(tmp_path, recwarn):
    x = _asm(_inputs(tmp_path, AB), toc="auto", toc_title="Contents {NO_SUCH_TOKEN}")
    assert len(recwarn) == 0
    assert _paras(x)[0] == "{\\pard\\qc\\b\\fs28 Contents \\{NO_SUCH_TOKEN\\}\\par}"


# R: FT-AS4021 [FR-AS255]
def test_datetime_and_page_token_filled(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    opts(render_time="2026-11-12 09:30:00")
    p = _title(f, "Contents {DATETIME:%Y-%m-%d} {AUTO_PAGE}")
    assert re.search(r"Contents 2026-11-12 \\chpgn \\par\}$", p)


# R: FT-AS4022 [FR-AS256]
def test_title_named_l_r_c_aligns(tmp_path):
    f = _inputs(tmp_path, AB)
    assert _title(f, {"l": "Contents"}) == "{\\pard\\ql\\b\\fs28 Contents\\par}"
    assert _title(f, {"r": "Contents"}) == "{\\pard\\qr\\b\\fs28 Contents\\par}"
    assert _title(f, {"c": "Contents"}) == "{\\pard\\qc\\b\\fs28 Contents\\par}"
    assert _title(f, "Contents") == "{\\pard\\qc\\b\\fs28 Contents\\par}"
    assert _title(f, {"l": "Contents\nXYZ"}) == "{\\pard\\ql\\b\\fs28 Contents\\line XYZ\\par}"


# R: FT-AS4023 [FR-AS256]
def test_toc_title_one_string_at_most_one_name(tmp_path):
    f = _inputs(tmp_path, AB)
    out = str(tmp_path / "assembled.rtf")
    with pytest.raises(ValueError, match="may only be named l, c or r"):
        rr.assemble_rtf(f, out, toc="auto", toc_title={"x": "Contents"})
    for bad in ({"l": "A", "r": "B"}, ["A", "B"], 1):
        with pytest.raises(ValueError, match="^`toc_title` must be a single string"):
            rr.assemble_rtf(f, out, toc="auto", toc_title=bad)


# R: FT-AS4024 [FR-AS257]
def test_tokens_filled_in_a_heading(tmp_path, opts):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C"})
    opts(tokens={"STUDY_ID": "XYZ-101"})
    x = _asm(f, toc=[{"file": g, "label": la, "heading": h} for g, la, h in zip(
        f, ["{STUDY_ID} entry", "b", "c"], ["Efficacy {STUDY_ID}", None, "Safety {NOPE}"], strict=True)])
    assert _headings(x) == ["Efficacy XYZ-101", "Safety \\{NOPE\\}"]
    assert _labels(x)[0] == "\\{STUDY_ID\\} entry"


# -- the title's lines in the height estimate --------------------------------------

# R: FT-AS4025 [FR-AS259]
def test_height_estimate_counts_title_line_breaks(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    n = 35
    toc = [{"file": f[i % 2], "label": f"Entry {i + 1:02d}"} for i in range(n)]
    e = [{"type": "entry", "label": "x", "level": 2}] * n
    assert max(_toc_entry_pages(e, 1)) == 1
    assert max(_toc_entry_pages(e, 2)) == 2
    one = _asm(f, toc=toc)
    two = _asm(f, toc=toc, toc_title="Contents\n")
    assert sum("\\pagebb" in ln for ln in one) == 0
    assert sum("\\pagebb" in ln for ln in two) == 1
    assert [b - a for a, b in zip(_pages(one), _pages(two), strict=True)] == [1] * n
    opts(tokens={"TWO": "x\ny"})
    three = _asm(f, toc=toc, toc_title="Contents {TWO}")
    assert sum("\\pagebb" in ln for ln in three) == 1
    assert _toc_title_lines("a\\line b\\\\line c\\line ") == 3


# -- toc_style --------------------------------------------------------------------

# R: FT-AS4026 [FR-AS260]
def test_toc_style_sizes_and_bold(tmp_path):
    f = _inputs(tmp_path, AB)
    st = {"title": {"size": 16, "bold": False}, "heading": {"size": 12, "bold": False},
          "entry": {"size": 9, "bold": True}, "gap": {"size": 6}}
    x = _asm(f, toc=[{"file": f[0], "label": "a", "heading": "H"},
                     {"file": f[1], "label": "b", "heading": None}], toc_style=st)
    p = _paras(x)
    assert p[0] == "{\\pard\\qc\\fs32 Table of Contents\\par}"
    assert p[1] == "{\\pard\\fs12\\par}"
    assert p[2] == "{\\pard\\fs24 H\\par}"
    assert p[3].startswith("{\\pard\\ri648\\keep\\b\\fs18\\tqr\\tldot\\tx13680 ")
    y = _asm(f, toc="auto", toc_style={"entry": {"size": 10.5}})
    assert _entries(y)[0].startswith("{\\pard\\ri756\\keep\\fs21\\tqr")


# R: FT-AS4027 [FR-AS260]
def test_toc_style_from_the_option_argument_wins(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    opts(toc_style={"title": {"size": 20}})
    assert _paras(_asm(f, toc="auto"))[0] == "{\\pard\\qc\\b\\fs40 Table of Contents\\par}"
    assert _paras(_asm(f, toc="auto", toc_style={"title": {"size": 8}}))[0] == \
        "{\\pard\\qc\\b\\fs16 Table of Contents\\par}"
    assert "toc_style" in rr.rtfreporter_options()


# R: FT-AS4028 [FR-AS260]
def test_partial_toc_style_merged_key_by_key(tmp_path):
    f = _inputs(tmp_path, AB)
    tab = [{"file": f[0], "label": "a", "heading": "H"},
           {"file": f[1], "label": "b", "heading": None}]
    p = _paras(_asm(f, toc=tab, toc_style={"entry": {"bold": True}}))
    assert p[0] == "{\\pard\\qc\\b\\fs28 Table of Contents\\par}"
    assert p[1] == "{\\pard\\fs18\\par}"
    assert p[2] == "{\\pard\\b\\fs22 H\\par}"
    assert p[3].startswith("{\\pard\\ri720\\keep\\b\\fs20\\tqr")
    p2 = _paras(_asm(f, toc=tab, toc_style={"heading": {"size": 13}}))
    assert p2[2] == "{\\pard\\b\\fs26 H\\par}"
    assert p2[3].startswith("{\\pard\\ri720\\keep\\fs20\\tqr")
    assert _paras(_asm(f, toc=tab, toc_style={}))[:3] == \
        _paras(_asm(f, toc=tab, toc_style=None))[:3]


# R: FT-AS4029 [FR-AS260 FR-AS259]
def test_height_estimate_uses_toc_style_sizes(tmp_path):
    f = _inputs(tmp_path, AB)
    toc = [{"file": f[i % 2], "label": f"Entry {i + 1:02d}"} for i in range(30)]
    small = _asm(f, toc=toc)
    big = _asm(f, toc=toc, toc_style={"entry": {"size": 20}})
    assert sum("\\pagebb" in ln for ln in small) == 0
    assert sum("\\pagebb" in ln for ln in big) > 0
    assert _pages(big)[0] > _pages(small)[0]


# R: FT-AS4030 [FR-AS261]
def test_toc_style_checks_name_the_key(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    out = str(tmp_path / "assembled.rtf")

    def bad(st, msg):
        with pytest.raises(ValueError, match=msg):
            rr.assemble_rtf(f, out, toc="auto", toc_style=st)

    bad({"foot": {"size": 8}},
        r"`toc_style` has unknown key\(s\) 'foot'; the keys are title, heading, entry, gap")
    bad({"title": {"colour": "red"}}, r"`toc_style\.title` has unknown key\(s\) 'colour'")
    bad({"gap": {"bold": True}}, r"`toc_style\.gap` has unknown key\(s\) 'bold'; it takes size")
    for k, sz in [("title", 0), ("title", -3), ("entry", "big"), ("entry", [9, 10]),
                  ("heading", 10.3), ("heading", float("inf"))]:
        bad({k: {"size": sz}}, rf"`toc_style\.{k}\.size` must be a positive number")
    for b in ("yes", [True, False]):
        bad({"title": {"bold": b}}, r"`toc_style\.title\.bold` must be True or False")
    bad("big", "`toc_style` must be None or a dict with the keys title, heading, entry, gap")
    bad([8], "`toc_style` must be None or a dict")
    bad({"title": 12}, r"`toc_style\.title` must be a dict with size and bold")
    opts(toc_style={"entry": {"size": 0}})
    with pytest.raises(ValueError, match=r"`toc_style\.entry\.size`"):
        rr.assemble_rtf(f, out, toc="auto")


# R: FT-AS4031 [FR-AS260]
def test_toc_writes_no_font_of_its_own(tmp_path):
    f = _inputs(tmp_path, AB, font="Arial")
    x = _asm(f, toc=[{"file": f[0], "label": "a", "heading": "H"},
                     {"file": f[1], "label": "b", "heading": None}])
    assert "Arial" in x[1]
    assert not any(re.search(r"\\f[0-9]", p) for p in _paras(x))


# R: FT-AS4032 [FR-AS262]
def test_default_title_and_style_byte_for_byte(tmp_path):
    out, f, toc = _case_baseline(tmp_path)
    assert _bytes(out) == _bytes(FX / "toc-baseline-defaults.rtf")
    out2 = tmp_path / "again.rtf"
    rr.assemble_rtf(f, str(out2), cover=COVER, toc=toc, toc_title={"c": "Table of Contents"},
                    toc_style={})
    assert _bytes(out2) == _bytes(out)


# -- where a file is named ----------------------------------------------------------

# R: FT-AS4033 [FR-AS268]
def test_file_column_absolute_or_relative(tmp_path, monkeypatch):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 A", "t_14_2_1": "Table 14.2.1 B"})
    ab = _asm(f, toc=[{"file": g} for g in f])
    assert _labels(ab) == ["Table 14.1.1 A", "Table 14.2.1 B"]
    monkeypatch.chdir(tmp_path)
    out = str(tmp_path / "relative.rtf")
    rr.assemble_rtf(toc=[{"file": "t_14_1_1.rtf"}, {"file": "t_14_2_1.rtf"}], output_file=out)
    rel = _read(out)
    assert _labels(rel) == ["Table 14.1.1 A", "Table 14.2.1 B"]
    assert _entries(rel) == _entries(ab)
    rr.assemble_rtf(["t_14_1_1.rtf", "t_14_2_1.rtf"], out, overwrite=True,
                    toc=[{"file": "./t_14_1_1.rtf", "label": "one"},
                         {"file": "t_14_2_1.rtf", "label": "two"}])
    assert _labels(_read(out)) == ["one", "two"]
    with pytest.raises(FileNotFoundError,
                       match=re.escape("The table of contents names missing file(s): 1, 2")):
        rr.assemble_rtf(f, out, overwrite=True,
                        toc=[{"file": 1, "label": "a"}, {"file": 2, "label": "b"}])


# -- layout: digits, long labels, several pages, a cover ----------------------------

# R: FT-AS4035 [FR-AS264 FR-AS125]
def test_page_numbers_crossing_digits_keep_one_layout(tmp_path):
    x = _read(_case_digits(tmp_path))
    assert _pages(x) == [2, 9, 10, 98, 99, 100]
    e = _entries(x)
    assert len(e) == 6
    assert all(s.startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 {\\field") for s in e)
    assert all(re.search(r"\\tab\{\\field\{\\\*\\fldinst PAGEREF tfl_t_14_[0-9]_[0-9] \\\\h\}"
                         r"\{\\fldrslt [0-9]+\}\}\\par\}$", s) for s in e)
    bm = [re.sub(r".*PAGEREF ([^ ]+) .*", r"\1", s) for s in e]
    assert bm == ["tfl_" + b for b in ("t_14_1_1", "t_14_1_2", "t_14_2_1", "t_14_2_2",
                                       "t_14_3_1", "t_14_3_2")]
    for b in bm:
        assert any("{\\*\\bkmkstart " + b + "}" in ln for ln in x)


# R: FT-AS4036 [FR-AS264]
def test_leader_off_keeps_the_tab_stop(tmp_path):
    f = _inputs(tmp_path, AB, pages=[9, 90])
    e = _entries(_asm(f, toc="auto", toc_leader="none"))
    assert all(s.startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tx13680 ") for s in e)
    assert not any("tldot" in s for s in e)


# R: FT-AS4037 [FR-AS265]
def test_long_label_one_paragraph_counted_in_the_estimate(tmp_path):
    e = _entries(_read(_case_longlabel(tmp_path)))
    assert len(e) == 3
    lab = _long_label()
    assert len(lab) > 2 * 114
    assert re.match(r"^\{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 .*fldrslt "
                    + re.escape(lab[:20]), e[1])
    assert lab in e[1]
    assert e[2].startswith("{\\pard\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
    assert not any(re.search(r"\\fi[0-9-]", s) for s in e)
    assert sum(s.endswith("\\par}") for s in e) == 3
    one = {"type": "entry", "label": "x", "level": 2}
    long = {"type": "entry", "label": lab, "level": 2}
    assert max(_toc_entry_pages([one] * 35)) == 1
    assert max(_toc_entry_pages([one] * 34 + [long])) == 2


# R: FT-AS4038 [FR-AS263 FR-AS125]
def test_two_page_toc_split_where_the_estimate_says(tmp_path):
    out, f = _case_multipage(tmp_path)
    x = _read(out)
    p = _paras(x)
    pb = [i for i, s in enumerate(p) if "\\pagebb" in s]
    assert len(pb) == 1
    assert p[pb[0]] == "{\\pard\\pagebb\\b\\fs22 Safety\\par}"
    assert _headings(x) == ["Safety"]
    pages = _toc_entry_pages(_normalize_toc(_multipage_toc(f), f))
    assert max(pages) == 2
    assert [i + 1 for i in range(1, len(pages)) if pages[i] - pages[i - 1] == 1] == [35]
    assert _pages(x)[0] == 3
    assert not any(re.search("pgnlcrm|pgnrestart|pgndec", ln) for ln in x)


# R: FT-AS4039 [FR-AS263 FR-AS130]
def test_two_page_toc_numbering(tmp_path):
    f = _inputs(tmp_path, AB, pages=[2, 1])
    x = _asm(f, toc=[{"file": f[i % 2], "label": f"Entry {i + 1:02d}"} for i in range(40)])
    assert sum("\\pagebb" in ln for ln in x) == 1
    assert "\\sectd\\sbkpage\\lndscpsxn" in x
    assert not any(re.search("pgnlcrm|pgnrestart|pgndec", ln) for ln in x)
    assert _pages(x)[:2] == [3, 5]


# R: FT-AS4040 [FR-AS266 FR-AS109]
def test_cover_toc_body_sections_and_cached_numbers(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 A", "t_14_2_1": "Table 14.2.1 B",
                           "t_14_3_1": "Table 14.3.1 C"}, pages=[2, 1, 3])
    x = _asm(f, cover=COVER, toc="auto")
    sect = [i for i, ln in enumerate(x) if ln == "\\sect"]
    assert len(sect) == 4
    assert any("\\fs44 Study XYZ-101" in ln for ln in x[:sect[0] + 1])
    assert any("\\fs28 Table of Contents" in ln for ln in x[sect[0] + 1:sect[1] + 1])
    rest = x[sect[1] + 1:]
    assert not any(re.search(r"\\fs28 Table of Contents|\\fs44", ln) for ln in rest)
    assert any("Table 14.1.1 A" in ln for ln in rest)
    assert not any(re.search("pgnlcrm|pgnrestart|pgndec", ln) for ln in x)
    assert _pages(x) == [3, 5, 6]


# -- the pending-human fixtures --------------------------------------------------------

# R: FT-AS4041 [FR-AS264]
def test_digits_fixture_byte_for_byte(tmp_path):
    assert _bytes(_case_digits(tmp_path)) == _bytes(FX / "toc-digits.rtf")


# R: FT-AS4042 [FR-AS265]
def test_longlabel_fixture_byte_for_byte(tmp_path):
    assert _bytes(_case_longlabel(tmp_path)) == _bytes(FX / "toc-longlabel.rtf")


# R: FT-AS4043 [FR-AS263]
def test_multipage_fixture_byte_for_byte(tmp_path):
    assert _bytes(_case_multipage(tmp_path)[0]) == _bytes(FX / "toc-multipage.rtf")


# R: FT-AS4044 [FR-AS266]
def test_cover_fixture_byte_for_byte(tmp_path):
    assert _bytes(_case_cover(tmp_path)) == _bytes(FX / "toc-cover.rtf")


# -- the hanging indent of an entry ---------------------------------------------------

def _hang_toc(f):
    return [{"file": g, "heading": h, "label": la, "level": lv} for g, h, la, lv in
            zip(f, ["Efficacy", None, None], ["One", "Two", "Three"], [1, 2, 3], strict=True)]


ABC = {"t_14_1_1": "A", "t_14_2_1": "B", "t_14_3_1": "C"}


# R: FT-AS4045 [FR-AS269]
def test_no_hanging_by_default(tmp_path):
    f = _inputs(tmp_path, ABC)
    x = _asm(f, toc=_hang_toc(f))
    e = _entries(x)
    assert len(e) == 3
    assert not any(re.search(r"\\fi[0-9-]", s) for s in e)
    assert e[1].startswith(LEVEL)
    assert _asm(f, toc=_hang_toc(f), toc_style={"entry": {"hanging": False}}) == x
    d2 = tmp_path / "d2"
    d2.mkdir()
    assert _bytes(_case_baseline(d2)[0]) == _bytes(FX / "toc-baseline-defaults.rtf")


# R: FT-AS4046 [FR-AS269]
def test_hanging_true_on_every_level(tmp_path):
    f = _inputs(tmp_path, ABC)
    x0 = _asm(f, toc=_hang_toc(f))
    x = _asm(f, toc=_hang_toc(f), toc_style={"entry": {"hanging": True}})
    e = _entries(x)
    assert len(e) == 3
    assert all(s.startswith("{\\pard\\li720\\fi-720\\ri720\\keep\\fs20\\tqr\\tldot\\tx13680 ")
               for s in e)

    def noent(lines):
        return [p for p in _paras(lines) if "PAGEREF" not in p]

    assert noent(x) == noent(x0)
    assert sum("\\b\\fs22 Efficacy" in p for p in noent(x)) == 1
    assert not any(re.search(r"\\fi[0-9-]", p) for p in noent(x))


# R: FT-AS4047 [FR-AS269]
def test_hanging_360(tmp_path):
    f = _inputs(tmp_path, ABC)
    e = _entries(_asm(f, toc=_hang_toc(f), toc_style={"entry": {"hanging": 360}}))
    assert all(s.startswith("{\\pard\\li360\\fi-360\\ri720\\keep\\fs20\\tqr") for s in e)


# R: FT-AS4048 [FR-AS269 FR-AS260]
def test_hanging_from_the_option_argument_wins(tmp_path, opts):
    f = _inputs(tmp_path, ABC)
    opts(toc_style={"entry": {"hanging": 360}})
    e = _entries(_asm(f, toc=_hang_toc(f)))
    assert e[1].startswith("{\\pard\\li360\\fi-360\\ri720\\keep\\fs20\\tqr")
    e = _entries(_asm(f, toc=_hang_toc(f), toc_style={"entry": {"hanging": True}}))
    assert e[1].startswith("{\\pard\\li720\\fi-720\\ri720\\keep\\fs20\\tqr")
    e = _entries(_asm(f, toc=_hang_toc(f), toc_style={"entry": {"hanging": False}}))
    assert not any(re.search(r"\\fi[0-9-]", s) for s in e)


# R: FT-AS4049 [FR-AS269 FR-AS261]
def test_hanging_checks(tmp_path, opts):
    f = _inputs(tmp_path, AB)
    out = str(tmp_path / "assembled.rtf")
    msg = r"`toc_style\.entry\.hanging` must be True, False or a positive whole number of twips"
    for h in ("yes", -1, 0, 1.5, [1, 2], [True, False]):
        with pytest.raises(ValueError, match=msg):
            rr.assemble_rtf(f, out, toc="auto", toc_style={"entry": {"hanging": h}})
    for k, m in [("heading", r"`toc_style\.heading` has unknown key\(s\) 'hanging'; "
                             "it takes size, bold"),
                 ("title", r"`toc_style\.title` has unknown key\(s\) 'hanging'"),
                 ("gap", r"`toc_style\.gap` has unknown key\(s\) 'hanging'")]:
        with pytest.raises(ValueError, match=m):
            rr.assemble_rtf(f, out, toc="auto", toc_style={k: {"hanging": True}})
    opts(toc_style={"entry": {"hanging": "yes"}})
    with pytest.raises(ValueError, match=msg):
        rr.assemble_rtf(f, out, toc="auto")


# R: FT-AS4050 [FR-AS269 FR-AS265]
def test_hanging_wrapped_label_lines_in_the_estimate():
    assert _toc_label_lines("x" * 150, 2, 20, 0) == 2
    assert _toc_label_lines("x" * 150, 2, 20, 720) == 2
    full = "x" * 214
    assert _toc_label_lines(full, 2, 20, 0) == 2
    assert _toc_label_lines(full, 2, 20, 720) == 3
    for n in (1, 50, 109, 110, 200, 215, 246, 400, 1000):
        for lv in (1, 2, 3):
            assert _toc_label_lines("x" * n, lv, 20, 720) >= _toc_label_lines("x" * n, lv, 20, 0)
    assert _toc_label_lines("x", 2, 20, 720) == 1
    one = {"type": "entry", "label": "x", "level": 2}
    long = {"type": "entry", "label": full, "level": 2}
    on = _toc_style({"entry": {"hanging": True}})
    off = _toc_style(None)
    assert max(_toc_entry_pages([one] * 33 + [long], 1, off)) == 1
    assert max(_toc_entry_pages([one] * 33 + [long], 1, on)) == 2


# R: FT-AS4051 [FR-AS269]
def test_hanging_fixture_byte_for_byte(tmp_path):
    out = _case_longlabel(tmp_path, toc_style={"entry": {"hanging": True}})
    assert _bytes(out) == _bytes(FX / "toc-hanging.rtf")
    e = _entries(_read(out))
    assert e[1].startswith("{\\pard\\li1880\\fi-1880\\ri720\\keep\\fs20")
    assert e[2].startswith("{\\pard\\li1880\\fi-1880\\ri720\\keep\\fs20")
