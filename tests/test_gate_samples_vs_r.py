"""The parity gate's samples and showcase (PARITY_GATE.md): R's own reports in
inst/rtf-examples/ and inst/rtf-examples/showcase/, rebuilt here from the same
input and compared byte for byte with what R's generators wrote
(data-raw/xcheck/gate_samples_r.R, tests/xcheck_golden/gate/samples/).
The goldens are R's output at rtfreporter c5059b3 (PARITY_GATE.md names it).

The inputs R makes with what Python has not (R's random numbers, Tplyr's
display frame, the gtsummary / tern reports an assembly joins) are kept beside
the goldens and read here; everything else is the R program's own code,
written in Python.

figure-example embeds the PNG R drew, so its whole file, picture data
included, is R's."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

import rtfreporter as rr

GOLD = Path(__file__).parent / "xcheck_golden" / "gate" / "samples"


def golden(name: str) -> str:
    return (GOLD / name).read_bytes().decode("ascii").replace("\r\n", "\n")


def out(doc) -> str:
    return doc.generate_rtfreport().replace("\r\n", "\n")


def mask_pict(rtf: str) -> str:
    """The RTF with every embedded picture's data replaced by a marker: what a
    figure report must match when its picture is drawn by each ecosystem."""
    return re.sub(r"(\\pict(?:\\[a-z]+-?[0-9]*)*\s*)[0-9A-Fa-f\s]+\}",
                  r"\1<pict data>}", rtf)


def read_cells(name: str) -> list[list[str]]:
    """R's cells, by position (the watermark helper's frame has no names)."""
    with open(GOLD / name, newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))[1:]


VISITS = ["Day 1", "Day 7", "Day 14", "Day 28", "Day 42", "Day 56",
          "Day 70", "Day 84", "Day 112", "Day 140", "Day 168", "Day 196"]
PK_HEADER = [
    {"l": "Drug Co., Ltd.", "r": "CONFIDENTIAL"},
    {"l": "Protocol: RTF-101", "r": "Page {PAGE} of {TOTAL_PAGES}"},
    {"c": "Table 14.2.1"},
    {"c": "Summary of Plasma Concentrations by Nominal Time and Visit"},
    {"c": "<Pharmacokinetic Analysis Set>"},
]


def pk_pages(cells: list[list[str]], span: str):
    """gen_pk_conc.R's (and the watermark helper's) pages, from R's cells."""
    names = ["Nominal Time (h)"] + VISITS
    pk = {n: [r[j] for r in cells] for j, n in enumerate(names)}
    widths = rr.auto_col_widths(pk, col_header=names)
    half = len(VISITS) // 2
    pages = rr.as_rtftables(
        pk, split="group_safe", group_by="indent", max_rows=21,
        blank_rows=rr.blank_rows_by_change("Nominal Time (h)", group_by="indent"),
        blank_row_first=True, blank_row_end=True,
        col_header=[[rr.col_cell((1, len(VISITS)), span)], names],
        column_widths_twips=widths, border="tfl")
    pages = rr.set_decimal_split(pages, cols=VISITS)
    return rr.paginate_cols(pages, at=half + 1, order="down")


# --------------------------------------------------------------- samples --

def test_pk_concentration():
    """data-raw/gen_pk_conc.R: a table split by rows and by columns."""
    pages = pk_pages(read_cells("pk-concentration-cells.csv"),
                     "Plasma Concentration (ng/mL)")
    fn = ["CV% = coefficient of variation.  BLQ = below the limit of quantitation",
          "(LLOQ = 0.500 ng/mL).  Concentrations are summarised to three",
          "significant figures; the decimal points are aligned by column splitting."]
    doc = (rr.rtf_document(page=rr.rtf_page(orientation="landscape"))
           .rtf_section(page=1, header=rr.rtf_header(PK_HEADER)))
    for p in pages:
        doc = doc.rtf_tables(p)
    doc = rr.rtf_footnotes(doc, [fn for _ in pages])
    assert out(doc) == golden("pk-concentration.rtf")


