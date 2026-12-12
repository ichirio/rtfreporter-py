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
