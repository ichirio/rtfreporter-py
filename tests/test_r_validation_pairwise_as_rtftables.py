"""R tests/testthat/test-validation-pairwise-as-rtftables.R, ported (P5d batch d).

as_rtftables(): how its pagination arguments act together (split x max_rows
x stub x cell_format x first_rows x page_by x blank_rows), a pairwise set
checked by invariants on the pages and the RTF, decision tables, and the
listing set.  A page's R list name ("A...1") is its base name ``.name`` here;
a page's blank rows are R's positions (``p.blank_rows`` keeps R's numbers:
k is after the k-th row, 0 the top edge).
"""

import itertools
import re

import rtfreporter as rr
from rtfreporter.blank_rows import BEFORE_FIRST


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


def _rs(pages):
    return rr.generate_rtfreport(rr.rtf_tables(rr.rtf_document(), pages)).replace("\r\n", "\n")


def _pg_txt(txt, keep):
    body = txt[txt.index("\\trowd"):]
    return [p for p in re.split(r"\\sect(?![a-z])|\\page(?![a-z])", body) if keep(p)]


def _cells(r):
    return ["" if v is None else str(v) for v in r]


def _blanks(p):
    """A page's blank rows as R's positions (0 the top edge, k after row k)."""
    return sorted(0 if b is BEFORE_FIRST else int(b) for b in (p.blank_rows or []))


def _vr_data():
    return {"grp": (["A"] * 3 + ["B"] * 4 + ["C"] * 2) * 2,
            "label": [f"lab{i}" for i in range(1, 19)],
            "period": ["P1"] * 9 + ["P2"] * 9,
            "val": [str(i) for i in range(1, 19)]}


def _vr_rows(pg, df):
    """Per row: its record (None for a label / continuation row), whether it
    is a continuation row, its group (R .vr_rows())."""
    txt = ["|".join(_cells(r)) for r in pg.rows]
    rec = [int(m.group(1)) if (m := re.search(r"lab([0-9]+)", t)) else None for t in txt]
    cont = ["(Cont.)" in t for t in txt]
    first = [t.split("|")[0].strip() for t in txt]
    grp = [re.sub(r" [(]Cont[.][)]$", "", f) if r is None else df["grp"][r - 1]
           for r, f in zip(rec, first, strict=False)]
    return {"rec": rec, "cont": cont, "grp": grp, "first": first}


