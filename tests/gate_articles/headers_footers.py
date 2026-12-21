"""vignettes/articles/headers-footers.Rmd: the reports its chunks keep (hf_*).

R wrote the goldens with ``{DATETIME}`` pinned (``rtfreporter.render_time``),
so the report that uses it is rendered here under the same option, set and
restored around the render."""

from __future__ import annotations

import pandas as pd

from rtfreporter import (
    generate_rtfreport,
    rtf_document,
    rtf_footer,
    rtf_header,
    rtf_section,
    rtf_tables,
    rtfreporter_options,
)

RENDER_TIME = "2026-12-17 09:00:00"


def _df():
    # R's data.frame(): a pandas DataFrame
    return pd.DataFrame({"A": ["1", "2"], "B": ["x", "y"]})


def _hdr():
    # the chunk "bold-row": the last `hdr` the article defines before it is used
    return rtf_header(rows=[
        {"columns": {"l": "Example Pharma Study EP-101", "r": "Confidential"},
         "bold": True},
        {"l": "Table 14.1.1", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
    ])


def _ftr():
    return rtf_footer({"c": "ACME Pharma, Inc."})


def hf_whole_doc():
    df = _df()
    doc = rtf_tables(rtf_document(), [df, df, df])  # three pages
    return rtf_section(doc, page=1, header=_hdr(), footer=_ftr())


def hf_ranges():
    df = _df()
    hdr_b = rtf_header(rows=[{"l": "Protocol XYZ-001", "r": "Table 14.2.1"}])
    doc = rtf_tables(rtf_document(), [df, df, df, df])
    doc = rtf_section(doc, page=1, header=_hdr(), footer=_ftr())
    return rtf_section(doc, page=3, header=hdr_b, footer=None)  # None = keep ftr


def hf_auto_section():
    df = _df()
    doc = rtf_section(rtf_document(), header=_hdr(), footer=_ftr())  # base (no page)
    return rtf_tables(doc, {"Demographics": df, "Adverse events": df},
                      auto_section=True, section_label_align="center")


def hf_run_tokens():
    df = _df()
    doc = rtf_document(program_fallback="programs/t_dm.R")
    doc = rtf_tables(doc, [df])
    doc = rtf_section(doc, page=1, footer=rtf_footer([
        {"l": "Program: {PROGRAM}", "r": "Run: {DATETIME:%Y-%m-%d %H:%M}"}]))
    old = rtfreporter_options(render_time=RENDER_TIME)
    try:
        return generate_rtfreport(doc)
    finally:
        rtfreporter_options(**old)


def hf_own_tokens():
    hdr_study = rtf_header([
        {"l": "Study {STUDY}", "r": "Page {PAGE} of {TOTAL_PAGES}"},
        {"c": "{POPULATION}"}],                 # left out when POPULATION is ""
        drop_empty_rows=True)
    doc = rtf_document(tokens={"STUDY": "ABC-123", "POPULATION": ""})
    doc = rtf_tables(doc, [_df()])
    return rtf_section(doc, page=1, header=hdr_study)


REPORTS = {
    "hf_whole_doc": hf_whole_doc,
    "hf_ranges": hf_ranges,
    "hf_auto_section": hf_auto_section,
    "hf_run_tokens": hf_run_tokens,
    "hf_own_tokens": hf_own_tokens,
}

KNOWN = {
    # R found its program as the script Rscript ran (the gate's
    # data-raw/xcheck/gate_articles_r.R); Python finds the script it runs
    # (pytest).  With that program given, the bytes are R's.
    "hf_run_tokens": "r-differences: Where the shape of a call differs: {PROGRAM} is "
                     "found from each language's own way of running a program",
}
