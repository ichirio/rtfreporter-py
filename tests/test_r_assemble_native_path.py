"""Port of R tests/testthat/test-assemble-native-path.R.  R stops early when
a path has a character the session's native encoding cannot hold (a Japanese
name in a C locale).  Python's paths are Unicode whatever the locale, so the
case cannot arise (docs/r-differences.md); what is checked here is that such
a path simply works."""

import rtfreporter as rr

KANJI = "誦験"


def _mk(d, name):
    f = d / name
    rr.generate_rtfreport(
        rr.rtf_document().rtf_tables(rr.rtftable({"Parameter": ["Age"], "Value": ["75.1"]})),
        str(f))
    return str(f)


def test_a_non_ascii_output_and_input_path_work(tmp_path):
    f1, f2 = _mk(tmp_path, "t1.rtf"), _mk(tmp_path, f"{KANJI}.rtf")
    out = tmp_path / f"{KANJI}-book.rtf"
    rr.assemble_rtf([f1, f2], str(out))
    assert out.exists()


def test_a_non_ascii_folder_assembles(tmp_path):
    d = tmp_path / KANJI
    d.mkdir()
    _mk(d, "t1.rtf")
    _mk(d, "t2.rtf")
    spec = rr.assemble_folder(str(d))
    assert len(spec) == 2