def _vr_check(cs):
    df = _vr_data()
    stub = cs["stub"] == "yes"
    kw = {"split": cs["split"]}
    if cs["max_rows"] != "none":
        kw["max_rows"] = int(cs["max_rows"])
    if stub:
        kw["stub"] = ["grp", "label"]
    if cs["cell_format"] == "yes":
        kw["cell_format"] = "right_align"
    fr = 2 if cs["first_rows"] == "inside" else (4 if stub else 3)
    if cs["first_rows"] != "no":
        kw["first_rows"] = fr
    if cs["page_by"] == "yes":
        kw["page_by"] = "period"
        kw["drop_cols"] = "period"
    if cs["blank_rows"] == "yes":
        kw["blank_rows"] = "between_groups"
    pages = rr.as_rtftables(df, **kw)
    rows = [_vr_rows(p, df) for p in pages]
    bad = []

    def recs_of(r):
        return [x for x in r["rec"] if x is not None]

    recs = [x for r in rows for x in recs_of(r)]
    if cs["split"] == "by_value":
        order = list(dict.fromkeys(df["grp"]))
        want = sorted(range(1, 19), key=lambda i: (order.index(df["grp"][i - 1]), i))
    else:
        want = list(range(1, 19))
    if recs != want:
        bad.append("records")
    per = [{df["period"][x - 1] for x in recs_of(r)} for r in rows]
    if cs["page_by"] == "yes" and any(len(p) != 1 for p in per):
        bad.append("one period")
    if cs["split"] == "by_value" and any(len(set(r["grp"])) != 1 for r in rows):
        bad.append("one group")
    n = [p.nrows for p in pages]
    if cs["max_rows"] != "none" and cs["split"] != "none":
        chk = n[1:] if cs["first_rows"] != "no" else n
        if any(x > int(cs["max_rows"]) for x in chk):
            bad.append("budget")
    if cs["first_rows"] != "no" and n[0] != fr:
        bad.append("first_rows")
    if cs["split"] == "none":
        np_ = (2 if cs["page_by"] == "yes" else 1) + (cs["first_rows"] != "no")
        if len(pages) != np_:
            bad.append("pages of none")
    for i, r in enumerate(rows):
        inside = False
        if i > 0:
            last = recs_of(rows[i - 1])[-1]
            nxt = recs_of(r)[0]
            inside = df["grp"][last - 1] == df["grp"][nxt - 1] and (
                df["period"][last - 1] == df["period"][nxt - 1]
                or (cs["split"] == "by_value" and cs["page_by"] == "no"))
        headless = inside and cs["split"] == "none"
        if headless:
            inside = False
        if r["cont"][0] != inside:
            bad.append(f"cont page {i}")
        if sum(r["cont"]) > 1 or any(r["cont"][1:]):
            bad.append(f"cont rows page {i}")
        if headless:
            continue
        if stub:
            for k, x in enumerate(r["rec"]):
                if x is None:
                    continue
                lab = [j for j in range(k + 1) if r["rec"][j] is None]
                if not lab or r["grp"][max(lab)] != df["grp"][x - 1]:
                    bad.append(f"stub page {i}")
        g = r["grp"]
        want_b = [k + 1 for k in range(len(g) - 1) if g[k] != g[k + 1]]
        if cs["blank_rows"] == "no":
            want_b = []
        if _blanks(pages[i]) != want_b:
            bad.append(f"blanks page {i}")
    if cs["split"] == "group_safe":
        size = {"A": 4, "B": 5, "C": 3} if stub else {"A": 3, "B": 4, "C": 2}
        pg_of = [i for i, r in enumerate(rows) for _ in recs_of(r)]
        run = [f"{df['grp'][x - 1]} {df['period'][x - 1]}" for x in recs]
        for u in dict.fromkeys(run):
            gname = u.split(" ")[0]
            on = {pg_of[k] for k in range(len(run)) if run[k] == u}
            if size[gname] <= int(cs["max_rows"]) and len(on) > 1 and \
                    not (cs["first_rows"] != "no" and gname == "A" and "P1" in u):
                bad.append(f"group_safe cut {u}")
    vals = [_cells(r)[-1] for p in pages for r in p.rows
            if re.search(r"lab[0-9]+", "|".join(_cells(r)))]
    w = {len(v) for v in vals}
    if cs["cell_format"] == "yes" and len(w) != 1:
        bad.append("widths")
    if cs["cell_format"] == "no" and len(w) == 1:
        bad.append("widths unformatted")
    pg_txt = _pg_txt(_rs(pages), lambda p: re.search(r"lab[0-9]+", p))
    if len(pg_txt) != len(pages):
        bad.append("rtf pages")
    else:
        for i, t in enumerate(pg_txt):
            got = [int(x) for x in re.findall(r"lab([0-9]+)", t)]
            if got != recs_of(rows[i]):
                bad.append(f"rtf page {i}")
            if t.count("(Cont.)") != sum(rows[i]["cont"]):
                bad.append(f"rtf cont page {i}")
    return bad


# R: FT-TB779 [FR-TB121 FR-TB137 FR-TB150 FR-PL433 FR-IX262 FR-TB608 FR-TB609 FR-TB610 FR-TB611]
def test_pairwise_split_max_rows_stub_cell_format_first_rows_page_by_blank_rows():
    cand = _expand_grid(split=["none", "group_safe", "group_force", "by_value"],
                        max_rows=["none", "3", "5"], stub=["no", "yes"],
                        cell_format=["no", "yes"], first_rows=["no", "end", "inside"],
                        page_by=["no", "yes"], blank_rows=["no", "yes"])
    cand = [c for c in cand
            if not (c["split"] in ("group_safe", "group_force") and c["max_rows"] == "none")
            and not (c["first_rows"] != "no"
                     and (c["page_by"] == "yes" or c["split"] == "by_value"))]
    assert len(cand) == 272
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < 30
    for cs in rows:
        assert _vr_check(cs) == [], " / ".join(cs.values())


