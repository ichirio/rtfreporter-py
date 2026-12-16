"""Port of R tests/testthat/test-listing-col-features.R: listing_col()'s
headers derived from the data, the "stack" / "flow" layouts, key columns
whose repeats are blanked, labels, a listing's own ``wrap`` and
listing_wrap_code().  Only what tests/test_listing_args.py and
tests/test_listing_vs_r.py do not cover.  R's `label` attribute is pandas'
``df.attrs["labels"]`` (docs/r-differences.md).  Values R computes are
compared with R's (data-raw/xcheck/p5b4_listing_r.R).

Not ported: the table_plan() tests ("a plan listing blanks the same way",
FT-IX037, FT-IX038, FT-IX039, FT-IX040, FT-IX042, FT-IX044, FT-IX045): no
table_plan in 0.8.x.  "the template has not drifted from the rule it was
copied from" compares R's generated template file with the deparsed
functions; Python reads the live source, so there is nothing to drift.
FT-IX043 calls R's internal .page_by_runs() on a table's stub label rows."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out
from rtfreporter.listing import _listing_wrap_sep_word

pd = pytest.importorskip("pandas")

N = "listing_col_features"
R = p5_json(N, "values")


def _adsl():
    d = pd.DataFrame({
        "USUBJID": ["01-701-1015", "01-701-1015", "01-701-1023"],
        "AGE": ["40", "40", "63"], "SEX": ["F", "F", "M"],
        "AEDECOD": ["HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION", "SKIN ULCER"],
        "VISIT": ["SCREENING", "WEEK 4", "SCREENING"]})
    d.attrs["labels"] = {"USUBJID": "Unique Subject Identifier", "AGE": "Age",
                         "SEX": "Sex", "AEDECOD": "Preferred Term"}
    return d


def _labels_of(body):
    return [cl.label for cl in body.listing.cols]


def _lab_of(spec, data=None, j=0):
    return rr.build_listing(_adsl() if data is None else data, spec).listing.cols[j].label


def _col(body, name):
    j = body.column_names.index(name)
    return [r[j] for r in body.rows]


def _printed(v):
    return ["" if x is None else str(x) for x in v]


def _pages(pages):
    """Each page as {column: values}, as the R side writes it."""
    return [{nm: _printed(r[j] for r in p.rows) for j, nm in enumerate(p.column_names)}
            for p in pages]


def _spec(*cols, **kw):
    return rr.listing_spec(list(cols), **kw)


BARE = {"spacer": False, "blank_row": False, "record": False}


# -- the header comes from the data -------------------------------------------------


# R: "an omitted label is derived from the columns' label attributes"
def test_an_omitted_label_comes_from_the_label_attributes():
    body = rr.build_listing(_adsl(), _spec(rr.listing_col("AEDECOD", width=20)))
    assert _labels_of(body) == ["Preferred Term"]


# R: "a column with no label attribute falls back to its name"
def test_no_label_falls_back_to_the_name():
    body = rr.build_listing(_adsl(), _spec(rr.listing_col("VISIT", width=20)))
    assert _labels_of(body) == ["VISIT"]


# R: "several source columns give one label per line, separator kept"
def test_several_columns_give_one_label_per_line():
    body = rr.build_listing(_adsl(), _spec(rr.listing_col(["AGE", "SEX"], width=20)))
    assert _labels_of(body) == ["Age/\nSex"]


# R: "a derived header is wrapped to the column, so it cannot be wider"
def test_a_derived_header_is_wrapped_to_the_column():
    lab = _lab_of(_spec(rr.listing_col("USUBJID", width=8)))
    assert lab == R["usubjid_w8"]
    lines = lab.split("\n")
    assert len(lines) > 1
    assert all(w <= 8 for w in rr.listing_disp_width(lines))


# R: "a label the author laid out is used exactly as written"
def test_a_label_laid_out_by_the_author_is_kept():
    spec = _spec(rr.listing_col("AEDECOD", width=6, label=["A header the", "author wrote"]))
    assert _labels_of(rr.build_listing(_adsl(), spec)) == ["A header the\nauthor wrote"]


# R: "label = \"\" asks for a deliberately empty header"
def test_an_empty_label_is_an_empty_header():
    assert _labels_of(rr.build_listing(_adsl(), _spec(rr.listing_col("AEDECOD", label="")))) \
        == [""]


# R: "the derived header reaches the rendered table"
def test_the_derived_header_reaches_the_table():
    pages = rr.as_rtftables(_adsl(), listing=_spec(rr.listing_col("AEDECOD", width=20),
                                                   rr.listing_col("VISIT", width=12)))
    labels = pages[0].col_header[0].labels
    assert [labels[0], labels[2]] == ["Preferred Term", "VISIT"]
    assert p5_out(pages) == p5_golden(N, "derived_header")


# -- layout: stack / flow --------------------------------------------------------------


# R: "\"stack\" breaks after every separator, \"flow\" fills the line"
def test_stack_breaks_flow_fills():
    assert _listing_wrap_sep_word("40/F", 20, "/", "stack") == ["40/", "F"]
    assert _listing_wrap_sep_word("40/F", 20, "/", "flow") == ["40/F"]


# R: "\"flow\" still breaks once the line is full"
def test_flow_breaks_once_the_line_is_full():
    assert _listing_wrap_sep_word("40/F/SCREENING/COMPLETED", 12, "/", "flow") == \
        ["40/F/", "SCREENING/", "COMPLETED"]


# R: "with no width there is nothing to lay out, under either layout"
def test_no_width_no_layout():
    assert _listing_wrap_sep_word("40/F", None, "/", "stack") == ["40/F"]
    assert _listing_wrap_sep_word("40/F", None, "/", "flow") == ["40/F"]


# R: "layout is per column, and the listing's own is the default"
def test_layout_per_column_and_the_listing_default():
    d = {"AGE": ["40"], "SEX": ["F"]}
    body = rr.build_listing(d, _spec(
        rr.listing_col(["AGE", "SEX"], width=20, name="A"),
        rr.listing_col(["AGE", "SEX"], width=20, layout="flow", name="B"), **BARE))
    assert _col(body, "A") == ["40/", "F"]
    assert _col(body, "B") == ["40/F", ""]
    body2 = rr.build_listing(d, _spec(rr.listing_col(["AGE", "SEX"], width=20),
                                      layout="flow", **BARE))
    assert [r[0] for r in body2.rows] == ["40/F"]


# R: "layout is validated"
def test_layout_is_validated():
    with pytest.raises(ValueError, match="should be one of"):
        rr.listing_col("A", layout="sideways")
    with pytest.raises(ValueError, match="should be one of"):
        rr.listing_spec("A", layout="sideways")


# -- collapse_repeats ------------------------------------------------------------------


def _key_spec():
    return _spec(rr.listing_col("USUBJID", width=12, collapse_repeats=True),
                 rr.listing_col("AEDECOD", width=16))


# R: "a marked column is carried down its record's rows"
def test_a_marked_column_is_carried_down_its_record():
    body = rr.build_listing(_adsl(), _key_spec())
    exp = R["carried"]
    assert _col(body, "USUBJID") == exp["USUBJID"]
    assert _col(body, "AEDECOD") == exp["AEDECOD"]
    rec = _col(body, ".rtf_record")
    rows = [i for i, r in enumerate(rec) if r == 2]
    assert len(rows) - 1 == 3
    assert all(_col(body, "USUBJID")[i] == "01-701-1015" for i in rows)  # its blank too (#742)


# R: "records of the same value print it once, their blank rows between (#742)"
def test_records_of_the_same_value_print_it_once():
    d = {"USUBJID": ["S1", "S1", "S2", "S2"], "AEDECOD": ["Cough", "Headache", "Nausea", "Rash"]}
    spec = _spec(rr.listing_col("USUBJID", label="Subject", collapse_repeats=True),
                 rr.listing_col("AEDECOD", label="Term"))
    assert spec.blank_row is True
    t = rr.as_rtftables(d, listing=spec)[0]
    ids = _printed(r[t.column_names.index("USUBJID")] for r in t.rows)
    assert [x for x in ids if x] == ["S1", "S2"]
    assert _printed(r[t.column_names.index("AEDECOD")] for r in t.rows) == \
        ["Cough", "", "Headache", "", "Nausea", "", "Rash", ""]


# R: "an unmarked column is padded with blanks, as before"
def test_an_unmarked_column_is_padded():
    body = rr.build_listing(_adsl(), _spec(rr.listing_col("USUBJID", width=12),
                                           rr.listing_col("AEDECOD", width=16)))
    rec = _col(body, ".rtf_record")
    assert [v for v, r in zip(_col(body, "USUBJID"), rec, strict=True) if r == 2] == \
        ["01-701-1015", "", "", ""]


# R: "a cell that already wraps is not carried down"
def test_a_cell_that_wraps_is_not_carried_down():
    d = {"A": ["AAAA BBBB CCCC"], "B": ["x\ny\nz"]}
    body = rr.build_listing(d, _spec(rr.listing_col("A", width=4, collapse_repeats=True),
                                     rr.listing_col("B", width=4), **BARE))
    assert _col(body, "A") == ["AAAA", "BBBB", "CCCC"]


# R: "as_rtftables blanks the repeats the marked column carried"
def test_as_rtftables_blanks_the_carried_repeats():
    pages = rr.as_rtftables(_adsl(), listing=_key_spec())
    assert _pages(pages) == R["carried_pages"]
    ids = _printed(r[0] for r in pages[0].rows)
    assert [x for x in ids if x] == ["01-701-1015", "01-701-1023"]


WRAP_KEYS = {"TRT": ["Placebo", "Xanomeline High Dose", "Xanomeline High Dose"],
             "SUBJ": ["S-1", "S-2", "S-3"], "TERM": ["A", "B", "C"]}


def _wrap_spec(trt_width=12, blank_row=True):
    return _spec(rr.listing_col("TRT", width=trt_width, collapse_repeats=True),
                 rr.listing_col("SUBJ", width=8, collapse_repeats=True),
                 rr.listing_col("TERM", width=8), blank_row=blank_row)


# R: "with no wrap the blanking is what it always was"
def test_with_no_wrap_the_blanking_is_as_before():
    pages = rr.as_rtftables(WRAP_KEYS, listing=_wrap_spec(trt_width=22))
    assert _pages(pages) == R["no_wrap"]
    p = _pages(pages)[0]
    assert [x for x in p["SUBJ"] if x] == ["S-1", "S-2", "S-3"]
    assert p["TRT"].count("Xanomeline High Dose") == 1


# R: "without blank rows, a key still collapses across records"
def test_without_blank_rows_a_key_still_collapses():
    d = {**WRAP_KEYS, "SUBJ": ["S-1", "S-2", "S-2"]}
    pages = rr.as_rtftables(d, listing=_wrap_spec(trt_width=22, blank_row=False))
    assert _pages(pages)[0]["SUBJ"] == ["S-1", "S-2", ""]
    assert _pages(pages) == R["no_blank"]


# R: "a record continued on the next page shows its key again"
def test_a_continued_record_shows_its_key_again():
    d = {"TRT": ["Xanomeline High Dose"], "SUBJ": ["S-9"],
         "TERM": ["a long term that wraps over several lines"]}
    pages = rr.as_rtftables(d, listing=_wrap_spec(), max_rows=3, split="rows", split_rows=[2])
    assert len(pages) > 1
    for p in _pages(pages):
        assert p["SUBJ"][0] == "S-9"
        assert sum(1 for x in p["SUBJ"] if x) == 1
    assert _pages(pages) == R["continued"]


# R: "FT-IX041 [FR-IX414]: first_rows does not cut a listing record, and the
# record that opens the next page shows its keys"
def test_ft_ix041_first_rows_does_not_cut_a_record():
    d = {"SOC": ["Infections and disorders"] * 4,
         "TERM": ["a b c d e f g h", "a b c d e f g h", "a b c d", "a"],
         "SUBJ": ["S1", "S2", "S3", "S4"]}
    spec = _spec(rr.listing_col("SOC", width=12, collapse_repeats=True),
                 rr.listing_col("TERM", width=4), rr.listing_col("SUBJ", width=4))
    x = _pages(rr.as_rtftables(d, listing=spec, max_rows=40, first_rows=7))
    assert len(x) > 1
    assert [s for s in x[0]["SUBJ"] if s] == ["S1"]
    assert [s for s in x[1]["SUBJ"] if s][0] == "S2"
    assert x[1]["SOC"][0] and x[1]["SUBJ"][0]
    assert x == R["first_rows"]


# R: "a caller's own collapse_repeats wins over the marked columns"
def test_a_callers_collapse_repeats_wins():
    pages = rr.as_rtftables(_adsl(), listing=_key_spec(), collapse_repeats="AEDECOD")
    ids = _printed(r[0] for r in pages[0].rows)
    assert sum(1 for x in ids if x) > 3
    assert _pages(pages) == R["own_collapse"]


# -- label: a vector is the lines, a string is words to lay out (#380) -------------------


# R: "a character vector is one line per element"
def test_a_list_label_is_one_line_per_element():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", width=15, label=["Unique", "Subject ID"]))) \
        == "Unique\nSubject ID"


# R: "a vector is a layout, so it is not re-wrapped"
def test_a_list_label_is_not_rewrapped():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", width=4, label=["A", "BBBB CCCC"]))) \
        == "A\nBBBB CCCC"


# R: "a single string is laid out at the width"
def test_a_string_label_is_laid_out_at_the_width():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", width=16,
                                        label="Preferred term of the event"))) \
        == "Preferred term\nof the event"


# R: "a single string with no width is left as one line"
def test_a_string_label_with_no_width_is_one_line():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", label="Preferred term of the event"))) \
        == "Preferred term of the event"


# R: "a string carrying its own breaks is a layout too"
def test_a_string_with_its_own_breaks_is_a_layout():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", width=8,
                                        label="Preferred term\nof the event"))) \
        == "Preferred term\nof the event"


# R: "the layout rule is the cells' rule: separator, words, hard split"
def test_the_label_layout_is_the_cells_rule():
    assert _lab_of(_spec(rr.listing_col("AEDECOD", width=22,
                                        label="COMPLETED/UPPER/HYPERGLYCAEMIA"))) \
        == "COMPLETED/UPPER/\nHYPERGLYCAEMIA"
    lab = _lab_of(_spec(rr.listing_col("AEDECOD", width=8, label="Immunohistochemistry")))
    assert lab == R["immuno"]
    assert all(w <= 8 for w in rr.listing_disp_width(lab.split("\n")))


# R: "label is validated" (R's 1:2, character(0), c("a", NA))
def test_label_is_validated():
    for bad in ([1, 2], [], ["a", None]):
        with pytest.raises(ValueError, match="list of header lines"):
            rr.listing_col("A", label=bad)


# -- listing_wrap() ----------------------------------------------------------------------


# R: "listing_wrap() applies the rule and returns the lines"
def test_listing_wrap_applies_the_rule():
    assert rr.listing_wrap("COMPLETED/UPPER/HYPERGLYCAEMIA", 22) == \
        ["COMPLETED/", "UPPER/", "HYPERGLYCAEMIA"]
    assert rr.listing_wrap("40/F", 20, layout="flow") == ["40/F"]
    got = rr.listing_wrap("Immunohistochemistry", 8)
    assert got == R["wrap_immuno"]
    assert all(w <= 8 for w in rr.listing_disp_width(got))


# R: "listing_wrap() composes with a vector label"
def test_listing_wrap_composes_with_a_list_label():
    spec = _spec(rr.listing_col("AEDECOD", width=16,
                                label=rr.listing_wrap("Preferred term of the event", 16)))
    assert _lab_of(spec) == "Preferred term\nof the event"


# R: "listing_wrap() validates its arguments"
def test_listing_wrap_validates_its_arguments():
    with pytest.raises(ValueError, match="single string"):
        rr.listing_wrap("a", 10, sep=["/", "-"])
    with pytest.raises(ValueError, match="positive number"):
        rr.listing_wrap("a", -1)


# -- a derived header breaks where the data breaks (#384) ---------------------------------


def _pair(width, layout):
    d = pd.DataFrame({"SEX": ["Female", "Male"], "AGE": ["18", "72"]})
    d.attrs["labels"] = {"SEX": "Sex", "AGE": "Age"}
    b = rr.build_listing(d, _spec(rr.listing_col(["SEX", "AGE"], width=width, layout=layout),
                                  **BARE))
    return [r[0] for r in b.rows][:2], b.listing.cols[0].label.split("\n")


# R: "stacked: the header breaks at the separator, as the cell does"
def test_stacked_header_breaks_at_the_separator():
    cell, head = _pair(9, "stack")
    assert cell == ["Female/", "18"]
    assert head == ["Sex/", "Age"]


# R: "flowed: a cell on one line gets a header on one line"
def test_flowed_header_on_one_line():
    cell, head = _pair(9, "flow")
    assert cell[0] == "Female/18"
    assert head == ["Sex/Age"]


# R: "a flowed header used to stay stacked -- two labels can share a line"
def test_two_flowed_labels_share_a_line():
    assert len(_pair(20, "flow")[1]) == 1
    assert len(_pair(20, "stack")[1]) == 2


# R: "stacked headers are unchanged by the join"
def test_stacked_headers_unchanged_by_the_join():
    assert _lab_of(_spec(rr.listing_col(["AGE", "SEX"], width=4))) == "Age/\nSex"


# -- listing_spec(wrap = ): a listing's own splitter ---------------------------------------


def _by_pipe(text, width, sep, layout):
    # R's strsplit(): no empty piece after a trailing "|"
    parts = str(text).split("|")
    return parts[:-1] if len(parts) > 1 and parts[-1] == "" else parts


# R: "a custom wrap lays out the cells and the headers alike"
def test_a_custom_wrap_lays_out_cells_and_headers():
    spec = _spec(rr.listing_col("A", width=20, label="X|Y|Z"), sep="|", wrap=_by_pipe, **BARE)
    b = rr.build_listing({"A": ["a|b|c"]}, spec)
    assert _col(b, "A") == ["a", "b", "c"]
    assert b.listing.cols[0].label == "X\nY\nZ"


# R: "a custom wrap is used for a DERIVED header too"
def test_a_custom_wrap_for_a_derived_header():
    d = pd.DataFrame({"A": ["a"], "B": ["b"]})
    d.attrs["labels"] = {"A": "Alpha", "B": "Beta"}
    spec = _spec(rr.listing_col(["A", "B"], width=20), sep="|", wrap=_by_pipe, **BARE)
    assert rr.build_listing(d, spec).listing.cols[0].label == "Alpha\nBeta"


# R: "wrap is validated, and its contract enforced"
def test_wrap_is_validated_and_its_contract_enforced():
    with pytest.raises(ValueError, match="must be a function"):
        rr.listing_spec("A", wrap="nope")
    with pytest.raises(ValueError, match="four arguments"):
        rr.listing_spec("A", wrap=lambda x: x)
    spec = _spec(rr.listing_col("A", width=5), wrap=lambda text, width, sep, layout: 42, **BARE)
    with pytest.raises(ValueError, match="non-empty list"):
        rr.build_listing({"A": ["x"]}, spec)


# R: "the cell path enforces the contract too, not just the header"
def test_the_cell_path_enforces_the_contract():
    spec = _spec(rr.listing_col("A", width=5, label=["A", "B"]),
                 wrap=lambda text, width, sep, layout: 42, **BARE)
    with pytest.raises(ValueError, match="non-empty list"):
        rr.build_listing({"A": ["x"]}, spec)


# R: "wrap = listing_wrap is a no-op, so it can be delegated to"
def test_wrap_listing_wrap_is_a_no_op():
    d = pd.DataFrame({"SEX": ["Female"], "AGE": ["18"]})
    d.attrs["labels"] = {"SEX": "Sex", "AGE": "Age"}

    def build(**kw):
        b = rr.build_listing(d, _spec(rr.listing_col(["SEX", "AGE"], width=9), **BARE, **kw))
        return [r[0] for r in b.rows], b.listing.cols[0].label

    assert build(wrap=rr.listing_wrap) == build()

    def shout(text, width, sep, layout):
        return [s.upper() for s in rr.listing_wrap(text, width, sep, layout)]

    cells, label = build(wrap=shout)
    assert cells == [c.upper() for c in build()[0]]
    assert label == build()[1].upper()


# -- listing_wrap_code(): the rule as source --------------------------------------------------


def _exec(src):
    ns: dict = {}
    exec(compile(src, "<wrap>", "exec"), ns)
    return ns


# R: "the emitted rule is self-contained and IS the shipped rule"
def test_the_emitted_rule_is_the_shipped_rule():
    src = rr.listing_wrap_code("my_wrap")
    assert "rtfreporter.listing" not in src
    assert "_listing_" not in src
    assert "listing_disp_width(" in src
    ns = _exec(src)
    assert {"my_wrap", "my_wrap_flow", "my_wrap_words"} <= set(ns)
    txt = ["COMPLETED/UPPER/HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION",
           "日本語の長い記述/A", "a\nb", "",
           "SUPERCALIFRAGILISTIC"]
    for w in (None, 6, 12, 40):
        for lay in ("stack", "flow"):
            for t in txt:
                assert ns["my_wrap"](t, w, "/", lay) == rr.listing_wrap(t, w, "/", lay), (t, w, lay)


# R: "what it emits can be handed straight back as `wrap`"
def test_what_it_emits_can_be_handed_back_as_wrap():
    ns = _exec(rr.listing_wrap_code("edited"))
    d = {"AEDECOD": ["ACUTE KIDNEY INJURY"]}
    plain = _spec(rr.listing_col("AEDECOD", width=12, label="H"), **BARE)
    edited = _spec(rr.listing_col("AEDECOD", width=12, label="H"), wrap=ns["edited"], **BARE)
    assert rr.build_listing(d, edited).rows == rr.build_listing(d, plain).rows


# R: "the source keeps its comments, which is the point of copying it"
def test_the_source_keeps_its_comments():
    lines = rr.listing_wrap_code().split("\n")
    assert any(ln.strip().startswith("#") for ln in lines[9:])
    assert "#364" in "\n".join(lines)


# R: "the header names the entry function and states the contract"
def test_the_header_names_the_entry_function_and_the_contract():
    src = rr.listing_wrap_code("house_rule")
    assert "wrap=house_rule" in src
    assert "text, width, sep, layout" in src
    assert rr.__version__ in src


# R: "the helpers are named after `name`, so two rules can coexist"
def test_two_rules_can_coexist():
    ns = _exec(rr.listing_wrap_code("alpha"))
    ns.update(_exec(rr.listing_wrap_code("beta")))
    assert {"alpha", "alpha_words", "beta", "beta_words"} <= set(ns)
    assert ns["alpha"]("A/B", 3, "/", "stack") == ns["beta"]("A/B", 3, "/", "stack")


# R: "listing_wrap_code() validates `name`"
def test_listing_wrap_code_validates_name():
    for bad in (["a", "b"], "", "2fast"):
        with pytest.raises(ValueError, match="identifier"):
            rr.listing_wrap_code(bad)


# -- the measurements the rule is built on ------------------------------------------------------


# R: "listing_disp_width() counts columns, not characters"
def test_listing_disp_width_counts_columns():
    assert rr.listing_disp_width(["ABC", "あいう"]) == [3, 6]
    assert rr.listing_disp_width([None, ""]) == [0, 0]
    assert rr.listing_disp_width(42) == 2


# R: "listing_take() gives the longest prefix that fits"
def test_listing_take_gives_the_longest_prefix():
    assert rr.listing_take("HYPERGLYCAEMIA", 6) == "HYPERG"
    assert rr.listing_take("あいう", 4) == "あい"
    assert rr.listing_take("", 5) == ""
    assert rr.listing_take("あ", 1) == "あ"


# R: "listing_split_after() keeps the separator on the line it closes"
def test_listing_split_after_keeps_the_separator():
    assert rr.listing_split_after("COMPLETED/UPPER", "/") == ["COMPLETED/", "UPPER"]
    assert rr.listing_split_after("a.b", ".") == ["a.", "b"]
    assert rr.listing_split_after("a/b", "") == ["a/b"]
    assert rr.listing_split_after("a/b", None) == ["a/b"]


# R: "the emitted rule shares them rather than carrying a copy"
def test_the_emitted_rule_shares_the_measurements():
    src = rr.listing_wrap_code("shared")
    assert "shared_disp_width" not in src
    assert "listing_disp_width(" in src
    assert "listing_split_after(" in src


# R: "the measures and listing_wrap() refuse what is not one string or one width (#764)"
def test_the_measures_refuse_what_is_not_one_value():
    with pytest.raises(ValueError, match="`x` must be one string"):
        rr.listing_take(["a", "b"], 3)
    with pytest.raises(ValueError, match="`x` must be one string"):
        rr.listing_take(None, 3)
    with pytest.raises(ValueError, match="`width` must be one number"):
        rr.listing_take("abc", None)
    with pytest.raises(ValueError, match="`width` must be one number"):
        rr.listing_take("abc", [1, 2])
    assert rr.listing_take("abc", 0) == "a"
    with pytest.raises(ValueError, match="`text` must be one string"):
        rr.listing_split_after(["a/b", "c"], "/")
    with pytest.raises(ValueError, match="`text` must be one string"):
        rr.listing_split_after(None, "/")
    with pytest.raises(ValueError, match="`sep` must be one string"):
        rr.listing_split_after("a/b", ["/", "-"])
    assert rr.listing_split_after("a/b", None) == ["a/b"]
    with pytest.raises(ValueError, match="`width` must be a single positive number"):
        rr.listing_wrap("a b", float("nan"))
    # a wrap rule may take the four arguments through *args
    assert isinstance(rr.listing_spec("A", wrap=lambda text, width, *a: [text]), rr.ListingSpec)
    with pytest.raises(ValueError, match="four arguments"):
        rr.listing_spec("A", wrap=lambda text, width: text)
