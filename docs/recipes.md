# Four complete recipes: DM, AE, PK and LB

Copy-and-run programs for the four table shapes a clinical report is mostly
made of. Each builds its data, its table and its document, and ends in a
rendered RTF. They are deliberately shown together because **their arguments
barely overlap** -- what a demographics table needs, an adverse events table
does not, and vice versa.

!!! success "Checked against R"

    These are the R package's recipes (`` ?`rtfreporter-recipes` ``), and each
    program below writes **byte-for-byte the same RTF** as the R version
    (`tests/test_recipes_vs_r.py`).

## Which arguments each shape actually uses

| Setting | DM | AE | PK | LB |
|---|:-:|:-:|:-:|:-:|
| `stub=stub_spec(...)` (hierarchy) | -- | yes | yes | -- |
| `group_col` / `group_by` | yes | yes | yes | -- |
| `blank_rows` | -- | yes | yes | -- |
| `split` / `max_rows` | yes | yes | yes | -- |
| `page_by` (a page per value) | -- | -- | -- | yes |
| `drop_cols` (hidden carrier) | -- | -- | -- | yes |
| `cell_format` (n, % aligned) | -- | yes | -- | yes |
| `set_col_header()` (N=xx) | -- | yes | -- | yes |
| `set_decimal_split()` | -- | -- | yes | -- |
| `paginate_cols()` (too wide) | -- | -- | yes | -- |
| `fmt_*()` before building | -- | yes | yes | yes |

The single most common mistake is reaching for a stub on a table that has no
hierarchy (DM), or omitting it on one that does (AE, PK).

All four start from:

```python
from rtfreporter import (
    as_rtftables, col_cell, generate_rtfreport, paginate_cols, rtf_border,
    rtf_document, rtf_footnotes, rtf_header, rtf_page, rtf_section,
    rtf_tables, set_col_header, set_decimal_split, stub_spec,
)
```

## 1. DM -- demographics

A flat table, grouped by characteristic so a characteristic is never split
across pages.

```python
dm = {
    "Characteristic": ["Age (years)", "Age (years)", "Age (years)", "Sex", "Sex"],
    "Statistic": ["n", "Mean (SD)", "Median", "Male, n (%)", "Female, n (%)"],
    "Drug A": ["60", "54.2 (11.3)", "55.0", "31 (51.7%)", "29 (48.3%)"],
    "Drug B": ["58", "56.8 (10.1)", "57.5", "27 (46.6%)", "31 (53.4%)"],
}

dm_doc = rtf_tables(
    rtf_document(page=rtf_page(orientation="landscape")),
    as_rtftables(dm,
                 group_col="Characteristic",   # keep a characteristic whole
                 split="group_safe",
                 max_rows=20,
                 border="tfl"),
    titles=[["Table 14.1.1", "Demographic and Baseline Characteristics",
             "<Safety Analysis Set>"]],
)
generate_rtfreport(dm_doc, "t-14-1-1.rtf", overwrite=True)
```

## 2. AE -- adverse events

