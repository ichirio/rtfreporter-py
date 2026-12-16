"""R tests/testthat/test-validation-pairwise-table-style.R, ported (P5d batch d).

rtftable(): how its styling arguments act together (border x header rows x
stub x widths x padding x height x alignment x blank rows), the frame
against the header, where a style value comes from, blank rows in a frame,
"none" and the group underline, and the style verbs.  Positions are 0-based
here (R's cols = 2 is cols=1, row = 1 is row=0); R's blank_rows 0 / k / -1
are BEFORE_FIRST / k - 1 / AFTER_LAST.
"""

import itertools
import re
import warnings

import pytest

import rtfreporter as rr
from rtfreporter import AFTER_LAST, BEFORE_FIRST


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


def _expand_grid(**axes) -> list[dict]:
    """R's expand.grid(): the first axis varies fastest."""
    names = list(axes)
    out = []
    for combo in itertools.product(*[axes[n] for n in reversed(names)]):
        out.append(dict(zip(reversed(names), combo, strict=False)))
    return [{n: r[n] for n in names} for r in out]


def _ts_pairs(levels, ok_pair):
    """Every pair of levels of two factors that the constraint allows."""
    out = set()
    for a, b in itertools.combinations(levels, 2):
        for va in levels[a]:
            for vb in levels[b]:
                if ok_pair((a, b), va, vb):
                    out.add(f"{a}|{va}|{b}|{vb}")
    return out


def _ts_data():
    return {"Param": ["Age", "Sex", "Wt"], "A": ["1.0", "2.0", "3.0"], "B": ["4", "5", "6"]}


def _ts_split_data():
    return {"Param": ["Age", "Sex", "Wt"], "A": ["1.25", "NE", "3.0"], "B": ["4", "5", "6"]}


def _ts_body(tbl, style=None):
    """The table's rows as written: the RTF from the first \\trowd on."""
    doc = rr.rtf_section(rr.rtf_document(style=style), page=1, header=None, footer=None)
    txt = rr.generate_rtfreport(rr.rtf_tables(doc, [tbl])).replace("\r\n", "\n")
    return txt[txt.index("\\trowd"):]


_CD = r"(?:\\(?:cl|brdr)[a-z]+[0-9]*)*\\cellx[0-9]+"


def _split_row(r):
    m = re.match(r"^(.*\\cellx[0-9]+)", r, re.S)
    d = m.group(1)
    cd = re.findall(_CD, d)
    ct = re.split(r"\\cell(?![a-z])", r[len(d):])[:len(cd)]
    return cd, ct


def _rows_of(body):
    rows = re.split(r"\\row(?![a-z])", body)
    return [r.replace("\n", "") for r in rows if "\\trowd" in r]


def _num(x, rx):
    m = re.search(rx + r"([0-9]+)", x)
    return int(m.group(1)) if m else 0


def _ts_text(ct):
    return re.sub(r"\\[a-z]+-?[0-9]* ?|[{}]", "", ct).strip()


def _ts_rows(body):
    """Per row its \\trrh and, per cell, \\cellx, the four borders,
    \\clvertal, top / bottom padding, \\q, \\li, \\ri and the text (R .ts_rows())."""
    out = []
    for r in _rows_of(body):
        cd, ct = _split_row(r)
        d = re.match(r"^(.*\\cellx[0-9]+)", r, re.S).group(1)

        def side(s, cd=cd):
            return [bool(re.search(r"\\clbrdr" + s + r"\\brdr(?!nil|none)", c)) for c in cd]

        def va(c):
            m = re.findall(r"\\clvertal([tcb])", c)
            return m[-1] if m else c

        out.append({
            "trrh": int(re.findall(r"\\trrh(-?[0-9]+)", d)[-1]),
            "cellx": [int(re.search(r"\\cellx([0-9]+)$", c).group(1)) for c in cd],
            "t": side("t"), "b": side("b"), "l": side("l"), "r": side("r"),
            "va": [va(c) for c in cd],
            "padt": [_num(c, r"\\clpadl") for c in cd],
            "padb": [_num(c, r"\\clpadb") for c in cd],
            "q": [m.group(1) if (m := re.search(r"\\q([lrcj])", c)) else "" for c in ct],
            "li": [_num(c, r"\\li") for c in ct],
            "ri": [_num(c, r"\\ri") for c in ct],
            "text": [_ts_text(c) for c in ct],
        })
    return out


def _ts_render(tbl, style=None):
    return _ts_rows(_ts_body(tbl, style))


def _ts_raw(tbl):
    out = []
    for r in _rows_of(_ts_body(tbl)):
        cd, ct = _split_row(r)
        out.append({"def": cd, "ct": ct,
                    "cellx": [int(re.search(r"\\cellx([0-9]+)$", c).group(1)) for c in cd]})
    return out


def _ts_side1(d, s):
    m = re.search(r"\\clbrdr" + s + r"\\brdr([a-z]+)", d)
    return m.group(1) if m else ""


