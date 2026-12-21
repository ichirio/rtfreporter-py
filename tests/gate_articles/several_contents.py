"""vignettes/articles/several-contents.Rmd: the {column} tokens chunk.

The article's other reports are built with table_plan(), out of scope here."""

from __future__ import annotations

import pandas as pd

from rtfreporter import as_rtftables, rtf_document, rtf_header


def t_tokens():
    lab = pd.DataFrame({
        "PARAM": ["ALT (U/L)"] * 3 + ["AST (U/L)"] * 3,
        "Visit": ["Baseline", "Week 2", "Week 4"] * 2,
        "Mean": [21.3, 22.0, 21.8, 24.1, 24.9, 25.2],
    })
    pages = as_rtftables(lab, page_by="PARAM", drop_cols="PARAM")
    return (rtf_document()
            .rtf_section(header=rtf_header([{"l": "Parameter: {PARAM}",
                                             "r": "Page {PAGE} of {TOTAL_PAGES}"}]))
            .rtf_tables(pages, titles=[["Table 14.3.1", "Mean of {PARAM} by Visit"]]))


REPORTS = {
    "t_tokens": t_tokens,
}
