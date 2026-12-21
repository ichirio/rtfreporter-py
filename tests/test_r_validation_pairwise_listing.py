"""R tests/testthat/test-validation-pairwise-listing.R, ported (P5d batch d).

The listing builders -- listing_spec() / listing_col() / build_listing() /
listing_wrap() / listing_wrap_code() / listing_code() with
fit_listing_widths() -- pairwise, checked on the body, the fitted spec, the
RTF written and the code written out; and a decision table of the key column.
A built listing is a Frame (R's attr(b, "rtf_listing") is ``b.listing``); a
variable label is the pandas frame's ``attrs["labels"]``; listing_code() and
listing_wrap_code() write Python source, run back with exec(); a blanked
repeat is "" here (R's NA), both written as an empty cell.
"""

import itertools
import math
import re

import pandas as pd

import rtfreporter as rr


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


VL_PAGE = {
    "letter_land": {"page": {"paper_size": "letter", "orientation": "landscape"},
                    "paper": (15840, 12240), "land": True, "w": 13680},
    "a4_port": {"page": {"paper_size": "A4", "orientation": "portrait"},
                "paper": (11905, 16838), "land": False, "w": 9745},
    "letter_1in": {"page": {"paper_size": "letter", "orientation": "portrait",
                            "margin_left_in": 1, "margin_right_in": 1},
                   "paper": (12240, 15840), "land": False, "w": 9360},
}
VL_FONT = {"courier18": {"font": "Courier New", "size": 18},
           "courier16": {"font": "Courier New", "size": 16},
           "arial18": {"font": "Arial", "size": 18}}


def _vl_data(kind):
    term2 = {"ascii": "UPPER RESPIRATORY TRACT INFECTION",
             "long": "IMMUNOHISTOCHEMISTRYREACTION",
             "nonascii": "頭痛 (ずつう) café"}[kind]
    d = pd.DataFrame({"ID": ["S-01", "S-01", "S-02"],
                      "TERM": ["HEADACHE", term2, "RASH"],
                      "LOC": ["FRONTAL", None, "LEFT ARM"],
                      "AGE": ["34", "34", "51"],
                      "SEX": ["F", "F", "男" if kind == "nonascii" else "M"]})
    d.attrs["labels"] = {"TERM": "Reported Term"}
    return d


def _vl_wrap_fn(kind):
    """The wrap rule of a case."""
    if kind == "default":
        return None
    if kind == "listing_wrap":
        return rr.listing_wrap
    if kind == "code":
        env: dict = {}
        exec(rr.listing_wrap_code("vl_wrap"), env)
        return env["vl_wrap"]
    return lambda text, width, sep, layout: [
        s.upper() for s in rr.listing_wrap(text, width, sep, layout)]


def _vl_lines(text, width, sep, layout, wrap):
    """The oracle of a cell's lines."""
    out = rr.listing_wrap(text, width, sep, layout)
    return [s.upper() for s in out] if wrap == "custom" else out


