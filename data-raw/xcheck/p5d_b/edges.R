# P5d batch b, part edges: tests/testthat/test-coverage-edges.R.
# Read by data-raw/xcheck/p5d_b_r.R (put, put_json, printed, ... come from it).
nm <- "edges"

# -- printed objects ------------------------------------------------------------
pr <- list(
  page_wh = printed(rtf_page(width_in = 8.5, height_in = 11)),
  page_a4 = printed(rtf_page(paper_size = "A4", orientation = "portrait")),
  page_w = printed(rtf_page(width_in = 8.5)),
  page_top = printed(rtf_page(margin_top_in = 1)),
  wm_font = printed(rtf_watermark("DRAFT", font = "Arial")),
  wm_plain = printed(rtf_watermark("DRAFT")),
  stub_label = printed(stub_spec(vars = c("SOC", "PT"), label = "Term", label_span = TRUE)),
  stub_plain = printed(stub_spec(vars = "PT"))
)

sp <- listing_spec(list(listing_col("USUBJID", label = c("Subject", "ID")),
                        listing_col(c("AGE", "TERM"), width = 20, sep = " / ")))
d <- data.frame(USUBJID = c("S1", "S2"), AGE = c(30, NA),
                TERM = c("a very long adverse event term that wraps", NA),
                stringsAsFactors = FALSE)
pr$listing_spec <- printed(sp)
pr$listing_norec <- printed(listing_spec("a", record = FALSE))
pr$listing_col <- printed(sp$cols[[1]])
pr$listing_col_z <- printed(listing_col("z"))
pr$listing_fitted <- printed(fit_listing_widths(d, sp, total_width = 60))

dd <- data.frame(a = "x", stringsAsFactors = FALSE)
pr$doc_two <- printed(rtf_document() |> rtf_tables(list(dd, dd)))
pr$doc_sized <- printed(rtf_document(page = rtf_page(width_in = 8.5, height_in = 11)))
pr$doc_default <- printed(rtf_document())

# the console preview: rule styles, no columns, no rows, two tables
d2 <- data.frame(a = c("x", "y"), b = 1:2, stringsAsFactors = FALSE)
rule <- function(side) printed(rtftable(d2, col_header = c("A", "B")) |>
                                 style_zone(header = rtf_border(bottom = side)))
for (ascii in c(TRUE, FALSE)) {
  old <- options(rtfreporter.print_ascii = ascii)
  for (s in c("double", "thick", "single", "none", "dash", "dot")) {
    pr[[paste0("rule_", s, if (ascii) "_ascii" else "")]] <- rule(rtf_border_line(s))
  }
  options(old)
}
pr$zero_cols <- printed(rtftable(d2[, 0]))
pr$zero_rows <- printed(rtftable(d2[0, ]))
pr$two_tables <- printed(rtftable(list(d2, d2[1, ]), col_header = c("A", "B")))

# print(rtftable) with a spanning header and n = 0 / 1 / NA / Inf
d3 <- data.frame(a = c("x", "y", "z"), b = 1:3, c = c(1.5, 2.5, 3.5),
                 stringsAsFactors = FALSE)
t1 <- rtftable(d3, col_header = rtf_col_header(
  list(col_cell(1, "One"), col_cell(c(2, 3), "Two and a very long spanner label")),
  c("a", "b", "c\nline2")))
old <- options(rtfreporter.print_ascii = TRUE)
pr$span_n1 <- utils::capture.output(print(t1, n = 1))
pr$span_na <- utils::capture.output(print(t1, n = NA))
pr$span_default <- utils::capture.output(print(t1))
pr$span_n0 <- utils::capture.output(print(t1, n = 0))
options(old)
put_json(nm, "printed", pr)

# -- fit_listing_widths(): the widths R fits ------------------------------------
dl <- data.frame(USUBJID = c("S1", "S2"), AGE = c(30, NA),
                 TERM = c("a very long adverse event term that wraps again", "short"),
                 stringsAsFactors = FALSE)
spl <- listing_spec(list(listing_col("USUBJID"), listing_col(c("AGE", "TERM"), sep = " / "),
                         listing_col("AGE", label = c("A", "B"), width = 6, rel_width = 2,
                                     align = "right", layout = "flow",
                                     collapse_repeats = TRUE)),
                    sep = ", ", spacer = FALSE, record = "REC",
                    wrap = function(text, width, sep, layout) text)
fitted <- fit_listing_widths(dl, spl, total_width = 40)
put_json(nm, "fit", list(
  width = vapply(fitted$cols, function(z) as.integer(z$width), 1L),
  rel_width = vapply(fitted$cols, function(z) as.numeric(z$rel_width), 1),
  label = vapply(fitted$cols, function(z) z$label, "")))

# -- rendered documents ---------------------------------------------------------
put(nm, "multi_table", rtftable(list(data.frame(a = c("x1", "x2"), b = 1:2),
                                     data.frame(a = "y1", b = 3L)),
                                col_header = c("AAA", "BBB")))
d4 <- data.frame(a = c("x", "y"), b = 1:2, stringsAsFactors = FALSE)
put(nm, "no_rows", rtftable(d4[0, ]))
put(nm, "one_row", rtftable(d4[1, ]))
put(nm, "one_col", rtftable(d4["a"]))
put(nm, "one_row_pages", as_rtftables(data.frame(g = c("a", "a", "b"), v = 1:3,
                                                  stringsAsFactors = FALSE)[1, ]))
