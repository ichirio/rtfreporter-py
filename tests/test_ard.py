"""ard() / Ard: the basic API (values are compared with R in test_ard_vs_r.py)."""

import pytest

import rtfreporter as rr

DATA = {"arm": ["B", "A", "B", "A"], "age": [10, 20, 30, 40]}


def test_ids_are_columns_only_when_given():
    plain = rr.ard(DATA, by="arm", operations=[rr.Summary("age")])
    assert plain.columns[0] == "group1"
    assert not {"output_id", "analysis_id", "population_id"} & set(plain.columns)
    tagged = rr.ard(DATA, by="arm", operations=[rr.Summary("age")],
                    population_id="SAF", output_id="T1")
    assert tagged.columns[:3] == ("output_id", "population_id", "group1")
    assert {r["output_id"] for r in tagged.to_records()} == {"T1"}


def test_cards_column_order_and_header_n_rows():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age", stats=["N", "mean"])])
    assert a.columns == ("group1", "group1_level", "variable", "variable_level", "context",
                         "stat_name", "stat_label", "stat", "fmt_fun", "warning", "error")
    rec = a.to_records()
    assert [(r["group1_level"], r["stat_name"], r["stat"]) for r in rec[:4]] == [
        ("A", "N", 2), ("A", "mean", 30.0), ("B", "N", 2), ("B", "mean", 20.0)]
    header = [r for r in rec if r["context"] != "summary"]
    assert header[0]["variable"] == "arm" and header[0]["variable_level"] == "A"
    assert header[-1]["variable"] == "..ard_total_n.." and header[-1]["stat"] == 4


def test_level_order_from_levels_and_empty_level():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age", stats="N")],
               levels={"arm": ["B", "A", "C"]})
    got = [(r["group1_level"], r["stat"]) for r in a.to_records() if r["context"] == "summary"]
    assert got == [("B", 2), ("A", 2), ("C", 0)]
    with pytest.raises(ValueError, match="outside `levels`"):
        rr.ard(DATA, by="arm", operations=[rr.Summary("age")], levels={"arm": ["A"]})


def test_operations_keep_their_order():
    a = rr.ard(DATA, operations=[rr.Summary("age", stats=["max"]), rr.Summary("age", stats=["min"])])
    assert [r["stat_name"] for r in a.to_records()][:2] == ["max", "min"]


def test_no_by_gives_total_only():
    a = rr.ard(DATA, operations=[rr.Summary("age", stats=["N"])])
    assert "group1" not in a.columns
    assert a.to_records()[-1]["stat"] == 4


def test_quartiles_and_sd_follow_r():
    a = rr.ard({"x": [1, 2, 3, 4]}, operations=[rr.Summary("x")])
    s = {r["stat_name"]: r["stat"] for r in a.to_records() if r["context"] == "summary"}
    assert (s["p25"], s["median"], s["p75"]) == (1.5, 2.5, 3.5)
    one = rr.ard({"x": [5]}, operations=[rr.Summary("x", stats=["sd"])])
    assert one.to_records()[0]["stat"] is None


def test_ard_is_a_table_input():
    from rtfreporter._inputs import read_input

    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age", stats="N")])
    rd = read_input(a)
    assert rd.column_names == list(a.columns) and len(rd.rows) == len(a)


def test_arguments_are_checked():
    with pytest.raises(ValueError, match="not in `data`"):
        rr.ard(DATA, by="zzz", operations=[rr.Summary("age")])
    with pytest.raises(TypeError, match="operations"):
        rr.ard(DATA, operations=[])
    with pytest.raises(ValueError, match="`stats` must be"):
        rr.Summary("age", stats=["mode"])


def test_pandas_categorical_order_is_kept():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"arm": pd.Categorical(["A", "B", "A"], categories=["B", "A", "C"]),
                       "age": [1, 2, 3]})
    a = rr.ard(df, by="arm", operations=[rr.Summary("age", stats="N")])
    assert [r["group1_level"] for r in a.to_records() if r["context"] == "summary"] == ["B", "A", "C"]
    assert a.to_pandas().shape[0] == len(a)


def test_polars_enum_order_is_kept():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({"arm": pl.Series(["A", "B"], dtype=pl.Enum(["B", "A"])), "age": [1, 2]})
    a = rr.ard(df, by="arm", operations=[rr.Summary("age", stats="N")])
    assert [r["group1_level"] for r in a.to_records() if r["context"] == "summary"] == ["B", "A"]


def test_plain_inputs_have_no_levels():
    assert dict(rr.ard(DATA, by="arm", operations=[rr.Summary("age")]).levels) == {
        "arm": ("A", "B")}


# ------------------------------------------------------------------ Count

