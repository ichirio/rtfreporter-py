"""vignettes/from-gt.Rmd ("From gt and gtsummary"), its chunks in Python
with great_tables."""

from __future__ import annotations

import pandas as pd

from rtfreporter import as_rtftables, rtf_document, rtf_header


def gt_basic():
    from great_tables import GT

    dm = pd.DataFrame({
        "stat": ["Age (years), mean (SD)", "Female, n (%)", "Weight (kg), mean (SD)"],
        "placebo": ["54.2 (11.3)", "14 (46.7%)", "78.4 (14.2)"],
        "drug": ["56.8 (10.1)", "17 (56.7%)", "76.9 (13.5)"],
        "total": ["55.5 (10.7)", "31 (51.7%)", "77.7 (13.8)"],
    })
    g = (
        GT(dm)
        .cols_label(stat="Characteristic", placebo="Placebo (N=30)",
                    drug="Drug (N=30)", total="Total (N=60)")
        .tab_header(title="Table 14.1.1",
                    subtitle="Demographics and baseline characteristics")
        .tab_source_note("Source: ADSL (invented example data).")
    )
    pages = as_rtftables(g)   # read_meta = True by default
    return pages


def gt_ae():
    from great_tables import GT

    ae = pd.DataFrame({
        "SOC": ["Nervous system disorders", "Nervous system disorders",
                "Nervous system disorders", "Gastrointestinal disorders",
                "Gastrointestinal disorders"],
        "PT": ["Headache", "Dizziness", "Insomnia", "Nausea", "Diarrhoea"],
        "Placebo_n": ["10 (33.3)", "2 ( 6.7)", "3 (10.0)", "6 (20.0)", "4 (13.3)"],
        "Active_n": ["13 (43.3)", "2 ( 6.7)", "4 (13.3)", "7 (23.3)", "5 (16.7)"],
        "Total_n": ["23 (38.3)", "4 ( 6.7)", "7 (11.7)", "13 (21.7)", "9 (15.0)"],
    })
    ae_gt = (
        GT(ae, groupname_col="SOC", rowname_col="PT")
        .cols_label(PT="Preferred Term",
                    Placebo_n="Placebo (N=30)",
                    Active_n="Active (N=30)",
                    Total_n="Total (N=60)")
        .tab_stubhead(label="SOC / PT")
        .cols_align("right", columns=["Placebo_n", "Active_n", "Total_n"])
        .tab_spanner(label="Treatment Arm", columns=["Placebo_n", "Active_n", "Total_n"])
        .tab_header(title="Table 14.2.1",
                    subtitle="Adverse Events Summary (Safety Population)")
        .tab_source_note("Source: ADaM ADAE.")
        .tab_footnote("Percentages are based on column N.")
    )
    return (
        rtf_document()
        .rtf_section(
            page=1,
            header=rtf_header(rows=[{"l": "Protocol RTF-101", "r": "Page {AUTO_PAGE}"}]),
            footer=None)
        .rtf_tables(as_rtftables(ae_gt))
    )


REPORTS = {"gt_basic": gt_basic, "gt_ae": gt_ae}

KNOWN = {}
