"""Port of R tests/testthat/test-pk-conc-example.R: the PK concentration
example, where set_decimal_split() and paginate_cols() meet.  The document is
compared byte for byte with R's, and the page structure with R's values
(data-raw/xcheck/p5_r.R); positions are 0-based here."""

import re

from helpers import p5_golden, p5_json, p5_out

import rtfreporter as rr
from rtfreporter.render import compute_cellx, render_rtftable

N = "pk_conc_example"
R = p5_json(N, "pages")
VISITS = ["Day 1", "Day 7", "Day 14", "Day 28", "Day 42", "Day 56",
          "Day 70", "Day 84", "Day 112", "Day 140", "Day 168", "Day 196"]
STATS = ["n", "Mean", "SD", "CV%", "Median", "Min, Max"]
HALF = len(VISITS) // 2
W = R["writable"]


def _fmt(x):
    if x >= 1000:
        return f"{x:.1f}"
    if x >= 100:
        return f"{x:.2f}"
    if x >= 10:
        return f"{x:.3f}"
    return f"{x:.4f}"


def _cell(stat, t, v):
    if t == "24 h" and v == 1:
        return {"n": "24", "Min, Max": "BLQ, BLQ"}.get(stat, "BLQ")
    if t == "24 h" and v == 2 and stat in ("Mean", "Median"):
        return "<0.500"
    base = 1000 + 25 * v
    return {"n": "24", "Mean": _fmt(base), "SD": _fmt(base * 0.2), "CV%": "19.9",
            "Median": _fmt(base * 0.97),
            "Min, Max": f"{base * 0.55:.2f}, {base * 1.62:.1f}"}.get(stat, "")


def _df():
    rows = []
    for t in ("0.5 h", "24 h"):
        rows.append([t] + [""] * len(VISITS))
        for s in STATS:
            rows.append(["  " + s] + [_cell(s, t, v) for v in range(1, len(VISITS) + 1)])
    names = ["Nominal Time (h)"] + VISITS
    return {n: [r[j] for r in rows] for j, n in enumerate(names)}


def _widths():
    d = _df()
    return rr.auto_col_widths(d, col_header=list(d))


def _pages():
    return rr.paginate_cols(rr.set_decimal_split(rr.as_rtftables(
        _df(), split="group_safe", group_by="indent", max_rows=7,
        col_header=[[rr.col_cell((1, len(VISITS)), "Plasma Concentration (ng/mL)")],
                    ["Nominal Time (h)"] + VISITS],
        column_widths_twips=_widths(), border="tfl"), cols=VISITS),
        at=HALF + 1, order="down")


def _right(p):
    return compute_cellx(p.ncols, W, p)[-1]


def test_widths_are_rs():
    assert _widths() == R["widths"]


def test_row_bands_by_column_blocks_row_band_outer():
    pages = _pages()
    assert len(pages) == 4
    assert [p.column_names for p in pages] == R["cols"]
    assert [p.rows[0][0] for p in pages] == R["first"]


def test_decimal_split_cols_reindexed_onto_each_page():
    for p, rc in zip(_pages(), R["split_cols"], strict=True):
        assert p.decimal_split["cols"] == [c - 1 for c in rc]
        assert p.ncols == HALF + 1
        assert 0 not in p.decimal_split["cols"]


def test_stub_repeated_on_every_page():
    for p in _pages():
        assert p.column_names[0] == "Nominal Time (h)"


def test_the_whole_table_does_not_fit_but_each_block_does():
    full = rr.as_rtftables(_df(), column_widths_twips=_widths(), border="tfl")[0]
    wide = compute_cellx(full.ncols, W, full)[-1]
    assert wide == R["full_right"]
    assert wide / W > 1.5
    for p, cx in zip(_pages(), R["cellx"], strict=True):
        assert compute_cellx(p.ncols, W, p) == cx
        assert _right(p) <= W
        assert _right(p) / W > 0.9


def test_rows_render_and_close_at_the_page_edge():
    for p in _pages():
        out = render_rtftable(p, W)
        assert out
        assert all(re.search(rf"\\cellx{_right(p)}([^0-9]|$)", r) for r in out)
    out = render_rtftable(_pages()[0], W)
    mean = next(r for r in out if "Mean" in r)
    assert len(re.findall(r"\\cellx", mean)) == 1 + 2 * HALF
    assert re.search(r"\\qr\\li0\\ri0 1025\\cell", mean)
    page3 = render_rtftable(_pages()[2], W)
    assert any(re.search(r"\\qr\\li0\\ri0 <0\\cell", r) for r in page3)
    assert any("BLQ\\cell" in r for r in page3)


def test_the_document_numbers_every_page_as_r():
    pages = _pages()
    hdr = rr.rtf_header([
        {"l": "Drug Co., Ltd.", "r": "CONFIDENTIAL"},
        {"l": "Protocol: RTF-101", "r": "Page {PAGE} of {TOTAL_PAGES}"},
        {"c": "Table 14.2.1"},
        {"c": "Summary of Plasma Concentrations by Nominal Time and Visit"},
        {"c": "<Pharmacokinetic Analysis Set>"}])
    doc = rr.rtf_document(page=rr.rtf_page(orientation="landscape")).rtf_section(
        page=1, header=hdr)
    for p in pages:
        doc = doc.rtf_tables(p)
    doc = rr.rtf_footnotes(doc, [["CV% = coefficient of variation."] for _ in pages])
    txt = p5_out(doc)
    assert txt == p5_golden(N, "document")
    for i in range(1, len(pages) + 1):
        assert f"Page {i} of {len(pages)}" in txt
    assert "\\footerr" not in txt