The SOC / PT hierarchy folded into one indented stub column.
`cell_format="count_paren_bare"` lines the counts and the percentages up in
columns (a bare `"0"` on the count's digit), each arm's header carries its
`N=xx`, and the footnote block's top border draws the rule under the table.

```python
ae = {
    "SOC": ["Cardiac disorders"] * 2 + ["Gastrointestinal disorders"] * 3,
    "PT": ["Atrial fibrillation", "Bradycardia", "Nausea", "Vomiting", "Diarrhoea"],
    "Drug A": ["3 (5.0%)", "1 (1.7%)", "8 (13.3%)", "4 (6.7%)", "2 (3.3%)"],
    "Drug B": ["2 (3.4%)", "0", "6 (10.3%)", "3 (5.2%)", "5 (8.6%)"],
}

big_n = {"Drug A": 60, "Drug B": 58}           # treated subjects per arm
ae_hdr = {arm: f"{arm}\nN={n}\nn (%)" for arm, n in big_n.items()}  # these columns

ae_pages = as_rtftables(ae,
                        stub=stub_spec(["SOC", "PT"]),  # the hierarchy DM does not have
                        group_by="indent",              # groups are found by indentation
                        blank_rows="between_groups",
                        split="group_safe",
                        max_rows=20,
                        cell_format="count_paren_bare", # n and (%) in columns
                        border="tfl")
ae_pages = set_col_header(ae_pages, ae_hdr)    # "Drug A" / "N=60" / "n (%)"

ae_doc = rtf_tables(
    rtf_document(page=rtf_page(orientation="landscape")),
    ae_pages,
    titles=[["Table 14.3.1",
             "Adverse Events by System Organ Class and Preferred Term",
             "<Safety Analysis Set>"]],
)
ae_doc = rtf_footnotes(ae_doc, "Percentages use the number of treated subjects (N).",
                       border=rtf_border(top=True))  # the rule under the table
generate_rtfreport(ae_doc, "t-14-3-1.rtf", overwrite=True)
```

## 3. PK -- concentrations

Decimal alignment, and a table wider than a page.

```python
pk = {
    "Time": ["1 h"] * 3 + ["2 h"] * 3,
    "Statistic": ["n", "Mean", "SD"] * 2,
    "Day 1": ["24", "1104.5", "233.41"] * 2,
    "Day 7": ["24", "88.012", "19.223"] * 2,
    "Day 14": ["24", "9.0125", "2.1044"] * 2,
    "Day 28": ["24", "1234.5", "301.22"] * 2,
}

pk_pages = as_rtftables(
    pk,
    stub=stub_spec(["Time", "Statistic"]),
    group_by="indent",
    blank_rows="between_groups",
    # ABSOLUTE widths: relative ones are normalised to the page, so the table
    # could never be too wide and paginate_cols() would have nothing to do
    column_widths_twips=[2000] + [1800] * 4,
    border="tfl",
)
pk_pages = set_decimal_split(pk_pages, cols=["Day 1", "Day 7", "Day 14", "Day 28"])
pk_pages = paginate_cols(pk_pages, at=3, keep=0)    # split by COLUMN, repeat the stub

pk_doc = rtf_document(page=rtf_page(orientation="landscape"))
for p in pk_pages:
    pk_doc = rtf_tables(pk_doc, p)
generate_rtfreport(pk_doc, "t-14-2-1.rtf", overwrite=True)
```

`at=3` and `keep=0` are 0-based column positions (R's `at = 4L`,
`keep = 1L`): the second page starts at the fourth column, and the stub is
kept on it.

## 4. LB -- laboratory shift

One parameter per page: baseline category down, post-baseline category
across, by arm. The parameter is a column that is never printed -- the
"carrier" idiom. Name it in `page_by` **and** in `drop_cols`: the first gives
each parameter its own page, the second keeps it off the table. The page
header writes the parameter's name with `{PARAM}`, the page's value of that
column. Each arm's `N=xx` heads a "Worst Post-baseline" row over its Low /
Normal / High, then a Total column; a Total row closes the table. The cells
are n (%), lined up by `cell_format="count_paren_bare"` on the count columns.
The denominator is the subjects in the arm with a baseline and at least one
post-baseline value of the parameter -- the Total row's Total, which can be
smaller than N -- and a footnote says so.

```python
# Counts: baseline Low / Normal / High down, worst post-baseline Low / Normal
# / High across, for the subjects with a baseline and at least one
# post-baseline value of the parameter (fewer than N where some lack one).
lb_counts = {
    "Alanine Aminotransferase (U/L)": {
        "A": [3, 2, 0,  1, 43, 3,  0, 2, 4],     # 58 of N=60
        "B": [2, 1, 0,  2, 42, 2,  0, 3, 4]},    # 56 of N=58
    "Aspartate Aminotransferase (U/L)": {
        "A": [2, 3, 0,  0, 47, 2,  0, 1, 5],     # 60 of N=60
        "B": [4, 0, 0,  1, 42, 3,  0, 2, 5]},    # 57 of N=58
}
big_n = {"A": 60, "B": 58}
cats = ["Low", "Normal", "High", "Total"]


def shift_cells(x):
    """n (%) with a Total row and column; the denominator is the table's total."""
    m = [x[0:3], x[3:6], x[6:9]]
    m = [r + [sum(r)] for r in m]
    m.append([sum(col) for col in zip(*m)])
    total = m[3][3]
    return [["0" if v == 0 else f"{v} ({100 * v / total:.1f}%)" for v in r] for r in m]


lb = {"PARAM": [], "Baseline": []} | {f"{a}_{c}": [] for a in "AB" for c in cats}
for param, arms in lb_counts.items():
    cells = {a: shift_cells(arms[a]) for a in "AB"}
    for i, base in enumerate(cats):
        lb["PARAM"].append(param)                # carrier: makes the pages,
        lb["Baseline"].append(base)              # not printed
        for a in "AB":
            for j, c in enumerate(cats):
                lb[f"{a}_{c}"].append(cells[a][i][j])

lb_pages = as_rtftables(lb,
                        page_by="PARAM",      # a page per parameter ...
                        drop_cols="PARAM",    # ... but never print it
                        # PARAM and Baseline as they are; n (%) in columns
                        cell_format=[None, None] + ["count_paren_bare"] * 8,
                        border="tfl")
lb_pages = set_col_header(                    # rows top first
    lb_pages,
    [col_cell(("A_Low", "A_Total"), f"Drug A\nN={big_n['A']}"),
     col_cell(("B_Low", "B_Total"), f"Drug B\nN={big_n['B']}")],
    [col_cell(("A_Low", "A_High"), "Worst Post-baseline"),
     col_cell(("B_Low", "B_High"), "Worst Post-baseline")],
    ["Baseline"] + cats + cats,
)

lb_doc = rtf_document(page=rtf_page(orientation="landscape"))
lb_doc = rtf_section(lb_doc, header=rtf_header(rows=[
    {"l": "Parameter: {PARAM}"}]))           # the page's PARAM value
lb_doc = rtf_tables(lb_doc, lb_pages,
                    titles=[["Table 14.3.4.1",
                             "Shift from Baseline to Worst Post-baseline Category",
                             "<Safety Analysis Set>"]])
lb_doc = rtf_footnotes(lb_doc, [[                # one block, on every page
    "Low / Normal / High: the site's reference range categories.",
    "Percentages use the subjects in the arm with a baseline and at "
    "least one post-baseline value (the Total row's Total)."]],
    border=rtf_border(top=True))
generate_rtfreport(lb_doc, "t-14-3-4-1.rtf", overwrite=True)
```

`col_cell()` takes the first and last column of a spanner, by name or by
0-based position.

## Where next

- [Get started](getting-started.md) walks through one report slowly.
- [Importing tables](importing-tables.md) for the conversion,
  [Adding tables and figures](adding-content.md) for placement,
  [Rendering and post-processing](output.md) to render.
- [Listings](listings.md) for the fifth shape, which is built from source data.