CDATA = {"arm": ["A", "A", "A", "B", "B", None], "sex": ["F", "M", "F", "M", None, "F"]}


def _count(a):
    return [(r["group1_level"], r["variable_level"], r["stat_name"], r["stat"])
            for r in a.to_records() if r["context"].startswith("tabulate") and r["variable"] == "sex"]


def test_count_gives_n_N_p_per_level():
    a = rr.ard(CDATA, by="arm", operations=[rr.Count("sex")])
    assert _count(a) == [
        ("A", "F", "n", 2), ("A", "F", "N", 3), ("A", "F", "p", 2 / 3),
        ("A", "M", "n", 1), ("A", "M", "N", 3), ("A", "M", "p", 1 / 3),
        ("B", "F", "n", 0), ("B", "F", "N", 1), ("B", "F", "p", 0.0),
        ("B", "M", "n", 1), ("B", "M", "N", 1), ("B", "M", "p", 1.0)]
    first = a.to_records()[0]
    assert (first["stat_label"], first["fmt_fun"]) == ("n", 0)


def test_count_declared_level_and_selected_values():
    a = rr.ard(CDATA, by="arm", operations=[rr.Count("sex")], levels={"sex": ["M", "F", "X"]})
    assert [x[1] for x in _count(a)][:9:3] == ["M", "F", "X"]
    assert ("A", "X", "n", 0) in _count(a)
    b = rr.ard(CDATA, by="arm", operations=[rr.Count("sex", values={"sex": "M"})])
    assert {(x[0], x[1], x[2]): x[3] for x in _count(b)} == {
        ("A", "M", "n"): 1, ("A", "M", "N"): 3, ("A", "M", "p"): 1 / 3,
        ("B", "M", "n"): 1, ("B", "M", "N"): 1, ("B", "M", "p"): 1.0}
    assert {r["context"] for r in b.to_records() if r["variable"] == "sex"} == {"tabulate_value"}


def test_count_and_summary_in_one_list_keep_their_order():
    d = {"arm": ["A", "B"], "age": [1, 2], "sex": ["F", "M"]}
    a = rr.ard(d, by="arm", operations=[rr.Count("sex"), rr.Summary("age", stats="N")])
    ctx = [r["context"] for r in a.to_records()]
    assert ctx.index("tabulate") < ctx.index("summary")
    assert sum(1 for r in a.to_records() if r["variable"] == "..ard_total_n..") == 1


def test_count_denominators():
    rows = {(r["group1_level"], r["variable_level"]): r["stat"]
            for r in rr.ard(CDATA, by="arm", operations=[rr.Count("sex", denominator="row")]).to_records()
            if r["variable"] == "sex" and r["stat_name"] == "N"}
    assert rows[("A", "F")] == rows[("B", "F")] == 2
    frame = {"arm": ["A"] * 4 + ["B"] * 2}
    a = rr.ard(CDATA, by="arm", operations=[rr.Count("sex", denominator=frame)])
    assert [x[3] for x in _count(a) if x[2] == "N"] == [4, 4, 2, 2]


def test_count_arguments_are_checked():
    with pytest.raises(ValueError, match="denominator"):
        rr.Count("sex", denominator="total")
    with pytest.raises(ValueError, match="not in `variables`"):
        rr.Count("sex", values={"arm": "A"})
    with pytest.raises(ValueError, match="not a level"):
        rr.ard(CDATA, by="arm", operations=[rr.Count("sex", values={"sex": "Z"})])
    with pytest.raises(ValueError, match="outside `levels`"):
        rr.ard(CDATA, by="arm", operations=[rr.Count("sex")], levels={"sex": ["F"]})
    assert rr.Count("sex") == rr.Count(["sex"])


def test_count_pandas_categorical_and_bool_levels():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"arm": ["A", "A"], "sex": pd.Categorical(["F", "F"], categories=["M", "F"]),
                       "flag": [True, True]})
    a = rr.ard(df, by="arm", operations=[rr.Count(["sex", "flag"])])
    got = [(r["variable"], r["variable_level"]) for r in a.to_records()
           if r["stat_name"] == "n" and r["variable"] in ("sex", "flag")]
    assert got == [("sex", "M"), ("sex", "F"), ("flag", False), ("flag", True)]


def test_levels_from_levels_observed_unobserved_and_bool():
    data = {"arm": ["B", "A", "A"], "sex": ["F", "M", "F"], "flag": [True, True, True],
            "age": [1, 2, 3]}
    ops = [rr.Count(["sex", "flag"]), rr.Summary("age", stats="N")]
    a = rr.ard(data, by="arm", operations=ops, levels={"sex": ["M", "F", "U"]})
    assert dict(a.levels) == {"arm": ("A", "B"), "sex": ("M", "F", "U"),
                              "flag": (False, True)}
    b = rr.ard(data, by="arm", operations=ops, levels={"arm": ["B", "A", "Z"]})
    assert b.levels["arm"] == ("B", "A", "Z")
    assert [r["group1_level"] for r in b.to_records() if r["context"] == "summary"] == ["B", "A", "Z"]
    assert b.levels["sex"] == ("F", "M")


