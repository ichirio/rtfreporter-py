"""The ARD subpackage stands alone: it imports nothing else from rtfreporter."""

import ast
import importlib
from pathlib import Path

import rtfreporter as rr

# `rtfreporter.ard` the function shadows the subpackage as an attribute.
ard_pkg = importlib.import_module("rtfreporter.ard")

PKG = Path(ard_pkg.__file__).parent


def _offences(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level > 1:
                bad.append(f"{path.name}:{node.lineno} relative import beyond the subpackage")
            if node.level == 0 and (mod == "rtfreporter" or mod.startswith("rtfreporter.")) \
                    and not (mod == "rtfreporter.ard" or mod.startswith("rtfreporter.ard.")):
                bad.append(f"{path.name}:{node.lineno} imports {mod}")
        elif isinstance(node, ast.Import):
            for a in node.names:
                if (a.name == "rtfreporter" or a.name.startswith("rtfreporter.")) \
                        and not (a.name == "rtfreporter.ard" or a.name.startswith("rtfreporter.ard.")):
                    bad.append(f"{path.name}:{node.lineno} imports {a.name}")
    return bad


def test_ard_subpackage_imports_nothing_from_the_rest_of_rtfreporter():
    files = sorted(PKG.glob("*.py"))
    assert len(files) >= 5
    bad = [b for f in files for b in _offences(f)]
    assert bad == []


def _frame():
    return {"ARM": ["A", "A", "B", "B"], "AGE": [30, 40, 50, 60], "SEX": ["F", "M", "F", "F"]}


def test_schema_version_and_columns_match_the_emitted_columns():
    a = rr.ard(_frame(), by="ARM", operations=[rr.Summary("AGE"), rr.Count("SEX")],
               output_id="T1", analysis_id="a", population_id="ITT")
    assert a.schema.version == ard_pkg.ARD_SCHEMA_VERSION == "1"
    assert a.schema.names == a.columns == tuple(c.name for c in ard_pkg.COLUMNS)
    assert a.schema.id_columns == ard_pkg.ID_COLUMNS
    assert dict(a.schema.levels) == dict(a.levels)
    rec = a.to_records()[0]
    assert tuple(rec) == a.columns
    for spec in ard_pkg.COLUMNS:
        for r in a.to_records():
            v = r[spec.name]
            assert v is None and spec.nullable or isinstance(v, spec.types) or object in spec.types


def test_optional_columns_are_the_ids_and_the_group_columns():
    a = rr.ard(_frame(), operations=[rr.Summary("AGE")])
    optional = [c.name for c in ard_pkg.COLUMNS if c.optional]
    assert optional == ["output_id", "analysis_id", "population_id", "group1", "group1_level"]
    assert a.columns == tuple(c.name for c in ard_pkg.COLUMNS if not c.optional)


def test_schema_is_read_only():
    a = rr.ard(_frame(), operations=[rr.Summary("AGE")])
    try:
        a.schema.version = "2"
    except AttributeError:
        pass
    else:
        raise AssertionError("schema must be frozen")


def test_an_ard_reads_through_the_public_contract():
    from rtfreporter._inputs import read_input

    a = rr.ard(_frame(), by="ARM", operations=[rr.Count("SEX")])
    assert isinstance(a, ard_pkg.ArdLike)
    got = read_input(a)
    assert got.column_names == list(a.columns)
    assert got.rows == [list(r) for r in a.rows]


# ---- the reader: each input the ARD takes, and the level order it keeps

import pytest  # noqa: E402

_ROWS = {"arm": ["A", "B", "A", "B"], "sex": ["F", "M", "F", None], "age": [1, 2, 3, 4]}


def _by_arm_and_sex(data):
    return rr.ard(data, by="arm", operations=[rr.Count("sex"), rr.Summary("age", stats="N")])


def _group_order(a):
    return [r["group1_level"] for r in a.to_records()
            if r["context"] == "summary" and r["stat_name"] == "N"]


def test_reader_takes_a_dict_of_lists_and_a_list_of_records():
    cols = _by_arm_and_sex(_ROWS)
    recs = _by_arm_and_sex([dict(zip(_ROWS, v, strict=True)) for v in zip(*_ROWS.values(), strict=True)])
    assert cols.to_records() == recs.to_records()
    assert _group_order(cols) == ["A", "B"]
    assert dict(cols.levels) == {"arm": ("A", "B"), "sex": ("F", "M")}


def test_reader_rejects_an_unsupported_input():
    with pytest.raises(TypeError, match="pandas or polars DataFrame"):
        rr.ard([1, 2, 3], operations=[rr.Summary("age")])


def test_reader_keeps_a_pandas_categorical_order():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({
        "arm": pd.Categorical(["A", "B", "A", "B"], categories=["B", "A", "C"]),
        "sex": pd.Categorical(["F", "M", "F", None], categories=["M", "F", "U"]),
        "age": [1, 2, 3, 4]})
    a = _by_arm_and_sex(df)
    assert _group_order(a) == ["B", "A", "C"]
    assert dict(a.levels) == {"arm": ("B", "A", "C"), "sex": ("M", "F", "U")}
    n_u = [r["stat"] for r in a.to_records()
           if r["variable_level"] == "U" and r["stat_name"] == "n"]
    assert n_u == [0, 0, 0]


def test_reader_keeps_a_polars_enum_order_in_a_dataframe_and_a_lazyframe():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({
        "arm": pl.Series(["A", "B", "A", "B"], dtype=pl.Enum(["B", "A", "C"])),
        "sex": pl.Series(["F", "M", "F", None], dtype=pl.Enum(["M", "F", "U"])),
        "age": [1, 2, 3, 4]})
    for data in (df, df.lazy()):
        a = _by_arm_and_sex(data)
        assert _group_order(a) == ["B", "A", "C"]
        assert dict(a.levels) == {"arm": ("B", "A", "C"), "sex": ("M", "F", "U")}


def test_reader_keeps_a_polars_categorical_order():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({"arm": pl.Series(["B", "A", "B"], dtype=pl.Categorical),
                       "age": [1, 2, 3]})
    a = rr.ard(df, by="arm", operations=[rr.Summary("age", stats="N")])
    assert sorted(_group_order(a)) == ["A", "B"]
    assert set(a.levels["arm"]) == {"A", "B"}


def test_operations_are_immutable_values():
    s1, s2 = rr.Summary("age", stats=["N", "mean"]), rr.Summary(["age"], stats=("N", "mean"))
    c1, c2 = rr.Count("sex", values={"sex": "F"}), rr.Count(["sex"], values={"sex": ["F"]})
    assert s1 == s2 and hash(s1) == hash(s2) and s1 != c1
    assert c1 == c2 and hash(c1) == hash(c2) and c1 != s1
    assert repr(s1) == "Summary(variables=['age'], stats=['N', 'mean'])"
    assert repr(c1) == "Count(variables=['sex'], values={'sex': ['F']}, denominator='column')"
    with pytest.raises(AttributeError):
        s1.stats = ("N",)
    with pytest.raises(AttributeError):
        c1.values = ()
