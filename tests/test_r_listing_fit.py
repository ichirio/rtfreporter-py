"""Port of R tests/testthat/test-listing-fit.R: fit_listing_widths() proposes
the widths from the page and the data (#369), listing_code() hands back the
source.  Only what tests/test_listing_args.py and tests/test_listing_vs_r.py
do not cover.  Every fit is compared with R's: widths, rel_widths, labels,
the character budget and each column's demand (data-raw/xcheck/
p5b4_listing_r.R).  R's `label` attribute is pandas' ``df.attrs["labels"]``.

Not ported: "listing_spec() no longer takes a labels argument" (an unknown
keyword is a TypeError in any Python function)."""

import math

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out

pd = pytest.importorskip("pandas")

N = "listing_fit"
R = p5_json(N, "values")


def _fit_adsl():
    d = pd.DataFrame({
        "USUBJID": [f"PILOT-20{a}-10{b:02d}" for a, b in
                    zip([4] * 4 + [5] * 4 + [6] * 4, range(1, 13), strict=True)],
        "DCDECOD": ["COMPLETED", "DISCONTINUED", "ONGOING"] * 4,
        "AELOC": ["UPPER", None, "LOWER", None] * 3,
        "AEDECOD": ["HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION"] * 6,
        "AETOXGR": ["3", "4", "3", "2"] * 3})
    d.attrs["labels"] = {"USUBJID": "Unique Subject ID", "AETOXGR": "Grade at Initial Diagnosis"}
    return d


def _plain(**kw):
    return rr.listing_spec([rr.listing_col("USUBJID"),
                            rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"]),
                            rr.listing_col("AETOXGR")], **kw)


def _unlabelled():
    return pd.DataFrame({"USUBJID": ["01-701-1015", "01-701-1023"],
                         "DCDECOD": ["COMPLETED", "ONGOING"], "AELOC": ["UPPER", None],
                         "AEDECOD": ["HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION"]})


LABELS = {"USUBJID": "Unique Subject ID", "DCDECOD": "Disposition",
          "AELOC": "Location of the Event", "AEDECOD": "Preferred Term"}


def _widths(spec):
    return [cl.width for cl in spec.cols]


def _vec(v):
    return v if isinstance(v, list) else [v]


def _same(fitted, key):
    """The fit as R gives it."""
    r = R[key] if isinstance(key, str) else R[key[0]][key[1]]
    assert _widths(fitted) == _vec(r["width"])
    assert [cl.rel_width for cl in fitted.cols] == _vec(r["rel_width"])
    assert [cl.label for cl in fitted.cols] == _vec(r["label"])
    assert fitted.fit["total_width"] == r["total_width"]
    assert fitted.fit["demand"] == r["demand"]


# -- the page decides the budget -------------------------------------------------------


# R: "every column comes back with a width"
def test_every_column_comes_back_with_a_width():
    fitted = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=60)
    assert isinstance(fitted, rr.ListingSpec)
    assert all(cl.width is not None for cl in fitted.cols)
    _same(fitted, "w60")


# R: "the widths and the gutters fill the budget exactly"
def test_widths_and_gutters_fill_the_budget():
    spec = _plain()
    fitted = rr.fit_listing_widths(_fit_adsl(), spec, total_width=60)
    assert sum(_widths(fitted)) + (len(spec.cols) - 1) * spec.spacer_rel_width == 60


# R: "the gutters are counted, and dropping them frees their width"
def test_dropping_the_gutters_frees_their_width():
    wide = rr.fit_listing_widths(_fit_adsl(), _plain(spacer=False), total_width=60)
    assert sum(_widths(wide)) == 60
    _same(wide, "w60_nospacer")


# R: "a wider page gives wider columns"
def test_a_wider_page_gives_wider_columns():
    narrow = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=60)
    wide = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=120)
    assert all(w >= n for w, n in zip(_widths(wide), _widths(narrow), strict=True))
    assert sum(_widths(wide)) > sum(_widths(narrow))
    _same(wide, "w120")