# R: FT-TB780 [FR-TB608 FR-TB609]
def test_by_value_with_max_rows_on_values_that_come_back_later():
    df = _vr_data()

    def read(p):
        out = []
        for pg in p:
            r = _vr_rows(pg, df)
            out.append(" ".join((["Cont"] if r["cont"][0] else [])
                                + [str(x) for x in r["rec"] if x is not None]))
        return out

    p1 = rr.as_rtftables(df, split="by_value", max_rows=3)
    assert read(p1) == ["1 2 3", "Cont 10", "Cont 11 12", "4 5 6", "Cont 7 13", "Cont 14",
                        "Cont 15 16", "8 9", "Cont 17 18"]
    assert [p.name for p in p1] == ["A"] * 3 + ["B"] * 4 + ["C"] * 2
    p2 = rr.as_rtftables(df, split="by_value", max_rows=2, page_by="period", drop_cols="period")
    assert read(p2) == ["1 2", "Cont 3", "10 11", "Cont 12", "4 5", "Cont 6", "Cont 7",
                        "13 14", "Cont 15", "Cont 16", "8 9", "17 18"]
    assert [p.page_by or "" for p in p2] == ["P1", "P1", "P2", "P2", "P1", "P1", "P1", "P2",
                                             "P2", "P2", "P1", "P2"]


def _vr_read(p):
    """A page as one string: per row its record, else its first cell."""
    out = []
    for pg in p:
        s = []
        for r in pg.rows:
            t = "|".join(_cells(r))
            m = re.search(r"lab([0-9]+)", t)
            s.append(m.group(1) if m else t.split("|")[0].strip())
        out.append(" ".join(s))
    return out


# R: FT-TB781 [FR-TB150 FR-TB610]
def test_a_first_rows_cut_inside_a_group_opens_the_next_page_with_its_continuation_row():
    df = {"grp": ["A"] * 3 + ["B"] * 4, "label": [f"lab{i}" for i in range(1, 8)],
          "val": [str(i) for i in range(1, 8)]}

    def pg(**kw):
        return _vr_read(rr.as_rtftables(df, max_rows=5, first_rows=2, **kw))

    assert pg(split="group_force") == ["1 2", "A (Cont.) 3 4 5", "B (Cont.) 6 7"]
    assert pg(split="group_force", stub=["grp", "label"]) == ["A 1", "A (Cont.) 2 3",
                                                              "B 4 5 6 7"]
    assert pg(split="group_safe") == ["1 2", "A (Cont.) 3", "4 5 6 7"]
    assert pg(split="group_safe", stub=["grp", "label"]) == ["A 1", "A (Cont.) 2 3",
                                                             "B 4 5 6 7"]
    assert _vr_read(rr.as_rtftables(df, split="group_safe", max_rows=5, first_rows=3)) == \
        ["1 2 3", "4 5 6 7"]
    assert _vr_read(rr.as_rtftables(df, first_rows=2)) == ["1 2", "3 4 5 6 7"]
    assert _vr_read(rr.as_rtftables(df, split="group_force", max_rows=1, first_rows=2)) == \
        ["1 2", "3", "4", "5", "6", "7"]


# R: FT-TB782 [FR-TB596 FR-TB611] (completes
# tests/test_xcheck_vs_r.py::test_matches_r_byte_for_byte[by_value_stub_max_rows]: max_rows = 1)
def test_by_value_with_a_stub_max_rows_1():
    df = {"grp": ["A"] * 6 + ["B"] * 2, "label": [f"lab{i}" for i in range(1, 9)],
          "period": ["P1", "P2"] * 4, "val": [str(i) for i in range(1, 9)]}
    p1 = rr.as_rtftables(df, split="by_value", stub=["grp", "label"], max_rows=1,
                         drop_cols="period")
    assert _vr_read(p1) == ["A", *[str(i) for i in range(1, 7)], "B", "7", "8"]


def _vl_data():
    return {"SUBJ": ["S01"] * 3 + ["S02"] * 2 + ["S03"] * 3,
            "SEQ": [f"E{i}" for i in range(1, 9)],
            "TERM": ["Headache", "Nausea and vomiting at night", "Rash",
                     "Fatigue and long lasting weakness", "Cough",
                     "Pain in the lower back", "Fever", "Dry mouth"]}


