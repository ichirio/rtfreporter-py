"""vignettes/articles/figures.Rmd: figures.

R draws ``p`` with ggplot2 and ``alt_box`` with base graphics; here the same
figures are drawn with matplotlib (a Figure, and a drawing function), at
rtfplot()'s default render size, as R does.  Only the picture data may differ
(FIGURES).  The data are R's random numbers (rnorm, rlnorm with no seed): the
pictures use numbers of their own, and the ALT summary table (fg_mixed) the
cells R printed, saved beside the goldens."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from gate_articles import GOLD  # noqa: E402
from rtfreporter import (  # noqa: E402
    rtf_document,
    rtf_footer,
    rtf_header,
    rtfplot,
    rtfreporter_options,
)

#: R option rtfreporter.render_time, as the R goldens were written
RENDER_TIME = "2026-12-17 09:00:00"


def _text(doc) -> str:
    """The document's RTF with {DATETIME} pinned as R pins it."""
    old = rtfreporter_options(render_time=RENDER_TIME)
    try:
        return doc.generate_rtfreport()
    finally:
        rtfreporter_options(**old)


def _p() -> Figure:
    # invented summary statistics: the change from baseline is 0 at week 0
    rng = np.random.default_rng(1)
    week = np.arange(13)
    fig = Figure()
    ax = fig.subplots()
    for k, (arm, slope) in enumerate([("Placebo", 0.5), ("Drug", 0.9)]):
        mean = slope * week + np.where(week == 0, 0, rng.normal(0, 0.2, 13))
        se = np.where(week == 0, 0, 0.4 + 0.05 * week)
        x = week + (k - 0.5) * 0.2        # position_dodge(width = 0.4)
        ax.errorbar(x, mean, yerr=se, marker="o", markersize=3, linewidth=0.7,
                    capsize=3, label=arm)
    ax.set_xticks(week)
    ax.set_xlabel("Study week")
    ax.set_ylabel("Mean (SE) change from baseline\nin symptom score")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2)
    fig.tight_layout()
    return fig


def _alt_box():
    # invented ALT values at week 12, one per subject
    rng = np.random.default_rng(2)
    alt = {"Placebo": np.round(rng.lognormal(np.log(24), 0.35, 40)),
           "Drug": np.round(rng.lognormal(np.log(27), 0.40, 40))}

    def alt_box():
        plt.boxplot(list(alt.values()), tick_labels=list(alt))
        plt.xlabel("")
        plt.ylabel("ALT (U/L) at Week 12")

    return alt_box


def fg_ggplot():
    doc = (
        rtf_document(program="/studies/XYZ-001/programs/tfl/f_change.R",
                     tokens={"STUDY": "XYZ-001"})
        .rtf_section(
            header=rtf_header([
                {"l": "Ichirio Pharma", "r": "DRAFT"},
                {"l": "Protocol: {STUDY}", "r": "Page {PAGE} of {TOTAL_PAGES}"},
                {"c": ""},
                {"c": "Figure 14.2.1"},
                {"c": "Mean (SE) Change from Baseline in Symptom Score by Week"},
                {"c": "<Full Analysis Set>"}]),
            footer=rtf_footer([
                {"l": "SE = standard error; the bars are the mean +/- 1 SE."},
                {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
        .rtf_figures([_p()])
    )
    return _text(doc)


def fg_function():
    fig = rtfplot(_alt_box())
    doc = (
        rtf_document(program="/studies/XYZ-001/programs/tfl/f_alt_box.R",
                     tokens={"STUDY": "XYZ-001"})
        .rtf_section(
            header=rtf_header([
                {"l": "Ichirio Pharma", "r": "DRAFT"},
                {"l": "Protocol: {STUDY}", "r": "Page {PAGE} of {TOTAL_PAGES}"},
                {"c": ""},
                {"c": "Figure 14.2.2"},
                {"c": "Alanine Aminotransferase (U/L) at Week 12 by Treatment"},
                {"c": "<Safety Analysis Set>"}]),
            footer=rtf_footer([
                {"l": "Box: 25th to 75th percentile; line: median; whiskers: "
                      "the furthest values within 1.5 x IQR."},
                {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
        .rtf_figures(fig)
    )
    return _text(doc)


def fg_mixed():
    # ALT at week 12 summarised by arm: R's stats() of its rlnorm() values,
    # the cells R printed
    alt_tbl = pd.read_csv(GOLD / "figures" / "alt_tbl.csv", dtype=str,
                          keep_default_na=False)
    alt_title = ["Table 14.3.4.2",
                 "Summary of Alanine Aminotransferase (U/L) at Week 12",
                 "<Safety Analysis Set>"]
    report = (
        rtf_document(program="/studies/XYZ-001/programs/tfl/t_f_alt.R",
                     tokens={"STUDY": "XYZ-001"})
        .rtf_section(
            header=rtf_header([
                {"l": "Ichirio Pharma", "r": "DRAFT"},
                {"l": "Protocol: {STUDY}", "r": "Page {PAGE} of {TOTAL_PAGES}"}]),
            footer=rtf_footer([
                {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
        .rtf_tables([alt_tbl], titles=[alt_title])
        .rtf_figures([_p(), _alt_box()],
                     titles=[["Figure 14.2.1",
                              "Mean (SE) Change from Baseline in Symptom Score by Week",
                              "<Full Analysis Set>"],
                             ["Figure 14.2.2",
                              "Alanine Aminotransferase (U/L) at Week 12 by Treatment",
                              "<Safety Analysis Set>"]])
    )
    return _text(report)


REPORTS = {
    "fg_function": fg_function,
    "fg_ggplot": fg_ggplot,
    "fg_mixed": fg_mixed,
}

FIGURES = {"fg_function", "fg_ggplot", "fg_mixed"}
