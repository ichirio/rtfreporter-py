# The R side of P5b batch 1 of the parity plan: the R test files on assembling
# and titles that Python covered thinly (assemble-page-sequence, assemble-spec,
# assemble-title-reader, assemble-toc-title, auto-title, footnote-placement,
# header-footer-color, band-row-emphasis), ported to tests/test_r_*.py.  The
# documents those tests build are written here by R, so the Python tests
# compare their output byte for byte.
#
# Usage (from the repo root):
#   RTFR_SRC=path/to/rtfreporter Rscript data-raw/xcheck/p5b_assemble_r.R
#
# RTFR_SRC is the R package's source: its tests/testthat/fixtures hold the
# picture (validation/dot.png) and the table of contents books R checks.
# Writes tests/xcheck_golden/p5b_assemble/<test file>/.

src <- Sys.getenv("RTFR_SRC", "C:/Yrepo/rtfreporter")
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(src) &&
    !nzchar(Sys.getenv("RTFR_INSTALLED"))) {
  suppressMessages(devtools::load_all(src, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
fx <- file.path(src, "tests", "testthat", "fixtures")

root <- file.path(getwd(), "tests", "xcheck_golden", "p5b_assemble")
dir_of <- function(name) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  d
}
put <- function(name, id, doc) {
  f <- file.path(dir_of(name), paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  invisible(f)
}
copy_in <- function(name, from, id = basename(from)) {
  file.copy(from, file.path(dir_of(name), id), overwrite = TRUE)
}

# ---- header-footer-color ------------------------------------------------------
local({
  nm <- "header_footer_color"
  doc <- function(header = NULL, footer = NULL) {
    rtf_document() |>
      rtf_section(header = header, footer = footer) |>
      rtf_tables(list(data.frame(A = 1)))
  }
  put(nm, "band_color", doc(
    header = rtf_header(list(c(l = "Protocol XYZ", r = "Page {PAGE}"),
                             list(columns = c(l = "DRAFT"), color = "#c00000")),
                        color = "#7F7F7F"),
    footer = rtf_footer(c(l = "Confidential"), color = "#7F7F7F")))
  put(nm, "band_plain", doc(header = rtf_header(c(l = "Protocol XYZ"))))
  put(nm, "title_colors", rtf_document() |> rtf_tables(list(data.frame(A = 1))) |>
        rtf_titles(list(list(list(text = "T", color = "#c00000"),
                             list(text = "S", color = "#7f7f7f")))))
})

# ---- band-row-emphasis ----------------------------------------------------------
local({
  nm <- "band_row_emphasis"
  df <- data.frame(A = c("1", "2"), B = c("x", "y"), stringsAsFactors = FALSE)
  doc <- function(header = NULL, footer = NULL, footnotes = NULL) {
    d <- rtf_document() |>
      rtf_section(page = 1, header = header, footer = footer) |>
      rtf_tables(list(df))
    if (!is.null(footnotes)) d <- rtf_footnotes(d, list(footnotes))
    d
  }
  put(nm, "header_row", doc(rtf_header(list(
    c(l = "Example Pharma", r = "Page {PAGE}"),
    list(columns = c(l = "Protocol: EXP-001", c = "ITT", r = "Draft"),
         bold = TRUE, italic = TRUE, underline = TRUE),
    c(c = "Table 14.1.1")))))
  put(nm, "footer_rows", doc(footer = rtf_footer(list(
    list(columns = c(l = "Confidential"), italic = TRUE),
    list(columns = c(r = "Example Pharma"), underline = TRUE)))))
  put(nm, "with_border_color_tokens", doc(rtf_header(list(
    list(columns = c(l = "Study ^{a} {AUTO_PAGE}", r = "Page {PAGE} of {TOTAL_PAGES}"),
         bold = TRUE, color = "#C00000", border = rtf_border(bottom = TRUE)),
    c(l = "Example Pharma")))))
  put(nm, "plain_rows", doc(rtf_header(list(
    list(columns = c(l = "Example Pharma", r = "Page {PAGE}")), c(c = "Draft")))))
  put(nm, "footnote_row", doc(footnotes = list(
    "Note 1",
    list(columns = c(l = "Source: ADSL", r = "Example Pharma"),
         bold = TRUE, underline = TRUE))))
  put(nm, "footnote_text", rtf_document(style = rtf_style(footnote_format = "text")) |>
        rtf_tables(list(df)) |>
        rtf_footnotes(list(list("Note 1", list(columns = "Source: ADSL", italic = TRUE)))))
})

# ---- footnote-placement ---------------------------------------------------------
local({
  nm <- "footnote_placement"
  png <- file.path(fx, "validation", "dot.png")
  copy_in(nm, png)
  fig <- function(align, style = NULL) {
    rtf_document(style = style) |>
      rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
      rtf_figures(list(rtfplot(png, width_twips = 4320L, height_twips = 2880L,
                               align = align)),
                  titles = "Figure 14.2.1", footnotes = c("Note A", "Note B"))
  }
  tbl <- function(align, style = NULL) {
    tb <- rtftable(data.frame(A = 1L, B = "x", stringsAsFactors = FALSE),
                   table_align = align)
    rtf_document(style = style) |>
      rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
      rtf_tables(list(tb), titles = list(c("Table 14.1.1", "Summary")),
                 footnotes = list(c("Note A", "Note B")))
  }
  narrow <- function(align) {
    tb <- rtftable(data.frame(A = 1L, B = "x", stringsAsFactors = FALSE),
                   table_align = align, table_width_twips = 6000L)
    rtf_document() |>
      rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
      rtf_tables(list(tb), footnotes = list(c("Note A", "Note B")))
  }
  for (a in c("center", "right", "left")) {
    put(nm, paste0("fig_", a), fig(a))
    put(nm, paste0("tbl_", a), tbl(a))
  }
  put(nm, "fig_center_page", fig("center", rtf_style(footnote_width = "page")))
  put(nm, "fig_left_page", fig("left", rtf_style(footnote_width = "page")))
  put(nm, "tbl_title_table", tbl("center", rtf_style(title_format = "table")))
  put(nm, "fig_bands", rtf_document() |>
        rtf_section(page = 1, secinfo = list(header = rtf_header(c(l = "HDR")),
                                             footer = rtf_footer(c(l = "FTR")))) |>
        rtf_figures(list(rtfplot(png, width_twips = 4320L, height_twips = 2880L)),
                    footnotes = "Note A"))
  put(nm, "fig_center_text", fig("center", rtf_style(footnote_format = "text")))
  put(nm, "narrow_center", narrow("center"))
  put(nm, "narrow_left", narrow("left"))
  put(nm, "narrow_page", rtf_document(style = rtf_style(footnote_width = "page")) |>
        rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
        rtf_tables(list(rtftable(data.frame(A = 1L, B = "x", stringsAsFactors = FALSE),
                                 table_width_twips = 6000L)),
                   footnotes = list(c("Note A", "Note B"))))
  df <- data.frame(a = c("n", "Mean"), b = c("24", "1.0"), stringsAsFactors = FALSE)
  put(nm, "characters", rtf_document(page = rtf_page(orientation = "landscape"),
               font_table = list(list(name = c(latin = "Courier New",
                                               east_asian = "MS Gothic"))),
               font_lang = c(east_asian = "ja"),
               watermark = rtf_watermark("DRAFT")) |>
    rtf_tables(rtftable(df, border = "tfl",
                        col_header = c("A", "Plasma (ng/mL); \u03bb_{z} = 0.18 h^{-1}, t\u00bd = 3.8 h"))) |>
    rtf_footnotes(list(c(
      "C_{max} (\u03bcg/mL); AUC in ng\u00b7h/mL; \u03bb_{z}; t\u00bd.",
      "Mean \u00b1 SD; \u2264 0.500 ng/mL; \u2265 80%; 25 \u00b0C.",
      "\u6ce8: \u6570\u5024"))))
})

# ---- auto-title -------------------------------------------------------------------
local({
  nm <- "auto_title"
  pages <- function() {
    d <- data.frame(G = c("Cohort A", "Cohort A", "Cohort B"),
                    Stat = c("n", "Mean", "n"), Value = c("24", "1.5", "18"),
                    stringsAsFactors = FALSE)
    as_rtftables(d, split = "by_value", group_col = "G", border = "tfl")
  }
  fmt <- function(doc, f) {
    doc$document$style <- rtf_style(title_format = f)
    doc
  }
  named <- function() {
    list(`Heading Alpha` = data.frame(Item = c("row a1", "row a2"), Val = c("1", "2"),
                                      stringsAsFactors = FALSE),
         `Heading Beta`  = data.frame(Item = c("row b1", "row b2"), Val = c("3", "4"),
                                      stringsAsFactors = FALSE))
  }
  shell <- list("Table 14.3.4.2", "Shift Table",
                list(text = "{PAGE_HEADING}", align = "right", italic = TRUE),
                "(Safety Analysis Set)")
  doc <- rtf_document() |> rtf_tables(pages(), auto_title = TRUE)
  for (f in c("text", "table")) put(nm, paste0("label_", f), fmt(doc, f))
  put(nm, "label_right", fmt(rtf_document() |>
        rtf_tables(pages(), auto_title = TRUE, title_label_align = "right"), "text"))
  put(nm, "titled", rtf_document() |>
        rtf_tables(pages(), titles = list("Table 14.1.1", "Table 14.1.2"), auto_title = TRUE))
  p <- pages()
  attr(p[[1L]], "rtf_titles") <- "Title of cohort A"
  attr(p[[2L]], "rtf_footnotes") <- "Footnote of cohort B"
  put(nm, "section_carried", fmt(rtf_document() |> rtf_tables(p, auto_section = TRUE), NULL))
  doc <- rtf_document() |> rtf_tables(named(), auto_title = TRUE) |> rtf_titles(list(shell))
  for (f in c("text", "table")) put(nm, paste0("marker_", f), fmt(doc, f))
  half <- named()
  names(half) <- c("Heading Alpha", "")
  put(nm, "marker_mixed", fmt(rtf_document() |>
        rtf_tables(half, titles = list(shell), auto_title = TRUE), "text"))
  put(nm, "marker_only", fmt(rtf_document() |>
        rtf_tables(list(named()[[1L]]), titles = list("{PAGE_HEADING}")), "text"))
  big <- data.frame(Item = sprintf("row %02d", 1:60), Val = as.character(1:60),
                    stringsAsFactors = FALSE)
  pg <- as_rtftables(big, split = "rows", split_rows = 25)
  names(pg) <- rep("Heading Alpha", length(pg))
  put(nm, "cont_title", fmt(rtf_document() |>
        rtf_tables(pg, titles = list(shell), auto_title = TRUE, cont_title = "(continued)"),
        "text"))
  cm <- list(`Parameter: C_{max} (ng/mL)` = named()[[1L]])
  doc <- rtf_document() |> rtf_tables(cm, titles = list(shell), auto_title = TRUE)
  for (f in c("text", "table")) put(nm, paste0("cmax_", f), fmt(doc, f))
  png <- file.path(fx, "validation", "dot.png")
  copy_in(nm, png)
  put(nm, "figure_marker", rtf_document() |>
        rtf_figures(png, titles = list(c("Figure 1", "{PAGE_HEADING}"))))
  put(nm, "figure_rtf_titles", fmt(rtf_document() |> rtf_figures(png) |>
        rtf_titles(list(shell)), "text"))
})

# ---- assemble-toc-title: R's own fixtures, the books its tests rebuild ----------
local({
  nm <- "assemble_toc_title"
  for (f in c("toc-baseline-defaults.rtf", "toc-digits.rtf", "toc-longlabel.rtf",
              "toc-multipage.rtf", "toc-cover.rtf", "toc-hanging.rtf")) {
    copy_in(nm, file.path(fx, f))
  }
})

# ---- assemble-page-sequence: the books ------------------------------------------
local({
  nm <- "assemble_page_sequence"
  input <- function(dir, tag, n, band = c("header", "slot")) {
    band <- match.arg(band)
    hf <- if (band == "header") {
      list(header = rtf_header(rows = list(c(l = paste("Study EX-1", tag),
                                             r = "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"))),
           footer = NULL)
    } else {
      list(header = rtf_header(rows = list(c(l = paste("Study EX-1", tag)))),
           footer = rtf_footer(c(c = "{BOOK_PAGE}")))
    }
    doc <- rtf_section(rtf_document(), page = 1, secinfo = hf)
    tbls <- lapply(seq_len(n), function(i) {
      data.frame(A = sprintf("%s row p%d", tag, i), stringsAsFactors = FALSE)
    })
    doc <- rtf_tables(doc, tbls, titles = list(c(paste("Table", tag))))
    f <- file.path(dir, paste0("t_", gsub(".", "_", tag, fixed = TRUE), ".rtf"))
    generate_rtfreport(doc, f, overwrite = TRUE)
    f
  }
  inputs <- function(dir, band = "header") {
    c(input(dir, "14.1.1", 3L, band), input(dir, "14.1.2", 2L, band),
      input(dir, "14.1.3", 2L, band))
  }
  cover <- list(title = "Study EX-1", subtitle = "Tables")
  out <- dir_of(nm)
  d <- tempfile("ps"); dir.create(d)
  assemble_rtf(inputs(d), file.path(out, "cover.rtf"), cover = cover, toc = "auto",
               overwrite = TRUE)
  unlink(d, recursive = TRUE)
  d <- tempfile("ps"); dir.create(d)
  assemble_rtf(inputs(d, "slot"), file.path(out, "book_page.rtf"), cover = cover,
               toc = "auto", book_page = "Book {AUTO_PAGE} of {AUTO_TOTAL_PAGES}",
               overwrite = TRUE)
  unlink(d, recursive = TRUE)
  d <- tempfile("ps"); dir.create(d)
  f <- inputs(d)
  assemble_rtf(f, file.path(out, "no_cover.rtf"), toc = "auto", overwrite = TRUE)
  assemble_folder(d, file.path(out, "folder.rtf"), overwrite = TRUE)
  unlink(d, recursive = TRUE)
})