def _vl_check(cs):
    src = _vl_data()
    sp = rr.listing_spec([rr.listing_col("SUBJ", collapse_repeats=cs["collapse"] == "yes"),
                          rr.listing_col("SEQ"),
                          rr.listing_col("TERM", width=12 if cs["wrap"] == "yes" else None,
                                         layout="flow")],
                         blank_row=cs["blank_row"] == "yes",
                         blank_row_first=cs["blank_row_first"] == "yes")
    bl = rr.build_listing(src, sp)
    ri = bl.column_names.index(".rtf_record")
    rec_rows = [0] * 8
    for r in bl.rows:
        rec_rows[int(r[ri]) - 1] += 1
    kw = {"listing": sp}
    mr = None if cs["max_rows"] == "none" else int(cs["max_rows"])
    if mr is not None:
        kw["max_rows"] = mr
    if cs["split"] == "group_force":
        kw["split"] = "group_force"
    count = cs["count"] == "yes"
    if count:
        kw["count_blank_rows"] = True
    fr = {"none": None, "end": sum(rec_rows[:2]), "inside": sum(rec_rows[:2]) + 1}[cs["first_rows"]]
    if fr is not None and count and cs["blank_rows"] == "yes":
        fr += 1 if cs["first_rows"] == "end" else 2
    if fr is not None:
        kw["first_rows"] = fr
    if cs["first_rows"] == "inside" and rec_rows[2] > 1:
        fr_page = sum(rec_rows[:2]) + int(count and cs["blank_rows"] == "yes")
    else:
        fr_page = fr
    if cs["blank_rows"] == "yes":
        kw["blank_rows"] = "between_groups"
    pages = rr.as_rtftables(src, **kw)
    bad = []
    cur = 0
    rows = []
    for pg in pages:
        def cell(name, pg=pg):
            j = pg.column_names.index(name)
            return [_cells(r)[j] for r in pg.rows]
        seq = cell("SEQ")
        rec = []
        for s in seq:
            if s:
                cur = int(s[1:])
            rec.append(cur)
        rows.append({"rec": rec, "subj": cell("SUBJ"), "seq": seq, "term": cell("TERM")})
    seen = [0] * 8
    rec_text = [x - int(cs["blank_row"] == "yes" and mr is not None) for x in rec_rows]
    want_rows = list(rec_rows)
    for i, r in enumerate(rows):
        r["cont"] = [False] * len(r["rec"])
        empty = [not a and not b and not c for a, b, c in zip(r["subj"], r["seq"], r["term"], strict=False)]
        last = rows[i - 1]["rec"][-1] if i > 0 else 0
        inside = last > 0 and seen[last - 1] < rec_text[last - 1]
        if inside and mr is not None:
            if empty[0]:
                bad.append(f"cont row page {i}")
        elif not inside and not r["seq"][0]:
            bad.append(f"cont page {i}")
        for x, c in zip(r["rec"], r["cont"], strict=False):
            if not c and x > 0:
                seen[x - 1] += 1
        k = r["rec"][-1]
        if i < len(rows) - 1 and rec_text[k - 1] < rec_rows[k - 1] and \
                seen[k - 1] == rec_text[k - 1]:
            want_rows[k - 1] = rec_text[k - 1]
    if seen != want_rows:
        bad.append("record rows")

    def words(x):
        return [w for s in x if s for w in re.split(r" +", s)]

    if [w for r in rows for w in words(r["term"])] != words(src["TERM"]):
        bad.append("words")
    if [s for r in rows for s in r["seq"] if s] != src["SEQ"]:
        bad.append("records")
    body_n = [p.nrows + (sum(b > 0 for b in _blanks(p)) if count else 0) for p in pages]
    n = []
    for i, p in enumerate(pages):
        r = rows[i]
        top_empty = not r["subj"][0] and not r["seq"][0] and not r["term"][0]
        n.append(body_n[i] + int(count and 0 in _blanks(p) and not top_empty))
    if fr is not None and body_n[0] != fr_page:
        bad.append("first_rows")
    if mr is not None:
        if any(x > mr for x in (n[1:] if fr is not None else n)):
            bad.append("budget")
    elif len(pages) != 1 + (fr is not None):
        bad.append("pages of none")
    if mr is not None and cs["split"] == "default":
        edge = 1 if count and cs["blank_row_first"] == "yes" else 0
        pg_of = [i for i, r in enumerate(rows) for _ in r["rec"]]
        rc = [None if c else x for r in rows for x, c in zip(r["rec"], r["cont"], strict=False)]
        for k in range(1, 9):
            cut = len({pg_of[j] for j in range(len(rc)) if rc[j] == k}) > 1
            by_fr = fr is not None and k == 3 and cs["first_rows"] == "inside"
            if cut and rec_rows[k - 1] + edge <= mr and not by_fr:
                bad.append(f"safe cut {k}")
    for i, r in enumerate(rows):
        want = [bool(s) for s in r["seq"]]
        if cs["collapse"] == "yes":
            s = [src["SUBJ"][x - 1] for x in r["rec"]]
            kk = [j for j, c in enumerate(r["cont"]) if not c]
            want = [False] * len(s)
            for q, j in enumerate(kk):
                want[j] = q == 0 or s[j] != s[kk[q - 1]]
        if [bool(x) for x in r["subj"]] != want:
            bad.append(f"subj page {i}")
        want_b = ([0] if cs["blank_row_first"] == "yes" else []) + (
            [j + 1 for j in range(len(r["rec"]) - 1) if r["rec"][j] != r["rec"][j + 1]]
            if cs["blank_rows"] == "yes" else [])
        if _blanks(pages[i]) != want_b:
            bad.append(f"blanks page {i}")
    pg_txt = _pg_txt(_rs(pages), lambda p: "\\cell" in p)
    if len(pg_txt) != len(pages):
        bad.append("rtf pages")
    else:
        for i, t in enumerate(pg_txt):
            if re.findall(r"\bE[0-9]\b", t) != [s for s in rows[i]["seq"] if s]:
                bad.append(f"rtf page {i}")
            at = 0
            for w in words(rows[i]["term"]):
                m = t.find(w, at)
                if m < 0:
                    bad.append(f"rtf words page {i}")
                    break
                at = m + len(w)
    return bad


