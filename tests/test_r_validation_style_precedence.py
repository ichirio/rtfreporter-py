"""R tests/testthat/test-validation-style-precedence.R, ported (P5d batch d).

How a style value is resolved, highest first: the module's own argument (S1)
> rtf_style(<module>={key: }) (S2) > rtf_style(<key>=) (S3) > the
rtfreporter.* option (S4) > the baseline (S5).  Each source has its own
value, so the rendered RTF names the winner.
"""

import itertools
import re

import pytest

import rtfreporter as rr


@pytest.fixture(autouse=True)
def _reset_options():
    yield
    rr.rtfreporter_reset_defaults()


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


SP_SOURCES = ["arg", "section", "shared", "option"]
SP_MARK = {"table": "TBL", "titles": "TTL", "footnotes": "FNT", "header": "HDR",
           "footer": "FTR"}
SP_MODULES = {
    "font_size_half_points": list(SP_MARK),
    "cell_padding_left_twips": ["table", "header", "footer"],
    "markup": list(SP_MARK),
    "title_format": ["titles"],
}
SP_KEY_SOURCES = {
    "font_size_half_points": SP_SOURCES, "cell_padding_left_twips": SP_SOURCES,
    "markup": SP_SOURCES, "title_format": ["shared", "option"],
}
SP_NUM = {
    "font_size_half_points": {"arg": 30, "section": 28, "shared": 26, "option": 22,
                              "baseline": 18},
    "cell_padding_left_twips": {"arg": 55, "section": 66, "shared": 44, "option": 77,
                                "baseline": 0},
}
SP_CAT = {"markup": {"win": "relational", "lose": "none", "baseline": "script"},
          "title_format": {"win": "table", "lose": "text", "baseline": "text"}}


def _sp_text(m):
    return f"{SP_MARK[m]} >= 1^{{2}}"


def _sp_data():
    return {"A": [_sp_text("table"), "a2"], "B": ["b1", "b2"]}


def _sp_value(key, s, winner):
    if key in SP_NUM:
        return SP_NUM[key][s]
    cv = SP_CAT[key]
    if s == "baseline":
        return cv["baseline"]
    return cv["win"] if s == winner else cv["lose"]


def _sp_doc(own=None, style=None, route="document", bands=None):
    """A document with all five modules (R .sp_doc())."""
    own = own or {}
    bands = bands or {}
    tbl = rr.rtftable(_sp_data(), **own.get("table", {}))
    hd = bands["header"] if "header" in bands else rr.rtf_header(
        {"l": _sp_text("header")}, **own.get("header", {}))
    ft = bands["footer"] if "footer" in bands else rr.rtf_footer(
        {"l": _sp_text("footer")}, **own.get("footer", {}))
    if route == "document":
        doc = rr.rtf_document(style=style)
    else:
        doc = rr.rtf_config(rr.rtf_document(), style=style)
    doc = rr.rtf_section(doc, page=1, header=hd, footer=ft)
    doc = rr.rtf_tables(doc, [tbl])
    doc = rr.rtf_titles(doc, _sp_text("titles"), **own.get("titles", {}))
    return rr.rtf_footnotes(doc, _sp_text("footnotes"), **own.get("footnotes", {}))


