"""vignettes/articles/borders.Rmd: the reports its chunks keep (bd_*)."""

from __future__ import annotations

from rtfreporter import (
    col_cell,
    rtf_border,
    rtf_col_header,
    rtftable,
    style_body,
    style_header,
    style_zone,
)

LINE = True  # single, 15 twips (~0.5pt), black


def _df():
    return {"Parameter": ["Age (years)", "  Mean", "  SD"],
            "Value": ["", "75.1", "8.2"]}


def _df5():
    return {"Item": ["Age"], "A_N": [30], "A_Mean": [45.2],
            "B_N": [30], "B_Mean": [46.1]}


def bd_preset():
    return rtftable(_df(), border="tfl")


def bd_whole():
    line = LINE
    return rtftable(_df(),
                    border=rtf_border(top=line, bottom=line, left=line, right=line,
                                      inside_h=line))


def bd_zones():
    line = LINE
    tbl = rtftable(_df(), border="none")
    return style_zone(tbl,
                      header=rtf_border(top=line, bottom=line),
                      last_row=rtf_border(bottom=line))


def bd_grid():
    line = LINE
    tbl = rtftable({"A": ["1", "2"], "B": ["x", "y"]}, border="none")
    return style_zone(tbl, body=rtf_border(top=line, bottom=line,
                                           left=line, right=line,
                                           inside_h=line, inside_v=line))


def bd_colspec():
    return rtftable(_df(), border="tfl",
                    col_spec=[{"col": "Value", "border": rtf_border(bottom="thick")}])


def bd_header():
    hdr = rtf_col_header(
        [col_cell(0, ""),
         col_cell((1, 2), "Drug A"),
         col_cell((3, 4), "Drug B")],
        ["Item", "N", "Mean", "N", "Mean"],
    )
    return rtftable(_df5(), col_header=hdr, border="tfl")


def bd_header_suppress():
    hdr = rtf_col_header(
        [col_cell(0, ""),
         col_cell((1, 2), "Drug A", border=rtf_border(bottom="none")),
         col_cell((3, 4), "Drug B")],
        ["Item", "N", "Mean", "N", "Mean"],
    )
    return rtftable(_df5(), col_header=hdr, border="tfl")


def bd_verbs():
    df = {"Item": ["Age", "Sex"], "A": ["1", "2"], "B": ["3", "4"], "C": ["5", "6"]}
    hdr = rtf_col_header(
        [col_cell(0, ""), col_cell((1, 3), "Treatment Group")],
        [col_cell(0, ""), col_cell((1, 3), "(N = 254)")],
        ["Item", "Placebo", "Drug A", "Drug B"],
    )
    tbl = rtftable(df, col_header=hdr, border="tfl")
    tbl = style_header(tbl, row=1, cols=[1, 2, 3],
                       border=rtf_border(top=True, bottom="none"))
    tbl = style_body(tbl, rows=lambda r: r["Item"] == "Sex",
                     border=rtf_border(bottom=True))
    return style_zone(tbl, last_row=rtf_border(bottom="double"))


REPORTS = {
    "bd_preset": bd_preset,
    "bd_whole": bd_whole,
    "bd_zones": bd_zones,
    "bd_grid": bd_grid,
    "bd_colspec": bd_colspec,
    "bd_header": bd_header,
    "bd_header_suppress": bd_header_suppress,
    "bd_verbs": bd_verbs,
}