# R: "the budget really does come from the paper, margins and font"
def test_the_budget_comes_from_paper_margins_and_font():
    def fit_on(**kw):
        return rr.fit_listing_widths(_fit_adsl(), _plain(), page=rr.rtf_page(**kw),
                                     font_size_half_points=16)

    a4_land = fit_on(paper_size="a4", orientation="landscape",
                     margin_left_in=0.5, margin_right_in=0.5)
    a4_port = fit_on(paper_size="a4", orientation="portrait",
                     margin_left_in=0.5, margin_right_in=0.5)
    wide_margins = fit_on(paper_size="a4", orientation="landscape",
                          margin_left_in=2, margin_right_in=2)
    assert a4_land.fit["total_width"] > a4_port.fit["total_width"]
    assert a4_land.fit["total_width"] > wide_margins.fit["total_width"]
    _same(a4_land, "a4_land")
    _same(a4_port, "a4_port")
    _same(wide_margins, "a4_wide_margins")
    small = rr.fit_listing_widths(_fit_adsl(), _plain(), page=rr.rtf_page(paper_size="a4"),
                                  font_size_half_points=12)
    big = rr.fit_listing_widths(_fit_adsl(), _plain(), page=rr.rtf_page(paper_size="a4"),
                                font_size_half_points=24)
    assert small.fit["total_width"] > big.fit["total_width"]
    _same(small, "font12")
    _same(big, "font24")


# -- what a column demands ----------------------------------------------------------------


# R: "a column with wider data gets a wider share"
def test_wider_data_gets_a_wider_share():
    w = _widths(rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=120))
    assert w[1] > w[2]


# R: "a long header does not claim a column the data does not need"
def test_a_long_header_does_not_claim_the_column():
    demand = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=120).fit["demand"]
    assert 9 <= demand["AETOXGR"] < 26


# R: "one very long value does not dominate the layout"
def test_one_long_value_does_not_dominate():
    d = _fit_adsl()
    d.loc[0, "AETOXGR"] = "X" * 200
    q = rr.fit_listing_widths(d, _plain(), total_width=120)
    assert q.fit["demand"]["AETOXGR"] < 200
    mx = rr.fit_listing_widths(d, _plain(), total_width=120, probs=1)
    assert mx.fit["demand"]["AETOXGR"] >= 200
    _same(q, "long_q")
    _same(mx, "long_max")


# R: "no column is fitted narrower than min_width"
def test_no_column_narrower_than_min_width():
    fitted = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=30, min_width=8)
    assert all(w >= 8 for w in _widths(fitted))
    _same(fitted, "min8")


# -- a width you set is a decision, not a proposal --------------------------------------------


# R: "an explicit width is kept, and the rest fit around it"
def test_an_explicit_width_is_kept():
    spec = rr.listing_spec([rr.listing_col("USUBJID", width=20),
                            rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"]),
                            rr.listing_col("AETOXGR")])
    fitted = rr.fit_listing_widths(_fit_adsl(), spec, total_width=60)
    assert _widths(fitted)[0] == 20
    assert sum(_widths(fitted)) + 2 == 60
    _same(fitted, "fixed20")


# R: "a spec whose widths are all set comes back unchanged"
def test_a_spec_with_every_width_set_is_unchanged():
    spec = rr.listing_spec([rr.listing_col("USUBJID", width=11),
                            rr.listing_col("AETOXGR", width=8)])
    assert _widths(rr.fit_listing_widths(_fit_adsl(), spec, total_width=60)) == [11, 8]


# -- validation -------------------------------------------------------------------------------------


# R: "an impossible budget is refused with an explanation"
def test_an_impossible_budget_is_refused():
    with pytest.raises(ValueError, match="cannot each be"):
        rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=8)


# R: "the arguments are validated" (min_width and probs: tests/test_listing_args.py)
def test_the_arguments_are_validated():
    spec = _plain()
    with pytest.raises(TypeError, match="DataFrame"):
        rr.fit_listing_widths([1, 2, 3], spec)
    with pytest.raises(ValueError, match="must be a listing_spec"):
        rr.fit_listing_widths(_fit_adsl(), "spec")
    body = rr.build_listing(_fit_adsl(), rr.fit_listing_widths(_fit_adsl(), spec,
                                                               total_width=60))
    with pytest.raises(ValueError, match="already been through"):
        rr.fit_listing_widths(body, spec)


# -- listing_code() -------------------------------------------------------------------------------------


def _eval(code):
    ns = {name: getattr(rr, name) for name in ("listing_spec", "listing_col")}
    exec(compile(code, "<listing_code>", "exec"), ns)
    return ns


# R: "the code round-trips: parse it and get the same widths back"
def test_the_code_round_trips():
    fitted = rr.fit_listing_widths(_fit_adsl(), _plain(), total_width=90)
    again = _eval(rr.listing_code(fitted, name="again"))["again"]
    assert isinstance(again, rr.ListingSpec)
    assert _widths(again) == _widths(fitted)
    assert [c.name for c in again.cols] == [c.name for c in fitted.cols]
    _same(fitted, "w90")


# R: "the code assigns to a name when asked"
def test_the_code_assigns_to_a_name():
    assert rr.listing_code(_plain(), name="listing").startswith("listing = listing_spec([")


