"""vignettes/articles/gallery.Rmd: its two figures, f_km and f_vs.

R draws the Kaplan-Meier plot with base graphics and survival, and the mean
change from baseline with ggplot2, both on the CDISC pilot data; here each is
drawn with matplotlib at the same render size (8 x 4.6 in at 150 dpi).  Only
the picture data may differ (FIGURES), so the pictures use invented numbers
of the same shape.  The gallery's tables and listing are table plans (out of
scope)."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from rtfreporter import (  # noqa: E402
    rtf_document,
    rtf_footer,
    rtf_header,
    rtfplot,
    rtfreporter_options,
)

#: R option rtfreporter.render_time, as the R goldens were written
RENDER_TIME = "2026-12-17 09:00:00"
ARMS = ["Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"]
COLOURS = ["grey", "#1f77b4", "#d62728"]


def _text(doc) -> str:
    old = rtfreporter_options(render_time=RENDER_TIME)
    try:
        return doc.generate_rtfreport()
    finally:
        rtfreporter_options(**old)


def _doc(program, number, title, notes):
    return (
        rtf_document(program=program, tokens={"STUDY": "XYZ-001"})
        .rtf_section(
            header=rtf_header([
                {"l": "Ichirio Pharma", "r": "DRAFT"},
                {"l": "Protocol: {STUDY} (CDISC pilot data)",
                 "r": "Page {PAGE} of {TOTAL_PAGES}"},
                {"c": ""},
                {"c": number},
                {"c": title},
                {"c": "<Safety Analysis Set>"}]),
            footer=rtf_footer([*({"l": n} for n in notes),
                               {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
    )


def _km():
    # invented step curves, one per arm
    plt.subplots_adjust(left=0.12, bottom=0.14, right=0.98, top=0.97)
    for k, (arm, col) in enumerate(zip(ARMS, COLOURS, strict=True)):
        t = [0, 20, 45, 80, 120, 180]
        s = [1.0, 0.95 - 0.05 * k, 0.88 - 0.1 * k, 0.8 - 0.12 * k,
             0.74 - 0.13 * k, 0.7 - 0.14 * k]
        plt.step(t, s, where="post", color=col, linestyle="--" if k == 0 else "-",
                 linewidth=2, label=arm)
    plt.xlabel("Days since first dose")
    plt.ylabel("Probability of no skin event")
    plt.legend(loc="lower left", frameon=False)


def f_km():
    doc = _doc("/studies/XYZ-001/programs/tfl/f_km.R", "Figure 14.3.2.1",
               "Time to First Skin and Subcutaneous Tissue Event",
               ["Time from the first dose to the first treatment-emergent skin and "
                "subcutaneous tissue event.",
                "Subjects without one are censored at the last dose (+)."])
    return _text(doc.rtf_figures(rtfplot(_km, render_width=8, render_height=4.6,
                                         render_dpi=150)))


def _vs():
    # invented mean (SE) changes at weeks 8, 16 and 24
    for k, (arm, col) in enumerate(zip(ARMS, COLOURS, strict=True)):
        x = [w + (k - 1) * 0.6 for w in (8, 16, 24)]
        m = [-1.0 - k, -2.0 - k, -1.5 - k]
        plt.errorbar(x, m, yerr=[1.5, 1.6, 1.8], color=col, marker="o", label=arm)
    plt.axhline(0, color="0.7")
    plt.xticks([8, 16, 24])
    plt.xlabel("Week")
    plt.ylabel("Mean (SE) change in systolic BP (mmHg)")
    plt.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False)
    plt.tight_layout()


def f_vs():
    doc = _doc("/studies/XYZ-001/programs/tfl/f_vs.R", "Figure 14.3.5.1",
               "Mean Change from Baseline in Systolic Blood Pressure",
               ["SE = standard error.",
                "Systolic blood pressure measured after lying down for 5 minutes."])
    return _text(doc.rtf_figures(rtfplot(_vs, render_width=8, render_height=4.6,
                                         render_dpi=150)))


REPORTS = {"f_km": f_km, "f_vs": f_vs}
FIGURES = {"f_km", "f_vs"}
