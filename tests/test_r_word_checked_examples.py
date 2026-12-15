"""Port of R tests/testthat/test-word-checked-examples.R: the two examples
in R's inst/rtf-examples/ a person checked in Word, rebuilt here and compared
byte for byte with R's (data-raw/xcheck/p5_r.R rebuilds them with R's helper;
its watermark example is the shipped file).  The PK cells come from R's
random numbers, so R writes them (pk-cells.csv) and this lays them out; the
figure embeds the PNG R drew, so the whole file, picture data included, is
R's."""

import csv

from helpers import p5_dir, p5_golden, p5_out

import rtfreporter as rr

N = "word_checked_examples"
VISITS = ["Day 1", "Day 7", "Day 14", "Day 28", "Day 42", "Day 56",
          "Day 70", "Day 84", "Day 112", "Day 140", "Day 168", "Day 196"]


def _pk_parts(span):
    with open(p5_dir(N) / "pk-cells.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))[1:]
    names = ["Nominal Time (h)"] + VISITS
    pk = {n: [r[j] for r in rows] for j, n in enumerate(names)}
    widths = rr.auto_col_widths(pk, col_header=names)
    half = len(VISITS) // 2
    pages = rr.paginate_cols(rr.set_decimal_split(rr.as_rtftables(
        pk, split="group_safe", group_by="indent", max_rows=21,
        blank_rows=rr.blank_rows_by_change("Nominal Time (h)", group_by="indent"),
        blank_row_first=True, blank_row_end=True,
        col_header=[[rr.col_cell((1, len(VISITS)), span)], names],
        column_widths_twips=widths, border="tfl"), cols=VISITS),
        at=half + 1, order="down")
    header = rr.rtf_header([
        {"l": "Drug Co., Ltd.", "r": "CONFIDENTIAL"},
        {"l": "Protocol: RTF-101", "r": "Page {PAGE} of {TOTAL_PAGES}"},
        {"c": "Table 14.2.1"},
        {"c": "Summary of Plasma Concentrations by Nominal Time and Visit"},
        {"c": "<Pharmacokinetic Analysis Set>"}])
    return pages, header


def test_watermark_example_rebuilt_byte_for_byte():
    pages, header = _pk_parts("Plasma Concentration (ng/mL)"
                              ";  λ_{z} = 0.18 h^{-1},  t½ = 3.8 h")
    fn = [
        "C_{max} = maximum concentration (μg/mL = 1000 ng/mL); "
        "AUC in ng·h/mL; λ_{z} = terminal rate constant; t½ = half-life.",
        "Mean ± SD.  BLQ = below the limit of quantitation "
        "(≤ 0.500 ng/mL); subjects with compliance ≥ 80%.  Samples assayed at 25 °C.",
        "注: 数値は架空のデータです。"
        " (Japanese note)",
    ]
    doc = rr.rtf_document(
        page=rr.rtf_page(orientation="landscape"),
        font_table=[{"name": {"latin": "Courier New", "east_asian": "MS Gothic"}}],
        font_lang={"east_asian": "ja"},
        watermark=rr.rtf_watermark("DRAFT")).rtf_section(page=1, header=header)
    for p in pages:
        doc = doc.rtf_tables(p)
    doc = rr.rtf_footnotes(doc, [fn for _ in pages])
    assert p5_out(doc) == p5_golden(N, "watermark-example")


def test_figure_example_rebuilt_byte_for_byte():
    header = rr.rtf_header([{"l": "Drug Co., Ltd.", "r": "CONFIDENTIAL"},
                            {"l": "Protocol: RTF-101", "r": "Page {PAGE} of {TOTAL_PAGES}"}])
    footer = rr.rtf_footer([{"l": "Figure 14.2.1 - fictional data, for layout review"}])
    png = str(p5_dir(N) / "figure-example.png")
    doc = (rr.rtf_document(page=rr.rtf_page(orientation="landscape"))
           .rtf_section(page=1, header=header, footer=footer)
           .rtf_figures([rr.rtfplot(png, width_twips=11520, height_twips=7200, align="center")],
                        titles=[["Figure 14.2.1",
                                 "Mean Change from Baseline in Systolic Blood Pressure by Visit",
                                 "Safety Population"]],
                        footnotes=[["Error bars show the standard error of the mean.",
                                    "Source: data-raw/gen_figure_example.R (fictional data)"]]))
    assert p5_out(doc) == p5_golden(N, "figure-example")
