"""Port of R tests/testthat/test-listing-vs-manual.R: build_listing()
against the hand-written listing layout it replaces (R's
helper-listing-manual.R).  R writes its data, its build_listing() result and
the hand-written layout (data-raw/xcheck/p5_r.R); here build_listing() is
compared with them cell for cell, and the paged document byte for byte.  R's
hand-written rule (`.hand_wrap()`) is R test code, so its side of the four
deliberate differences is R's recorded output."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out
from rtfreporter.listing import _listing_wrap_sep_word

N = "listing_vs_manual"
R = p5_json(N, "data")
# (jsonlite writes a numeric NA as "NA")
ADAE = {k: [None if v in (None, "NA") else v for v in col] for k, col in R["adae"].items()}


def _spec():
    lc = rr.listing_col
    return rr.listing_spec([
        lc("USUBJID", width=12),
        lc(["AEBODSYS", "AEDECOD"], width=24, name="COL01"),
        lc("ASTDT", name="COL02"),
        lc("ASTDY", name="COL03"),
        lc(["AESEV", "AESER", "AEREL"], width=16, name="COL04"),
        lc(["AEACN", "AEOUT"], width=18, name="COL05"),
        lc("AETOXGR", name="COL06"),
        lc(["DOSE", "DOSEPRV"], width=8, name="COL07"),
        lc("TRTA", name="COL08"),
        lc("AECONTRT", name="COL09")])


def _col(frame, name):
    j = frame.column_names.index(name)
    return [r[j] for r in frame.rows]


def _text(col):
    return ["" if v is None else str(v) for v in col]


@pytest.fixture(scope="module")
def auto():
    return rr.build_listing(ADAE, _spec())


def test_build_listing_is_rs_cell_for_cell(auto):
    assert auto.column_names == R["auto_names"]
    for name in R["auto_names"]:
        if name == ".rtf_record":
            assert [str(v) for v in _col(auto, name)] == R["auto"][name]
        else:
            assert _text(_col(auto, name)) == R["auto"][name], name


def test_it_reproduces_the_hand_written_layout(auto):
    manual = R["manual"]
    printed = [n for n in auto.column_names if n != ".rtf_record"]
    assert len(manual) == len(printed) == 19
    for m, a in zip(manual, printed, strict=True):
        assert manual[m] == _text(_col(auto, a)), (m, a)


def test_a_missing_value_is_skipped_not_a_doubled_separator(auto):
    assert not any("//" in str(v) for v in _col(auto, "COL04"))
    rows6 = [i for i, r in enumerate(_col(auto, ".rtf_record")) if r == 6]
    assert _col(auto, "COL04")[rows6[0]] == "MILD"


def test_the_gutter_columns_are_blank(auto):
    gut = [n for n in auto.column_names if n.startswith(".sp")]
    assert len(gut) == 9
    assert all(all(v == "" for v in _col(auto, g)) for g in gut)


def test_a_token_wider_than_the_column_is_hard_split():
    assert R["hand_wrap_long"] == ["", "ABCDEFGHIJKLMNOP"]
    assert _listing_wrap_sep_word("ABCDEFGHIJKLMNOP", 8, "/") == ["ABCDEFGH", "IJKLMNOP"]


def test_display_width_not_characters():
    jp = "肺腺癌ステージIIIB"
    assert all(rr.listing_disp_width(x) <= 8 for x in _listing_wrap_sep_word(jp, 8, "/"))


def test_an_empty_cell_still_occupies_its_row():
    assert _listing_wrap_sep_word("", 10, "/") == [""]
    auto = rr.build_listing({"A": ["x", None], "B": ["keep", "keep2"]}, rr.listing_spec([
        rr.listing_col("A", width=10, name="COLA"), rr.listing_col("B", name="COLB")]))
    assert _col(auto, ".rtf_record") == [1, 1, 2, 2]


def test_a_newline_in_the_data_is_honoured():
    assert _listing_wrap_sep_word("one\ntwo", 20, "/") == ["one", "two"]


def test_the_listing_renders_end_to_end_as_r():
    tbls = rr.as_rtftables(ADAE, listing=_spec(), max_rows=12)
    assert len(tbls) > 1
    assert all(t.nrows <= 12 and t.ncols == 19 for t in tbls)
    doc = rr.rtf_document(page=rr.rtf_page(orientation="landscape")).rtf_section(
        header=rr.rtf_header([["Listing 16.2.7.1"], ["Adverse Events"]])).rtf_tables(tbls)
    txt = p5_out(doc)
    assert txt == p5_golden(N, "document")
    assert "XYZ-101-0001" in txt
