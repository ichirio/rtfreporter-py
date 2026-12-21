"""Port of R tests/testthat/test-cmd-fmt.R (#306): no rendered report may
carry a command-template placeholder such as ``{orientation_cmd}``.

R fills its command templates with an internal ``.cmd_fmt()`` that errors on
an unsupplied slot; Python fills the same templates (rtfreporter._commands)
with ``str.format``, which raises ``KeyError`` on one, so R's tests of the
helper itself have no Python subject.  The guard and the regression it
exists for are ported."""

import re

import pytest

import rtfreporter as rr
from rtfreporter import _commands as C

# R .CMD_FMT_SLOT
SLOT = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")


def _rtf(orientation, df):
    doc = rr.rtf_document(page=rr.rtf_page(orientation=orientation)).rtf_tables(
        rr.rtftable(df, border="tfl"))
    return doc.generate_rtfreport()


# R: "an unsupplied slot is an error, not silent output"
def test_unsupplied_slot_is_an_error():
    with pytest.raises(KeyError, match="height_twips"):
        C.PAGE_SETTINGS_TEMPLATE.format(width_twips=1)


# R: "no rendered report can carry a placeholder"
def test_landscape_report_has_no_placeholder():
    txt = _rtf("landscape", {"A": ["1.5"], "B": ["2"]})
    assert not SLOT.search(txt)


# R: "a portrait report is equally clean"
def test_portrait_report_has_no_placeholder():
    txt = _rtf("portrait", {"A": ["1.5"]})
    assert not SLOT.search(txt)
    assert "\\landscape" not in txt
