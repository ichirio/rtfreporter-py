"""vignettes/articles/page-setup.Rmd: the reports its chunks keep (ps_*).

The article's chunks that set ``options(rtfreporter.*)`` are not evaluated
(``eval = FALSE``), so no report here changes the session's options."""

from __future__ import annotations

from rtfreporter import (
    as_rtftables,
    rtf_border,
    rtf_border_line,
    rtf_document,
    rtf_header,
    rtf_section,
    rtf_style,
    rtf_tables,
)


def _df():
    return {"Parameter": ["Age (years)", "  Mean", "  SD"],
            "Value": ["", "75.1", "8.2"]}


def ps_quick():
    return rtf_tables(rtf_document(), as_rtftables(_df()))


def ps_portrait():
    doc = rtf_document(page={
        "orientation": "portrait",
        "width_in": 8.27, "height_in": 11.69,
        "margin_left_in": 0.75, "margin_right_in": 0.75,
        "margin_top_in": 1.0, "margin_bottom_in": 1.0,
    })
    return rtf_tables(doc, as_rtftables(_df()))


def ps_font():
    return rtf_tables(rtf_document(font_table=[{"name": "Arial"}]), as_rtftables(_df()))


def ps_fontsize():
    doc = rtf_document(style=rtf_style(font_size_half_points=22))
    return rtf_tables(doc, as_rtftables(_df()))


def ps_rowheight():
    return rtf_tables(rtf_document(), as_rtftables(
        _df(),
        row_height_twips=280,
        header_row_height_twips=300,
        blank_row_height_twips=140,
    ))


def ps_colors_border():
    navy_rule = rtf_border(bottom=rtf_border_line(color="#1F4E79"))
    doc = rtf_section(rtf_document(), page=1,
                      header=rtf_header(rows=[{"l": "Protocol XYZ-001"}], border=navy_rule),
                      footer=None)
    return rtf_tables(doc, as_rtftables(_df()))


def ps_colors():
    return rtf_tables(rtf_document(), as_rtftables(
        _df(),
        col_spec=[{"col": 1, "color": "#C00000"}],  # column 2 text in red
    ))


REPORTS = {
    "ps_quick": ps_quick,
    "ps_portrait": ps_portrait,
    "ps_font": ps_font,
    "ps_fontsize": ps_fontsize,
    "ps_rowheight": ps_rowheight,
    "ps_colors_border": ps_colors_border,
    "ps_colors": ps_colors,
}

KNOWN = {}
