"""The API R removed in 0.9.0 (R #788) is gone here too, and the replacements
it named work."""

import pytest

import rtfreporter as rr

REMOVED = (
    "add_col_header_row", "assemble_files", "assemble_from_spec", "assemble_spec",
    "assemble_toc", "col_header_from_names", "DefaultFormat", "rtf_default_format", "fmt_count_paren_bare", "format_count_pct",
    "paginate", "realign_count_pct", "rtf_border_bottom", "rtf_border_box",
    "rtf_border_none", "rtf_border_side", "rtf_border_tfl", "rtf_border_top",
    "rtf_border_with", "rtf_table_border", "set_header_cell", "toc_entry", "toc_heading",
    "update_footer_row", "update_header_row",
)


def test_removed_exports_are_gone():
    for name in REMOVED:
        # (``rr.format_count_pct`` is still the module that holds the formatters)
        assert not callable(getattr(rr, name, None)), name
        assert name not in rr.__all__, name


def test_removed_arguments_are_gone():
    data = {"g": ["a", "a", "b"], "v": [1, 2, 3]}
    with pytest.raises(TypeError):
        rr.rtftable(data, spanning_header=[rr.col_cell((0, 1), "S")])
    with pytest.raises(TypeError):
        rr.as_rtftables(data, stub_vars=["g"])
    with pytest.raises(TypeError):
        rr.set_blank_rows(df=data)
    with pytest.raises(TypeError):
        rr.add_cont_label(chunk=data, label="a")
    with pytest.raises(TypeError):
        rr.text_width_in("abc", size_half_points=18)


def test_document_takes_no_default_format():
    # R #975: rtf_style() replaced rtf_default_format() / default_format=
    with pytest.raises(TypeError):
        rr.rtf_document(default_format={"font_size_half_points": 20})
    with pytest.raises(TypeError):
        rr.rtf_config(rr.rtf_document(), default_format={"font_size_half_points": 20})


def test_assemble_takes_no_toc_page_numbering(tmp_path):
    # R #1049: one page sequence from the first page, no TOC numbering choice
    with pytest.raises(TypeError):
        rr.assemble_rtf(["a.rtf", "b.rtf"], str(tmp_path / "o.rtf"),
                        toc_page_numbering="decimal")
    with pytest.raises(TypeError):
        rr.assemble_folder(str(tmp_path), toc_page_numbering="decimal")


def test_rtf_tables_takes_no_table_format():
    # R #790: a table's format is rtftable()'s / as_rtftables()'s
    with pytest.raises(TypeError):
        rr.rtf_tables(rr.rtf_document(), {"v": [1, 2]}, font="Arial")


def test_set_blank_rows_and_add_cont_label_take_data():
    data = {"g": ["a", "a", "b"], "v": [1, 2, 3]}
    new = rr.set_blank_rows(data=data, blank_rows="between_groups", group_col="g")
    assert rr.set_blank_rows(data, "between_groups", group_col="g").blank_rows == new.blank_rows
    assert new.blank_rows == [1]
    lab = rr.add_cont_label(data=data, label="a")
    assert lab.rows[0] == ["a (Cont.)", None]      # R: NA in the numeric column v


def test_spanning_row_is_the_first_col_header_row():
    data = {"a": [1], "b": [2], "c": [3]}
    span = [rr.col_cell((1, 2), "Treatment")]
    t = rr.rtftable(data, col_header=[span, ["", "B", "C"]])
    assert len(t.col_header) == 2 and t.col_header[0].kind == "spanning"


def test_rtf_table_style_align_default_keeps_each_columns_own():
    # R #522: an unset align no longer left-aligns every column
    style = rr.rtf_table_style()
    assert style.align is None and rr.rtf_table_style_tfl().align is None
    t = rr.rtftable({"Parameter": ["Age"], "Value": ["75.1"]}, style=style)
    assert [c.align for c in t.col_spec] == ["left", "center"]
    t = rr.rtftable({"Parameter": ["Age"], "Value": ["75.1"]},
                    style=rr.rtf_table_style(align="left"))
    assert [c.align for c in t.col_spec] == ["left", "left"]
