"""vignettes/articles/importing-tables.Rmd: importing tables."""

from __future__ import annotations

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

KNOWN = {
    "im_gt": "open (the maintainer decides): an unformatted number of a GT prints "
             "as great_tables' str() (6.0 -> \"6.0\"), R gt's as format() of its "
             "column (\"6\"; 21 and 22.8 -> \"21.0\", \"22.8\")",
}
