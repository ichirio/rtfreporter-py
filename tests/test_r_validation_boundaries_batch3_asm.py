"""R tests/testthat/test-validation-boundaries-batch3.R, ported (P5d batch d).

The equivalence classes and boundary values of assemble_rtf() (FT-AS140) and
assemble_folder() (FT-AS141); the other blocks of the R file are ported in
their own files.  One row per case, run in a loop as R's .eb3_run() runs
them.  R's NA and NULL are both Python's ``None``: where R has a case of
each, the one ``None`` case stands for both (and where NULL is a valid value,
R's NA case has no Python form).
"""

import os
import re
import shutil

import pytest

import rtfreporter as rr

# a case: (argument, class, value, expect, check, more); `expect` is
# "ok:<regex>" (the result matches), "no:<regex>" (it does not), "ok" / "obj"
# with a check function, or "error:<regex>"


def _case(arg, cls, val, expect, chk=None, more=None):
    return (arg, cls, val, expect, chk, more or {})


def _err(arg, cls, val, pat, more=None):
    return _case(arg, cls, val, "error:" + pat, more=more)


def _obj(arg, cls, val, chk, more=None):
    return _case(arg, cls, val, "obj", chk=chk, more=more)


def _run(cases, run):
    """R's .eb3_run()."""
    for arg, cls, val, expect, chk, more in cases:
        args = {arg: val, **more}
        lab = f"{arg} = <{cls}>"
        kind, _, pat = expect.partition(":")
        obj = expect == "obj"
        if kind == "error":
            with pytest.raises((ValueError, TypeError, FileNotFoundError, FileExistsError),
                               match=pat):
                run(args, obj)
            continue
        res = run(args, obj)
        if kind == "no":
            assert not re.search(pat, res), lab
        elif not pat:
            assert chk(res) is True, lab
        else:
            assert re.search(pat, res), lab


