"""R tests/testthat/test-validation-pairwise-page.R, ported (P5d batch d).

rtf_page(): how the paper (a preset or explicit sizes), the orientation, the
margins and the header / footer distances act together in the file a
document writes -- a pairwise set (R's .allpairs()) and a decision table.
"""

import itertools
import re
import warnings

import pytest

import rtfreporter as rr

PP_DF = {"Param": ["Age", "Weight"], "Value": ["65", "70"]}


def _allpairs(cand: list[dict]) -> tuple[list[dict], set, set]:
    """R's helper-allpairs.R .allpairs(): greedy pairwise cover, the row
    covering most uncovered pairs first (the first such row on a tie)."""
    keys = list(cand[0])
    prs = list(itertools.combinations(keys, 2))
    lab = [[f"{a}|{r[a]}|{b}|{r[b]}" for a, b in prs] for r in cand]
    need = {x for row in lab for x in row}
    left = set(need)
    pick = []
    while left:
        i = max(range(len(cand)), key=lambda k: (sum(x in left for x in lab[k]), -k))
        pick.append(i)
        left -= set(lab[i])
    covered = {x for i in pick for x in lab[i]}
    return [cand[i] for i in pick], need, covered


def _expand_grid(**axes) -> list[dict]:
    """R's expand.grid(): the first axis varies fastest."""
    names = list(axes)
    out = []
    for combo in itertools.product(*[axes[n] for n in reversed(names)]):
        out.append(dict(zip(reversed(names), combo, strict=True)))
    return [{n: r[n] for n in names} for r in out]


