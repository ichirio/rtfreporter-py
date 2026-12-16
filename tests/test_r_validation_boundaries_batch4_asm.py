"""R tests/testthat/test-validation-boundaries-batch4.R, ported (P5d batch d).

The equivalence classes and boundary values of assemble_folder()'s dir,
recursive and spec_file (FT-AS142); the other blocks of the R file are
ported in their own files.  R's NA and NULL are both Python's ``None``: where
R has a case of each, the one ``None`` case stands for both.
"""

import os
import re

import pytest

import rtfreporter as rr


@pytest.fixture(scope="module")
def eb4(tmp_path_factory):
    """A folder of two one-page files and a folder of one (R's .eb4_dirs())."""
    two = tmp_path_factory.mktemp("eb4two")
    one = tmp_path_factory.mktemp("eb4one")

    def mk(d, t, f):
        doc = rr.rtf_tables(rr.rtf_document(), [{"Parameter": ["Age"], "Value": ["75.1"]}])
        doc = rr.rtf_titles(doc, [[f"Table {t}", "Safety Population"]])
        rr.generate_rtfreport(doc, str(d / f))

    mk(two, "14.1.1", "t14_1_1.rtf")
    mk(two, "14.2.1", "t14_2_1.rtf")
    mk(one, "14.3.1", "t14_3_1.rtf")
    return {"two": str(two), "one": str(one)}


# R: FT-AS142 [FR-AS148 FR-AS153 FR-AS247]
def test_assemble_folder_dir_recursive_and_spec_file_classes_and_boundaries(eb4, tmp_path):
    dr = r"^`dir` must be a single folder path\."
    rc = r"^`recursive` must be True or False\."
    sf = r"^`spec_file` must be None or a single path ending in \.xlsx or \.csv\."
    one = (r"^`dir` holds one \.rtf file \(t14_3_1\.rtf\); assembling needs two or more\.")
    n = iter(range(10**6))

    def out():
        return str(tmp_path / f"o{next(n)}.rtf")

    csv_kanji = str(tmp_path / "目次_eb4.csv")
    spec_one = str(tmp_path / "eb4_one.csv")
    # (argument, class, value, expected: a regex of the error or a check, more)
    cases = [
        ("dir", "NA / NULL", None, dr, {}),
        ("dir", "empty string", "", dr, {}),
        ("dir", "length 2", [eb4["two"], eb4["two"]], dr, {}),
        ("dir", "length 0", [], dr, {}),
        ("dir", "a number", 1, dr, {}),
        ("dir", "True", True, dr, {}),
        ("dir", "one .rtf file, no output_file", eb4["one"],
         lambda x: isinstance(x, list) and len(x) == 1, {}),
        ("dir", "one .rtf file, an output_file", eb4["one"], one, {"output_file": out()}),
        ("dir", "one .rtf file, a spec_file too", eb4["one"], one,
         {"output_file": out(), "spec_file": spec_one}),
        ("recursive", "NA / NULL", None, rc, {}),
        ("recursive", "a string", "yes", rc, {}),
        ("recursive", "a number", 1, rc, {}),
        ("recursive", "length 2", [True, False], rc, {}),
        ("recursive", "length 0", [], rc, {}),
        ("spec_file", "length 2", ["a.csv", "b.csv"], sf, {}),
        ("spec_file", "length 0", [], sf, {}),
        ("spec_file", "a folder that is not there", str(tmp_path / "eb4_nodir" / "t.csv"),
         "^The folder of `spec_file` does not exist: ", {}),
        ("spec_file", "non-ASCII name", csv_kanji,
         lambda x: isinstance(x, list) and os.path.exists(csv_kanji), {}),
        ("spec_file", "a bad value, a bad dir too", "s.txt",
         r"^`spec_file` must end in \.xlsx or \.csv\.", {"dir": str(tmp_path / "eb4_nope")}),
    ]
    for arg, cls, val, want, more in cases:
        args = {arg: val, **more}
        if "dir" not in args:
            args = {"dir": eb4["two"], **args}
        if isinstance(want, str):
            with pytest.raises((ValueError, TypeError), match=want):
                rr.assemble_folder(**args)
        else:
            assert want(rr.assemble_folder(**args)), f"{arg} = <{cls}>"
    # the one-file folder stopped before its spec file was written
    assert not os.path.exists(spec_one)
    # an upper-case .XLSX, when openpyxl is there
    pytest.importorskip("openpyxl")
    xl = str(tmp_path / "eb4_spec.XLSX")
    rr.assemble_folder(eb4["two"], spec_file=xl)
    assert os.path.exists(xl)
    assert re.search(r"\.XLSX$", xl)