def test_watermark_example():
    """data-raw/gen_watermark_example.R: per-slot fonts, Unicode, a watermark."""
    pages = pk_pages(read_cells("watermark-example-cells.csv"),
                     "Plasma Concentration (ng/mL);  λ_{z} = 0.18 h^{-1},  t½ = 3.8 h")
    fn = [
        "C_{max} = maximum concentration (μg/mL = 1000 ng/mL); "
        "AUC in ng·h/mL; λ_{z} = terminal rate constant; t½ = half-life.",
        "Mean ± SD.  BLQ = below the limit of quantitation "
        "(≤ 0.500 ng/mL); subjects with compliance ≥ 80%.  Samples assayed at 25 °C.",
        "注: 数値は架空のデータです。 (Japanese note)",
    ]
    doc = rr.rtf_document(
        page=rr.rtf_page(orientation="landscape"),
        font_table=[{"name": {"latin": "Courier New", "east_asian": "MS Gothic"}}],
        font_lang={"east_asian": "ja"},
        watermark=rr.rtf_watermark("DRAFT")).rtf_section(
            page=1, header=rr.rtf_header(PK_HEADER))
    for p in pages:
        doc = doc.rtf_tables(p)
    doc = rr.rtf_footnotes(doc, [fn for _ in pages])
    assert out(doc) == golden("watermark-example.rtf")


def test_figure_example():
    """data-raw/gen_figure_example.R, embedding the PNG R drew."""
    header = rr.rtf_header([{"l": "Drug Co., Ltd.", "r": "CONFIDENTIAL"},
                            {"l": "Protocol: RTF-101", "r": "Page {PAGE} of {TOTAL_PAGES}"}])
    footer = rr.rtf_footer([{"l": "Figure 14.2.1 - fictional data, for layout review"}])
    doc = (rr.rtf_document(page=rr.rtf_page(orientation="landscape"))
           .rtf_section(page=1, header=header, footer=footer)
           .rtf_figures([rr.rtfplot(str(GOLD / "figure-example.png"), width_twips=11520,
                                    height_twips=7200, align="center")],
                        titles=[["Figure 14.2.1",
                                 "Mean Change from Baseline in Systolic Blood Pressure by Visit",
                                 "Safety Population"]],
                        footnotes=[["Error bars show the standard error of the mean.",
                                    "Source: data-raw/gen_figure_example.R (fictional data)"]]))
    got = out(doc)
    assert mask_pict(got) == mask_pict(golden("figure-example.rtf"))
    assert got == golden("figure-example.rtf")   # the same PNG, so the same bytes


def test_pharmaverse_assembled(tmp_path):
    """data-raw/gen_tlg_catalog_rtf.R's assemble_rtf() of its two reports (made
    with gtsummary and tern in R; kept as R wrote them)."""
    f1 = tmp_path / "pharmaverse-demographic-gtsummary.rtf"
    f2 = tmp_path / "pharmaverse-adverse-events-tern.rtf"
    f1.write_bytes((GOLD / "assembled-input-1.rtf").read_bytes())
    f2.write_bytes((GOLD / "assembled-input-2.rtf").read_bytes())
    book = tmp_path / "pharmaverse-assembled.rtf"
    rr.assemble_rtf(
        [str(f1), str(f2)], str(book), overwrite=True,
        book_page="Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}",
        toc=[{"file": str(f1), "heading": "DEMOGRAPHIC DATA", "level": 2,
              "label": "Table 14.1.1b  Demographic and Baseline Characteristics (gtsummary)"},
             {"file": str(f2), "heading": "SAFETY DATA", "level": 2,
              "label": "Table 14.3.1a  Adverse Events by SOC and Preferred Term (tern)"}],
        toc_title="Table of Contents")
    got = book.read_bytes().decode("ascii").replace("\r\n", "\n")
    assert got == golden("pharmaverse-assembled.rtf")


# -------------------------------------------------------------- showcase --

ARMS = ["Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"]
# R: rtf_document(page = list(paper_size = "letter", orientation = "landscape"))
LETTER_LANDSCAPE = {"paper_size": "letter", "orientation": "landscape"}


def read_disp(name: str) -> dict:
    return json.loads((GOLD / name).read_text(encoding="utf-8"))