# R: "only what differs from the defaults is written out"
def test_only_what_differs_from_the_defaults_is_written():
    plain = rr.listing_code(_plain())
    for arg in ("type=", "spacer=", "blank_row="):
        assert arg not in plain
    odd = rr.listing_code(_plain(spacer=False, sep=" | ", record=False))
    assert "spacer=False" in odd
    assert "sep=' | '" in odd
    assert "record=False" in odd


# R: "a multi-line label survives the round trip"
def test_a_multi_line_label_survives_the_round_trip():
    spec = rr.listing_spec([rr.listing_col("USUBJID", width=11, label="Unique\nSubject ID")])
    code = rr.listing_code(spec, name="again")
    assert "label='Unique\\nSubject ID'" in code
    assert _eval(code)["again"].cols[0].label == "Unique\nSubject ID"


# R: "the per-column settings are written out"
def test_the_per_column_settings_are_written_out():
    spec = rr.listing_spec([
        rr.listing_col("USUBJID", width=11, collapse_repeats=True),
        rr.listing_col(["AGE", "SEX"], width=8, layout="flow", name="COL02", align="center")])
    code = rr.listing_code(spec)
    for s in ("collapse_repeats=True", "layout='flow'", "name='COL02'", "align='center'",
              "['AGE', 'SEX']"):
        assert s in code


# R: "listing_code() validates its arguments"
def test_listing_code_validates_its_arguments():
    with pytest.raises(ValueError, match="must be a listing_spec"):
        rr.listing_code("spec")
    with pytest.raises(ValueError, match="non-empty string"):
        rr.listing_code(_plain(), name="")
    with pytest.raises(ValueError, match="non-negative"):
        rr.listing_code(_plain(), indent=-1)


# -- end to end --------------------------------------------------------------------------------------------


# R: "a fitted spec renders, and its widths reach the table"
def test_a_fitted_spec_renders_with_its_widths():
    fitted = rr.fit_listing_widths(
        _fit_adsl(), _plain(),
        page=rr.rtf_page(paper_size="a4", orientation="landscape",
                         margin_left_in=0.5, margin_right_in=0.5),
        font_size_half_points=16)
    pages = rr.as_rtftables(_fit_adsl(), listing=fitted)
    assert len(pages[0].column_names) == 5  # 3 columns + 2 gutters
    assert pages[0].col_rel_width == R["e2e_rel"]
    assert p5_out(pages) == p5_golden(N, "fitted_a4")


# -- fit_listing_widths(labels = ): the words for the source variables ---------------------------------------


# R: "labels supply the header when the data carries none"
def test_labels_supply_the_header():
    fitted = rr.fit_listing_widths(_unlabelled(), rr.listing_spec(
        [rr.listing_col("USUBJID", width=20)]), total_width=20, labels=LABELS)
    assert fitted.cols[0].label == "Unique Subject ID"