def _ts_side(defs, s):
    return [_ts_side1(d, s) for d in defs]


def _ts_q(ct):
    m = re.match(r"^\\q([lrcj])", ct)
    return m.group(1) if m else ct


def _bd():
    return {"tfl": "tfl", "none": "none", "box": rr.rtf_border(all=True),
            "grid": rr.rtf_border(all=True, inside_h=True, inside_v=True)}


TS_HEADER = {"names": None, "two": [["a", "b", "c"], ["P", "A", "B"]],
             "span": [[{"from": 1, "to": 2, "label": "Trt"}], ["P", "A", "B"]]}


def _ts_args(cs):
    a = {"border": _bd()[cs["border"]], "col_header": TS_HEADER[cs["header"]]}
    if cs["stub"] == "none":
        a["row_title"] = []
    if cs["widths"] == "rel":
        a["col_rel_width"] = [2, 1, 1]
    elif cs["widths"] == "twips":
        a["column_widths_twips"] = [3000, 1500, 1500]
    elif cs["widths"] == "pct":
        a["table_width_pct"] = 50
    if cs["pad"] in ("lr", "all"):
        a["cell_padding_left_twips"] = 40
        a["cell_padding_right_twips"] = 30
    if cs["pad"] in ("tb", "all"):
        a["cell_padding_top_twips"] = 20
        a["cell_padding_bottom_twips"] = 10
    if cs["height"] != "default":
        a["row_height_twips"] = 300
        a["row_height_exact"] = cs["height"] == "exact"
    if cs["halign"] == "data":
        a["col_spec"] = [{"col": 1, "align": "right"}]
    if cs["halign"] == "header":
        a["col_header_align"] = "left"
    a["cell_valign"] = cs["valign"]
    a["blank_rows"] = {"none": None, "inside": [0], "ends": [BEFORE_FIRST, AFTER_LAST]}[cs["blank"]]
    return a


def _ts_check(cs, W):
    rows = _ts_render(rr.rtftable(_ts_data(), **_ts_args(cs)))
    bad = []
    data_txt = [["Age", "1.0", "4"], ["Sex", "2.0", "5"], ["Wt", "3.0", "6"]]
    hdr_txt = {"names": [["Param", "A", "B"]], "two": [["a", "b", "c"], ["P", "A", "B"]],
               "span": [["", "Trt"], ["P", "A", "B"]]}[cs["header"]]
    blank = [["", "", ""] if cs["border"] == "grid" else [""]]
    seq_txt = (hdr_txt + (blank if cs["blank"] == "ends" else []) + data_txt[:1]
               + (blank if cs["blank"] == "inside" else []) + data_txt[1:]
               + (blank if cs["blank"] == "ends" else []))
    if [r["text"] for r in rows] != seq_txt:
        return ["rows"]
    nh = len(hdr_txt)
    kind = ["blank" if all(not x for x in t) else ("header" if i < nh else "data")
            for i, t in enumerate(seq_txt)]
    if cs["header"] == "span":
        kind[0] = "span"
    first, last = 0, len(rows) - 1
    framed = cs["border"] in ("box", "grid")
    cx = None
    if cs["widths"] == "rel":
        w = [round(W * f / 4) for f in (2, 1, 1)]
        w[2] = W - w[0] - w[1]
        cx = list(itertools.accumulate(w))
    elif cs["widths"] == "twips":
        cx = [3000, 4500, 6000]
    full = rows[next(i for i, k in enumerate(kind) if k in ("header", "data"))]["cellx"]
    if cx is None:
        end = round(W * 0.5) if cs["widths"] == "pct" else W
        if full[2] != end or any(b - a <= 0 for a, b in zip([0] + full, full, strict=False)):
            bad.append("widths")
        cx = full
    height = {"default": 230, "exact": -300, "min": 300}[cs["height"]]
    pl = 40 if cs["pad"] in ("lr", "all") else 0
    pr = 30 if cs["pad"] in ("lr", "all") else 0
    pt = 20 if cs["pad"] in ("tb", "all") else 0
    pb = 10 if cs["pad"] in ("tb", "all") else 0
    dq = ["l" if cs["stub"] == "col1" else "c", "r" if cs["halign"] == "data" else "c", "c"]
    for i, r in enumerate(rows):
        k = kind[i]

        def tag(x, i=i):
            return f"{x} row {i}"

        if r["trrh"] != height:
            bad.append(tag("trrh"))
        want_cx = ((cx if cs["border"] == "grid" else [cx[2]]) if k == "blank"
                   else [cx[0], cx[2]] if k == "span" else cx)
        if r["cellx"] != list(want_cx):
            bad.append(tag("cellx"))
        n = len(r["cellx"])
        wt, wb, wl, wr = ([False] * n for _ in range(4))
        if cs["border"] == "tfl":
            if i == first:
                wt = [True] * n
            if i == nh - 1:
                wb = [True] * n
        elif framed:
            if i == first:
                wt = [True] * n
            if i == last or cs["border"] == "grid":
                wb = [True] * n
            wl[0] = True
            wr[n - 1] = True
            if cs["border"] == "grid":
                wl = [True] * n
                wr = [True] * n
        if k == "span" and cs["border"] != "none":
            wb[1] = True
        if [r["t"], r["b"], r["l"], r["r"]] != [wt, wb, wl, wr]:
            bad.append(tag("borders"))
        if k == "blank":
            if any(r["padt"]) or any(r["padb"]):
                bad.append(tag("blank pad"))
            continue
        if any(v != cs["valign"][0] for v in r["va"]):
            bad.append(tag("valign"))
        if any(v != pt for v in r["padt"]) or any(v != pb for v in r["padb"]):
            bad.append(tag("pad tb"))
        if any(v != pl for v in r["li"]) or any(v != pr for v in r["ri"]):
            bad.append(tag("pad lr"))
        wq = dq if k == "data" else (["l"] * 3 if cs["halign"] == "header" else dq)
        if k == "span":
            if r["q"][1] != wq[1]:
                bad.append(tag("align span"))
        elif r["q"] != wq:
            bad.append(tag("align"))
    return bad