def _read(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def eb3(tmp_path_factory):
    """Two one-page TFL files in a folder of their own (R's .eb3_files())."""
    d = tmp_path_factory.mktemp("eb3asm")

    def mk(t, f):
        doc = rr.rtf_tables(rr.rtf_document(), [{"Parameter": ["Age"], "Value": ["75.1"]}])
        doc = rr.rtf_titles(doc, [[f"Table {t}", "Safety Population"]])
        rr.generate_rtfreport(doc, str(d / f))
        return str(d / f)

    return {"files": [mk("14.1.1", "t14_1_1.rtf"), mk("14.2.1", "t14_2_1.rtf")], "dir": str(d)}


# R: FT-AS140 [FR-AS102 FR-AS103 FR-AS104 FR-AS107 FR-AS108 FR-AS109 FR-AS110 FR-AS112 FR-AS114 FR-AS115 FR-AS116 FR-AS118 FR-AS119 FR-AS124 FR-AS127 FR-AS128 FR-AS129 FR-AS133 FR-AS134 FR-AS139 FR-AS238 FR-AS244 FR-AS245 FR-AS246 FR-AS258 FR-AS271]
def test_assemble_rtf_equivalence_classes_and_boundaries(eb3, tmp_path):
    C, E = _case, _err
    f = eb3["files"]
    a, b = f
    n = iter(range(10**6))

    def tmp():
        return str(tmp_path / f"o{next(n)}.rtf")

    def tab(**kw):
        return [{"file": p, "label": lab, **{k: v[i] if isinstance(v, list) else v
                                             for k, v in kw.items()}}
                for i, (p, lab) in enumerate(zip(f, ["L1", "L2"], strict=True))]

    exists_out = str(tmp_path / "exists.rtf")
    with open(exists_out, "w") as fh:
        fh.write("{\\rtf1 x}\n")
    nf = "^Input file not found"
    two = "^`input_files` must be a list of paths with at least 2 elements"
    of = "^`output_file` must be a single non-empty file path"
    ow = "^`overwrite` must be True or False"
    cv = "^`cover` must be None or a dict with the fields title"
    ln = "^`toc` must be a list of labels the same length as `input_files`"
    lvl = "^A TOC entry's `level` must be a whole number from 1 to 3"
    tt = "^`toc_title` must be a single string"
    bp = "^`bookmark_prefix` must be a single string of letters, digits and `_`"
    bk = "^`book_page` must be None or a single string"
    ma = "should be one of"
    cases = [
        E("input_files", "length 1", [a], two),
        E("input_files", "length 0", [], two),
        E("input_files", "a number", [1, 2], two),
        E("input_files", "NA", [a, None], nf),
        E("input_files", "a missing file", [a, os.path.join(os.path.dirname(a), "nope.rtf")], nf),
        C("input_files", "the same file twice", [a, a], "ok", more={"toc": "auto"},
          chk=lambda x: "bkmkstart tfl_t14_1_1_1" in x and "bkmkstart tfl_t14_1_1_2" in x),
        C("output_file", "non-ASCII name", str(tmp_path / "出力.rtf"), "ok:Table 14.2.1"),
        E("output_file", "NA / NULL", None, of),
        E("output_file", "empty string", "", of),
        E("output_file", "length 2", [tmp(), tmp()], of),
        E("output_file", "a number", 1, of),
        E("output_file", "a folder that is not there",
          str(tmp_path / "no_such_dir" / "o.rtf"), "^The folder of `output_file` does not exist"),
        E("output_file", "one of the inputs", a, "^`output_file` is one of the `input_files`",
          more={"overwrite": True}),
        E("output_file", "exists, overwrite False", exists_out, "^`output_file` already exists"),
        C("overwrite", "True", True, "ok:Table 14.1.1", more={"output_file": exists_out}),
        E("overwrite", "NA", None, ow),
        E("overwrite", "a string", "yes", ow),
        E("overwrite", "a number", 1, ow),
        E("overwrite", "length 2", [True, False], ow),
        C("cover", "valid", {"title": "CVR", "subtitle": "SUBT"}, r"ok:\\fs44 CVR\\par"),
        C("cover", "length 0", {}, r"no:\\fs44"),
        C("cover", "empty field", {"title": ""}, r"no:\\fs44"),
        C("cover", "NA field", {"title": None, "date": "2026-01-01"}, "ok",
          chk=lambda x: (not re.search(r"\\fs44", x) and not re.search(r"\\fs22 None", x)
                         and bool(re.search(r"\\fs22 2026-01-01", x)))),
        C("cover", "NA line of meta", {"meta": ["M1", None]}, "ok",
          chk=lambda x: ("\\fs20 M1\\par" in x and "\\fs20 \\par" not in x
                         and "\\fs20 None" not in x)),
        C("cover", "non-ASCII", {"title": "試験"}, r"ok:\\fs44 \\u-30106\?\\u-26093\?"),
        C("cover", "long", {"title": "c" * 500}, r"ok:\\fs44 " + "c" * 500),
        E("cover", "a string", "Cover", cv),
        E("cover", "a number", 1, cv),
        E("cover", "True", True, cv),
        E("cover", "unknown field", {"titel": "x"}, cv),
        E("cover", "a field of length 2", {"title": ["a", "b"]},
          r"^`cover\.title` must be a single string"),
        C("toc", "auto", "auto", "ok", chk=lambda x: "HYPERLINK" in x and "Table 14.2.1" in x),
        E("toc", "another case", "AUTO", ln),
        E("toc", "length 0", [], ln),
        E("toc", "wrong length", ["only one"], ln),
        E("toc", "an NA label", ["x", None], "^`toc` labels must not be None"),
        E("toc", "a number", 1, '^`toc` must be None, "auto"'),
        E("toc", "True", True, '^`toc` must be None, "auto"'),
        C("toc", "table, level 1 (min)", tab(level=1), r"no:\\li[1-9]"),
        C("toc", "table, level 3 (max)", tab(level=3), r"ok:\\li1200",
          more={"toc_style": {"indent": 600}}),
        C("toc", "table, level NA (default 2)", tab(level=None), r"ok:\\li600",
          more={"toc_style": {"indent": 600}}),
        E("toc", "table, level 0", tab(level=0), lvl),
        E("toc", "table, level 4", tab(level=4), lvl),
        E("toc", "table, level 2.5", tab(level=2.5), lvl),
        E("toc", "table, level -1", tab(level=-1), lvl),
        E("toc", "table, level Inf", tab(level=float("inf")), lvl),
        C("toc", "table, an NA label (read from the file's title)",
          [{"file": f[0], "label": None}, {"file": f[1], "label": "y"}],
          r"ok:fldrslt Table 14\.1\.1"),
        C("toc", "table without label (read from the titles)", [{"file": p} for p in f],
          r"ok:fldrslt Table 14\.2\.1"),
        E("toc", "table without file", [{"label": "a"}, {"label": "b"}],
          "^A table of contents needs the column `file`"),
        E("toc", "table naming a missing file",
          [{"file": a, "label": "x"}, {"file": "zz.rtf", "label": "y"}],
          "^The table of contents names missing file"),
        E("toc", "a .csv that is not there", str(tmp_path / "no_such_toc.csv"),
          "^`toc` file not found"),
        E("toc", "a .txt path", "toc.txt", r"^Spec file must end in \.xlsx or \.csv"),
        C("toc_title", "valid", "Contents", "ok:Contents", more={"toc": "auto"}),
        C("toc_title", "empty string", "", "no:Table of Contents", more={"toc": "auto"}),
        C("toc_title", "non-ASCII", "目次", r"ok:\\u30446\?\\u27425\?", more={"toc": "auto"}),
        C("toc_title", "long", "t" * 300, "ok:" + "t" * 300, more={"toc": "auto"}),
        E("toc_title", "NA / NULL", None, tt),
        E("toc_title", "length 2", ["a", "b"], tt),
        E("toc_title", "length 0", [], tt),
        E("toc_title", "a number", 1, tt),
        C("toc_leader", "none", "none", "no:tldot", more={"toc": "auto"}),
        C("toc_leader", "prefix", "d", "ok:tldot", more={"toc": "auto"}),
        E("toc_leader", "unknown", "bogus", ma),
        # (R: "'arg' must be NULL or a character vector" for NA; Python's None
        # is refused as any value not listed)
        E("toc_leader", "NA", None, ma),
        E("toc_page_numbering", "removed: roman", "roman", "toc_page_numbering",
          more={"toc": "auto"}),
        E("toc_page_numbering", "removed: none", "none", "toc_page_numbering",
          more={"toc": "auto"}),
        C("bookmark_prefix", "empty string", "", r"ok:bkmkstart t14_1_1\}", more={"toc": "auto"}),
        C("bookmark_prefix", "valid", "studyX_", "ok:bkmkstart studyX_t14_2_1",
          more={"toc": "auto"}),
        E("bookmark_prefix", "NA", None, bp),
        E("bookmark_prefix", "a space", "a b", bp),
        E("bookmark_prefix", "length 2", ["a", "b"], bp),
        E("bookmark_prefix", "a number", 1, bp),
        E("bookmark_prefix", "non-ASCII", "試", bp),
        C("book_page", "valid", "Page {AUTO_PAGE}", "ok:Table 14.2.1"),
        E("book_page", "static token", "{PAGE}", "^`book_page` cannot use the static"),
        E("book_page", "length 2", ["a", "b"], bk),
        E("book_page", "length 0", [], bk),
        E("book_page", "a number", 1, bk),
    ]
    pd = None
    try:
        import pandas as pd
    except ImportError:
        pass
    if pd is not None:
        cases += [
            E("cover", "a data frame", pd.DataFrame({"title": ["x"]}), cv),
            E("toc", "table of 0 rows", pd.DataFrame({"file": [], "label": []}), two),
        ]

    def run(args, obj):
        if "input_files" not in args and not (
                isinstance(args.get("toc"), list) and args["toc"]
                and all(isinstance(r, dict) for r in args["toc"])
                or hasattr(args.get("toc"), "columns")):
            args = {"input_files": f, **args}
        if "output_file" not in args:
            args["output_file"] = tmp()
        out = rr.assemble_rtf(**args)
        return _read(out)

    _run(cases, run)


# R: FT-AS141 [FR-AS148 FR-AS152 FR-AS153 FR-AS154 FR-AS155 FR-AS156 FR-AS157 FR-AS158 FR-AS238 FR-AS271]
def test_assemble_folder_equivalence_classes_and_boundaries(eb3, tmp_path):
    C, E, Ob = _case, _err, _obj
    f = eb3["files"]
    d = eb3["dir"]
    # a folder with a sub-folder (recursive), a folder of no .rtf file, and a
    # folder in kanji
    top = tmp_path / "eb3top"
    (top / "sub").mkdir(parents=True)
    for p in f:
        shutil.copy(p, top)
    shutil.copy(f[0], top / "sub" / "t14_3_1.rtf")
    empty = tmp_path / "eb3empty"
    empty.mkdir()
    kanji = tmp_path / "eb3k" / "試験"
    kanji.mkdir(parents=True)
    for p in f:
        shutil.copy(p, kanji)
    out_exists = str(tmp_path / "exists.rtf")
    with open(out_exists, "w") as fh:
        fh.write("{\\rtf1 x}\n")
    sf = r"^`spec_file` must end in \.xlsx or \.csv\."
    csv = str(tmp_path / "eb3_spec.csv")
    CSV = str(tmp_path / "eb3_spec2.CSV")
    n = iter(range(10**6))

    def tmp():
        return str(tmp_path / f"o{next(n)}.rtf")

    def nrows(k):
        return lambda x: isinstance(x, list) and len(x) == k

    def read_rows(p):
        with open(p, encoding="utf-8") as fh:
            return len(fh.read().strip().split("\n")) - 1

    cases = [
        Ob("dir", "valid", d, nrows(2)),
        Ob("dir", "non-ASCII", str(kanji), nrows(2)),
        E("dir", "not there", os.path.join(d, "nope"), "^Directory not found"),
        E("dir", "no .rtf file", str(empty), r"^No RTF files found\."),
        Ob("output_file", "None", None, nrows(2)),
        Ob("output_file", "a path", tmp(),
          lambda x: list(x) == ["output", "spec"] and os.path.exists(x["output"])),
        E("output_file", "exists, overwrite False", out_exists, "^`output_file` already exists"),
        Ob("spec_file", ".csv", csv, lambda x: os.path.exists(csv) and read_rows(csv) == 2),
        Ob("spec_file", ".CSV", CSV, lambda x: os.path.exists(CSV)),
        E("spec_file", ".txt", str(tmp_path / "s.txt"), sf),
        E("spec_file", "no extension", str(tmp_path / "s"), sf),
        E("spec_file", "empty string", "", sf),
        E("spec_file", "a number", 1, sf),
        Ob("recursive", "True", True, nrows(3), more={"dir": str(top)}),
        Ob("recursive", "False (default)", False, nrows(2), more={"dir": str(top)}),
        C("toc_title", "default", "Table of Contents", r"no:\\pgn", more={"output_file": tmp()}),
        E("toc_page_numbering", "removed, with output_file", "decimal", "toc_page_numbering",
          more={"output_file": tmp()}),
        C("cover", "passed on (**kwargs)", {"title": "STUDY-EB3"}, "ok:STUDY-EB3",
          more={"output_file": tmp()}),
        E("bogus", "an unknown argument (**kwargs)", 1, "unexpected keyword argument",
          more={"output_file": tmp()}),
    ]

    def run(args, obj):
        if "dir" not in args:
            args = {"dir": d, **args}
        res = rr.assemble_folder(**args)
        return res if obj else _read(res["output"])

    _run(cases, run)
    # the table's level, edited and handed back to assemble_rtf()
    spec = rr.assemble_folder(d)
    for lv in (0, 4):
        for r in spec:
            r["level"] = lv
        with pytest.raises(ValueError,
                           match="^A TOC entry's `level` must be a whole number from 1 to 3"):
            rr.assemble_rtf(toc=spec, output_file=tmp())
