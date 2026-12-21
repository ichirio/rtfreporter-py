"""vignettes/articles/output.Rmd ("Rendering, post-processing and
assembly"), its chunks in Python."""

from __future__ import annotations

import pandas as pd

from rtfreporter import as_rtftables, rtf_document


def out_doc():
    df = pd.DataFrame({
        "Parameter": ["Creatinine clearance", "  Mean", "  SD"],
        "Result": ["", "88 ug/mL", "12 ug/mL"],
    })
    return rtf_document().rtf_tables(as_rtftables(df),
                                     titles=[["Table 14.3.1 Renal Function"]])


REPORTS = {"out_doc": out_doc}