def test_showcase_dm_tplyr():
    """showcase-dm.Rmd, the Tplyr block: Tplyr's display frame through the
    shared rtfreporter furniture."""
    disp = read_disp("dm_tplyr-disp.json")
    arm_n = dict(zip(ARMS, (disp[a][0] for a in ARMS), strict=True))   # "Number of Subjects"
    dm_header = rr.rtf_header([
        {"l": "Acme Biopharma, Inc.", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
        {"l": "Protocol ABC-2026-001", "r": "Status: Draft"},
        {"c": "Table 14.1.1"},
        {"c": "Summary of Demographic and Baseline Characteristics"},
        {"c": "Safety Population"},
        {"c": ""}])
    dm_footer = rr.rtf_footer([
        {"l": "Note: Percentages are based on the number of non-missing subjects "
              "in each treatment group."},
        {"l": "Program: /prod/abc/tfl/t_14_1_1_dm.R", "r": "Generated: 2026-06-17 09:14"},
        {"l": "Source: ADSL", "r": "CONFIDENTIAL"}])
    col_header = ["Characteristic"] + [f"{a}\nN = {arm_n[a]}" for a in ARMS]
    col_spec = ([{"col": 0, "align": "left", "header_align": "center"}]
                + [{"col": j, "align": "center", "header_align": "center"} for j in (1, 2, 3)])
    pages = rr.as_rtftables(disp, align_count_pct=True, col_header=col_header,
                            col_spec=col_spec, col_rel_width=[40, 20, 20, 20],
                            blank_rows="between_groups")
    doc = (rr.rtf_document(page=LETTER_LANDSCAPE)
           .rtf_section(page=1, header=dm_header, footer=dm_footer)
           .rtf_tables(pages))
    assert out(doc) == golden("dm_tplyr.rtf")


def fmt_ae(x, nbsp=" "):
    """showcase-ae.Rmd's cell formatter: a bare zero becomes "0 (0.0%)", then
    the column is aligned."""
    x = ["0 (0.0%)" if (v or "").strip() == "0" else v for v in x]
    return rr.fmt_count_paren(x, nbsp=nbsp, bare=True)


def test_showcase_ae_tplyr():
    """showcase-ae.Rmd, the Tplyr block (paginated with group_force)."""
    disp = read_disp("ae_tplyr-disp.json")
    arm_n = {"Placebo": 86, "Xanomeline Low Dose": 96, "Xanomeline High Dose": 72}
    ae_header = rr.rtf_header([
        {"l": "Acme Biopharma, Inc.", "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"},
        {"l": "Protocol ABC-2026-001", "r": "Status: Draft"},
        {"c": "Table 14.3.1"},
        {"c": "Treatment-Emergent Adverse Events Occurring in >= 3% of Subjects "
              "in Any Treatment Group"},
        {"c": "by System Organ Class and Preferred Term -- Safety Population"},
        {"c": ""}])
    ae_footer = rr.rtf_footer([
        {"l": "Note: A subject with multiple events within a category is counted once "
              "for that category. Percentages use the number of subjects in the safety "
              "population per group."},
        {"l": "Program: /prod/abc/tfl/t_14_3_1_ae.R", "r": "Generated: 2026-06-17 09:14"},
        {"l": "Source: ADSL, ADAE", "r": "CONFIDENTIAL"}])
    col_header = (["System Organ Class /\nPreferred Term"]
                  + [f"{a}\nN = {arm_n[a]}" for a in ARMS])
    col_spec = ([{"col": 0, "align": "left", "header_align": "left"}]
                + [{"col": j, "align": "center", "header_align": "center"} for j in (1, 2, 3)])
    pages = rr.as_rtftables(disp, col_header=col_header, split="group_force",
                            max_rows=16, blank_rows="between_groups", cell_format=fmt_ae,
                            col_spec=col_spec, col_rel_width=[0.52, 0.16, 0.16, 0.16],
                            row_height_twips=200)
    doc = (rr.rtf_document(page=LETTER_LANDSCAPE)
           .rtf_section(page=1, header=ae_header, footer=ae_footer)
           .rtf_tables(pages))
    assert out(doc) == golden("ae_tplyr.rtf")


@pytest.mark.parametrize("name", sorted(p.name for p in GOLD.glob("*.rtf")))
def test_every_golden_has_its_test(name):
    """A golden R wrote is compared by a test above (assembled inputs aside)."""
    tested = {"pk-concentration.rtf", "watermark-example.rtf", "figure-example.rtf",
              "pharmaverse-assembled.rtf", "dm_tplyr.rtf", "ae_tplyr.rtf",
              "assembled-input-1.rtf", "assembled-input-2.rtf"}
    assert name in tested
