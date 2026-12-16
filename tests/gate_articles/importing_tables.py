"""vignettes/articles/importing-tables.Rmd: importing tables."""

from __future__ import annotations

import re

import pandas as pd

from rtfreporter import as_rtftable, as_rtftables


def _df() -> pd.DataFrame:
    return pd.DataFrame({
        "Parameter": ["Age (years)", "  Mean", "  SD"],
        "Placebo": ["", "75.1", "8.2"],
        "Active": ["", "74.4", "7.9"],
    })


def im_df():
    return as_rtftables(_df())     # a list of RtfTable page objects


def im_tbl():
    return as_rtftable(_df())      # one RtfTable, not a list


def im_gt():
    from great_tables import GT

    # R: head(mtcars[, c("mpg", "cyl")], 3); both columns are doubles in R
    mtcars = pd.DataFrame({"mpg": [21.0, 21.0, 22.8], "cyl": [6.0, 6.0, 4.0]})
    g = (GT(mtcars)
         .cols_label(mpg="Miles/gallon", cyl="Cylinders")
         .cols_align("right", columns=["mpg", "cyl"]))
    return as_rtftable(g)          # reads the labels + alignment


REPORTS = {
    "im_df": im_df,
    "im_tbl": im_tbl,
    "im_gt": im_gt,
}



def _cyl_as_r(rtf: str) -> str:
    """R's gt writes the unformatted whole-number column cyl with format():
    "6", "4"; great_tables writes "6.0", "4.0" (docs/r-differences.md, "Where
    the shape of a call differs").  Only those cells -- the second cell of a
    body row -- are put back as R writes them."""
    return re.sub(r"(\\qr\\li0\\ri0 [0-9.]+\\cell\\qr\\li0\\ri0 )(\d+)\.0(\\cell\\row)",
                  r"\1\2\3", rtf)


ACCEPTED = {
    "im_gt": ("r-differences: an unformatted float column of a GT is written as "
              "great_tables shows it (6.0), R's gt as format() does (6)", _cyl_as_r),
}
