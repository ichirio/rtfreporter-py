"""vignettes/rtfreporter-quickstart.Rmd ("Tables from data frames: a feature
tour"), its chunks in Python."""

from __future__ import annotations

import os
import tempfile

import pandas as pd

from rtfreporter import (
    AFTER_LAST,
    BEFORE_FIRST,
    auto_col_widths,
    fmt_count_paren,
    rtf_border,
    rtf_border_line,
    rtf_document,
    rtf_footer,
    rtf_header,
    rtfplot,
    rtftable,
    style_zone,
)

# the pictures' files, removed when the session ends
_TMP = tempfile.TemporaryDirectory()


def _df():
    return pd.DataFrame({"A": [1, 2, 3], "B": ["a", "b", "c"], "C": [1.1, 2.2, 3.3]})


def _df_demog():
    return pd.DataFrame({
        "Group": ["Sex", "Sex", "Sex", "Race", "Race", "Race", "Total"],
        "Category": ["Male", "Female", "Subtotal", "Asian", "Other", "Subtotal", ""],
        "N": [45, 35, 80, 40, 40, 80, 80],
    })


def qs_minimal():
    df = pd.DataFrame({
        "Subject": ["001", "002", "003"],
        "Arm": ["Active", "Placebo", "Active"],
        "Age": [34, 45, 28],
        "Sex": ["M", "F", "M"],
    })
    return (
        rtf_document()
        .rtf_section(
            page=1,
            header=rtf_header(rows=[
                {"l": "Protocol: RTF-101", "r": "ACME Pharma"},
                {"l": "Listing 16.2.4.1 Demographic Data",
                 "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
            ]),
            footer=rtf_footer(rows=[{"l": "Source: DM domain.", "r": "CONFIDENTIAL"}]))
        .rtf_tables([
            rtftable(df, col_rel_width=[2, 2, 1, 1], row_height_twips=280)
        ])
    )


def _shift_cells(low, norm, high):
    # m: baseline Low / Normal / High down, worst post-baseline across,
    # with a Total row and column
    m = [[low[i], norm[i], high[i]] for i in range(3)]
    m = [r + [sum(r)] for r in m]
    m = m + [[sum(r[j] for r in m) for j in range(4)]]
    tot = m[3][3]
    x = [["0" if v == 0 else f"{v:d} ({100 * v / tot:.1f}%)" for v in r] for r in m]
    return [fmt_count_paren([x[i][j] for i in range(4)], bare=True) for j in range(4)]


_CATS = ["Low", "Normal", "High", "Total"]


def _make_shift_df(a_low, a_norm, a_high, b_low, b_norm, b_high):
    cols = _shift_cells(a_low, a_norm, a_high) + _shift_cells(b_low, b_norm, b_high)
    names = [p + c for p in ("A_", "B_") for c in _CATS]
    d = {"Baseline": _CATS}
    d.update(dict(zip(names, cols, strict=True)))
    return pd.DataFrame(d)


def qs_shift():
    lab_data = [
        {"label": "ALT (Alanine Aminotransferase)",
         "df": _make_shift_df([4, 0, 0], [1, 13, 1], [0, 2, 3],
                              [3, 0, 0], [1, 14, 0], [0, 1, 4])},
        {"label": "AST (Aspartate Aminotransferase)",
         "df": _make_shift_df([5, 0, 0], [0, 11, 2], [0, 1, 5],
                              [4, 0, 0], [1, 12, 1], [0, 2, 4])},
        {"label": "HGB (Hemoglobin)",
         "df": _make_shift_df([2, 1, 0], [1, 16, 1], [0, 1, 2],
                              [3, 0, 0], [0, 15, 2], [0, 2, 2])},
    ]
    spanning_hdr = [
        {"from": 1, "to": 4, "label": "Treatment A  (N=24)", "underline": True},
        {"from": 5, "to": 8, "label": "Treatment B  (N=24)", "underline": True},
    ]
    worst_hdr = [
        {"from": 1, "to": 3, "label": "Worst Post-baseline", "underline": True},
        {"from": 5, "to": 7, "label": "Worst Post-baseline", "underline": True},
    ]
    col_hdr = ["Baseline", *_CATS, *_CATS]
    col_widths = [2160] + [1300] * 8
    col_spec_shift = [{"col": j, "align": "left" if j == 0 else "center"}
                      for j in range(9)]
    common_footer = rtf_footer(rows=[
        {"l": "ALT=Alanine Aminotransferase; AST=Aspartate Aminotransferase; HGB=Hemoglobin"},
        {"l": "Low/Normal/High: site reference range categories."},
        {"l": "Percentages use the subjects with a baseline and at least one "
              "post-baseline value (the Total row's Total).", "r": "CONFIDENTIAL"},
    ])
    doc = rtf_document()
    for i, item in enumerate(lab_data, start=1):
        tbl = rtftable(
            data=item["df"],
            col_header=[spanning_hdr, worst_hdr, col_hdr],
            col_spec=col_spec_shift,
            column_widths_twips=col_widths,
            border="tfl",
            row_height_twips=280,
        )
        sec_header = rtf_header(rows=[
            {"l": "Protocol: LAB-001", "r": "ACME Pharma"},
            {"l": "Study Title: Phase III Safety Lab Assessment",
             "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
            {"c": "Table 14.3.1  Shift from Baseline to Worst Post-baseline "
                  "Category (Safety Population)"},
            {"l": item["label"]},
        ])
        doc = doc.rtf_section(page=i, header=sec_header, footer=common_footer).rtf_tables([tbl])
    return doc


def _png_path():
    """R's ggplot of rnorm() points, drawn with matplotlib at ggsave()'s size
    (7 x 4.5 in at 150 dpi: 1050 x 675 px)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    rng = np.random.default_rng(1)
    x = np.arange(1, 11)
    y = x ** 2 + rng.normal(0, 3, 10)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(x, y, s=30, color="#2166AC")
    b, a = np.polyfit(x, y, 1)
    ax.plot(x, a + b * x, color="#D6604D")
    ax.set(title="Lab value vs. Visit (simulated)", xlabel="Visit", ylabel="Lab value")
    path = os.path.join(_TMP.name, "png_path.png")   # R's tempfile()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def qs_figure():
    png_path = _png_path()
    return (
        rtf_document()
        .rtf_section(
            page=1,
            header=rtf_header(rows=[
                {"l": "Protocol: FIG-001", "r": "ACME Pharma"},
                {"l": "Figure 14.1.1  Lab Value vs. Visit (Safety Population)"},
            ]),
            footer=rtf_footer(rows=[{"l": "Source: LB domain."}]))
        .rtf_tables([rtfplot(png_path, width_twips=9000)])
    )


def qs_fig_table():
    png_path = _png_path()
    tbl_summary = rtftable(
        pd.DataFrame({"Statistic": ["n", "Mean", "SD"], "Value": ["30", "42.7", "8.4"]}),
        table_width_pct=40,
        table_align="left",
        row_height_twips=280,
    )
    return (
        rtf_document()
        .rtf_section(
            page=1,
            header=rtf_header(rows=[
                {"l": "Protocol: FIG-001", "r": "ACME Pharma"},
                {"l": "Figure and Summary Table"},
            ]),
            footer=rtf_footer(rows=[{"l": "Source: LB domain.", "r": "CONFIDENTIAL"}]))
        .rtf_tables([
            rtfplot(png_path, width_twips=7200),  # page 1: figure
            tbl_summary,                           # page 2: summary table
        ])
    )


def qs_sizing():
    return rtftable(_df(), table_width_twips=9000, table_align="center")


def qs_widths():
    return rtftable(_df(), column_widths_twips=[4320, 2160, 2160])


def qs_spanning():
    df_shift = pd.DataFrame({
        "Baseline": ["Low", "Normal", "High"],
        "A_Low": [4, 0, 0], "A_Norm": [1, 13, 1], "A_High": [0, 2, 3],
        "B_Low": [3, 0, 0], "B_Norm": [1, 14, 0], "B_High": [0, 1, 4],
    })
    return rtftable(
        data=df_shift,
        col_header=[
            [{"from": 1, "to": 3, "label": "Treatment A  (N=24)", "underline": True},
             {"from": 4, "to": 6, "label": "Treatment B  (N=24)", "underline": True}],
            ["Baseline", "Low", "Normal", "High", "Low", "Normal", "High"],
        ],
        column_widths_twips=[2160, 900, 900, 900, 900, 900, 900],
        col_spec=[{"col": j, "align": "left" if j == 0 else "center"} for j in range(7)],
        border="tfl",
        row_height_twips=280,
    )


def qs_multi():
    df_a = pd.DataFrame({"Label": ["Low", "Normal", "High"], "n": [4, 13, 3]})
    df_b = pd.DataFrame({"Label": ["Low", "Normal", "High"], "n": [3, 14, 4]})
    return rtftable(
        data=[df_a, df_b],
        col_header=[["Baseline", "Arm A"], ["Baseline", "Arm B"]],
        column_widths_twips=[3600, 2160],
        border="tfl",
        row_height_twips=280,
    )


def qs_borders():
    return style_zone(
        rtftable(_df(), border="none"),
        header=rtf_border(top=True, bottom=True),
        last_row=rtf_border(bottom=rtf_border_line("double", 10)),
    )


def qs_autowidth():
    df_ae = pd.DataFrame({
        "USUBJID": ["001-001", "001-002"],
        "AETERM": ["Headache", "Nausea"],
        "AESTDTC": ["2024-01-15", "2024-02-03"],
        "AESER": ["N", "N"],
    })
    w = auto_col_widths(df_ae,
                        col_header="Subject ID | AE Term | Start Date | Serious",
                        table_width_twips=14400)
    return rtftable(df_ae,
                    col_header=["Subject ID", "AE Term", "Start Date", "Serious"],
                    column_widths_twips=w,
                    border="tfl",
                    row_height_twips=280)


def qs_blank():
    # R blank_rows = c(0, 3, 6, -1)
    return rtftable(_df_demog(), blank_rows=[BEFORE_FIRST, 2, 5, AFTER_LAST])


def qs_titles():
    # the blank-rows chunk before it ends with
    # attr(df_demog, "rtf_blank_rows") <- c(0, 3, 6, -1)
    df_demog = _df_demog()
    df_demog.attrs["rtf_blank_rows"] = [BEFORE_FIRST, 2, 5, AFTER_LAST]
    return (
        rtf_document()
        .rtf_tables([df_demog, df_demog])
        .rtf_titles(["Page One", "Page Two"])
        .rtf_footnotes([None, "Source: ADSL."])
    )


REPORTS = {
    "qs_minimal": qs_minimal,
    "qs_shift": qs_shift,
    "qs_figure": qs_figure,
    "qs_fig_table": qs_fig_table,
    "qs_sizing": qs_sizing,
    "qs_widths": qs_widths,
    "qs_spanning": qs_spanning,
    "qs_multi": qs_multi,
    "qs_borders": qs_borders,
    "qs_autowidth": qs_autowidth,
    "qs_blank": qs_blank,
    "qs_titles": qs_titles,
}

FIGURES = {"qs_figure", "qs_fig_table"}

KNOWN = {}


