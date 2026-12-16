"""R tests/testthat/test-cov-assemble.R, ported (P5d batch a).

Edge paths of ``assemble_rtf()`` and the assembly-spec helpers: an input with
no body after its section preamble, a structured TOC list, a bad cover, and
the internal guards.  R-only: ``.toc_label_from_title()`` (an R helper with
no caller; Python reads labels with ``_rtf_table_label()``).
"""

import os

import pytest

import rtfreporter as rr
from rtfreporter.assemble import (
    _assemble_from_spec,
    _build_toc_section,
    _toc_entry,
    _toc_heading,
    _write_spec,
)


def _bare_inputs(d):
    fs = [os.path.join(d, n) for n in ("bare1.rtf", "bare2.rtf")]
    for f in fs:
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(["{\\rtf1\\ansi", "\\sectd", "\\sbkpage\\lndscpsxn", "}"]) + "\n")
    return fs


def _lines(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read().split("\n")[:-1]


# R: "assemble_rtf() puts the bookmark after the preamble of a file with no body"
def test_bookmark_after_the_preamble_of_a_file_with_no_body(tmp_path):
    fs = _bare_inputs(str(tmp_path))
    out = os.path.join(tmp_path, "out.rtf")
    rr.assemble_rtf(fs, out, toc=["One", "Two"])
    x = _lines(out)
    for b in ("tfl_bare1", "tfl_bare2"):
        bk = [i for i, ln in enumerate(x)
              if ln == f"{{\\*\\bkmkstart {b}}}{{\\*\\bkmkend {b}}}"]
        assert len(bk) == 1
        # straight after the section's preamble line, nothing lost after it
        assert x[bk[0] - 1] == "\\sbkpage\\lndscpsxn"
        assert x[bk[0] - 2] == "\\sectd"
    assert any("outlinelevel0 One\\par}" in ln for ln in x)
    assert any("outlinelevel0 Two\\par}" in ln for ln in x)
    assert x[-1] == "}"


# R: "assemble_rtf() refuses a cover whose meta is not a character vector"
def test_cover_meta_not_a_character_vector_is_refused(tmp_path):
    fs = _bare_inputs(str(tmp_path))
    with pytest.raises(ValueError, match="`cover.meta` must be a character vector"):
        rr.assemble_rtf(fs, os.path.join(tmp_path, "out.rtf"),
                        cover={"title": "Study X", "meta": [["a"], ["b"]]})


# R: "a structured TOC: an entry with no file takes the next free one"
def test_structured_toc_entry_with_no_file_takes_the_next_free_one(tmp_path):
    fs = _bare_inputs(str(tmp_path))
    out = os.path.join(tmp_path, "out.rtf")
    rr.assemble_rtf(fs, out, toc=[_toc_heading("Part A"), _toc_entry("Second", file=1),
                                  _toc_entry("First")])
    x = _lines(out)
    links = [ln for ln in x if "HYPERLINK" in ln]
    assert len(links) == 2
    assert '"tfl_bare2"}{\\fldrslt Second}' in links[0]
    assert '"tfl_bare1"}{\\fldrslt First}' in links[1]
    assert any(" Part A\\par}" in ln for ln in x)


# R: "a structured TOC with more entries than files stops: index out of range"
def test_structured_toc_with_more_entries_than_files_stops(tmp_path):
    fs = _bare_inputs(str(tmp_path))
    out = os.path.join(tmp_path, "out.rtf")
    with pytest.raises(ValueError, match="`toc`: file index out of range"):
        rr.assemble_rtf(fs, out, toc=[_toc_entry("A"), _toc_entry("B"), _toc_entry("C")])
    with pytest.raises(ValueError, match="`toc`: file index out of range"):
        rr.assemble_rtf(fs, out, toc=[_toc_entry("A", file=4)])


# R: ".toc_entry() refuses an NA label"
def test_toc_entry_refuses_a_missing_label():
    with pytest.raises(ValueError, match="A TOC entry's `label` must be a single string, not NA"):
        _toc_entry(None, file=0)
    with pytest.raises(ValueError, match="A TOC entry's `label` must be a single string, not NA"):
        _toc_entry(["a", "b"], file=0)


# R: ".build_toc_section() writes page 1 when no start pages are known"
def test_build_toc_section_writes_page_1_without_start_pages():
    entries = [{"label": "Only entry", "level": 1, "file_idx": 0, "type": "entry"}]
    x = _build_toc_section(entries, bookmarks=["bm_1"], toc_title="Contents",
                           entry_pages=None)
    ln = [s for s in x if "PAGEREF bm_1" in s]
    assert len(ln) == 1
    assert "{\\fldrslt 1}}\\par}" in ln[0]
    # an entry whose file has no start page is on page 1 as well
    x2 = _build_toc_section(entries, bookmarks=["bm_1"], toc_title="Contents",
                            entry_pages=[None])
    assert "{\\fldrslt 1}}\\par}" in [s for s in x2 if "PAGEREF bm_1" in s][0]


# R: ".write_spec() refuses a path that is not .xlsx or .csv"
# (covered row: tests/test_assemble_extra.py; R's "no file made" added here)
def test_write_spec_bad_extension_makes_no_file(tmp_path):
    p = os.path.join(tmp_path, "spec.txt")
    with pytest.raises(ValueError, match="`spec_file` must end in .xlsx or .csv"):
        _write_spec([{"file": "a.rtf", "label": "A"}], p)
    assert not os.path.exists(p)


# R: ".assemble_from_spec() refuses a spec with no file column"
# (covered row: tests/test_assemble_extra.py; R's second case, a mapping of
# columns, added here)
def test_assemble_from_spec_refuses_a_mapping(tmp_path):
    with pytest.raises(TypeError, match="`spec` must be an assembly-spec"):
        _assemble_from_spec({"file": "a.rtf"}, os.path.join(tmp_path, "o.rtf"))


# R: ".assemble_from_spec() names the files of the spec that are missing"
def test_assemble_from_spec_names_every_missing_file_in_spec_order(tmp_path):
    d = str(tmp_path)
    spec = [{"file": os.path.join(d, "gone1.rtf"), "order": 2},
            {"file": os.path.join(d, "gone2.rtf"), "order": 1}]
    with pytest.raises(FileNotFoundError,
                       match=r"Spec references missing file\(s\): .*gone2\.rtf, .*gone1\.rtf"):
        _assemble_from_spec(spec, os.path.join(d, "out.rtf"))
