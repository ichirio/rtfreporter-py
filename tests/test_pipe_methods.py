"""Same-name methods for R's piped verbs (#64): each gives what its function
gives with the object as the first argument."""

from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter.layout import RtfPages

PNG = str(Path(__file__).parent / "xcheck_golden" / "figure" / "tiny.png")
DATA = {"Grp": ["a", "a", "b"], "Item": ["n", "Mean", "n"], "Val": ["10", "1.25", "12"]}


def _doc():
    return rr.rtf_tables(rr.rtf_document(), rr.rtftable(DATA))


def _out(x):
    """What to compare: a document's or a table's RTF text, else the value."""
    if isinstance(x, rr.RtfDocument):
        return rr.generate_rtfreport(x)
    if isinstance(x, rr.RtfTable) or (isinstance(x, list) and x and isinstance(x[0], rr.RtfTable)):
        return rr.generate_rtfreport(rr.rtf_tables(rr.rtf_document(), x))
    if isinstance(x, RtfPages):
        return x.pages
    return x


DOC_VERBS = [
    ("rtf_titles", (["Table 1"],), {}),
    ("rtf_footnotes", (["Fictional data"],), {}),
    ("rtf_tables", (rr.rtftable(DATA),), {}),
    ("rtf_figures", ([PNG],), {}),
    ("rtf_section", (), {"page": 1, "header": rr.rtf_header(["Study XYZ"])}),
    ("rtf_layout", (), {}),
    ("rtf_config", (), {"watermark": "DRAFT"}),
    ("rtf_text_tokens", (), {}),
    ("generate_rtfreport", (), {}),
]

TABLE_VERBS = [
    ("set_col_header", (["Group", "Item", "Value"],), {}),
    ("add_header_row", (["", "", "Drug"],), {}),
    ("collapse_repeats", (["Grp"],), {}),
    ("paginate_cols", (), {"at": "Val", "keep": "Grp"}),
    ("set_decimal_split", (), {"cols": "Val"}),
    ("style_body", (), {"bold": True}),
    ("style_cols", (), {"cols": "Val", "align": "right"}),
    ("style_header", (), {"bold": True}),
    ("style_zone", (), {"header": rr.rtf_border(bottom=True)}),
    ("header_map", (), {}),
    ("rtf_columns", (), {}),
    ("rtf_header_source", (), {}),
]


@pytest.mark.parametrize(("verb", "args", "kwargs"), DOC_VERBS, ids=[v[0] for v in DOC_VERBS])
def test_document_method_is_the_function(verb, args, kwargs):
    fn = getattr(rr, verb)
    assert _out(getattr(_doc(), verb)(*args, **kwargs)) == _out(fn(_doc(), *args, **kwargs))


@pytest.mark.parametrize(("verb", "args", "kwargs"), TABLE_VERBS, ids=[v[0] for v in TABLE_VERBS])
def test_table_method_is_the_function(verb, args, kwargs):
    fn = getattr(rr, verb)
    tbl = rr.rtftable(DATA)
    assert _out(getattr(tbl, verb)(*args, **kwargs)) == _out(fn(rr.rtftable(DATA), *args, **kwargs))


def test_methods_chain_as_the_r_pipe():
    piped = (rr.rtf_document()
             .rtf_tables(rr.rtftable(DATA).set_col_header(["Group", "Item", "Value"])
                         .style_zone(header=rr.rtf_border(bottom=True)))
             .rtf_titles(["Table 1"])
             .rtf_footnotes(["Fictional data"]))
    called = rr.rtf_footnotes(
        rr.rtf_titles(
            rr.rtf_tables(rr.rtf_document(),
                          rr.style_zone(rr.set_col_header(rr.rtftable(DATA),
                                                          ["Group", "Item", "Value"]),
                                        header=rr.rtf_border(bottom=True))),
            ["Table 1"]),
        ["Fictional data"])
    assert piped.generate_rtfreport() == rr.generate_rtfreport(called)
