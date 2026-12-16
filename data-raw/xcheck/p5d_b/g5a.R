# Part g5a: test-tm-gaps-g5.R, FT-TB3200 .. FT-TB3249 (set_decimal_split(),
# widths, text widths, the style verbs, rtf_table_style()).
# Most expected values are written in the R tests themselves; what R computes
# and the tests do not spell out is written here.

nm <- "g5a"

# FT-TB3214 / FT-TB3217: text_width_in() measures Arial and Times New Roman
# per character from grDevices' AFM metrics (#740)
txt <- c("abc", "iii", "WWW", "Hello, World!", "0", "Mean (SD)", "xéy", "")
put_json(nm, "text_width", list(
  text = txt,
  arial = text_width_in(txt, font = "Arial"),
  times = text_width_in(txt, font = "Times New Roman"),
  courier = text_width_in(txt, font = "Courier New"),
  arial_24 = text_width_in(txt, font = "Arial", font_size_half_points = 24L)))

# FT-TB3201: with no ratio each page sizes its halves from its own parts
local({
  p1 <- data.frame(a = c("x", "y"), v = c("1.5", "2.25"), stringsAsFactors = FALSE)
  p2 <- data.frame(a = c("z", "w"), v = c("1000.125", "20.5"), stringsAsFactors = FALSE)
  pages <- list(rtftable(p1, col_rel_width = c(1, 1)),
                rtftable(p2, col_rel_width = c(1, 1)))
  put(nm, "decimal_auto_pages", set_decimal_split(pages, cols = 2L))
})
