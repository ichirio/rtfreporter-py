"""Pictures of the RTF the docs' Quickstart code writes.

The Python counterpart of the R package's data-raw/gen_article_shots.R and
data-raw/rtf_png.R.  For each page below, the script takes the page's code
block (the exact code a reader sees), runs it in a scratch folder, and turns
page 1 of the RTF it writes into a PNG under docs/assets/rtf-examples/, as R
does:

* only the first section (page) of the RTF is converted, cut at the first
  ``\\sect`` line (LibreOffice runs a short page on into the next section);
* LibreOffice (headless) writes a PDF; ``pdftoppm`` renders page 1 at 144 dpi;
* every run of blank rows taller than 36 px is cut to 36 px, so a short table
  keeps its running header and footer but loses the empty middle; the margins
  are trimmed to 24 px;
* a page with no colour is written as grey; ``pngquant`` / ``optipng`` shrink
  the file when they are installed.

Run from the repository root after a change to one of these code blocks:

    python data-raw/docs_shots.py

Needs LibreOffice (``soffice`` on the PATH, or the Flathub
``org.libreoffice.LibreOffice`` flatpak), ``pdftoppm`` (poppler-utils),
numpy and Pillow.  The scratch folder is under the home folder, because a
flatpak LibreOffice cannot see /tmp.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "assets" / "rtf-examples"

#: (page, heading of the section whose first code block is run, RTF it writes, picture)
SHOTS = [
    ("docs/index.md", "Quickstart", "t_dm.rtf", "qs_dm.png"),
    ("docs/getting-started.md", "From a data frame to RTF", "l_subj.rtf", "gs_listing.png"),
]


def code_block(page: Path, heading: str) -> str:
    """The first ```python block after ``## <heading>`` on ``page``."""
    text = page.read_text(encoding="utf-8")
    at = text.index(f"## {heading}\n")
    m = re.search(r"```python\n(.*?)```", text[at:], re.S)
    if m is None:
        raise ValueError(f"{page}: no python block under '## {heading}'")
    return m.group(1)


def soffice() -> list[str]:
    """The command that runs LibreOffice."""
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if exe:
        return [exe]
    if shutil.which("flatpak"):
        r = subprocess.run(["flatpak", "info", "org.libreoffice.LibreOffice"],
                           capture_output=True)
        if r.returncode == 0:
            return ["flatpak", "run", "org.libreoffice.LibreOffice"]
    sys.exit("LibreOffice (soffice) is needed for the pictures.")


def first_section(rtf: Path, dest: Path) -> Path:
    """The RTF cut at its first ``\\sect`` line: page 1's section only."""
    lines = rtf.read_text(encoding="ascii").split("\n")
    if "\\sect" in lines:
        lines = lines[: lines.index("\\sect")] + ["}"]
    dest.write_text("\n".join(lines), encoding="ascii")
    return dest


def rtf_to_png(rtf: Path, png: Path, work: Path, dpi: int = 144) -> None:
    src = first_section(rtf, work / f"page1-{rtf.name}")
    subprocess.run([*soffice(), "--headless", "--convert-to", "pdf", "--outdir",
                    str(work), str(src)], check=True, capture_output=True)
    pdf = src.with_suffix(".pdf")
    if not pdf.exists():
        raise RuntimeError(f"LibreOffice did not convert {rtf}")
    stem = work / f"render-{png.stem}"
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", "1", "-l", "1", "-singlefile",
                    "-png", str(pdf), str(stem)], check=True)
    squash_blank_band(Path(f"{stem}.png"), png)


def squash_blank_band(src: Path, dest: Path, keep: int = 36, pad: int = 24) -> None:
    """R's ``squash_blank_band()``: shorten blank row runs to ``keep`` px, trim
    the margins to ``pad`` px, write grey when the page has no colour."""
    img = np.asarray(Image.open(src).convert("RGB")).astype(float) / 255
    lum = img.mean(axis=2)
    ink_row = (lum < 0.95).any(axis=1)
    ink_col = (lum < 0.95).any(axis=0)
    rows = []
    i, n = 0, len(ink_row)
    while i < n:
        j = i
        while j < n and ink_row[j] == ink_row[i]:
            j += 1
        run = list(range(i, j))
        rows.extend(run if ink_row[i] else run[:keep])
        i = j
    ink = [k for k, r in enumerate(rows) if ink_row[r]]
    rows = rows[max(0, ink[0] - pad): min(len(rows), ink[-1] + pad + 1)]
    cols = np.flatnonzero(ink_col)
    cols = list(range(max(0, cols[0] - pad), min(lum.shape[1], cols[-1] + pad + 1)))
    out = img[np.ix_(rows, cols)]
    grey = (np.abs(out[:, :, 0] - out[:, :, 1]).max() < 0.02
            and np.abs(out[:, :, 1] - out[:, :, 2]).max() < 0.02)
    pic = Image.fromarray(((out[:, :, 0] if grey else out) * 255).round().astype(np.uint8))
    pic.save(dest, optimize=True)
    if shutil.which("pngquant"):
        subprocess.run(["pngquant", "--force", "--skip-if-larger", "--quality=60-90",
                        "--ext", ".png", str(dest)])
    if shutil.which("optipng"):
        subprocess.run(["optipng", "-quiet", "-o2", str(dest)])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = Path.home() / ".cache"
    base.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="rtfreporter-shots-", dir=base))
    try:
        for page, heading, rtf_name, png_name in SHOTS:
            code = code_block(ROOT / page, heading)
            run_dir = work / Path(png_name).stem
            run_dir.mkdir()
            old = os.getcwd()
            os.chdir(run_dir)   # the code writes its file where it runs
            try:
                exec(compile(code, f"{page} ({heading})", "exec"), {"__name__": "__main__"})
            finally:
                os.chdir(old)
            rtf_to_png(run_dir / rtf_name, OUT / png_name, work)
            print("wrote", (OUT / png_name).relative_to(ROOT))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
