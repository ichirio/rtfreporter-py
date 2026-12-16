"""Python builders of the R articles' reports, for tests/test_gate_articles_vs_r.py.

One module per R article (``vignettes/articles/<name>.Rmd`` or
``vignettes/<name>.Rmd``), named after it with ``-`` as ``_``.  Each module
defines ``REPORTS``: a dict of report name (the R golden's file name without
``.rtf``) to a function of no arguments returning an ``RtfDocument``, a list
of pages, one table, or the RTF text itself -- the R chunk's code written in
Python, on the same data.  ``FIGURES`` names the reports whose embedded
picture is drawn by each ecosystem's plotting library: those must match R
byte for byte outside the picture data.  ``KNOWN`` maps a report to the
reason it differs (an r-differences row), and the test expects it to fail.
"""

from __future__ import annotations

import importlib
from pathlib import Path

GOLD = Path(__file__).resolve().parent.parent / "xcheck_golden" / "gate" / "articles"


def article_module(article: str):
    return importlib.import_module(f"gate_articles.{article.replace('-', '_')}")


def keep(x):
    """R's hidden ``.keep(x, file)``: a document as it is, a figure on a
    default document, anything else through ``rtf_tables()`` of a default
    document."""
    import rtfreporter as rr

    if isinstance(x, rr.RtfDocument):
        return x
    from rtfreporter.figure import Figure

    if isinstance(x, Figure):
        return rr.rtf_document().rtf_figures(x)
    return rr.rtf_document().rtf_tables(x)
