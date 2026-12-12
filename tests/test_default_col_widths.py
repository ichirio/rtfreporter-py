"""default_col_widths() (R 4c05c50): the values R 0.9.0 gives for the same data."""

import rtfreporter as rr


def test_default_col_widths_matches_r():
    df = {"Characteristic": ["Age (years)", "  Mean (SD)", "  Median"],
          "Placebo": ["", "75.2 (8.59)", "76.0"],
          "Active": ["", "74.4 (7.89)", "75.0"]}
    assert rr.default_col_widths(df) == {"Characteristic": 1.5, "Placebo": 1.0, "Active": 1.0}
    wide = {"a": ["x", "y" * 32], "b": ["1", "2"], "c": ["3", "4" * 36]}
    assert rr.default_col_widths(wide, width_chars=60) == {"a": 3.0, "b": 1.0, "c": 3.0}
