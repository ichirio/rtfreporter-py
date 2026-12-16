"""vignettes/articles/pagination.Rmd: paginating tables with as_rtftables()."""

from __future__ import annotations

import pandas as pd

from rtfreporter import Frame, as_rtftables


def _df() -> pd.DataFrame:
    return pd.DataFrame({
        "Parameter": ["Age (years)", "  Mean", "  SD", "  Min", "  Max",
                      "Sex", "  F", "  M",
                      "Race", "  White", "  Black", "  Asian", "  Other"],
        "Value": ["", "75.1", "8.2", "50", "89",
                  "", "179 (58%)", "127 (42%)",
                  "", "273 (89%)", "29 (9%)", "2 (1%)", "2 (1%)"],
    })


def pg_rows():
    # R: split_rows = c(4, 9), 1-based cut positions
    return as_rtftables(_df(), split="rows", split_rows=[3, 8])


def pg_group_force():
    return as_rtftables(_df(), split="group_force", max_rows=6)


def pg_group_safe():
    return as_rtftables(_df(), split="group_safe", max_rows=6)


def pg_by_value():
    return as_rtftables(_df(), split="by_value")


def pg_group_value():
    # Group by a repeated key column (value), regardless of indentation.
    df_key = pd.DataFrame({
        "Visit": ["Week 1", "Week 1", "Week 2", "Week 2", "Week 4"],
        "Result": ["12", "0.3", "14", "0.4", "11"],
    })
    return as_rtftables(df_key, split="group_safe", max_rows=2,
                        group_col="Visit", group_by="value")


def pg_custom():
    # Fixed blocks of four rows, ignoring groups entirely.
    def by_four(df: Frame) -> list[Frame]:
        # R: split(df, (seq_len(nrow(df)) - 1L) %/% 4L), named "0", "1", ...
        return [Frame(df.column_names, df.rows[i:i + 4], name=str(i // 4))
                for i in range(0, len(df.rows), 4)]

    return as_rtftables(_df(), split=by_four)


def pg_compose():
    pages = as_rtftables(_df(), split="group_safe", max_rows=6)
    return [p for p in pages if p.nrows > 0]   # keep non-empty pages


def pg_blank():
    df_g = pd.DataFrame({
        "label": ["Group A", "  a1", "  a2", "Group B", "  b1", "  b2",
                  "Group C", "  c1", "  c2"],
        "v": [str(i) for i in range(1, 10)],
    })
    return as_rtftables(df_g, split="group_safe", max_rows=6,
                        blank_rows="between_groups")


REPORTS = {
    "pg_rows": pg_rows,
    "pg_group_force": pg_group_force,
    "pg_group_safe": pg_group_safe,
    "pg_by_value": pg_by_value,
    "pg_group_value": pg_group_value,
    "pg_custom": pg_custom,
    "pg_compose": pg_compose,
    "pg_blank": pg_blank,
}
