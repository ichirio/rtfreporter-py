# The natural file order of assemble_rtf(), for the port's test
# (tests/test_assemble_vs_r.py::test_natural_order_matches_r).
#
# Usage (from the repo root, with the R package installed):
#   Rscript data-raw/xcheck/natural_order_r.R
#
# Writes tests/xcheck_golden/assemble/natural_order.txt: the names of
# tests/test_assemble_vs_r.py::NATURAL_NAMES sorted by .natural_order().

suppressMessages(library(rtfreporter))
nm <- c("t10.rtf", "t2.rtf", "t02a.rtf", "T2.rtf", "t2-b.rtf", "t2.1.rtf",
        "t2_1.rtf", "t001.rtf", "t1.rtf", "a-1.rtf", "a1.rtf", "a.1.rtf",
        "a 1.rtf", "x20240101123045678901.rtf", "x9.rtf", "x20240101123045678900.rtf",
        "b00.rtf", "b0.rtf", "b000x.rtf", "b1.rtf", "10.rtf", "9.rtf", "_1.rtf",
        "z.rtf", "Z.rtf",
        "n9999999999999999.rtf", "n10000000000000000.rtf")
out <- file.path(getwd(), "tests", "xcheck_golden", "assemble", "natural_order.txt")
writeLines(nm[rtfreporter:::.natural_order(nm)], out, useBytes = TRUE)