def _W():
    return _ts_render(rr.rtftable(_ts_data()))[0]["cellx"][-1]


# R: FT-TB785 [FR-TB545 FR-TB547 FR-TB548 FR-TB552 FR-TB555 FR-TB564 FR-TB565 FR-TB566 FR-TB567 FR-TB568 FR-TB570 FR-TB457 FR-TB458 FR-IX338 FR-IX339 FR-TB614 FR-TB615 FR-TB616]
def test_pairwise_border_header_stub_widths_padding_height_alignment_valign_blank_rows():
    levels = {"border": ["tfl", "none", "box", "grid"], "header": ["names", "two", "span"],
              "stub": ["col1", "none"], "widths": ["default", "rel", "twips", "pct"],
              "pad": ["none", "lr", "tb", "all"], "height": ["default", "exact", "min"],
              "halign": ["default", "data", "header"], "valign": ["bottom", "top", "center"],
              "blank": ["none", "inside", "ends"]}
    cand = _expand_grid(**levels)
    assert len(cand) == 31104
    cand = cand[::89]
    rows, need, covered = _allpairs(cand)
    assert need == _ts_pairs(levels, lambda p, a, b: True)
    assert covered == need
    assert len(rows) < 30
    W = _W()
    for cs in rows:
        assert _ts_check(cs, W) == [], " / ".join(cs.values())


# R: FT-TB786 [FR-IX338 FR-TB566 FR-TB614]
def test_the_frames_top_edge_and_the_inside_h_seam_against_the_header():
    df = _ts_data()
    two = [["a", "b", "c"], ["P", "A", "B"]]

    def bits(border, col_header):
        rows = _ts_render(rr.rtftable(df, border=border, col_header=col_header))
        return [("T" if all(r["t"]) else "t" if any(r["t"]) else "-")
                + ("B" if all(r["b"]) else "b" if any(r["b"]) else "-") for r in rows]

    box = rr.rtf_border(all=True)
    grid = rr.rtf_border(all=True, inside_h=True, inside_v=True)
    dt = [(box, None, ["T-", "--", "--", "-B"]),
          (box, [], ["T-", "--", "-B"]),
          (grid, None, ["TB", "-B", "-B", "-B"]),
          (grid, [], ["TB", "-B", "-B"]),
          (box, two, ["T-", "--", "--", "--", "-B"]),
          ("tfl", None, ["TB", "--", "--", "--"]),
          ("tfl", [], ["--", "--", "--"])]
    for k, (b, h, want) in enumerate(dt, 1):
        assert bits(b, h) == want, f"row {k}"