def _pp_write(**kw):
    """The file the page gives, and the warnings it raised (R's .pp_write())."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        doc = rr.rtf_document(page=rr.rtf_page(**kw))
        txt = rr.generate_rtfreport(rr.rtf_tables(doc, PP_DF)).replace("\r\n", "\n")
    return txt, [str(x.message) for x in w]


def _num(txt, word):
    m = re.search(r"\\" + word + r"([0-9]+)", txt)
    return int(m.group(1)) if m else None


def _has_landscape(txt):
    return "\\landscape" in txt


def _preset(name):
    """Paper sides in twips, short then long, from the sizes the help states."""
    def mm(x):
        return [v / 25.4 * 1440 for v in x]
    return {"letter": [8.5 * 1440, 11 * 1440], "legal": [8.5 * 1440, 14 * 1440],
            "a4": mm([210, 297]), "a3": mm([297, 420]), "a5": mm([148, 210])}[name.lower()]


GEOMS = {
    "letter": {"paper_size": "letter"},
    "A4": {"paper_size": "A4"},
    "legal": {"paper_size": "legal"},
    "A3": {"paper_size": "A3"},
    "a5": {"paper_size": "a5"},
    "s10x7": {"width_in": 10, "height_in": 7},
    "s7x10": {"width_in": 7, "height_in": 10},
    "s8x8": {"width_in": 8, "height_in": 8},
    "s10x7A4": {"width_in": 10, "height_in": 7, "paper_size": "A4"},
}
MARGINS = {
    "default": {},
    "custom": {"margin_top_in": 1, "margin_bottom_in": 0.9, "margin_left_in": 0.5,
               "margin_right_in": 0.6},
    "thin": {"margin_top_in": 0.01, "margin_bottom_in": 0.01, "margin_left_in": 0.01,
             "margin_right_in": 0.01},
}
PAPER_WARN = "Both `paper_size` and `width_in`/`height_in`"
ORIENT_WARN = "contradicts the given dimensions"


def _r_round(x):
    """R's round(): halves to even, as Python's."""
    return int(round(x))


_CAND = _expand_grid(paper=list(GEOMS), orient=["unset", "landscape", "portrait"],
                     margins=list(MARGINS), header=["null", "0.3"], footer=["null", "0.4"])
_ROWS, _NEED, _COVERED = _allpairs(_CAND)


# R: FT-DC296 (the set: every pair covered)
def test_pairwise_page_set_covers_every_pair():
    assert len(_CAND) == 324
    assert _COVERED == _NEED
    assert len(_ROWS) < 45


# R: FT-DC296 [FR-DC152 FR-DC155 FR-DC157 FR-DC159 FR-DC161 FR-DC340 FR-IX309
# FR-IX310 FR-IX405]
@pytest.mark.parametrize("r", _ROWS, ids=["/".join(r.values()) for r in _ROWS])
def test_rtf_page_paper_orientation_margins_bands_pairwise(r):
    args = {**GEOMS[r["paper"]], **MARGINS[r["margins"]]}
    if r["orient"] != "unset":
        args["orientation"] = r["orient"]
    if r["header"] != "null":
        args["header_dist_in"] = 0.3
    if r["footer"] != "null":
        args["footer_dist_in"] = 0.4
    txt, warns = _pp_write(**args)
    w, h = _num(txt, "paperw"), _num(txt, "paperh")
    if "width_in" in args:
        assert [w, h] == [int(args["width_in"] * 1440), int(args["height_in"] * 1440)]
        land = args["width_in"] >= args["height_in"]
        want_warn = ([PAPER_WARN] if "paper_size" in args else []) + (
            [ORIENT_WARN] if r["orient"] != "unset" and (r["orient"] == "landscape") != land
            else [])
    else:
        side = _preset(args["paper_size"])
        land = r["orient"] != "portrait"
        assert abs(min(w, h) - min(side)) <= 1
        assert abs(max(w, h) - max(side)) <= 1
        assert (w > h) == land
        want_warn = []
    assert _has_landscape(txt) == land
    assert len(warns) == len(want_warn), warns
    for k in want_warn:
        assert any(k in x for x in warns)
    m = {"margin_top_in": 0.75, "margin_bottom_in": 0.75, "margin_left_in": 0.75,
         "margin_right_in": 0.75, **MARGINS[r["margins"]]}
    got = [_num(txt, "margt"), _num(txt, "margb"), _num(txt, "margl"), _num(txt, "margr")]
    assert got == [_r_round(m[k] * 1440) for k in
                   ("margin_top_in", "margin_bottom_in", "margin_left_in", "margin_right_in")]
    hd = m["margin_top_in"] if r["header"] == "null" else 0.3
    fd = m["margin_bottom_in"] if r["footer"] == "null" else 0.4
    assert _num(txt, "headery") == _r_round(hd * 1440)
    assert _num(txt, "footery") == _r_round(fd * 1440)


_TAB = _expand_grid(shape=["land", "port", "square"], paper=["unset", "A4"],
                    orient=["unset", "landscape", "portrait"])
_SHAPES = {"land": (10, 7), "port": (7, 10), "square": (8, 8)}


# R: FT-DC297 [FR-DC157 FR-DC340 FR-IX309 FR-IX310 FR-IX405]
@pytest.mark.parametrize("r", _TAB, ids=["/".join(r.values()) for r in _TAB])
def test_explicit_sizes_against_paper_size_and_orientation(r):
    assert len(_TAB) == 18
    sz = _SHAPES[r["shape"]]
    args = {"width_in": sz[0], "height_in": sz[1]}
    if r["paper"] != "unset":
        args["paper_size"] = "A4"
    if r["orient"] != "unset":
        args["orientation"] = r["orient"]
    txt, warns = _pp_write(**args)
    land = sz[0] >= sz[1]
    assert [_num(txt, "paperw"), _num(txt, "paperh")] == [int(v * 1440) for v in sz]
    assert _has_landscape(txt) == land
    paper_warn = any(PAPER_WARN in x for x in warns)
    orient_warn = any(ORIENT_WARN in x for x in warns)
    assert paper_warn == (r["paper"] != "unset")
    assert orient_warn == (r["orient"] != "unset" and (r["orient"] == "landscape") != land)
    assert len(warns) == paper_warn + orient_warn


# R: FT-DC297 (one size only: the other is landscape Letter's, 11 x 8.5 in)
@pytest.mark.parametrize("a, want", [({"width_in": 8}, (8, 8.5)), ({"width_in": 12}, (12, 8.5)),
                                     ({"height_in": 7}, (11, 7)), ({"height_in": 12}, (11, 12))])
def test_one_size_given_takes_the_other_from_landscape_letter(a, want):
    txt, warns = _pp_write(**a)
    assert [_num(txt, "paperw"), _num(txt, "paperh")] == [_r_round(v * 1440) for v in want]
    assert _has_landscape(txt) == (want[0] >= want[1])
    assert warns == []
