"""vignettes/articles/section-splitting.Rmd: one section per group."""

from __future__ import annotations

import pandas as pd

from gate_articles import GOLD
from rtfreporter import as_rtftables, combine_sections, rtf_document, rtf_header

arms = ["Placebo", "Low Dose", "High Dose"]
visits = ["Baseline", "Week 24"]


def _lab_body() -> pd.DataFrame:
    # R's lab_body is summarised from set.seed(1) random numbers: its cells,
    # as the R golden prints them, are saved beside the goldens.
    return pd.read_csv(GOLD / "section-splitting" / "lab_body.csv", dtype=str,
                       keep_default_na=False)


def ss_by_value():
    pages = as_rtftables(_lab_body(),
                         split="by_value",
                         group_col="Test",
                         drop_cols="Test",
                         col_header=["Visit", *arms])
    hdr = rtf_header(rows=[
        {"l": "Acme Biopharma, Inc.", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
        {"c": "Table 14.3  Laboratory Results -- Mean (SD) by Visit"},
        {"c": "Safety Population"},
        {"c": ""}])
    return (rtf_document(page={"paper_size": "letter", "orientation": "landscape"})
            .rtf_section(header=hdr)
            .rtf_tables(pages, auto_section=True))


def ss_combine():
    alt = as_rtftables(pd.DataFrame({"Visit": visits, "Placebo": ["26.2", "25.8"]}))
    ast = as_rtftables(pd.DataFrame({"Visit": visits, "Placebo": ["23.7", "19.9"]}))
    return combine_sections({"ALT (U/L)": alt}, {"AST (U/L)": ast})


REPORTS = {
    "ss_by_value": ss_by_value,
    "ss_combine": ss_combine,
}

KNOWN = {}
