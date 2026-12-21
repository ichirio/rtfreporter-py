"""vignettes/articles/listings.Rmd: listings with listing_spec().

The code is docs/listings.md's, which tests/test_samples_vs_r.py also runs."""

from __future__ import annotations

import pandas as pd

from rtfreporter import (
    as_rtftables,
    build_listing,
    listing_col,
    listing_spec,
    rtf_document,
    rtf_footer,
    rtf_header,
    rtf_style,
)


def _adsl() -> pd.DataFrame:
    return pd.DataFrame({
        "USUBJID":  ["XYZ01-204-1015", "XYZ01-204-1023", "XYZ01-205-100028",
                     "XYZ01-206-1034", "XYZ01-206-1045"],
        "PRIMDIAG": ["NON-SMALL CELL LUNG CANCER", "NON-SMALL CELL LUNG CANCER",
                     "SMALL CELL LUNG CANCER", "NON-SMALL CELL LUNG CANCER",
                     "SMALL CELL LUNG CANCER"],
        "TUMLOC":   ["UPPER LOBE", None, "LOWER LOBE", "UPPER LOBE", None],
        "HISTTYP":  ["ADENOCARCINOMA", "SQUAMOUS CELL CARCINOMA",
                     "SMALL CELL CARCINOMA", "ADENOCARCINOMA",
                     "SMALL CELL CARCINOMA"],
        "STAGEDX":  ["IIIA", "IV", "IIIB", "IV", "IV"],
        "HISTGR":   ["GRADE 2", "GRADE 3", "NOT ASSESSED", "GRADE 1",
                     "NOT ASSESSED"],
        "PRIORRT":  ["Y", "N", "Y", "N", "Y"],
        "BRESP1L":  ["PARTIAL RESPONSE", "PROGRESSIVE DISEASE", "COMPLETE RESPONSE",
                     "STABLE DISEASE", "PARTIAL RESPONSE"],
        "BRESPLL":  ["STABLE DISEASE", "PROGRESSIVE DISEASE", "PARTIAL RESPONSE",
                     "PROGRESSIVE DISEASE", "PROGRESSIVE DISEASE"],
        "ECOGBL":   ["0", "1", "1", "0", "2"],
    })


def _spec():
    return listing_spec([
        listing_col("USUBJID", width=15, label="Unique\nSubject ID"),
        listing_col(["PRIMDIAG", "TUMLOC", "HISTTYP"], width=22,
                    label="Primary Diagnosis/\nTumour Location/\nHistology"),
        listing_col("STAGEDX", label="Stage at\nInitial\nDiagnosis"),
        listing_col(["HISTGR", "PRIORRT"], width=18,
                    label="Histologic Grade/\nPrior Radiation\nTherapy"),
        listing_col(["BRESP1L", "BRESPLL"], width=20,
                    label="Best Response to\nthe 1st Line/\nthe Last Line"),
        listing_col("ECOGBL", label="ECOG\nPerformance\nat Baseline"),
    ])


def ls_composed():
    body = build_listing(_adsl(), _spec())
    return as_rtftables(body)


def ls_paginate():
    return as_rtftables(_adsl(), listing=_spec(), max_rows=8)


def ls_report():
    pages = as_rtftables(_adsl(), listing=_spec(), max_rows=30)
    return (
        rtf_document(
            page={"orientation": "landscape", "paper_size": "A4",     # R: page = list(...)
                  "margin_top_in": 0.5, "margin_bottom_in": 0.5,
                  "margin_left_in": 0.5, "margin_right_in": 0.5},
            style=rtf_style(font_size_half_points=16),
        )
        .rtf_section(
            header=rtf_header([["Listing 16.2.4.2"],
                               ["Baseline Disease Characteristics and Prior Therapy"],
                               ["<Safety Analysis Set>"]]),
            footer=rtf_footer([
                {"l": "Best response: to the first and to the last line of prior systemic therapy."},
                {"l": "ECOG: Eastern Cooperative Oncology Group."}]),
        )
        .rtf_tables(pages)
    )


REPORTS = {
    "ls_composed": ls_composed,
    "ls_paginate": ls_paginate,
    "ls_report": ls_report,
}