def _rs(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _sp_line(txt, m):
    mark = SP_MARK[m] + " "
    line = next(ln for ln in txt.split("\n") if mark in ln)
    at = line.index(mark)
    return line, line[:at], line[at:]


def _sp_last(x, word):
    m = re.findall(r"\\" + word + r"([0-9]+)", x)
    return int(m[-1]) if m else None


def _sp_observe(txt, key, m):
    """What module m shows for key in the rendered text (R .sp_observe())."""
    line, before, after = _sp_line(txt, m)
    if key == "font_size_half_points":
        fs = _sp_last(before, "fs")
        if fs is None:
            fs = _sp_last(re.search(r"\\widowctrl\\fs[0-9]+", txt).group(0), "fs")
        return fs
    if key == "cell_padding_left_twips":
        return _sp_last(before, "li")
    if key == "row_height_twips":
        return _sp_last(before, "trrh")
    if key == "markup":
        rel = "\\u8805?" in after
        scr = "{\\super 2}" in after
        return ["none", "script", "relational", "all"][scr + 2 * rel]
    if key == "title_format":
        return "table" if line.startswith("\\trowd") else "text"
    if key == "border":
        t = "\\clbrdrt" in before
        b = "\\clbrdrb" in before
        return ["none", "top", "bottom", "both"][t + 2 * b]
    if key == "color":
        cf = _sp_last(before, "cf")
        if cf is None:
            return "none"
        tbl = re.search(r"\{\\colortbl;[^}]*\}", txt).group(0)
        ent = re.sub(r"^\{\\colortbl;", "", tbl).split(";")
        rgb = [int(v) for v in re.findall(r"[0-9]+", ent[cf - 1])]
        return "#{:02X}{:02X}{:02X}".format(*rgb)
    raise AssertionError(key)


def _sp_run(key, module, sources, route="document"):
    """Build, render and read one case: `sources` set, the first the winner."""
    winner = sources[0] if sources else "baseline"

    def v(s):
        return _sp_value(key, s, winner)

    rr.rtfreporter_reset_defaults()
    if "option" in sources:
        rr.rtfreporter_options(**{key: v("option")})
    own, sty = {}, {}
    if "arg" in sources:
        own[module] = {key: v("arg")}
    if "section" in sources:
        sty[module] = {key: v("section")}
    if "shared" in sources:
        sty[key] = v("shared")
    style = rr.rtf_style(**sty) if sty else None
    got = _sp_observe(_rs(_sp_doc(own, style, route=route)), key, module)
    rr.rtfreporter_reset_defaults()
    return got, _sp_value(key, winner, winner)


def _sp_rows(src):
    """None, each alone, every adjacent pair, all (R .sp_rows())."""
    return ([[]] + [[s] for s in src] + [src[i:i + 2] for i in range(len(src) - 1)]
            + [list(src)])


def _sp_cases_a():
    return [(key, m, rows)
            for key in SP_MODULES
            for m in SP_MODULES[key]
            for rows in _sp_rows(SP_KEY_SOURCES[key])]


# R: FT-DC248 [FR-DC311 FR-DC315]
def test_decision_table_argument_section_shared_option_baseline():
    cases = _sp_cases_a()
    assert len(cases) == 122
    for key, m, src in cases:
        got, want = _sp_run(key, m, src)
        assert got == want, f"{key} / {m} / set {{{' '.join(src)}}}"


# R: FT-DC249 [FR-DC315 FR-DC318]
def test_pairwise_key_module_two_sources_route_the_higher_wins():
    pairs = [" ".join(p) for p in itertools.combinations(SP_SOURCES, 2)]
    cand = []
    for k in ["font_size_half_points", "cell_padding_left_twips", "markup"]:
        # R's expand.grid(): module fastest, then pair, then route
        for route in ["document", "config"]:
            for pair in pairs:
                for m in SP_MODULES[k]:
                    cand.append({"key": k, "module": m, "pair": pair, "route": route})
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < len(cand) / 3
    for r in rows:
        got, want = _sp_run(r["key"], r["module"], r["pair"].split(" "), route=r["route"])
        assert got == want, f"{r}"


# R: FT-DC250 [FR-DC318 FR-DC337]
def test_rtf_config_style_merges_key_by_key_a_section_beats_a_later_shared_key():
    st = rr.rtf_style
    cases = [
        (st(font_size_half_points=26), [st(font_size_half_points=20)], 20, 0),
        (st(table={"font_size_half_points": 28}),
         [st(table={"font_size_half_points": 21})], 21, 0),
        (st(table={"font_size_half_points": 28}), [st(font_size_half_points=20)], 28, 0),
        (st(font_size_half_points=26), [st(table={"font_size_half_points": 21})], 21, 0),
        (st(font_size_half_points=26, table={"font_size_half_points": 28}),
         [st(cell_padding_left_twips=40)], 28, 40),
        (st(font_size_half_points=26), [None], 26, 0),
        (st(font_size_half_points=26),
         [st(font_size_half_points=20), st(font_size_half_points=24)], 24, 0),
    ]
    for i, (dst, cfg, fs, li) in enumerate(cases, 1):
        doc = rr.rtf_document(style=dst)
        for s in cfg:
            doc = rr.rtf_config(doc, style=s)
        doc = rr.rtf_tables(doc, [rr.rtftable(_sp_data())])
        txt = _rs(doc)
        assert _sp_observe(txt, "font_size_half_points", "table") == fs, f"case {i} size"
        assert _sp_observe(txt, "cell_padding_left_twips", "table") == li, f"case {i} padding"


# R: FT-DC251 [FR-DC315 FR-DC316 FR-DC336]
def test_a_size_set_without_a_height_keeps_the_height_its_size_implies():
    sz = {"arg": 30, "section": 28, "shared": 26}
    hv = {"arg": 410, "section": 420, "shared": 430, "option": 450}

    def run(m, size_src, h_src):
        rr.rtfreporter_reset_defaults()
        if h_src == "option":
            rr.rtfreporter_options(row_height_twips=hv["option"])
        own, sec, sh = {}, {}, {}
        for src, d in (("arg", own), ("section", sec), ("shared", sh)):
            if size_src == src:
                d["font_size_half_points"] = sz[src]
            if h_src == src:
                d["row_height_twips"] = hv[src]
        sty = dict(sh)
        if sec:
            sty[m] = sec
        style = rr.rtf_style(**sty) if sty else None
        out = _sp_observe(_rs(_sp_doc({m: own}, style)), "row_height_twips", m)
        rr.rtfreporter_reset_defaults()
        return out

    for m in ("table", "header"):
        for s in ("arg", "section", "shared", "none"):
            implied = run(m, s, "none")
            for h in [*hv, "none"]:
                if h == "arg":
                    want = hv["arg"]
                elif h == "none":
                    want = implied
                elif s in ("arg", "section") and not (s == "section" and h == "section"):
                    want = implied
                else:
                    want = hv[h]
                assert run(m, s, h) == want, f"{m} / size from {s} / height from {h}"
        assert run(m, "arg", "none") != run(m, "none", "none")


# R: FT-DC252 [FR-DC313 FR-DC314 FR-DC316 FR-DC326] (completes
# tests/test_rtf_style.py::test_a_band_border_left_at_its_default_is_the_sections)
def test_a_bands_default_border_counts_as_unset_a_border_passed_is_its_own():
    b = rr.rtf_border(bottom=True)
    tp = rr.rtf_border(top=True)

    def hdr(**kw):
        return rr.rtf_header({"l": _sp_text("header")}, **kw)

    def ftr(**kw):
        return rr.rtf_footer({"l": _sp_text("footer")}, **kw)

    # the rows test_rtf_style.py does not check: an own top border, a bare
    # named vector, no section border, and the footnotes
    cases = [
        ("header", {"header": hdr(border=tp)}, {}, {"header": {"border": b}}, "top"),
        ("header", {"header": {"l": _sp_text("header")}}, {}, {"header": {"border": b}},
         "bottom"),
        ("header", {"header": hdr()}, {}, {}, "none"),
        ("footer", {"footer": ftr(border=tp)}, {}, {"footer": {"border": b}}, "top"),
        ("footer", {"footer": ftr()}, {}, {}, "top"),
        ("footnotes", {}, {}, {"footnotes": {"border": b}}, "bottom"),
        ("footnotes", {}, {"footnotes": {"border": tp}}, {"footnotes": {"border": b}}, "top"),
    ]
    for i, (m, bands, own, sty, want) in enumerate(cases, 1):
        style = rr.rtf_style(**sty) if sty else None
        txt = _rs(_sp_doc(own, style, bands=bands))
        assert _sp_observe(txt, "border", m) == want, f"case {i} ({m})"


# R: FT-DC253 [FR-DC312 FR-DC313 FR-DC314 FR-DC335]
def test_a_section_key_reaches_its_own_module_only():
    for key in ("font_size_half_points", "cell_padding_left_twips", "markup"):
        base = _sp_value(key, "baseline", "section")
        val = _sp_value(key, "section", "section")
        for s in SP_MODULES[key]:
            txt = _rs(_sp_doc(style=rr.rtf_style(**{s: {key: val}})))
            for m in SP_MODULES[key]:
                want = val if m == s else base
                assert _sp_observe(txt, key, m) == want, f"{key}: section {s}, module {m}"


# R: FT-DC254 [FR-DC310 FR-DC314 FR-DC315] (completes
# tests/test_xcheck_vs_r.py::test_matches_r_byte_for_byte[style_band_color])
def test_the_colour_reaches_the_header_and_footer_only():
    grey, red, blue = "#7F7F7F", "#C00000", "#0000FF"
    none3 = {"table": "none", "titles": "none", "footnotes": "none"}
    cases = [
        (rr.rtf_style(color=grey.lower()), {}, {**none3, "header": grey, "footer": grey}),
        (rr.rtf_style(color=grey, header={"color": red}), {},
         {**none3, "header": red, "footer": grey}),
        (rr.rtf_style(color=grey, header={"color": red}),
         {"header": rr.rtf_header({"l": _sp_text("header")}, color=blue)},
         {**none3, "header": blue, "footer": grey}),
        (rr.rtf_style(footer={"color": red}), {}, {**none3, "header": "none", "footer": red}),
        (None, {}, {**none3, "header": "none", "footer": "none"}),
    ]
    for i, (style, bands, want) in enumerate(cases, 1):
        txt = _rs(_sp_doc(style=style, bands=bands))
        got = {m: _sp_observe(txt, "color", m) for m in SP_MARK}
        assert got == want, f"colour case {i}"
