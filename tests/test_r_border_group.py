"""Port of R tests/testthat/test-border-group.R: rtf_table_style(
border_group=) puts a rule under the last row of each row group.  The
table_plan() parts are out of scope for 0.8.0 (no table_plan in Python).
Output is compared byte for byte with R (data-raw/xcheck/p5_r.R)."""

import re

import pytest
from helpers import p5_golden, p5_json, p5_out

import rtfreporter as rr

N = "border_group"
BG = {"Item": ["Age", " Mean", " SD", "Sex", " Female", " Male", "Race", " Asian", " White"],
      "Value": [str(i) for i in range(1, 10)]}
RULE = rr.rtf_border(bottom=True)


def _bottoms(rtf):
    return [len(re.findall(r"\\clbrdrb\\brdrs", r)) for r in rtf.split("\\trowd")[1:]]


def test_border_group_is_a_zone():
    s = rr.rtf_table_style(border_group=RULE)
    assert s.border_group == RULE
    assert rr.rtf_table_style().border_group is None
    with pytest.raises(TypeError, match="`border_group` must be None or an rtf_border object"):
        rr.rtf_table_style(border_group="x")


def test_print_names_the_group_zone():
    assert "group" in repr(rr.rtf_table_style(border_group=RULE))
    assert p5_json(N, "print_style")


def test_rule_under_the_last_row_of_every_group():
    pg = rr.as_rtftables(BG, group_by="indent", style=rr.rtf_table_style(border_group=RULE))
    out = p5_out(pg)
    assert out == p5_golden(N, "group_rule")
    assert _bottoms(out) == [0, 0, 0, 2, 0, 0, 2, 0, 0, 2]


def test_border_last_row_wins_with_no_double_line():
    pg = rr.as_rtftables(BG, group_by="indent", style=rr.rtf_table_style(
        border_group=RULE, border_last_row=rr.rtf_border(bottom=True)))
    out = p5_out(pg)
    assert out == p5_golden(N, "with_last_row")
    assert _bottoms(out) == [0, 0, 0, 2, 0, 0, 2, 0, 0, 2]


def test_default_none_is_a_table_without_it():
    out = p5_out(rr.as_rtftables(BG, group_by="indent", style=rr.rtf_table_style()))
    assert out == p5_golden(N, "default_null")
    assert out == p5_out(rr.as_rtftables(BG, group_by="indent",
                                         style=rr.rtf_table_style(border_group=None)))


def test_no_groups_or_one_group_changes_nothing():
    st1 = rr.rtf_table_style(border_group=RULE)
    assert p5_out(rr.as_rtftables(BG, style=st1)) == p5_golden(N, "no_groups")
    one = {"Item": ["Age", " Mean", " SD"], "Value": ["1", "2", "3"]}
    assert p5_out(rr.as_rtftables(one, group_by="indent", style=st1)) == \
        p5_golden(N, "one_group")


def test_group_split_across_pages_ruled_under_its_real_last_row():
    tb = {"Item": ["Age", " a1", " a2", " a3", " a4", " a5", "Sex", " F", " M"],
          "Value": [str(i) for i in range(1, 10)]}
    pg = rr.as_rtftables(tb, group_by="indent", split="group_force", max_rows=4,
                         style=rr.rtf_table_style(border_group=RULE))
    out = p5_out(pg)
    assert out == p5_golden(N, "split_group")
    rows = out.split("\\trowd")[1:]
    has = [r for r in rows if re.search(r"\\clbrdrb\\brdrs", r)]
    assert len(has) == 2
    assert "a5" in has[0]


def test_page_last_row_takes_border_last_row():
    pg = rr.as_rtftables(BG, group_by="indent", split="group_safe", max_rows=3,
                         style=rr.rtf_table_style(
                             border_group=rr.rtf_border(bottom=rr.rtf_border_line("double")),
                             border_last_row=rr.rtf_border(bottom=True)))
    out = p5_out(pg)
    assert out == p5_golden(N, "page_last_row")
    assert "\\clbrdrb\\brdrdb" not in out


def test_blank_row_between_groups_is_not_where_the_rule_goes():
    pg = rr.as_rtftables(BG, group_by="indent", blank_rows="between_groups",
                         style=rr.rtf_table_style(border_group=RULE))
    out = p5_out(pg)
    assert out == p5_golden(N, "between_groups")
    has = [r for r in out.split("\\trowd")[1:] if re.search(r"\\clbrdrb\\brdrs", r)]
    assert len(has) == 3
    assert all(re.search("SD|Male|White", r) for r in has)