# R: "a joined column joins its labels, and the breaks stay automatic"
def test_a_joined_column_joins_its_labels():
    spec = rr.listing_spec([rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"], width=22)])
    fitted = rr.fit_listing_widths(_unlabelled(), spec, total_width=22, labels=LABELS)
    assert fitted.cols[0].label == "Disposition/Location of the Event/Preferred Term"
    built = rr.build_listing(_unlabelled(), fitted).listing.cols[0].label
    assert built.split("\n") == ["Disposition/", "Location of the Event/", "Preferred Term"]
    assert built == R["joined_built"]
    _same(fitted, "joined")


# R: "precedence: listing_col(label) > labels > attribute > name"
def test_label_precedence():
    d = _unlabelled()
    d.attrs["labels"] = {"USUBJID": "FROM THE DATA"}

    def fit(spec, **kw):
        return rr.fit_listing_widths(d, spec, total_width=30, **kw).cols[0].label

    assert fit(rr.listing_spec([rr.listing_col("USUBJID", width=30, label="FROM THE COLUMN")]),
               labels=LABELS) == "FROM THE COLUMN"
    assert fit(rr.listing_spec([rr.listing_col("USUBJID", width=30)]), labels=LABELS) == \
        "Unique Subject ID"
    assert fit(rr.listing_spec([rr.listing_col("USUBJID", width=30)])) == "FROM THE DATA"
    assert fit(rr.listing_spec([rr.listing_col("DCDECOD", width=30)])) == "DCDECOD"


# R: "a variable the lookup does not name still falls back"
def test_a_variable_the_lookup_does_not_name_falls_back():
    fitted = rr.fit_listing_widths(
        _unlabelled(), rr.listing_spec([rr.listing_col("USUBJID", width=20),
                                        rr.listing_col("DCDECOD", width=20)]),
        total_width=41, labels={"USUBJID": "Unique Subject ID"})
    assert [c.label for c in fitted.cols] == ["Unique Subject ID", "DCDECOD"]


# R: "the width fit measures the supplied labels"
def test_the_fit_measures_the_supplied_labels():
    spec = rr.listing_spec([rr.listing_col("AELOC"), rr.listing_col("USUBJID")], spacer=False)
    fitted = rr.fit_listing_widths(_unlabelled(), spec, total_width=30, labels=LABELS)
    assert fitted.cols[0].width >= 8
    _same(fitted, "loc_floor")


# R: "labels are validated" (R's unnamed vectors; Python's lookup is a dict)
def test_labels_are_validated():
    spec = rr.listing_spec([rr.listing_col("USUBJID")])
    for bad in ("no names", ["Unnamed"], [1, 2]):
        with pytest.raises(ValueError, match="must be a dict"):
            rr.fit_listing_widths(_unlabelled(), spec, total_width=20, labels=bad)


# -- a header is never cut mid-word -----------------------------------------------------------------------------


# R: "scaling never takes a column below what its header needs"
def test_scaling_never_goes_below_the_header():
    d = _unlabelled().assign(AETOXGR=["3", "4"])
    spec = rr.listing_spec([rr.listing_col("USUBJID"),
                            rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"]),
                            rr.listing_col("AETOXGR")])
    fitted = rr.fit_listing_widths(d, spec, total_width=60,
                                   labels={**LABELS, "AETOXGR": "Grade at Initial Diagnosis"})
    assert fitted.cols[2].width >= 9
    assert not any(ln.endswith("Diagnosi") for ln in fitted.cols[2].label.split("\n"))
    _same(fitted, "diagnosis")


# R: "the budget is still respected exactly when a floor is raised"
def test_the_budget_is_kept_when_a_floor_is_raised():
    spec = rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col("AEDECOD"),
                            rr.listing_col("AELOC")])
    fitted = rr.fit_listing_widths(_unlabelled(), spec, total_width=45, labels=LABELS)
    assert sum(_widths(fitted)) + 2 == 45
    _same(fitted, "w45")


# -- the fitted spec is a template: everything written down (#375) -----------------------------------------------


# R: "fitting writes rel_width and the label down, not just the width"
def test_fitting_writes_rel_width_and_label_down():
    fitted = rr.fit_listing_widths(
        _unlabelled(), rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col("AEDECOD")]),
        total_width=40, labels=LABELS)
    for cl in fitted.cols:
        assert cl.width is not None and cl.rel_width is not None and cl.label is not None
        assert float(cl.rel_width) == float(cl.width)
    assert fitted.cols[0].label == "Unique Subject ID"
    built = rr.build_listing(_unlabelled(), fitted).listing.cols[0].label
    assert all(w <= fitted.cols[0].width for w in rr.listing_disp_width(built.split("\n")))
    _same(fitted, "w40")


# R: "a value the author set is still never touched"
def test_a_value_the_author_set_is_never_touched():
    spec = rr.listing_spec([rr.listing_col("USUBJID", width=12, rel_width=40, label="MINE"),
                            rr.listing_col("AEDECOD")])
    fitted = rr.fit_listing_widths(_unlabelled(), spec, total_width=60, labels=LABELS)
    assert (fitted.cols[0].width, fitted.cols[0].rel_width, fitted.cols[0].label) == \
        (12, 40, "MINE")