# R: FT-TB783 [FR-LS156 FR-PL952 FR-TB150 FR-TB610 FR-TB612 FR-TB613]
def test_pairwise_listing_split_max_rows_first_rows_count_blanks_wrap_collapse():
    cand = _expand_grid(split=["default", "group_force"], max_rows=["none", "4", "7"],
                        first_rows=["none", "end", "inside"], count=["no", "yes"],
                        blank_rows=["no", "yes"], blank_row=["no", "yes"],
                        blank_row_first=["no", "yes"], wrap=["no", "yes"],
                        collapse=["no", "yes"])
    cand = [c for c in cand if not (c["split"] == "group_force" and c["max_rows"] == "none")]
    assert len(cand) == 960
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < 20
    for cs in rows:
        assert _vl_check(cs) == [], " / ".join(cs.values())


# R: FT-TB972 [FR-TB613]
def test_a_cut_just_before_a_listing_records_blank_row_drops_it():
    def rd(p):
        out = []
        for x in p:
            cells = []
            for r in x.rows:
                c = [v for v in _cells(r)[:len(x.column_names)] if v]
                cells.append(" ".join(c) if c else "_")
            out.append(" | ".join(cells))
        return out

    df = {"SUBJ": ["S01", "S02", "S03"], "TERM": ["Headache", "Rash", "Cough"]}
    sp = rr.listing_spec(["SUBJ", "TERM"], spacer=False, blank_row_first=False)
    assert rd(rr.as_rtftables(df, listing=sp, max_rows=4, first_rows=1)) == \
        ["S01 Headache", "S02 Rash | _ | S03 Cough | _"]
    assert rd(rr.as_rtftables(df, listing=sp, max_rows=3, split="group_force")) == \
        ["S01 Headache | _ | S02 Rash", "S03 Cough | _"]
    long = {"SUBJ": ["S01", "S02"], "TERM": ["a b c", "d"]}
    spl = rr.listing_spec(["SUBJ", rr.listing_col("TERM", width=1, layout="flow")],
                          spacer=False, blank_row_first=False)
    assert rd(rr.as_rtftables(long, listing=spl, max_rows=3)) == ["S01 a | b | c", "S02 d | _"]
    df2 = {"SUBJ": ["S01", "S01", "S02"], "TERM": ["Headache", "Rash", "Cough"]}
    sp2 = rr.listing_spec([rr.listing_col("SUBJ", collapse_repeats=True), "TERM"],
                          spacer=False, blank_row_first=True)
    p = rr.as_rtftables(df2, listing=sp2, max_rows=3, split="group_force")
    assert rd(p) == ["S01 Headache | _ | Rash", "S02 Cough | _"]
    assert _blanks(p[1]) == [0]
    assert rd(rr.as_rtftables(long, listing=spl, max_rows=3, first_rows=1)) == \
        ["S01 a", "b | c | _", "S02 d | _"]