# R: FT-TB787 [FR-TB569 FR-TB570 FR-IX395 FR-IX335 FR-TB448 FR-TB450 FR-TB455 FR-DC315]
def test_the_argument_table_style_rtf_style_table_rtf_style_the_option():
    df = _ts_data()
    val_h = {"A": 410, "T": 420, "S": 430, "H": 440, "O": 450}
    val_p = {"A": 55, "T": 66, "S": 77, "H": 88, "O": 99}
    read = {"row_height_twips": lambda r: r["trrh"],
            "cell_padding_right_twips": lambda r: r["ri"][1],
            "cell_padding_top_twips": lambda r: r["padt"][1],
            "cell_padding_bottom_twips": lambda r: r["padb"][1]}
    sets = [("T", "T"), ("A T", "A"), ("T S", "T"), ("T H", "T"), ("T O", "T"),
            ("S H O", "S"), ("A T S H O", "A")]
    for key, rd in read.items():
        v = val_h if key == "row_height_twips" else val_p
        for s, win in sets:
            src = s.split(" ")
            ts = rr.rtf_table_style(**{key: v["T"]}) if "T" in src else None
            args = {key: v["A"]} if "A" in src else {}
            st_args = {}
            if "H" in src:
                st_args[key] = v["H"]
            if "S" in src:
                st_args["table"] = {key: v["S"]}
            st = rr.rtf_style(**st_args) if st_args else None
            rr.rtfreporter_reset_defaults()
            if "O" in src:
                rr.rtfreporter_options(**{key: v["O"]})
            rows = _ts_render(rr.rtftable(df, style=ts, **args), style=st)
            rr.rtfreporter_reset_defaults()
            assert rd(rows[1]) == v[win], f"{key}, set {s}"

    def q(**kw):
        rows = _ts_render(rr.rtftable(df, **kw))
        return {"header": rows[0]["q"][1], "data": rows[1]["q"][1]}

    ts = rr.rtf_table_style
    assert q(style=ts(header_align="right")) == {"header": "r", "data": "c"}
    assert q(style=ts(header_align="right"), col_header_align="left") == \
        {"header": "l", "data": "c"}
    assert q(style=ts(align="right")) == {"header": "r", "data": "r"}
    assert q(style=ts(align="right", header_align="left")) == {"header": "l", "data": "r"}

    def last_b(**kw):
        return [any(r["b"]) for r in _ts_render(rr.rtftable(df, **kw))]

    t = ts(border_last_row=rr.rtf_border(bottom=True))
    assert last_b(style=t) == [False, False, False, True]
    assert last_b(style=t, border="none") == [False, False, False, False]
    assert last_b(style=t, border=rr.rtf_border(all=True)) == [False, False, False, True]


def _ts_code(r):
    """A row coded "<top><bottom><left><right><inside v><cells>"."""
    n = len(r["def"])

    def hv(s):
        return [bool(x) for x in _ts_side(r["def"], s)]

    def tb(x, up):
        return up if all(x) else up.lower() if any(x) else "-"

    lft, rgt = hv("l"), hv("r")
    inner = n > 1 and (any(lft[1:]) or any(rgt[:-1]))
    return (tb(hv("t"), "T") + tb(hv("b"), "B") + ("L" if lft[0] else "-")
            + ("R" if rgt[n - 1] else "-") + ("v" if inner else "-") + str(n))


# R: FT-TB973 [FR-TB615 FR-TB567 FR-IX338 FR-TB566]
def test_a_blank_row_against_the_frame():
    df = _ts_data()
    box = rr.rtf_border(all=True)
    grid = rr.rtf_border(all=True, inside_h=True, inside_v=True)
    b = rr.rtf_border

    def code(tbl):
        return [_ts_code(r) for r in _ts_raw(tbl)]

    def t1(border, blank, col_header=None):
        return rr.rtftable(df, border=border, blank_rows=blank, col_header=col_header)

    dt = [
        (t1(box, [0, AFTER_LAST]), ["T-LR-3", "--LR-3", "--LR-1", "--LR-3", "--LR-3", "-BLR-1"]),
        (t1(grid, [0, AFTER_LAST]), ["TBLRv3", "-BLRv3", "-BLRv3", "-BLRv3", "-BLRv3",
                                     "-BLRv3"]),
        (t1(box, [BEFORE_FIRST, AFTER_LAST], []),
         ["T-LR-1", "--LR-3", "--LR-3", "--LR-3", "-BLR-1"]),
        (t1(grid, [BEFORE_FIRST], []), ["TBLRv3", "-BLRv3", "-BLRv3", "-BLRv3"]),
        (t1(b(all=True, inside_h=True), [1]),
         ["TBLR-3", "-BLR-3", "-BLR-3", "-BLR-1", "-BLR-3"]),
        (rr.style_zone(t1(box, [AFTER_LAST]), last_row=b(bottom="none")),
         ["T-LR-3", "--LR-3", "--LR-3", "--LR-3", "--LR-1"]),
        (rr.style_zone(t1(box, [AFTER_LAST]), last_row=b(bottom="double")),
         ["T-LR-3", "--LR-3", "--LR-3", "-BLR-3", "--LR-1"]),
        (t1("tfl", [BEFORE_FIRST, 0, AFTER_LAST]),
         ["TB---3", "-----1", "-----3", "-----1", "-----3", "-----3", "-----1"]),
        (t1("none", [0]), ["-----3", "-----3", "-----1", "-----3", "-----3"]),
        (rr.style_zone(t1("tfl", [0]), body=b(left=True, right=True, inside_v="none")),
         ["TB---3", "--LR-3", "--LR-1", "--LR-3", "--LR-3"]),
    ]
    for k, (tbl, want) in enumerate(dt, 1):
        assert code(tbl) == want, f"row {k}"
    dbl = _ts_raw(t1(b(all="double"), [AFTER_LAST]))
    assert _ts_side1(dbl[-1]["def"][0], "b") == "db"
    raw = _ts_raw(t1(box, [0], []))
    assert raw[1]["cellx"] == [raw[0]["cellx"][2]]
    assert not any("clpad" in d for d in raw[1]["def"])


