# The R side of P5 of the parity plan: the R test files that had no Python
# counterpart, ported to tests/test_r_*.py.  Every document those tests build
# is written here by R, so the Python tests compare their output byte for
# byte; values R computes (page names, data a test builds with R's random
# numbers) are written as JSON / CSV.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/p5/<test file>/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
`%||%` <- function(a, b) if (is.null(a)) b else a

root <- file.path(getwd(), "tests", "xcheck_golden", "p5")
dir_of <- function(name) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  d
}
# a document (or a page list) as the RTF file the test compares with
put <- function(name, id, doc) {
  if (!inherits(doc, "rtf_document")) doc <- rtf_tables(rtf_document(), doc)
  f <- file.path(dir_of(name), paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  invisible(f)
}
put_json <- function(name, id, x) {
  writeLines(jsonlite::toJSON(x, auto_unbox = TRUE, pretty = TRUE, null = "null",
                              digits = NA),
             file.path(dir_of(name), paste0(id, ".json")), useBytes = TRUE)
}

# ---- blank-row-normalize ------------------------------------------------------
local({
  nm <- "blank_row_normalize"
  one <- function(df, ...) {
    rtf_document() |>
      rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
      rtf_tables(rtftable(df, ...))
  }
  mix <- data.frame(A = c("x", "", "y", "", "", "z"), B = c("1", "", "2", "", "", "3"),
                    stringsAsFactors = FALSE)
  put(nm, "mix_default", one(mix))
  put(nm, "mix_detect", one(mix, blank_row_normalize = "detect"))
  put(nm, "mix_none", one(mix, blank_row_normalize = "none"))
  put(nm, "mix_collapse", one(mix, blank_row_normalize = "collapse"))
  sep <- data.frame(A = c("x", "", "y"), B = c("1", "", "2"), stringsAsFactors = FALSE)
  put(nm, "separator_next_to_blank", one(sep, blank_rows = 2L))
  nbsp <- intToUtf8(160L)
  ind <- data.frame(A = c("Group", paste0(nbsp, nbsp, "Sub"), "x"), B = c("", "", "1"),
                    stringsAsFactors = FALSE)
  put(nm, "nbsp_indent", one(ind, blank_row_normalize = "detect"))
  df <- data.frame(grp = c("A", "A", "B", "B"), val = c("1", "", "2", ""),
                   stringsAsFactors = FALSE)
  put(nm, "paged", as_rtftables(df, split = "rows", split_rows = 3L))
})

# ---- paginate-names -----------------------------------------------------------
local({
  nm <- "paginate_names"
  d1 <- data.frame(visit = c("Wk1", "Wk1", "Wk2", "Wk2", "Wk2", "Wk4"),
                   val = c(10, 11, 20, 22, 21, 30))
  d2 <- data.frame(label = c("Demographics", "  Age", "  Sex", "Vital signs", "  Systolic",
                             "Lab values", "  Hb", "  Plt"), v = 1:8,
                   stringsAsFactors = FALSE)
  d3 <- data.frame(visit = rep("Wk1", 8L), val = 1:8)
  r1 <- rtfreporter:::.paginate_df(d1, split = "by_value", group_col = "visit")
  r2 <- rtfreporter:::.paginate_df(d2, split = "by_value")
  r3 <- rtfreporter:::.paginate_df(d3, split = "by_value", group_col = "visit", max_rows = 3L)
  put_json(nm, "names", list(
    group_col = names(r1), group_rows = unname(vapply(r1, nrow, 1L)),
    indent = names(r2),
    forced = names(r3), forced_base = rtfreporter:::.page_name_base(names(r3)),
    forced_rows = unname(vapply(r3, nrow, 1L))))
  put(nm, "group_col", as_rtftables(d1, split = "by_value", group_col = "visit"))
  put(nm, "forced", as_rtftables(d3, split = "by_value", group_col = "visit", max_rows = 3L))
})

# ---- border-group --------------------------------------------------------------
local({
  nm <- "border_group"
  bg <- data.frame(Item = c("Age", " Mean", " SD", "Sex", " Female", " Male",
                            "Race", " Asian", " White"),
                   Value = as.character(1:9), stringsAsFactors = FALSE)
  rule <- rtf_border(bottom = TRUE)
  put(nm, "group_rule", as_rtftables(bg, group_by = "indent",
                                     style = rtf_table_style(border_group = rule)))
  put(nm, "with_last_row", as_rtftables(bg, group_by = "indent",
        style = rtf_table_style(border_group = rule,
                                border_last_row = rtf_border(bottom = TRUE))))
  put(nm, "default_null", as_rtftables(bg, group_by = "indent",
                                       style = rtf_table_style()))
  put(nm, "no_groups", as_rtftables(bg, style = rtf_table_style(border_group = rule)))
  one <- data.frame(Item = c("Age", " Mean", " SD"), Value = c("1", "2", "3"),
                    stringsAsFactors = FALSE)
  put(nm, "one_group", as_rtftables(one, group_by = "indent",
                                    style = rtf_table_style(border_group = rule)))
  tb <- data.frame(Item = c("Age", " a1", " a2", " a3", " a4", " a5", "Sex", " F", " M"),
                   Value = as.character(1:9), stringsAsFactors = FALSE)
  put(nm, "split_group", as_rtftables(tb, group_by = "indent", split = "group_force",
                                      max_rows = 4,
                                      style = rtf_table_style(border_group = rule)))
  put(nm, "page_last_row", as_rtftables(bg, group_by = "indent", split = "group_safe",
        max_rows = 3, style = rtf_table_style(
          border_group = rtf_border(bottom = rtf_border_line("double")),
          border_last_row = rtf_border(bottom = TRUE))))
  put(nm, "between_groups", as_rtftables(bg, group_by = "indent",
                                         blank_rows = "between_groups",
                                         style = rtf_table_style(border_group = rule)))
  put_json(nm, "print_style",
           paste(capture.output(print(rtf_table_style(border_group = rule))), collapse = "\n"))
})

# ---- numpages-cache --------------------------------------------------------------
local({
  nm <- "numpages_cache"
  d <- dir_of(nm)
  np <- function(tag, n_pages, with_total = TRUE, book_slot = FALSE) {
    right <- if (with_total) "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}" else "Page {AUTO_PAGE}"
    doc <- rtf_section(rtf_document(), page = 1, secinfo = list(
      header = rtf_header(rows = list(c(l = tag, r = right))),
      footer = if (book_slot) rtf_footer(c(c = "{BOOK_PAGE}")) else NULL))
    doc <- rtf_tables(doc, replicate(n_pages, data.frame(A = 1L), simplify = FALSE),
                      titles = list(c(tag)))
    f <- file.path(d, sprintf("%s_%d%s%s.rtf", tag, n_pages,
                              if (with_total) "" else "_nototal",
                              if (book_slot) "_slot" else ""))
    generate_rtfreport(doc, f, overwrite = TRUE)
    f
  }
  f1 <- np("T1", 3L); f2 <- np("T2", 2L)
  assemble_rtf(c(f1, f2), file.path(d, "book.rtf"), overwrite = TRUE)
  assemble_rtf(c(f1, f2), file.path(d, "book_toc.rtf"), overwrite = TRUE,
               toc = c("T1", "T2"))
  s1 <- np("T1", 3L, book_slot = TRUE); s2 <- np("T2", 2L, book_slot = TRUE)
  assemble_rtf(c(s1, s2), file.path(d, "book_slot.rtf"), overwrite = TRUE,
               book_page = "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}")
  n1 <- np("T1", 2L, with_total = FALSE); n2 <- np("T2", 2L, with_total = FALSE)
  assemble_rtf(c(n1, n2), file.path(d, "book_nototal.rtf"), overwrite = TRUE)
})

# ---- font-slots -----------------------------------------------------------------
local({
  nm <- "font_slots"
  ja <- c(latin = "Times New Roman", east_asian = "MS Mincho")
  ja_df <- data.frame(a = c("Age", "年齢"), b = c("1", "2"), stringsAsFactors = FALSE)
  base_doc <- function(font = NULL, tfont = NULL, hfont = NULL, wm = NULL, tf = "table") {
    df <- data.frame(a = c("x", "日本語"), b = c("1", "café"),
                     stringsAsFactors = FALSE)
    rtf_document(watermark = wm, style = rtf_style(title_format = tf)) |>
      rtf_section(page = 1, secinfo = list(
        header = rtf_header(rows = list(c(l = "HDR 日", r = "Page {PAGE}")), font = hfont),
        footer = rtf_footer(rows = list(c(l = "FTR")), font = hfont))) |>
      rtf_tables(rtftable(df, border = "tfl", font = font, col_rel_width = c(1, 1))) |>
      rtf_titles(list("Title 表"), font = tfont) |>
      rtf_footnotes(list("Foot"), font = tfont)
  }
  put(nm, "default", base_doc())
  put(nm, "single_strings", base_doc(font = "Arial", tfont = "Calibri", hfont = "Times New Roman",
                                     wm = rtf_watermark("DRAFT", font = "Arial"), tf = "text"))
  local({
    old <- options(rtfreporter.font = "Arial"); on.exit(options(old))
    put(nm, "option_arial", base_doc(font = "Times New Roman"))
  })
  put(nm, "named_ja", rtf_document(font_lang = c(east_asian = "ja")) |>
        rtf_tables(rtftable(ja_df, border = "tfl", font = ja)))
  put(nm, "named_ansi", rtf_document() |> rtf_tables(rtftable(ja_df, border = "tfl", font = ja)))
  for (lg in c("ja", "zh-Hans", "zh-Hant", "ko")) {
    put(nm, paste0("lang_", lg), rtf_document(font_lang = c(east_asian = lg)) |>
          rtf_tables(rtftable(ja_df, font = ja)))
  }
  put(nm, "lang_he", rtf_document(font_lang = c(complex = "he")) |>
        rtf_tables(rtftable(ja_df, font = c(latin = "Arial", complex = "David"))))
  put(nm, "two_charsets", rtf_document(font_lang = c(east_asian = "ja")) |>
        rtf_tables(rtftable(ja_df, font = c(latin = "MS Gothic", east_asian = "MS Gothic"))))
  for (tf in c("text", "table")) {
    put(nm, paste0("title_", tf), rtf_document(font_lang = c(east_asian = "ja"),
                                              style = rtf_style(title_format = tf)) |>
          rtf_tables(rtftable(ja_df, border = "tfl")) |>
          rtf_titles(list("表 14.1"), font = ja))
  }
  put(nm, "footnote", rtf_document(font_lang = c(east_asian = "ja")) |>
        rtf_tables(rtftable(ja_df, border = "tfl")) |>
        rtf_footnotes(list("注 note"), font = ja))
  put(nm, "bands", rtf_document(font_lang = c(east_asian = "ja")) |>
        rtf_section(page = 1, secinfo = list(
          header = rtf_header(rows = list(c(l = "ヘッダ")), font = ja),
          footer = rtf_footer(rows = list(c(l = "フッタ")), font = ja))) |>
        rtf_tables(rtftable(ja_df, border = "tfl")))
  put(nm, "missing_slot", rtf_document(font_table = list(list(name = c(
        latin = "Courier New", east_asian = "MS Gothic")))) |>
        rtf_tables(rtftable(ja_df, border = "tfl", font = "Arial")))
  put(nm, "hansi", rtf_document() |>
        rtf_tables(rtftable(ja_df, font = c(latin = "Arial", hansi = "Tahoma"))))
  put(nm, "all_langs", rtf_document(font_lang = c(latin = "en", east_asian = "ja",
                                                  complex = "ar")) |>
        rtf_tables(rtftable(ja_df, font = c(latin = "Arial", east_asian = "MS Gothic",
                                            complex = "Arial Unicode"))))
  put(nm, "slotted_default", rtf_document(font_table = list(list(name = ja)),
                                          font_lang = c(east_asian = "ja")) |>
        rtf_section(page = 1, secinfo = list(
          header = rtf_header(rows = list(c(l = "ヘッダ"))))) |>
        rtf_tables(rtftable(ja_df, border = "tfl")))
  local({
    old <- options(rtfreporter.font = ja, rtfreporter.font_lang = c(east_asian = "ja"))
    on.exit(options(old))
    put(nm, "options", rtf_document() |> rtf_tables(rtftable(ja_df)))
  })
  d <- rtf_document() |> rtf_tables(rtftable(ja_df, font = ja))
  put(nm, "config_ko", rtf_config(d, font_lang = c(east_asian = "ko")))
  put(nm, "watermark", rtf_document(watermark = rtf_watermark("社外秘", font = ja)) |>
        rtf_tables(rtftable(ja_df)))
  one <- text_width_in("0", font = "Courier")
  mixed <- "日本語abcＡ"
  put_json(nm, "widths", list(
    one = one, mixed = text_width_in(mixed, font = "Courier"),
    mixed_ea = text_width_in(mixed, font = c(latin = "Courier", east_asian = "MS Gothic")),
    mixed_cx = text_width_in(mixed, font = c(latin = "Courier", complex = "Arial")),
    wide = rtfreporter:::.ea_wide_count(c("abc", "あア가", "é", NA))))
})

# ---- pk-conc-example ------------------------------------------------------------
local({
  nm <- "pk_conc_example"
  VISITS <- c("Day 1", "Day 7", "Day 14", "Day 28", "Day 42", "Day 56",
              "Day 70", "Day 84", "Day 112", "Day 140", "Day 168", "Day 196")
  STATS  <- c("n", "Mean", "SD", "CV%", "Median", "Min, Max")
  HALF <- length(VISITS) / 2L
  cell <- function(stat, t, v) {
    if (t == "24 h" && v == 1L) return(switch(stat, "n" = "24", "Min, Max" = "BLQ, BLQ", "BLQ"))
    if (t == "24 h" && v == 2L && stat %in% c("Mean", "Median")) return("<0.500")
    fmt <- function(x) {
      if (x >= 1000) sprintf("%.1f", x) else if (x >= 100) sprintf("%.2f", x)
      else if (x >= 10) sprintf("%.3f", x) else sprintf("%.4f", x)
    }
    base <- 1000 + 25 * v
    switch(stat, "n" = "24", "Mean" = fmt(base), "SD" = fmt(base * 0.2), "CV%" = "19.9",
           "Median" = fmt(base * 0.97),
           "Min, Max" = sprintf("%.2f, %.1f", base * 0.55, base * 1.62), "")
  }
  rows <- list()
  for (t in c("0.5 h", "24 h")) {
    rows[[length(rows) + 1L]] <- c(t, rep("", length(VISITS)))
    for (s in STATS) rows[[length(rows) + 1L]] <- c(paste0("  ", s),
      vapply(seq_along(VISITS), function(v) cell(s, t, v), character(1L)))
  }
  d <- as.data.frame(do.call(rbind, rows), stringsAsFactors = FALSE)
  names(d) <- c("Nominal Time (h)", VISITS)
  widths <- auto_col_widths(d, col_header = names(d))
  pages <- as_rtftables(d, split = "group_safe", group_by = "indent", max_rows = 7L,
      col_header = list(list(col_cell(c(2, length(VISITS) + 1L), "Plasma Concentration (ng/mL)")),
                        c("Nominal Time (h)", VISITS)),
      column_widths_twips = widths, border = "tfl") |>
    set_decimal_split(cols = VISITS) |>
    paginate_cols(at = HALF + 2L, order = "down")
  W <- rtfreporter:::.default_writable_twips()
  full <- as_rtftables(d, column_widths_twips = widths, border = "tfl")[[1L]]
  put_json(nm, "pages", list(
    widths = widths, writable = W,
    full_right = tail(rtfreporter:::.compute_cellx(ncol(full$data), W, full), 1L),
    cols = lapply(pages, function(p) names(p$data)),
    first = vapply(pages, function(p) p$data[[1L]][1L], ""),
    split_cols = lapply(pages, function(p) p$decimal_split$cols),
    cellx = lapply(pages, function(p) rtfreporter:::.compute_cellx(ncol(p$data), W, p))))
  hdr <- rtf_header(rows = list(
    c(l = "Drug Co., Ltd.", r = "CONFIDENTIAL"),
    c(l = "Protocol: RTF-101", r = "Page {PAGE} of {TOTAL_PAGES}"),
    c(c = "Table 14.2.1"),
    c(c = "Summary of Plasma Concentrations by Nominal Time and Visit"),
    c(c = "<Pharmacokinetic Analysis Set>")))
  doc <- rtf_document(page = rtf_page(orientation = "landscape")) |>
    rtf_section(page = 1, secinfo = list(header = hdr))
  for (p in pages) doc <- rtf_tables(doc, p)
  doc <- rtf_footnotes(doc, lapply(seq_along(pages), function(i) "CV% = coefficient of variation."))
  put(nm, "document", doc)
})

# ---- word-checked-examples (needs the R source's helper; RTFR_SRC = its root) ----
local({
  src <- Sys.getenv("RTFR_SRC")
  helper <- file.path(src, "tests", "testthat", "helper-word-checked-examples.R")
  if (!nzchar(src) || !file.exists(helper)) return(invisible())
  nm <- "word_checked_examples"
  source(helper, local = TRUE)
  test_path <- function(...) file.path(src, "tests", "testthat", ...)
  # the PK cells the watermark example draws with R's random numbers, kept
  # as CSV for Python to lay out (Python has not R's random numbers)
  cap <- NULL
  orig <- .wck_seeded
  .wck_seeded <- function(seed, code) { r <- orig(seed, code); cap <<- r; r }
  doc <- .wck_watermark_doc()
  .wck_seeded <- orig
  d <- dir_of(nm)
  utils::write.csv(cap, file.path(d, "pk-cells.csv"), row.names = FALSE, fileEncoding = "UTF-8")
  put(nm, "watermark-example", doc)
  png <- file.path(d, "figure-example.png")
  .wck_figure_png(png)
  put(nm, "figure-example", .wck_figure_doc(png))
})

# ---- print-methods --------------------------------------------------------------
local({
  nm <- "print_methods"
  df <- data.frame(
    Characteristic = c("Age (years)", "  Mean (SD)", "Sex", "  Female"),
    A = c("", "75.1 (8.2)", "", "53 (54%)"),
    B = c("", "74.4 (7.9)", "", "48 (49%)"), check.names = FALSE)
  demo <- function() as_rtftable(df,
    col_header = c("Characteristic", "Drug A\nN = 98", "Placebo\nN = 98"),
    col_rel_width = c(50, 25, 25))
  co <- function(x, ...) utils::capture.output(print(x, ...))
  out <- list()
  out$demo_print <- co(demo())
  out$demo_format <- format(demo())
  out$demo_summary <- utils::capture.output(summary(demo()))
  sp <- rtftable(data.frame(g = c("A", "B"), n1 = c("1", "2"), n2 = c("3", "4")),
    col_header = list(list(list(pos = 1, label = ""), list(pos = c(2, 3), label = "Treated")),
                      c("Group", "x", "y")),
    border = rtfreporter:::.rtf_table_border(spanning = rtf_border(bottom = rtf_border_line())))
  out$spanning <- format(sp)
  out$right <- format(rtftable(data.frame(k = c("a", "b"), v = c("1", "1000")),
    col_header = c("k", "v"), col_spec = list(list(col = 2, align = "right"))))
  local({ old <- options(rtfreporter.print_ascii = TRUE); on.exit(options(old))
          out$ascii <<- format(demo()) })
  long <- rtftable(data.frame(k = as.character(1:20), v = as.character(1:20)),
                   col_header = c("k", "v"))
  out$more <- format(long, n = 5L)
  out$multi <- co(rtftable(list(data.frame(x = c("p", "q"), y = c("1", "2")),
                                data.frame(x = c("r", "s"), y = c("3", "4"))),
                           col_header = c("x", "y")))
  out$all <- co(rtftable(data.frame(Visit = paste("V", 1:15), a = 1:15)), n = Inf)
  d <- data.frame(Visit = "V1", a = 1, b = 2, c = 3, e = 4)
  out$stack <- co(rtftable(d, col_header = rtf_col_header(
    list(col_cell(1, ""), col_cell(2:3, "Placebo\n(N=86)"), col_cell(4:5, "Drug X\n(N=90)")),
    c("Visit", "Value", "Change", "Value", "Change"))))
  png <- file.path(dir_of(nm), "demo.png")
  grDevices::png(png, width = 120, height = 80); graphics::par(mar = c(0, 0, 0, 0))
  graphics::plot.new(); grDevices::dev.off()
  out$plot <- co(rtfplot(png, width_twips = 9000L))
  out$plot_native <- co(rtfplot(png))
  out$plot_h <- co(rtfplot(png, height_twips = 1440L, align = "left"))
  put_json(nm, "print", out)
})

# ---- assemble-toc-books (needs the R source's helper; RTFR_SRC = its root) ------
local({
  src <- Sys.getenv("RTFR_SRC")
  helper <- file.path(src, "tests", "testthat", "helper-toc-books.R")
  if (!nzchar(src) || !file.exists(helper)) return(invisible())
  source(helper, local = TRUE)
  d <- dir_of("toc_books")
  # the toc the helper assembles, kept for Python to assemble the same inputs
  real <- rtfreporter::assemble_rtf
  assemble_rtf <- function(toc, ...) {
    t <- toc; t$file <- basename(t$file)
    utils::write.csv(t, file.path(d, "toc.csv"), row.names = FALSE)
    real(toc = toc, ...)
  }
  .tb_build_books(d)
})

# ---- listing-vs-manual (needs the R source's helper; RTFR_SRC = its root) -------
local({
  src <- Sys.getenv("RTFR_SRC")
  helper <- file.path(src, "tests", "testthat", "helper-listing-manual.R")
  if (!nzchar(src) || !file.exists(helper)) return(invisible())
  source(helper, local = TRUE)
  nm <- "listing_vs_manual"
  spec_ae <- function(...) listing_spec(list(
    listing_col("USUBJID", width = 12),
    listing_col(c("AEBODSYS", "AEDECOD"),       width = 24, name = "COL01"),
    listing_col("ASTDT",                                    name = "COL02"),
    listing_col("ASTDY",                                    name = "COL03"),
    listing_col(c("AESEV", "AESER", "AEREL"),   width = 16, name = "COL04"),
    listing_col(c("AEACN", "AEOUT"),            width = 18, name = "COL05"),
    listing_col("AETOXGR",                                  name = "COL06"),
    listing_col(c("DOSE", "DOSEPRV"),           width = 8,  name = "COL07"),
    listing_col("TRTA",                                     name = "COL08"),
    listing_col("AECONTRT",                                 name = "COL09")), ...)
  adae <- .listing_ae()
  txt <- function(df) lapply(df, function(x) { x <- as.character(x); x[is.na(x)] <- ""; x })
  auto <- build_listing(adae, spec_ae())
  put_json(nm, "data", list(
    adae = lapply(adae, function(x) if (is.factor(x)) as.character(x) else x),
    auto = txt(auto), auto_names = names(auto),
    manual = txt(.manual_listing(adae, .listing_cols_ae(), .listing_widths_ae(),
                                 blank_first = FALSE)),
    hand_wrap_long = .hand_wrap("ABCDEFGHIJKLMNOP", 8)))
  tbls <- as_rtftables(adae, listing = spec_ae(), max_rows = 12)
  put(nm, "document", rtf_document(page = list(orientation = "landscape")) |>
    rtf_section(secinfo = list(header = rtf_header(list(c("Listing 16.2.7.1"),
                                                        c("Adverse Events"))))) |>
    rtf_tables(tbls))
})

# ---- promoted-header (gt) -------------------------------------------------------
local({
  nm <- "promoted_header"
  df <- data.frame(stat = c("n", "Mean"), lbl = c("Age", "Age"),
                   Placebo = c("10", "2.5"), Active = c("12", "3.1"))
  g <- function(border = TRUE) {
    x <- gt::gt(df, rowname_col = "stat")
    if (border) x <- gt::tab_style(x, gt::cell_borders(sides = "bottom"),
                                   gt::cells_column_labels("Placebo"))
    x
  }
  st <- stub_spec(c("rowname", "lbl"), label = "Parameter")
  put(nm, "stub_plain", rtf_tables(rtf_document(), as_rtftables(g(FALSE), stub = st)))
  put(nm, "stub", rtf_tables(rtf_document(), as_rtftables(g(), stub = st, border = "none")))
  pages <- as_rtftables(g(), border = "none")
  put(nm, "plain", rtf_tables(rtf_document(), pages))
  put(nm, "bold", rtf_tables(rtf_document(), style_header(pages, bold = TRUE)))
  put(nm, "italic_placebo", rtf_tables(rtf_document(),
                                       style_header(pages, cols = "Placebo", italic = TRUE)))
  put(nm, "pbo", rtf_tables(rtf_document(), set_col_header(pages, c(Placebo = "PBO"))))
  gs <- gt::tab_spanner(g(), "Treatment", columns = c("Placebo", "Active"))
  put(nm, "spanner", rtf_tables(rtf_document(), as_rtftables(gs)))
  put(nm, "spanner_pbo", rtf_tables(rtf_document(),
                                    set_col_header(as_rtftables(gs), c(Placebo = "PBO"))))
  pc <- function(f, t, l) list(from = f, to = t, label = l, promoted = TRUE)
  tb <- rtftable(df, border = "none", col_header = list(
    c("", "", "Arm A", "Arm B"),
    list(pc(1L, 2L, "Parameter"), pc(3L, 3L, "Placebo"), pc(4L, 4L, "Active"))))
  put(nm, "span_u", style_header(tb, row = 2L, cols = "lbl", underline = TRUE))
  put(nm, "span_b", style_header(tb, row = 1L, cols = "lbl", bold = TRUE))
})

# ---- multi-df -----------------------------------------------------------------
# rtftable(list(df1, df2)): several data frames, one table each, under shared
# widths, borders and styles (P5c)
local({
  nm <- "multi_df"
  d1 <- data.frame(a = c("Age", "Sex"), b = c("1.5", "20"), stringsAsFactors = FALSE)
  d2 <- data.frame(c = "Weight", d = "300.25", stringsAsFactors = FALSE)
  d3 <- data.frame(e = c("BMI", "BMI", "Ht"), f = c("7", "8", "9"), stringsAsFactors = FALSE)
  put(nm, "names", rtftable(list(d1, d2)))
  put(nm, "shared", rtftable(list(d1, d2), col_header = c("Item", "Value")))
  put(nm, "per_df", rtftable(list(d1, d2), col_header = list(c("Item A", "Value A"), NULL)))
  put(nm, "per_df_rows", rtftable(list(d1, d2),
    col_header = list(list(c("G1", "G1"), c("x", "y")), c("P", "Q"))))
  put(nm, "shared_rows", rtftable(list(d1, d2, d3),
    col_header = list(c("Top", "Top"), c("Item", "Value"))))
  put(nm, "shared_span", rtftable(list(d1, d2), col_header = rtf_col_header(
    list(col_cell(1, ""), col_cell(2, "Group")), c("Item", "Value"))))
  put(nm, "cell_styles", rtftable(list(data.frame(A = c("a1", "a2"), B = 1:2),
                                       data.frame(A = "z9", B = 3L)),
                                  cell_styles = list(NULL, NULL, list(bold = c(TRUE, NA)))))
  put(nm, "blank_rows", rtftable(list(d1, d3), blank_rows = c(0L, 1L)))
  put(nm, "widths", rtftable(list(d1, d2), col_rel_width = c(3, 1), table_align = "center",
                             border = "none"))
  put(nm, "decimal", set_decimal_split(rtftable(list(d1, d2)), cols = "b"))
  put(nm, "collapse", collapse_repeats(rtftable(list(d3, d3[3:1, ])), cols = "e"))
  put(nm, "add_row", add_header_row(rtftable(list(d1, d2)), c("", "Treatment")))
  put(nm, "add_row_bottom", add_header_row(rtftable(list(d1, d2), col_header = c("I", "V")),
                                           c("", "n"), .position = "bottom"))
  sh <- set_col_header(rtftable(list(d1, d2)), c("i1", "p1"), c("i2", "p2"))
  put(nm, "set_header", sh)
  put(nm, "style_header", style_header(sh, row = 2L, cols = 2L, bold = TRUE, align = "right"))
  put(nm, "style_header_u", style_header(sh, row = 1L, cols = 2L, underline = TRUE))
  # a header given at construction, and the column names, are styled (#1195)
  put(nm, "style_header_built", style_header(rtftable(list(d1, d2), col_header = c("I", "V")),
                                             cols = 2L, underline = TRUE))
  put(nm, "style_header_names", style_header(rtftable(list(d1, d2)), cols = 1L,
                                             underline = TRUE))
  # -1: after the last row of each data frame (#1196)
  put(nm, "blank_rows_last", rtftable(list(d1, d3), blank_rows = c(0L, -1L)))
  # a list of one data frame is one page, its data frame the table
  put(nm, "one_frame_page", rtf_tables(rtf_document(), list(d1)))
  put(nm, "style_body", style_body(rtftable(list(d1, d2)), rows = 3L, italic = TRUE))
  w <- data.frame(P = c("a", "b"), Q = c("1", "2"), R = c("3", "4"), S = c("5", "6"),
                  stringsAsFactors = FALSE)
  put(nm, "paginate_cols", paginate_cols(rtftable(list(w, w[2:1, ])), at = 3, keep = 1,
                                         fit = FALSE))
  put(nm, "paginate_cols_hdr", paginate_cols(rtftable(list(w, w)), at = 3, keep = 1,
                                             fit = FALSE, col_header = c("p", "q", "r", "s")))
  co <- function(x) utils::capture.output(print(x))
  put_json(nm, "print", list(
    names = co(rtftable(list(d1, d2))),
    per_df = co(rtftable(list(d1, d2), col_header = list(NULL, c("X", "Y")))),
    summary = co(summary(rtftable(list(d1, d2, d3), col_header = c("Item", "Value"))))))
  err <- function(e) conditionMessage(tryCatch(e, error = identity))
  put_json(nm, "errors", list(
    not_df = err(rtftable(list(d1, "x"))),
    ncol = err(rtftable(list(d1, data.frame(a = 1, b = 2, c = 3)))),
    empty = err(rtftable(list())),
    by_change = err(rtftable(list(d1, d2), blank_rows = blank_rows_by_change("a"))),
    cut = err(rtfreporter:::.rtftable_cut(rtftable(list(d1, d1)), 1L))))
})

cat("wrote", root, "\n")
