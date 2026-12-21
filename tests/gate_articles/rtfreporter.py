"""vignettes/rtfreporter.Rmd ("Get started"): its "bring your own table"
chunk in Python.  t_dm is a table plan on an ARD (out of scope here).

The chunk summarises cards::ADSL (the CDISC pilot ADSL), which Python does not
have: its ARM and AGE columns are kept as adsl.csv by the R golden script, and
the N and mean (SD) are computed here as R computes them."""

from __future__ import annotations

import csv
import statistics

from gate_articles import GOLD
from rtfreporter import rtf_col_header, rtf_document, rtftable


def t_byo():
    with open(GOLD / "rtfreporter" / "adsl.csv", newline="", encoding="utf-8") as fh:
        adsl = list(csv.DictReader(fh))
    arms = sorted({r["ARM"] for r in adsl})                    # table(): sorted levels
    ages = {a: [float(r["AGE"]) for r in adsl if r["ARM"] == a] for a in arms}
    n = {a: len(ages[a]) for a in arms}                         # table(adsl$ARM)
    age = [f"{statistics.mean(ages[a]):.1f} ({statistics.stdev(ages[a]):.2f})"
           for a in arms]                           # tapply(adsl$AGE, adsl$ARM, ...)
    df = {"Parameter": ["Age, mean (SD)"]}
    df.update({f"X{i}": [a] for i, a in enumerate(age, start=1)})   # t(as.vector(age))
    return rtf_document().rtf_tables(
        rtftable(df, border="tfl", col_header=rtf_col_header(
            ["", *(f"{k}\n(N={v:d})" for k, v in n.items())])),
        titles=[["Table 1", "A table brought as a data frame"]])


REPORTS = {"t_byo": t_byo}