# R: FT-TB974 [FR-TB616 FR-TB458 FR-IX341 FR-TB566]
def test_the_group_underline_under_a_spanning_cell_against_the_border():
    df = _ts_data()
    hdr = TS_HEADER["span"]

    def t1(border):
        return rr.rtftable(df, border=border, col_header=hdr)

    def under(tbl):
        r = _ts_raw(tbl)[0]
        return {"underline": bool(_ts_side1(r["def"][1], "b")),
                "any": "\\clbrdr" in _ts_body(tbl)}

    b = rr.rtf_border
    dt = [
        (t1("none"), False, False),
        (t1("tfl"), True, True),
        (t1(b(all=True)), True, True),
        (t1(rr.rtf_table_style_tfl()), True, True),
        (rr.style_zone(t1("none"), header=b(top=True)), True, True),
        (rr.style_header(t1("none"), row=0, cols=1, border=b(bottom=True)), True, True),
        (rr.style_header(t1("tfl"), row=0, cols=1, border=b(bottom="none")), False, True),
    ]
    for k, (tbl, u, a) in enumerate(dt, 1):
        assert under(tbl) == {"underline": u, "any": a}, f"row {k}"


def _ts_verb(factor, level):
    b = rr.rtf_border
    v = {
        "zone hdr": lambda x: rr.style_zone(x, header=b(bottom="double")),
        "zone ih": lambda x: rr.style_zone(x, body=b(inside_h=True)),
        "zone last": lambda x: rr.style_zone(x, last_row=b(bottom="thick")),
        "header align": lambda x: rr.style_header(x, cols=1, align="left"),
        "header label": lambda x: rr.style_header(x, cols=1, label="Arm"),
        "header border": lambda x: rr.style_header(x, row=0, cols=1, border=b(bottom="dot")),
        "header bold": lambda x: rr.style_header(x, cols=1, bold=True),
        "cols align": lambda x: rr.style_cols(x, cols=1, align="right"),
        "cols border": lambda x: rr.style_cols(x, cols=1, border=b(bottom="dash")),
        "cols bold": lambda x: rr.style_cols(x, cols=1, bold=True),
        "cols bg": lambda x: rr.style_cols(x, cols=1, background="#FF0000"),
        "cols hbold": lambda x: rr.style_cols(x, cols=1, header_bold=True),
        "body bold": lambda x: rr.style_body(x, rows=0, cols=1, bold=True),
        "body align": lambda x: rr.style_body(x, rows=0, cols=1, align="left"),
        "body border": lambda x: rr.style_body(x, rows=0, cols=1, border=b(bottom="dot")),
        "body color": lambda x: rr.style_body(x, rows=0, cols=1, color="#0000FF"),
        "split on": lambda x: rr.set_decimal_split(x, cols=1, ratio=0.5),
    }.get(f"{factor} {level}")
    return v or (lambda x: x)


def _ts_verbs_check(cs):
    def apply_in(order):
        x = rr.rtftable(_ts_split_data())
        for f in order:
            x = _ts_verb(f, cs[f])(x)
        return x

    ords = [["zone", "header", "cols", "body", "split"],
            ["split", "body", "cols", "header", "zone"],
            ["cols", "split", "zone", "body", "header"]]
    txt = [_ts_body(apply_in(o)) for o in ords]
    bad = []
    if txt[1] != txt[0] or txt[2] != txt[0]:
        bad = ["order"]
    rows = _ts_raw(apply_in(ords[0]))
    h = rows[0]
    want_hb = ("dot" if cs["header"] == "border" else "dash" if cs["cols"] == "border"
               else "db" if cs["zone"] == "hdr" else "s")
    if _ts_side1(h["def"][1], "b") != want_hb:
        bad.append("header bottom")
    if _ts_text(h["ct"][1]) != ("Arm" if cs["header"] == "label" else "A"):
        bad.append("header label")
    if _ts_q(h["ct"][1]) != ("l" if cs["header"] == "align" else "c"):
        bad.append("header align")
    if ("\\b " in h["ct"][1]) != (cs["header"] == "bold" or cs["cols"] == "hbold"):
        bad.append("header bold")
    r1 = rows[1]
    on = cs["split"] == "on"
    ia = [1, 2] if on else [1]
    if len(r1["def"]) != (4 if on else 3):
        return bad + ["split cells"]
    want_q = (["r", "l"] if on else ["l"] if cs["body"] == "align"
              else ["r"] if cs["cols"] == "align" else ["c"])
    if [_ts_q(r1["ct"][j]) for j in ia] != want_q:
        bad.append("body align")
    if [_ts_text(r1["ct"][j]) for j in ia] != (["1", ".25"] if on else ["1.25"]):
        bad.append("body text")
    if any(("\\b " in r1["ct"][j]) != (cs["body"] == "bold" or cs["cols"] == "bold")
           for j in ia):
        bad.append("body bold")
    if any(bool(re.search(r"\\cf([02-9]|[1-9][0-9])", r1["ct"][j])) != (cs["body"] == "color")
           for j in ia):
        bad.append("body color")
    if any(("\\clcbpat" in r1["def"][j]) != (cs["cols"] == "bg") for j in ia):
        bad.append("body fill")
    want_b1 = "dot" if cs["body"] == "border" else "s" if cs["zone"] == "ih" else ""
    if any(_ts_side1(r1["def"][j], "b") != want_b1 for j in ia):
        bad.append("body bottom")
    r2 = rows[2]
    if len(r2["def"]) != 3 or _ts_q(r2["ct"][1]) != ("r" if cs["cols"] == "align" else "c"):
        bad.append("unsplit row")
    if any(s != ("th" if cs["zone"] == "last" else "") for s in _ts_side(rows[3]["def"], "b")):
        bad.append("last bottom")
    return bad


