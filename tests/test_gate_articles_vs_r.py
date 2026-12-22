"""The parity gate's articles (PARITY_GATE.md): every report the R package's
articles write, rebuilt here from the article's own code on the same data and
compared byte for byte with what R wrote (data-raw/xcheck/gate_articles_r.R,
tests/xcheck_golden/gate/articles/<article>/<report>.rtf).  The goldens are
R's output at rtfreporter c5059b3 (PARITY_GATE.md names it).

A figure whose picture each ecosystem draws with its own library (ggplot2 or
R graphics against matplotlib) passes when everything outside the picture
data is byte-identical: only the embedded picture may differ.  The picture's
size (\\picw, \\pich, \\picwgoal, \\pichgoal) is compared too.

A report in its module's ACCEPTED differs from R only by an accepted
difference (a docs/r-differences.md row), which its function undoes before
the byte comparison.  A report in KNOWN differs from R for the reason given; one that
matches R again fails here until it leaves KNOWN."""

from __future__ import annotations

import re

import pytest

from gate_articles import GOLD, article_module, keep
from os_paths import linux_paths

CASES = sorted((d.name, f.stem) for d in GOLD.iterdir() if d.is_dir()
               for f in d.glob("*.rtf"))


def mask_pict(rtf: str) -> str:
    """The RTF with each embedded picture's data replaced by a marker."""
    return re.sub(r"(\\pict(?:\\[a-z]+-?[0-9]*)*\s*)[0-9A-Fa-f\s]+\}",
                  r"\1<pict data>}", rtf)


def as_text(x) -> str:
    if isinstance(x, str):
        return x.replace("\r\n", "\n")
    return keep(x).generate_rtfreport().replace("\r\n", "\n")


@pytest.mark.parametrize(("article", "report"), CASES, ids=[f"{a}/{r}" for a, r in CASES])
def test_article_report_matches_r(article, report):
    mod = article_module(article)
    inputs = getattr(mod, "INPUTS", set())
    if report in inputs:
        pytest.skip("an input the article's reports are built from, not a report")
    assert report in mod.REPORTS, f"{article}/{report}: R writes it, Python builds no such report"
    want = (GOLD / article / f"{report}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")
    got = linux_paths(as_text(mod.REPORTS[report]()))
    if report in getattr(mod, "FIGURES", set()):
        got, want = mask_pict(got), mask_pict(want)
    accepted = getattr(mod, "ACCEPTED", {}).get(report)
    if accepted:
        # an accepted difference (a docs/r-differences.md row): the report
        # still shows it, and with only that undone it is R's byte for byte
        undo = accepted[1]
        assert got != want, f"{article}/{report} now matches R: take it out of ACCEPTED"
        got = undo(got)
    known = getattr(mod, "KNOWN", {}).get(report)
    if known:
        # a known difference must still be one: a fixed report leaves KNOWN
        assert got != want, f"{article}/{report} now matches R: take it out of KNOWN"
        pytest.xfail(known)
    assert got == want


@pytest.mark.parametrize("article", sorted(d.name for d in GOLD.iterdir() if d.is_dir()))
def test_every_python_report_has_its_r_golden(article):
    mod = article_module(article)
    have = {f.stem for f in (GOLD / article).glob("*.rtf")}
    assert set(mod.REPORTS) <= have
