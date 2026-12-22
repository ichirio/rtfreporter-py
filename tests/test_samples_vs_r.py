"""The review samples, compared byte-for-byte with the R pages they mirror
(``data-raw/xcheck/samples_r.R`` writes ``tests/xcheck_golden/samples/``).

Each test runs the code block a reader sees in the docs, in a scratch folder,
with ``{DATETIME}`` fixed as the R side fixes it:

* ``qs_dm``: docs/index.md, Quickstart -- the R home page's DM table;
* ``ls_report``: docs/listings.md, "The whole report" -- the R Listings
  article's;
* ``l_sae``: docs/getting-started.md, "From a data frame to RTF" -- the R
  Gallery's severe AE listing, on invented records;
* ``fg_change``: docs/figures.md, "A plot object goes straight in" -- the R
  Figures article's first page, with the plot read from the same PNG file
  (matplotlib and ggplot2 never draw the same pixels).
"""

import re
from pathlib import Path

import pytest

import rtfreporter as rr
from os_paths import linux_paths

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).parent / "xcheck_golden" / "samples"


@pytest.fixture(autouse=True)
def _fixed_time(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    old = rr.rtfreporter_options(render_time="2026-12-17 09:00:00")
    yield
    rr.rtfreporter_options(**old)


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


def _read(path):
    return linux_paths(Path(path).read_text(encoding="ascii").replace("\r\n", "\n"))


def _blocks(page, section):
    """The ``python`` code blocks of one ``##`` section (doctests left out)."""
    md = (ROOT / "docs" / page).read_text(encoding="utf-8")
    body = md.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
    return [b for b in re.findall(r"```python\n(.*?)```", body, re.S)
            if not b.startswith(">>>")]


def _blocks_upto(page, section):
    """Every ``python`` block of a page up to and including ``section``'s."""
    md = (ROOT / "docs" / page).read_text(encoding="utf-8")
    head, rest = md.split(f"## {section}\n", 1)
    text = head + rest.split("\n## ", 1)[0]
    return [b for b in re.findall(r"```python\n(.*?)```", text, re.S)
            if not b.startswith(">>>")]


def test_quickstart_dm_matches_r_home_page():
    exec(_blocks("index.md", "Quickstart")[0], {})
    assert _read("t_dm.rtf") == _golden("qs_dm")


def test_listing_whole_report_matches_r_article():
    ns = {}
    for block in _blocks_upto("listings.md", "The whole report"):
        exec(block, ns)
    assert _read("listing-16-2-4-2.rtf") == _golden("ls_report")


def test_get_started_sae_listing_matches_r_gallery():
    exec(_blocks("getting-started.md", "From a data frame to RTF")[0], {})
    assert _read("l_sae.rtf") == _golden("l_sae")


def test_figure_page_matches_r_article():
    code = _blocks("figures.md", "A plot object goes straight in")[0]
    # the page as the docs build it, with the PNG in place of the matplotlib
    # figure: the drawing itself is not compared
    page = code[code.index("doc = ("):].replace(
        "[fig]", repr([str(GOLDEN / "fg_change.png")]))
    exec("from rtfreporter import rtf_document, rtf_footer, rtf_header\n" + page, ns := {})
    rr.generate_rtfreport(ns["doc"], "fg_change.rtf")
    assert _read("fg_change.rtf") == _golden("fg_change")