# R: FT-TB975 [FR-IX397 FR-IX330 FR-IX331 FR-TB408 FR-TB422 FR-TB430 FR-TB363]
def test_pairwise_the_style_verbs_in_any_order_on_overlapping_levels():
    levels = {"zone": ["none", "hdr", "ih", "last"],
              "header": ["none", "align", "label", "border", "bold"],
              "cols": ["none", "align", "border", "bold", "bg", "hbold"],
              "body": ["none", "bold", "align", "border", "color"],
              "split": ["none", "on"]}

    def out(h, c):
        return h == "bold" and c == "hbold"

    cand = [c for c in _expand_grid(**levels) if not out(c["header"], c["cols"])]
    rows, need, covered = _allpairs(cand)
    assert need == _ts_pairs(levels, lambda p, a, b: not (p == ("header", "cols") and out(a, b)))
    assert covered == need
    assert len(rows) < 40
    for cs in rows:
        assert _ts_verbs_check(cs) == [], " / ".join(cs.values())


# R: FT-TB976 [FR-IX398 FR-IX332 FR-TB439 FR-TB430 FR-TB408 FR-TB345]
def test_a_later_call_of_a_verb_on_the_same_target_against_an_earlier_one():
    t0 = rr.rtftable(_ts_split_data())
    b = rr.rtf_border

    def z(x, **kw):
        return rr.style_zone(x, **kw)

    def bo(x, **kw):
        return rr.style_body(x, rows=0, cols=1, **kw)

    def he(x, **kw):
        return rr.style_header(x, row=0, cols=1, **kw)

    def co(x, **kw):
        return rr.style_cols(x, cols=1, **kw)

    ds = rr.set_decimal_split
    dt = [
        (z(z(t0, header=b(top="double")), header=b(bottom="dot")),
         z(t0, header=b(top="double", bottom="dot"))),
        (z(z(t0, header=b(bottom="dot")), header=b(bottom="double")),
         z(t0, header=b(bottom="double"))),
        (z(z(t0, header=b(bottom="dot")), header=b(bottom="none")),
         z(t0, header=b(bottom="none"))),
        (z(z(t0, header=b(bottom="dot")), header=b()), z(t0, header=b(bottom="dot"))),
        (bo(bo(t0, border=b(bottom="dot")), border=b(top="double")),
         bo(t0, border=b(top="double", bottom="dot"))),
        (bo(bo(t0, border=b(bottom="dot")), border=b(bottom="none")),
         bo(t0, border=b(bottom="none"))),
        (he(he(t0, border=b(bottom="dot")), border=b(bottom="double")),
         he(t0, border=b(bottom="double"))),
        (co(co(t0, border=b(bottom="dot")), border=b(top="double")),
         co(t0, border=b(top="double", bottom="dot"))),
        (co(co(t0, align="left"), align="right"), co(t0, align="right")),
        (bo(bo(t0, align="left"), align="right"), bo(t0, align="right")),
        (he(he(t0, label="X"), label="Y"), he(t0, label="Y")),
        (co(he(t0, align="left"), header_align="right"), co(t0, header_align="right")),
        (he(co(t0, header_align="right"), align="left"), he(t0, align="left")),
        (co(co(t0, bold=True), bold=False), t0),
        (bo(bo(t0, color="#FF0000"), color="#0000FF"), bo(t0, color="#0000FF")),
        (ds(ds(t0, cols=1, ratio=0.3), cols=1, ratio=0.6), ds(t0, cols=1, ratio=0.6)),
        (ds(ds(t0, cols=1), cols=None), t0),
    ]
    for k, (got, want) in enumerate(dt, 1):
        assert _ts_body(got) == _ts_body(want), f"row {k}"
    plain = _ts_body(t0)
    same = [k for k, (got, _) in enumerate(dt, 1) if _ts_body(got) == plain]
    assert same == [6, 14, 17]