# R: "the emitted template carries width, rel_width and label"
def test_the_template_carries_width_rel_width_and_label():
    fitted = rr.fit_listing_widths(
        _unlabelled(), rr.listing_spec([rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"])]),
        total_width=44, labels=LABELS)
    code = rr.listing_code(fitted)
    for s in ("width=", "rel_width=", "label="):
        assert s in code


# R: "the template round-trips to the same widths and headers"
def test_the_template_round_trips():
    fitted = rr.fit_listing_widths(
        _unlabelled(), rr.listing_spec([rr.listing_col("USUBJID"),
                                        rr.listing_col(["DCDECOD", "AELOC", "AEDECOD"])]),
        total_width=50, labels=LABELS)
    again = _eval(rr.listing_code(fitted, name="again"))["again"]
    assert _widths(again) == _widths(fitted)
    assert [c.label for c in again.cols] == [c.label for c in fitted.cols]
    assert p5_out(rr.as_rtftables(_unlabelled(), listing=again)) == \
        p5_out(rr.as_rtftables(_unlabelled(), listing=fitted))
    _same(fitted, "w50")


# -- header_lines: a long label buys width (#378) ------------------------------------------------------------------


LONG = {"SHORT": ["12.5", "36.2"], "OTHER": ["aaaa", "bbbb"]}
LONG_LABELS = {"SHORT": "Time since Initial Diagnosis to Date of First Dose of Study Drug (months)",
               "OTHER": "Other"}


def _fit_hl(hl):
    spec = rr.listing_spec([rr.listing_col("SHORT"), rr.listing_col("OTHER")], spacer=False)
    return rr.fit_listing_widths(LONG, spec, total_width=60, labels=LONG_LABELS,
                                 header_lines=hl)


# R: "a long label over short data asks for more than its widest token"
def test_a_long_label_asks_for_more_than_its_widest_token():
    tall, wide = _fit_hl(math.inf), _fit_hl(4)
    assert wide.cols[0].width > tall.cols[0].width
    built = [rr.build_listing(LONG, s).listing.cols[0].label for s in (tall, wide)]
    assert len(built[1].split("\n")) < len(built[0].split("\n"))
    assert built == R["hl_built"]


# R: "header_lines is a target the fit gets close to"
def test_header_lines_is_a_target():
    fitted = _fit_hl(4)
    assert len(fitted.cols[0].label.split("\n")) <= 6
    assert fitted.cols[0].width >= 15


# R: "a lower header_lines buys more width, monotonically"
def test_a_lower_header_lines_buys_more_width():
    fits = [_fit_hl(h) for h in (math.inf, 6, 4, 3)]
    w = [f.cols[0].width for f in fits]
    assert all(b >= a for a, b in zip(w, w[1:], strict=False))
    for k, f in enumerate(fits):
        _same(f, ("hl", k))


# R: "header_lines = Inf asks nothing on the header's behalf"
def test_header_lines_inf_asks_nothing_for_the_header():
    assert _fit_hl(math.inf).fit["demand"]["SHORT"] <= 10
    assert _fit_hl(4).fit["demand"]["SHORT"] > _fit_hl(math.inf).fit["demand"]["SHORT"]


# R: "header_lines never overrides a width the author set"
def test_header_lines_never_overrides_a_set_width():
    spec = rr.listing_spec([rr.listing_col("SHORT", width=8), rr.listing_col("OTHER")],
                           spacer=False)
    fitted = rr.fit_listing_widths(LONG, spec, total_width=60, labels=LONG_LABELS,
                                   header_lines=3)
    assert fitted.cols[0].width == 8


# R: "header_lines is validated" (0: tests/test_listing_args.py)
def test_header_lines_is_validated():
    with pytest.raises(ValueError, match="single number"):
        rr.fit_listing_widths(LONG, rr.listing_spec([rr.listing_col("SHORT")]), total_width=20,
                              header_lines="four")


# R: "a fractional gutter is allowed, and frees width for the columns"
def test_a_fractional_gutter_frees_width():
    cols = [rr.listing_col("SHORT"), rr.listing_col("OTHER")]
    wide = rr.fit_listing_widths(LONG, rr.listing_spec(cols, spacer_rel_width=1),
                                 total_width=40, labels=LONG_LABELS)
    hair = rr.fit_listing_widths(LONG, rr.listing_spec(cols, spacer_rel_width=0.25),
                                 total_width=40, labels=LONG_LABELS)
    assert sum(_widths(hair)) > sum(_widths(wide))
    _same(wide, "gutter1")
    _same(hair, "gutter025")


# R: "FT-LS6401 [FR-LS211]: a fitted listing prints the header the same widths
# written by hand print, for a variable label with a line break of its own and
# for one without"
@pytest.mark.parametrize("b_label, key", [("Beta\nline2", "break"), ("Beta", "plain")])
def test_ft_ls6401_a_fitted_listing_prints_as_one_by_hand(b_label, key):
    d = pd.DataFrame({"A": ["aaa", "bbb"], "B": ["cc", "dd"]})
    d.attrs["labels"] = {"A": "Alpha label words", "B": b_label}
    fit = rr.fit_listing_widths(d, rr.listing_spec([rr.listing_col(["A", "B"], name="AB")]),
                                total_width=50)
    assert fit.cols[0].width == R[f"by_hand_width_{key}"]
    by_hand = rr.listing_spec([rr.listing_col(["A", "B"], name="AB", width=fit.cols[0].width)])
    tf = rr.as_rtftables(d, listing=fit)
    th = rr.as_rtftables(d, listing=by_hand)
    assert tf[0].col_header[0].labels == th[0].col_header[0].labels
    assert p5_out(tf) == p5_out(th) == p5_golden(N, f"by_hand_{key}")
