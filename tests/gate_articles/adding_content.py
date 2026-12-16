"""vignettes/articles/adding-content.Rmd ("Adding tables and figures"), its
chunks in Python."""

from __future__ import annotations

import os
import tempfile

import pandas as pd

from rtfreporter import (
    generate_rtfreport,
    rtf_border,
    rtf_document,
    rtfreporter_options,
    rtftable,
)

RENDER_TIME = "2026-12-17 09:00:00"


# the pictures' files, removed when the session ends
_TMP = tempfile.TemporaryDirectory()


def _df1():
    return pd.DataFrame({"Parameter": ["Age", "  Mean", "  SD"],
                         "Value": ["", "75.1", "8.2"]})


def _df2():
    return pd.DataFrame({"Parameter": ["Sex", "  F", "  M"],
                         "Value": ["", "53%", "47%"]})


def ac_single():
    tbl = rtftable(_df1(), border="tfl", row_height_twips=280,
                   col_rel_width=[2, 1],
                   col_spec=[{"col": 1, "align": "right"}])
    return rtf_document().rtf_tables(tbl)


def ac_row_title():
    # Columns 1-2 are row headings (left); columns 3+ are data (centre).
    return rtftable(_df1(), row_title=[0, 1])


def ac_titles_pages():
    return rtf_document().rtf_tables(
        [_df1(), _df2()],
        titles=[["Table 14.1.1", "Demographics"],
                ["Table 14.1.2", "Sex"]],
        footnotes=[["Source: ADSL"], None],
    )


def ac_titles_common():
    return rtf_document().rtf_tables(
        [_df1(), _df2()],
        footnotes=[["Confidential", "Source: ADSL"]])   # on both pages


def ac_titles():
    doc = (
        rtf_document()
        .rtf_tables(
            [_df1()],
            titles=[[
                "Table 14.1.1",
                {"text": "Provisional", "italic": True, "color": "#C00000"},
            ]])
        .rtf_footnotes([[{"l": "Source: ADSL", "r": "Run: {DATETIME:%Y-%m-%d}"}]],
                       border=rtf_border(top=True))
    )
    # R wrote the golden with {DATETIME} pinned (rtfreporter.render_time)
    old = rtfreporter_options(render_time=RENDER_TIME)
    try:
        return generate_rtfreport(doc)
    finally:
        rtfreporter_options(**old)


def _img():
    """R's png(img, width = 2500, height = 1438, res = 300);
    plot(1:10, main = "Mean over time"), drawn with matplotlib at the same
    pixel size and resolution."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(2500 / 300, 1438 / 300))
    ax.plot(range(1, 11), range(1, 11), "o", mfc="none", color="black")
    ax.set_title("Mean over time")
    img = os.path.join(_TMP.name, "img.png")   # R's tempfile()
    fig.savefig(img, dpi=300)
    plt.close(fig)
    return img


def ac_figure():
    img = _img()
    return rtf_document().rtf_figures(
        [img], align="center",   # native size (~8.3 x 4.8 in)
        titles=[["Figure 14.2.1", "Mean over time"]])


REPORTS = {
    "ac_single": ac_single,
    "ac_row_title": ac_row_title,
    "ac_titles_pages": ac_titles_pages,
    "ac_titles_common": ac_titles_common,
    "ac_titles": ac_titles,
    "ac_figure": ac_figure,
}

FIGURES = {"ac_figure"}