def test_levels_are_read_only():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age", stats="N")])
    with pytest.raises(TypeError):
        a.levels["arm"] = ("X",)
    assert isinstance(a.levels["arm"], tuple)
    assert rr.Ard(["x"], [(1,)]).levels == {}


def test_merge_levels_names_the_variable():
    from rtfreporter.ard._core import _merge_levels

    assert _merge_levels({"a": ("x", "y")}, {"a": ("x", "y"), "b": (1,)}) == {
        "a": ("x", "y"), "b": (1,)}
    with pytest.raises(ValueError, match="`a`"):
        _merge_levels({"a": ("x", "y")}, {"a": ("y", "x")})
    with pytest.raises(ValueError, match="`a`"):
        _merge_levels({"a": ("x", "y")}, {"a": ("x",)})


def test_levels_from_pandas_categorical_and_attrs():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"arm": pd.Categorical(["A"], categories=["B", "A"]), "age": [1]})
    a = rr.ard(df, by="arm", operations=[rr.Summary("age", stats="N")])
    assert a.levels["arm"] == ("B", "A")
    assert a.to_pandas().attrs["ard_levels"] == {"arm": ["B", "A"]}


# ------------------------------------------------------------------ ard_bind()

def _two():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age")], analysis_id="A1")
    b = rr.ard(DATA, by="arm", operations=[rr.Count("arm")], analysis_id="A2")
    return a, b


def test_ard_bind_two_ards_keeps_order_and_levels():
    a, b = _two()
    x = rr.ard_bind(a, b)
    assert x.columns == a.columns
    assert x.to_records() == a.to_records() + b.to_records()
    assert dict(x.levels) == {"arm": ("A", "B")}
    assert len(rr.ard_bind(a)) == len(a)


def test_ard_bind_fills_missing_ids_only():
    a, _ = _two()
    plain = rr.ard(DATA, by="arm", operations=[rr.Summary("age")])
    x = rr.ard_bind(a, plain, output_id="T1", analysis_id="X", population_id="SAF")
    assert x.columns[:3] == ("output_id", "analysis_id", "population_id")
    ids = {(r["output_id"], r["analysis_id"], r["population_id"]) for r in x.to_records()}
    assert ids == {("T1", "A1", "SAF"), ("T1", "X", "SAF")}
    assert "output_id" not in rr.ard_bind(plain).columns


def test_ard_bind_rows_differing_by_id_are_kept_and_columns_unioned():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age")], analysis_id="A1")
    b = rr.ard(DATA, by="arm", operations=[rr.Summary("age")], population_id="SAF")
    x = rr.ard_bind(a, b)
    assert len(x) == len(a) + len(b)
    assert x.columns[:3] == ("analysis_id", "population_id", "group1")
    rec = x.to_records()
    assert rec[0]["population_id"] is None and rec[-1]["analysis_id"] is None
    # the same ARD under two analysis_ids is not a duplicate
    plain = rr.ard(DATA, by="arm", operations=[rr.Summary("age")])
    assert len(rr.ard_bind(a, plain, analysis_id="A9")) == 2 * len(a)


def test_ard_bind_full_duplicate_raises_even_with_equal_values():
    a, _ = _two()
    with pytest.raises(ValueError, match="Duplicate rows"):
        rr.ard_bind(a, a)
    plain = rr.ard(DATA, by="arm", operations=[rr.Summary("age")])
    with pytest.raises(ValueError, match="stat_name"):
        rr.ard_bind(plain, plain)


def test_ard_bind_level_order_conflict_and_bad_input():
    a = rr.ard(DATA, by="arm", operations=[rr.Summary("age")], levels={"arm": ["A", "B"]})
    b = rr.ard(DATA, by="arm", operations=[rr.Summary("age")], levels={"arm": ["B", "A"]},
               analysis_id="Z")
    with pytest.raises(ValueError, match="arm"):
        rr.ard_bind(a, b)
    with pytest.raises(ValueError):
        rr.ard_bind()
    with pytest.raises(TypeError):
        rr.ard_bind([1])


# ---- header N (BIGN): from the population, not from the records ----

