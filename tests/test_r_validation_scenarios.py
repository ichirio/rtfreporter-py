"""R tests/testthat/test-validation-scenarios.R, ported (P5d batch d).

Data to an RTF file, byte for byte as R's reference.  Only FT-IX023 is in
scope: FT-IX022 and FT-IX024 build their tables with table_plan().  The
reference is R's (data-raw/xcheck/p5d_d/doc.R writes it, the same bytes as
R's tests/testthat/fixtures/validation/figure.rtf).
"""

from pathlib import Path

import rtfreporter as rr

GOLD = Path(__file__).parent / "xcheck_golden" / "p5d" / "d" / "doc"


def _val_figure_doc(png):
    """R's .val_figure_doc(): a figure page from a PNG file."""
    doc = rr.rtf_section(
        rr.rtf_document(), page=1,
        header=rr.rtf_header([{"l": "STUDY-01", "r": "Page {PAGE}"}]),
        footer=rr.rtf_footer([{"l": "Listing 16.2.1 / Table 14.1.1"}]))
    return rr.rtf_figures(doc, [rr.rtfplot(png, width_twips=4320, height_twips=2880)],
                          titles=[["Figure 14.2.1", "A dot"]],
                          footnotes="Source: fixtures/validation/dot.png")


# R: FT-IX023 [FR-IX133]
def test_a_figure_from_a_png_file_is_written_byte_for_byte_as_its_reference(tmp_path):
    f = tmp_path / "out.rtf"
    rr.generate_rtfreport(_val_figure_doc(str(GOLD / "dot.png")), str(f), overwrite=True)
    out = f.read_text(encoding="latin-1").splitlines()
    assert out == (GOLD / "figure.rtf").read_text(encoding="latin-1").splitlines()
    assert any("\\pngblip" in x for x in out)
    assert any("\\picwgoal4320\\pichgoal2880" in x for x in out)
    assert any("Figure 14.2.1" in x for x in out)
