# The R side of P4b of the parity plan, for tests/test_parity_p4b_vs_r.py:
# fonts per script slot (font = c(latin = , east_asian = )) on the font
# table, a table, the titles and footnotes, a header band, rtf_style() and a
# watermark, with and without font_lang; an East Asian family name in the
# font table.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/parity_p4b_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/parity_p4b/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "parity_p4b")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
out <- function(doc, id) {
  generate_rtfreport(doc, file.path(out_dir, paste0(id, ".rtf")), overwrite = TRUE)
}

df <- data.frame(Item = c("Age", "\u5e74\u9f62"), Value = c("54.2", "\u4e94\u5341"),
                 stringsAsFactors = FALSE)
slot <- c(latin = "Times New Roman", east_asian = "MS Mincho")
jp_name <- "\uff2d\uff33 \u660e\u671d"     # MS Mincho, as Windows names it

# 1. the document default named per slot
out(rtf_document(font_table = list(list(name = slot))) |> rtf_tables(rtftable(df)),
    "font_table_slotted")
# 2. ... with the languages
out(rtf_document(font_table = list(list(name = slot)),
                 font_lang = c(east_asian = "ja")) |> rtf_tables(rtftable(df)),
    "font_table_slotted_lang")
# 3. one element named per slot in a document of single families
out(rtf_document() |>
      rtf_tables(rtftable(df, font = c(latin = "Arial", east_asian = "MS Gothic"))),
    "table_font_slotted")
# 4. titles, footnotes and a header band named per slot
out(rtf_document() |>
      rtf_section(header = rtf_header(list(c(l = "\u8a66\u9a13 XYZ")),
                                      font = c(latin = "Arial", east_asian = "MS Gothic"))) |>
      rtf_tables(rtftable(df), titles = list("\u8868 14.1.1"),
                 footnotes = list("\u6ce8")) |>
      rtf_titles(list("\u8868 14.1.1"), font = slot) |>
      rtf_footnotes(list("\u6ce8"), font = c(latin = "Arial", complex = "Arial Unicode MS")),
    "blocks_font_slotted")
# 5. rtf_style()'s shared font named per slot
out(rtf_document(style = rtf_style(font = slot)) |> rtf_tables(rtftable(df)),
    "style_font_slotted")
# 6. a watermark in a slotted font: the East Asian family for Japanese text
out(rtf_document(watermark = rtf_watermark("\u793e\u5916\u79d8", font = slot)) |>
      rtf_tables(rtftable(df)),
    "watermark_slotted")
# 7. an East Asian family name in the font table (written as Word writes it)
out(rtf_document(font_table = list(list(name = c(latin = "Courier New", east_asian = jp_name))),
                 font_lang = c(east_asian = "ja")) |>
      rtf_tables(rtftable(df)),
    "font_table_cjk_name")

# 8. styled header / footer rows: list(columns = , row_height_twips = ,
#    color = , border = , bold = , italic = , underline = )
out(rtf_document() |>
      rtf_section(
        header = rtf_header(list(
          list(columns = c(l = "Protocol XYZ-001", r = "Page {AUTO_PAGE}"),
               bold = TRUE, color = "#C00000"),
          list(columns = c(c = "Fictional data"), italic = TRUE, underline = TRUE,
               row_height_twips = 400L,
               border = rtf_border(bottom = rtf_border_line(color = "#1F4E79"))),
          c(l = "plain row"))),
        footer = rtf_footer(list(
          list(columns = c(r = "Program: t_dm.R"), border = rtf_border(top = TRUE)),
          c(l = "Final")), color = "#7F7F7F")) |>
      rtf_tables(rtftable(df)),
    "band_rows_styled")
# 9. footnote rows with their own border, height and emphasis
out(rtf_document() |>
      rtf_tables(rtftable(df), footnotes = list(list(
        list(columns = c(l = "Note: fictional data."), border = rtf_border(top = TRUE),
             bold = TRUE),
        list(columns = c(l = "Source: listing 16.2.1", r = "Page {AUTO_PAGE}"),
             row_height_twips = 300L, italic = TRUE,
             border = rtf_border(bottom = rtf_border_line(style = "double", color = "#00B050"))),
        "plain"))),
    "footnote_rows_styled")

# print() of a table: the console text, box-drawing and ASCII
dm <- data.frame(
  Characteristic = c("Age (years)", "  Mean (SD)", "  Median", "Sex", "  Female, n (%)",
                     "  Male, n (%)"),
  `Drug A` = c("", "54.2 (11.3)", "55.0", "", "31 (51.7%)", "29 (48.3%)"),
  `Drug B` = c("", "56.8 (10.1)", "57.5", "", "27 (46.6%)", "31 (53.4%)"),
  check.names = FALSE, stringsAsFactors = FALSE)
tabs <- list(
  plain   = rtftable(dm),
  tfl     = rtftable(dm, border = "tfl", col_rel_width = c(2, 1, 1),
                     col_spec = list(list(col = 2L, align = "center"), list(col = 3L, align = "right"))),
  span    = rtftable(dm, border = "tfl", col_header = rtf_col_header(
                       list(col_cell(1L, ""), col_cell(2:3, "Treatment arm")),
                       c("Characteristic", "Drug A\nN = 60", "Drug B\nN = 58"))),
  wide    = rtftable(df)
)
prints <- list()
for (nm in names(tabs)) {
  prints[[nm]] <- paste(capture.output(print(tabs[[nm]])), collapse = "\n")
  prints[[paste0(nm, "_n3")]] <- paste(capture.output(print(tabs[[nm]], n = 3)), collapse = "\n")
}
op <- options(rtfreporter.print_ascii = TRUE)
for (nm in names(tabs)) {
  prints[[paste0(nm, "_ascii")]] <- paste(capture.output(print(tabs[[nm]])), collapse = "\n")
}
options(op)
prints[["summary_tfl"]] <- paste(capture.output(summary(tabs$tfl)), collapse = "\n")
writeLines(jsonlite::toJSON(prints, auto_unbox = TRUE, pretty = TRUE),
           file.path(out_dir, "print.json"), useBytes = TRUE)
cat("wrote", out_dir, "\n")