# R: FT-TB977 [FR-IX397 FR-IX331 FR-TB439 FR-TB422 FR-IX338]
def test_zones_and_levels_that_meet_on_the_same_cell():
    df = _ts_data()
    b = rr.rtf_border

    def bots(tbl):
        return [_ts_side1(r["def"][0], "b") for r in _ts_raw(tbl)[1:]]

    t0 = rr.rtftable(df)
    assert bots(rr.style_zone(t0, body=b(inside_h=True), last_row=b(bottom="thick"))) == \
        ["s", "s", "th"]
    assert bots(rr.style_zone(t0, body=b(inside_h=True), first_row=b(bottom="double"))) == \
        ["db", "s", ""]
    one = rr.style_zone(rr.rtftable({k: v[:1] for k, v in df.items()}),
                        first_row=b(bottom="double"), last_row=b(bottom="thick"))
    assert bots(one) == ["th"]
    fr = rr.style_zone(rr.rtftable(df, border=b(all=True), col_header=[]),
                       first_row=b(top="double"))
    assert _ts_side(_ts_raw(fr)[0]["def"], "t") == ["db"] * 3
    er = rr.style_body(rr.style_zone(t0, last_row=b(bottom="thick")), rows=2, cols=1,
                       border=b(bottom="none"))
    assert _ts_side(_ts_raw(er)[3]["def"], "b") == ["th", "", "th"]
    cb = _ts_raw(rr.style_cols(t0, cols=1, border=b(bottom="dot")))
    assert _ts_side(cb[0]["def"], "b") == ["s", "dot", "s"]
    assert [s for r in cb[1:] for s in _ts_side(r["def"], "b")] == [""] * 9

    def hz(x):
        return rr.style_zone(x, header=b(bottom="double"))

    def hc(x):
        return rr.style_cols(x, cols=1, border=b(bottom="dash"))

    def hh(x):
        return rr.style_header(x, row=0, cols=1, border=b(bottom="dot"))

    a1 = _ts_raw(hh(hc(hz(t0))))[0]
    a2 = _ts_raw(hz(hc(hh(t0))))[0]
    assert _ts_side(a1["def"], "b") == ["db", "dot", "db"]
    assert a2["def"] == a1["def"]


def _ts_split_check(cs, W):
    a = {"border": (rr.rtf_border(all=True, inside_h=True, inside_v=True)
                    if cs["border"] == "grid" else "tfl")}
    if cs["header"] == "span":
        a["col_header"] = TS_HEADER["span"]
    if cs["widths"] == "rel":
        a["col_rel_width"] = [2, 1, 1]
    elif cs["widths"] == "twips":
        a["column_widths_twips"] = [3000, 1500, 1500]
    elif cs["widths"] == "pct":
        a["table_width_pct"] = 50
    if cs["pad"] == "lr":
        a["cell_padding_left_twips"] = 40
        a["cell_padding_right_twips"] = 30
    if cs["align"] == "colspec":
        a["col_spec"] = [{"col": 1, "align": "right"}]
    x = rr.rtftable(_ts_split_data(), **a)
    if cs["align"] in ("cols", "body"):
        x = rr.style_cols(x, cols=1, align="left")
    if cs["align"] == "body":
        x = rr.style_body(x, cols=1, align="right")
    ratio = None if cs["ratio"] == "auto" else float(cs["ratio"])
    base = _ts_raw(x)
    got = _ts_raw(rr.set_decimal_split(x, cols=1, ratio=ratio))
    bad = []
    nh = 2 if cs["header"] == "span" else 1
    if got[:nh] != base[:nh]:
        bad.append("header")
    cx = base[nh]["cellx"]
    ne = got[nh + 1]
    want_ne = {"colspec": "r", "cols": "l", "body": "r"}.get(cs["align"], "c")
    if ne["cellx"] != cx or _ts_q(ne["ct"][1]) != want_ne:
        bad.append("unsplit row")
    pl = 40 if cs["pad"] == "lr" else 0
    pr = 30 if cs["pad"] == "lr" else 0
    for k in (1, 3):
        r = got[nh + k - 1]

        def tag(x, k=k):
            return f"{x} row {k}"

        if len(r["cellx"]) != 4 or [r["cellx"][0], *r["cellx"][2:]] != cx:
            bad.append(tag("cellx"))
            continue
        xs = r["cellx"][1]
        if cs["ratio"] == "auto":
            if xs <= cx[0] or xs >= cx[1]:
                bad.append(tag("split point"))
        elif xs != cx[0] + round((cx[1] - cx[0]) * float(cs["ratio"])):
            bad.append(tag("split point"))
        want = [f"\\qr\\li{pl}\\ri0", f"\\ql\\li0\\ri{pr}"]
        if not all(c.startswith(w) for c, w in zip(r["ct"][1:3], want, strict=False)):
            bad.append(tag("halves"))
        if [_ts_text(c) for c in r["ct"][1:3]] != (["1", ".25"] if k == 1 else ["3", ".0"]):
            bad.append(tag("text"))
        if cs["border"] == "grid":
            lr = [bool(s) for s in _ts_side(r["def"], "l")] + \
                 [bool(s) for s in _ts_side(r["def"], "r")]
            if lr != [True, True, False, True, True, False, True, True]:
                bad.append(tag("edges"))
    if cx[-1] != {"twips": 6000, "pct": round(W * 0.5)}.get(cs["widths"], W):
        bad.append("width")
    return bad