def _vl_join(v, sep):
    v = [str(x).strip() for x in v if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return sep.join(x for x in v if x)


def _vl_spec(cs, d):
    w = {"fixed": [8, 14, 6], "mixed": [8, None, None]}.get(cs["widths"], [None] * 3)
    cols = [
        rr.listing_col("ID", width=w[0], collapse_repeats=cs["key"] == "TRUE"),
        rr.listing_col(["TERM", "LOC"], width=w[1]),
        rr.listing_col(["AGE", "SEX"], width=w[2],
                       align="right" if cs["align"] == "column" else None)]
    spec = rr.listing_spec(cols, sep=cs["sep"], layout=cs["layout"],
                           align="center" if cs["align"] == "center" else None,
                           spacer=cs["spacer"] != "off",
                           spacer_rel_width=0.5 if cs["spacer"] == "half" else None,
                           wrap=_vl_wrap_fn(cs["wrap"]))
    if cs["widths"] in ("fit", "mixed", "min"):
        pg, ft = VL_PAGE[cs["page"]], VL_FONT[cs["font"]]
        spec = rr.fit_listing_widths(d, spec, page=rr.rtf_page(**pg["page"]),
                                     font=ft["font"], font_size_half_points=ft["size"],
                                     min_width=12 if cs["widths"] == "min" else 6)
    return spec


def _vl_rows(txt):
    """The \\cellx, \\q and text of every row of an RTF table, one dict per row."""
    out = []
    for r in re.findall(r"\\trowd.*?\\row", txt, flags=re.S):
        cx = [int(v) for v in re.findall(r"(?<=\\cellx)[0-9]+", r)]
        body = re.sub(r"^.*?\\cellx[0-9]+(?!.*\\cellx)", "", r, count=1, flags=re.S)
        cells = body.split("\\cell")
        cells = cells[:max(len(cells) - 1, 0)]
        q = []
        for c in cells:
            m = re.search(r"\\q([lcr])", c)
            q.append(m.group(1) if m else c)
        text = [re.sub(r"^.*?\\ri0(\\f[0-9]+)? ?", "", c, count=1, flags=re.S).strip()
                for c in cells]
        out.append({"cellx": cx, "q": q, "text": text})
    return out


def _vl_design():
    lv = {"widths": ["none", "fixed", "fit", "mixed", "min"],
          "wrap": ["default", "listing_wrap", "code", "custom"],
          "sep": ["/", " | ", "."],
          "layout": ["stack", "flow"],
          "key": ["FALSE", "TRUE"],
          "align": ["template", "center", "column"],
          "page": list(VL_PAGE),
          "font": list(VL_FONT),
          "data": ["ascii", "long", "nonascii"],
          "spacer": ["on", "half", "off"]}
    full = _expand_grid(**lv)
    cand = full[::97]
    every = {f"{a}|{x}|{b}|{y}" for a, b in itertools.combinations(lv, 2)
             for x in lv[a] for y in lv[b]}
    rows, need, covered = _allpairs(cand)
    return rows, need, covered, every, len(full)


def _col(frame, name):
    j = frame.column_names.index(name)
    return [r[j] for r in frame.rows]


# R: FT-LS160 [FR-LS253]
def test_pairwise_widths_wrap_sep_layout_key_align_page_font_data_gutters():
    cases, need, covered, every, n_full = _vl_design()
    assert n_full == 58320
    # every pair of levels of every two factors is in the candidates, and the
    # picked rows cover them all
    assert need == every
    assert covered == every
    assert len(cases) <= 40

    vars_ = {"ID": ["ID"], "TERM": ["TERM", "LOC"], "AGE": ["AGE", "SEX"]}
    for r, cs in enumerate(cases, 1):
        lab = f"case {r} ({cs})"
        d = _vl_data(cs["data"])
        pg, ft = VL_PAGE[cs["page"]], VL_FONT[cs["font"]]
        spec = _vl_spec(cs, d)
        width = [cl.width for cl in spec.cols]
        sep = cs["sep"]

        # -- widths ------------------------------------------------------------
        gutter = 0 if cs["spacer"] == "off" else 2 * (0.5 if cs["spacer"] == "half" else 1)
        if cs["widths"] == "none":
            assert all(v is None for v in width), lab
        elif cs["widths"] == "fixed":
            assert width == [8, 14, 6], lab
        else:
            budget = math.floor(pg["w"] / (rr.text_width_in(
                "0", font=ft["font"], font_size_half_points=ft["size"])[0] * 1440))
            assert spec.fit["total_width"] == budget, lab
            assert sum(width) + gutter == budget, lab
            if cs["widths"] == "mixed":
                assert width[0] == 8, lab
            if cs["widths"] == "min":
                assert all(v >= 12 for v in width), lab
            assert [cl.rel_width for cl in spec.cols] == [float(v) for v in width], lab

        # -- the body ----------------------------------------------------------
        body = rr.build_listing(d, spec)
        recs = d.to_dict("records")
        lines = [[_vl_lines(_vl_join([rec[v] for v in vs], sep), width[j], sep,
                            cs["layout"], cs["wrap"]) for rec in recs]
                 for j, vs in enumerate(vars_.values())]
        nl = [max(len(lines[j][i]) for j in range(3)) + 1 for i in range(len(recs))]
        assert len(body.rows) == sum(nl), lab
        sp_on = cs["spacer"] != "off"
        assert body.column_names == (["ID"] + [".sp1"] * sp_on + ["TERM"] + [".sp2"] * sp_on
                                     + ["AGE", ".rtf_record"]), lab
        for j, nm in enumerate(vars_):
            want = []
            for i in range(len(recs)):
                L = lines[j][i]
                fill = L[0] if j == 0 and cs["key"] == "TRUE" and len(L) == 1 else ""
                want += L + [fill] * (nl[i] - len(L))
            assert _col(body, nm) == want, (lab, nm)
            # every line fits its width, and no character is lost or added
            if width[j] is not None:
                assert all(v <= width[j] for L in lines[j]
                           for v in rr.listing_disp_width(L)), (lab, "fits", j)
            for i, rec in enumerate(recs):
                src = re.sub(r"\s", "", _vl_join([rec[v] for v in vars_[nm]], sep))
                if cs["wrap"] == "custom":
                    src = src.upper()
                assert re.sub(r"\s", "", "".join(lines[j][i])) == src, (lab, "chars", j)
        assert _col(body, ".rtf_record") == [i + 1 for i in range(len(recs))
                                             for _ in range(nl[i])], lab
        if sp_on:
            assert all(v == "" for v in _col(body, ".sp1") + _col(body, ".sp2")), lab
        # the derived header, wrapped as the cells are
        hdr_src = ["ID", f"Reported Term{sep}LOC", f"AGE{sep}SEX"]
        hdr = ["\n".join(_vl_lines(hdr_src[j], width[j], sep, cs["layout"], cs["wrap"]))
               for j in range(3)]
        assert [cl.label for cl in body.listing.cols] == hdr, lab

        # -- the RTF -----------------------------------------------------------
        doc = rr.rtf_tables(
            rr.rtf_document(page=rr.rtf_page(**pg["page"]),
                            style=rr.rtf_style(font=ft["font"],
                                               font_size_half_points=ft["size"])),
            rr.as_rtftables(d, listing=spec))
        txt = doc.generate_rtfreport()
        assert f"\\paperw{pg['paper'][0]}\\paperh{pg['paper'][1]}" in txt, lab
        assert ("\\landscape" in txt) == pg["land"], lab
        assert f"{ft['font']};}}" in txt, lab
        assert f"\\fs{ft['size']}" in txt, lab
        rows = _vl_rows(txt)
        hdr_row = rows[0]
        rel = [float(width[j]) if width[j] is not None
               else float(max(rr.listing_disp_width(hdr[j].split("\n")))) for j in range(3)]
        spw = 0.5 if cs["spacer"] == "half" else 1.0
        if sp_on:
            rel = [rel[0], spw, rel[1], spw, rel[2]]
        assert len(hdr_row["cellx"]) == len(rel), lab
        assert hdr_row["cellx"][-1] == pg["w"], lab
        cum = list(itertools.accumulate(rel))
        assert all(abs(c - s / sum(rel) * pg["w"]) <= 2
                   for c, s in zip(hdr_row["cellx"], cum, strict=True)), lab
        al = "c" if cs["align"] == "center" else "l"
        want_q = [al, al, "r" if cs["align"] == "column" else al]
        if sp_on:
            want_q = [want_q[0], al, want_q[1], al, want_q[2]]
        data_rows = [x for x in rows if len(x["cellx"]) == len(rel)][1:]
        assert {tuple(x["q"]) for x in data_rows} == {tuple(want_q)}, lab
        ids = [x["text"][0] for x in data_rows]
        assert ids.count("S-01") == (1 if cs["key"] == "TRUE" else 2), lab
        assert ids.count("S-02") == 1, lab
        if cs["data"] == "nonascii":
            assert "\\u-26579?" in txt, lab               # U+982D
            e_cp = ord("É" if cs["wrap"] == "custom" else "é")
            assert f"\\u{e_cp}?" in txt, lab

        # -- the code written out ------------------------------------------------
        code = rr.listing_code(spec, name="back")
        assert any(ln.startswith("# NOTE: this listing uses a custom `wrap`")
                   for ln in code.split("\n")) == (cs["wrap"] != "default"), lab
        env: dict = {"listing_spec": rr.listing_spec, "listing_col": rr.listing_col}
        exec(code, env)
        back = env["back"]
        keys = ("vars", "width", "sep", "layout", "name", "rel_width", "align",
                "collapse_repeats", "label")
        for j, cl in enumerate(spec.cols):
            for k in keys:
                assert getattr(back.cols[j], k) == getattr(cl, k), (lab, "code", j, k)
        for k in ("sep", "spacer", "spacer_rel_width", "align", "layout", "record_col"):
            assert getattr(back, k) == getattr(spec, k), (lab, "code", k)


# R: FT-LS161 [FR-LS156 FR-LS157]
def test_decision_table_key_column_record_lines_blank_row_page():
    dt = [  # key, key_lines, blank, other, want
        (False, 1, True, 1, ["K-1", ""]),
        (True, 1, True, 1, ["K-1", "K-1"]),
        (True, 1, False, 1, ["K-1"]),
        (True, 1, False, 2, ["K-1", "K-1"]),
        (True, 2, True, 1, ["K-1 LONG", "VALUE", ""]),
        (False, 2, False, 2, ["K-1 LONG", "VALUE"]),
    ]
    for r, (key, key_lines, blank, other, want) in enumerate(dt, 1):
        d = {"K": ["K-1" if key_lines == 1 else "K-1 LONG VALUE"],
             "V": ["AB" if other == 1 else "AB CD"]}
        spec = rr.listing_spec([rr.listing_col("K", width=9, collapse_repeats=key),
                                rr.listing_col("V", width=3)], blank_row=blank, spacer=False)
        assert _col(rr.build_listing(d, spec), "K") == want, f"row {r}"

    # rendered: a run of three records of one key, two to a page -- the value
    # once per run on a page, and again at the top of the next page
    d = {"K": ["K-1", "K-1", "K-1", "K-2"], "V": ["a", "b", "c", "d"]}
    for key in (True, False):
        spec = rr.listing_spec([rr.listing_col("K", width=5, collapse_repeats=key),
                                rr.listing_col("V", width=3)], spacer=False,
                               blank_row_first=False)
        pages = rr.as_rtftables(d, listing=spec, max_rows=4)
        assert len(pages) == 2
        ks = [[row[p.column_names.index("K")] for row in p.rows] for p in pages]
        if key:
            # (a blanked repeat is None, R's NA: written as an empty cell)
            assert ks[0] == ["K-1", None, None, None]
            assert ks[1] == ["K-1", None, "K-2", None]
        else:
            assert ks[0] == ["K-1", "", "K-1", ""]
            assert ks[1] == ["K-1", "", "K-2", ""]