ADSL = {"USUBJID": ["1", "2", "3", "4", "5"], "TRTA": ["A", "A", "B", "B", "C"]}
ADAE = {"USUBJID": ["1", "1", "2", "3", "3"], "TRTA": ["A", "A", "A", "B", "B"],
        "AESER": ["Y", "N", "N", "Y", "Y"]}


def _header(a):
    return {(r["variable_level"], r["stat_name"]): r["stat"] for r in a.to_records()
            if r["variable"] == "TRTA"}


def test_header_n_from_denominator_with_empty_arm():
    a = rr.ard(ADAE, by="TRTA", denominator=ADSL, subject="USUBJID",
               operations=[rr.Count("AESER")])
    h = _header(a)
    assert [h[(lv, "n")] for lv in "ABC"] == [2, 2, 1]
    assert h[("A", "N")] == 5
    tot = [r for r in a.to_records() if r["variable"] == "..ard_total_n.."]
    assert tot[0]["stat"] == 5
    assert a.levels["TRTA"] == ("A", "B", "C")
    # the arm C has no AE rows: n = 0 for the declared levels, N is its header N
    c = {(r["variable_level"], r["stat_name"]): r["stat"] for r in a.to_records()
         if r["variable"] == "AESER" and r["group1_level"] == "C"}
    assert c[("Y", "n")] == 0 and c[("Y", "N")] == 1 and c[("Y", "p")] == 0.0


def test_header_n_empty_arm_summary_and_by_order():
    a = rr.ard({"TRTA": ["B"], "x": [1.0]}, by="TRTA", denominator=ADSL,
               operations=[rr.Summary("x", stats=["N", "mean"])])
    rec = a.to_records()
    assert a.levels["TRTA"] == ("A", "B", "C")
    n = [r["stat"] for r in rec if r["group1_level"] == "A" and r["stat_name"] == "N"]
    m = [r["stat"] for r in rec if r["group1_level"] == "A" and r["stat_name"] == "mean"]
    assert n == [0] and m == [None]


def test_header_n_from_data_with_subject():
    a = rr.ard(ADSL, by="TRTA", subject="USUBJID", operations=[rr.Count("TRTA")])
    assert [_header(a)[(lv, "n")] for lv in "ABC"] == [2, 2, 1]
    dup = {"USUBJID": ["1", "2", "2"], "TRTA": ["A", "A", "A"], "x": [1, 2, 3]}
    b = rr.ard(dup, by="TRTA", subject="USUBJID", header_n=False,
               operations=[rr.Summary("x", stats="N")])
    assert [r["variable"] for r in b.to_records()] == ["x"] and b.to_records()[0]["stat"] == 3


def test_header_n_guard_names_both_fixes():
    with pytest.raises(ValueError) as e:
        rr.ard(ADAE, by="TRTA", subject="USUBJID", operations=[rr.Count("AESER")])
    msg = str(e.value)
    assert "repeated subjects in `USUBJID`" in msg
    assert 'denominator=ADSL' in msg and "header_n=False" in msg
    assert 'ard(ADAE, by="TRTA", denominator=ADSL, subject="USUBJID"' in msg
    # no guard without a subject, with header_n=False, or with a denominator
    rr.ard(ADAE, by="TRTA", operations=[rr.Count("AESER")])
    rr.ard(ADAE, by="TRTA", subject="USUBJID", header_n=False, operations=[rr.Count("AESER")])


def test_header_n_denominator_columns_are_checked():
    with pytest.raises(ValueError, match="no column `TRTA`"):
        rr.ard(ADAE, by="TRTA", denominator={"USUBJID": ["1"]}, operations=[rr.Count("AESER")])
    with pytest.raises(ValueError, match="no column `USUBJID`"):
        rr.ard(ADAE, by="TRTA", denominator={"TRTA": ["A"]}, subject="USUBJID",
               operations=[rr.Count("AESER")])


def test_header_n_false_keeps_levels():
    a = rr.ard(ADAE, by="TRTA", denominator=ADSL, header_n=False, operations=[rr.Count("AESER")])
    assert not [r for r in a.to_records() if r["variable"] in ("TRTA", "..ard_total_n..")]
    assert a.levels["TRTA"] == ("A", "B", "C")


def test_count_inherits_the_denominator_and_its_own_wins():
    ops = [rr.Count("AESER"), rr.Count("AESER", denominator="column")]
    a = rr.ard(ADAE, by="TRTA", denominator=ADSL, subject="USUBJID", operations=ops)
    big = [r["stat"] for r in a.to_records()
           if r["variable"] == "AESER" and r["group1_level"] == "A" and r["variable_level"] == "Y"
           and r["stat_name"] == "N"]
    assert big == [2, 3]  # the header N of arm A, then its own "column" (3 rows)
    assert rr.Count("x").denominator is None and "denominator=None" in repr(rr.Count("x"))