# R: FT-TB978 [FR-IX399 FR-IX330 FR-TB363 FR-TB364 FR-TB349 FR-TB360 FR-TB548 FR-TB568]
def test_pairwise_set_decimal_split_widths_alignment_ratio_padding_frame_header():
    levels = {"widths": ["default", "rel", "twips", "pct"],
              "align": ["default", "colspec", "cols", "body"],
              "ratio": ["0.3", "0.5", "auto"], "pad": ["none", "lr"],
              "border": ["tfl", "grid"], "header": ["names", "span"]}
    rows, need, covered = _allpairs(_expand_grid(**levels))
    assert covered == _ts_pairs(levels, lambda p, a, b: True)
    assert len(rows) < 25
    W = _W()
    for cs in rows:
        assert _ts_split_check(cs, W) == [], " / ".join(cs.values())


# R: FT-TB979 [FR-TB617 FR-IX400 FR-TB434 FR-IX333 FR-IX398]
def test_style_header_border_on_a_label_row_against_the_columns_header_styling():
    t0 = rr.rtftable(_ts_split_data())
    t2 = rr.rtftable(_ts_split_data(), col_header=[["a", "b", "c"], ["P", "A", "B"]])

    def promote(x):
        return rr.style_header(x, row=0, cols=2, border=rr.rtf_border(bottom="double"))

    def hb(x):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return rr.style_header(x, row=1, cols=1, bold=True)

    def cell_a(tbl):
        h = _ts_raw(tbl)[0]
        return {"def": h["def"][1], "ct": h["ct"][1], "def_b": h["def"][2]}

    dt = {
        "hbold": (t0, lambda x: rr.style_cols(x, cols=1, header_bold=True),
                  lambda a: "\\b " in a["ct"]),
        "hitalic": (t0, lambda x: rr.style_cols(x, cols=1, header_italic=True),
                    lambda a: "\\i " in a["ct"]),
        "halign": (t0, lambda x: rr.style_cols(x, cols=1, header_align="left"),
                   lambda a: _ts_q(a["ct"]) == "l"),
        "hfill": (t0, lambda x: rr.style_cols(x, cols=1, header_background="#FF0000"),
                  lambda a: "\\clcbpat" in a["def"] and "\\clcbpat" not in a["def_b"]),
        "other_row": (t2, hb, lambda a: "\\b " in a["ct"]),
    }
    for nm, (t, verb, ok) in dt.items():
        before = promote(verb(t))
        after = verb(promote(t))
        assert _ts_body(after) == _ts_body(before), f"{nm} order"
        assert ok(cell_a(after)), f"{nm} header cell A"
        assert _ts_side1(cell_a(after)["def_b"], "b") == "db", f"{nm} border"
    filled = rr.style_cols(t0, cols=1, header_background="#FF0000")
    assert _ts_body(rr.style_header(filled, row=0, cols=2, border=rr.rtf_border())) == \
        _ts_body(filled)

    def own(x):
        return rr.style_header(x, row=0, cols=1, bold=True)

    def off(x):
        return rr.style_cols(x, cols=1, header_bold=False)

    assert "\\b " not in cell_a(off(own(promote(t0))))["ct"]
    assert "\\b " in cell_a(own(off(promote(t0))))["ct"]
    tc = rr.rtftable(_ts_split_data(), col_header=rr.rtf_col_header(
        [rr.col_cell(0, "P"), rr.col_cell(1, "A"), rr.col_cell(2, "B")]))
    assert "\\b " not in cell_a(rr.style_cols(tc, cols=1, header_bold=True))["ct"]


# R's style_zone() leaves the zones it is not given as they are (no R block
# checks it alone): a style_zone(body=) after a style_zone(header=) keeps
# the header zone
def test_style_zone_keeps_the_zones_it_is_not_given():
    b = rr.rtf_border
    t0 = rr.rtftable(_ts_data())
    both = rr.style_zone(rr.style_zone(t0, header=b(bottom="double")), body=b(inside_h=True))
    one = rr.style_zone(t0, header=b(bottom="double"), body=b(inside_h=True))
    assert _ts_body(both) == _ts_body(one)
    assert _ts_side(_ts_raw(both)[0]["def"], "b") == ["db"] * 3
