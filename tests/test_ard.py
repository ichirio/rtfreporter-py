"""ard() / Ard: the basic API (values are compared with R in test_ard_vs_r.py)."""

import pytest

import rtfreporter as rr

DATA = {"arm": ["B", "A", "B", "A"], "age": [10, 20, 30, 40]}


def test_ids_are_columns_only_when_given():
    plain = rr.ard(DATA, by="arm", operations=[rr.summary("age")])
    assert plain.columns[0] == "group1"
    assert not {"output_id", "analysis_id", "population_id"} & set(plain.columns)
    tagged = rr.ard(DATA, by="arm", operations=[rr.summary("age")],
                    population_id="SAF", output_id="T1")
    assert tagged.columns[:3] == ("output_id", "population_id", "group1")
    assert {r["output_id"] for r in tagged.to_records()} == {"T1"}


def test_cards_column_order_and_header_n_rows():
    a = rr.ard(DATA, by="arm", operations=[rr.summary("age", stats=["N", "mean"])])
    assert a.columns == ("group1", "group1_level", "variable", "variable_level", "context",
                         "stat_name", "stat_label", "stat", "fmt_fun", "warning", "error")
    rec = a.to_records()
    assert [(r["group1_level"], r["stat_name"], r["stat"]) for r in rec[:4]] == [
        ("A", "N", 2), ("A", "mean", 30.0), ("B", "N", 2), ("B", "mean", 20.0)]
    header = [r for r in rec if r["context"] != "summary"]
    assert header[0]["variable"] == "arm" and header[0]["variable_level"] == "A"
    assert header[-1]["variable"] == "..ard_total_n.." and header[-1]["stat"] == 4


def test_level_order_from_levels_and_empty_level():
    a = rr.ard(DATA, by="arm", operations=[rr.summary("age", stats="N")],
               levels={"arm": ["B", "A", "C"]})
    got = [(r["group1_level"], r["stat"]) for r in a.to_records() if r["context"] == "summary"]
    assert got == [("B", 2), ("A", 2), ("C", 0)]
    with pytest.raises(ValueError, match="outside `levels`"):
        rr.ard(DATA, by="arm", operations=[rr.summary("age")], levels={"arm": ["A"]})


def test_operations_keep_their_order():
    a = rr.ard(DATA, operations=[rr.summary("age", stats=["max"]), rr.summary("age", stats=["min"])])
    assert [r["stat_name"] for r in a.to_records()][:2] == ["max", "min"]


def test_no_by_gives_total_only():
    a = rr.ard(DATA, operations=[rr.summary("age", stats=["N"])])
    assert "group1" not in a.columns
    assert a.to_records()[-1]["stat"] == 4


def test_quartiles_and_sd_follow_r():
    a = rr.ard({"x": [1, 2, 3, 4]}, operations=[rr.summary("x")])
    s = {r["stat_name"]: r["stat"] for r in a.to_records() if r["context"] == "summary"}
    assert (s["p25"], s["median"], s["p75"]) == (1.5, 2.5, 3.5)
    one = rr.ard({"x": [5]}, operations=[rr.summary("x", stats=["sd"])])
    assert one.to_records()[0]["stat"] is None


def test_ard_is_a_table_input():
    from rtfreporter._inputs import read_input

    a = rr.ard(DATA, by="arm", operations=[rr.summary("age", stats="N")])
    rd = read_input(a)
    assert rd.column_names == list(a.columns) and len(rd.rows) == len(a)


def test_arguments_are_checked():
    with pytest.raises(ValueError, match="not in `data`"):
        rr.ard(DATA, by="zzz", operations=[rr.summary("age")])
    with pytest.raises(TypeError, match="operations"):
        rr.ard(DATA, operations=[])
    with pytest.raises(ValueError, match="`stats` must be"):
        rr.summary("age", stats=["mode"])


def test_pandas_categorical_order_is_kept():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"arm": pd.Categorical(["A", "B", "A"], categories=["B", "A", "C"]),
                       "age": [1, 2, 3]})
    from rtfreporter._inputs import read_input

    assert read_input(df).levels == {"arm": ["B", "A", "C"]}
    a = rr.ard(df, by="arm", operations=[rr.summary("age", stats="N")])
    assert [r["group1_level"] for r in a.to_records() if r["context"] == "summary"] == ["B", "A", "C"]
    assert a.to_pandas().shape[0] == len(a)


def test_polars_enum_order_is_kept():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({"arm": pl.Series(["A", "B"], dtype=pl.Enum(["B", "A"])), "age": [1, 2]})
    a = rr.ard(df, by="arm", operations=[rr.summary("age", stats="N")])
    assert [r["group1_level"] for r in a.to_records() if r["context"] == "summary"] == ["B", "A"]


def test_plain_inputs_have_no_levels():
    from rtfreporter._inputs import read_input

    assert read_input(DATA).levels == {}
