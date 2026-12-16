"""R tests/testthat/test-validation-pairwise-widths.R, ported (P5d batch d).

auto_col_widths(): the header labels, the font and its size, the padding,
the minimum, a table width and the protected columns.  protect_cols are
0-based here (R's 1 is 0, R's 9 is 8).
"""

import itertools
import re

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
        out.append(dict(zip(reversed(names), combo, strict=False)))
    return [{n: r[n] for n in names} for r in out]


def _aw_df():
    return {"ID": ["SUBJ-0001-XX", "S2"],
            "Arm": ["Placebo", "Drug A 10 mg"],
            "Result": ["Mean\n12.3456789 (4.5)", "x"],
            "Visit": ["Week 12 follow-up", None]}


def _aw_df_short():
    return {"ID": ["SUBJ-0001-XX", "S2"], "Arm": ["Placebo", "Drug A 10 mg"],
            "Age": ["65", "7"], "Sex": ["F", "M"]}


AW_HEADERS = {
    "names": None,
    "long": ["Subject identifier", "Arm", "Result", "Visit"],
    "pipe": "Subject|Treatment arm of the study|Result|Visit",
    "list": [["A", "Treatment arm", "R", "V"],
             ["A second row that is far too long to count", "", "", ""]],
    "short": ["Subject identifier", "Arm"],
}


def _aw_labels(spec, d):
    if spec is None:
        return list(d)
    if isinstance(spec, list) and spec and isinstance(spec[0], list):
        spec = spec[0]
    if isinstance(spec, str):
        spec = spec.split("|")
    return list(spec) + [""] * (len(d) - len(spec))


def _aw_longest(x, font, size):
    x = ["" if v is None else v for v in x]
    lines = [ln for v in x + [""] for ln in re.split(r"\r\n|\r|\n", v)]
    w = rr.text_width_in(lines, font=font, font_size_half_points=size)
    return lines[w.index(max(w))]


def _aw_natural(d, labels, font, size, pad, mn):
    out = []
    for j, col in enumerate(d.values()):
        longest = [_aw_longest([labels[j]], font, size), _aw_longest(col, font, size)]
        w = round(max(rr.text_width_in(longest, font=font, font_size_half_points=size)) * 1440)
        out.append(max(w + pad, mn))
    return out


def _aw_check_scaled(got, nat, total, protect, mn, label):
    n = len(nat)
    assert sum(got) == total, label
    if total >= n * mn:
        assert all(g >= mn for g in got), label
    prot = [p for p in protect if 0 <= p < n]
    scal = [j for j in range(n) if j not in prot]
    holds = bool(prot) and bool(scal) and total - sum(nat[p] for p in prot) >= len(scal) * mn
    if not holds:
        prot, scal = [], list(range(n))
    assert [got[p] for p in prot] == [nat[p] for p in prot], label
    left = total - sum(nat[p] for p in prot)
    if left < len(scal) * mn:
        body = scal[:-1]
        ns = sum(nat[j] for j in scal)
        assert max((abs(got[j] - nat[j] * left / ns) for j in body), default=0) <= 1, label
        return
    held = [j for j in scal if mn > 0 and got[j] == mn]
    free = [j for j in scal if j not in held]
    factor = (left - mn * len(held)) / sum(nat[j] for j in free)
    body = free[:-1]
    assert max((abs(got[j] - nat[j] * factor) for j in body), default=0) <= 1, label
    assert all(nat[j] * factor <= mn + 1 for j in held), label


# R: FT-TB988 [FR-TB366 FR-TB369 FR-TB370 FR-TB371 FR-TB372 FR-TB373 FR-TB374 FR-TB375 FR-TB626 FR-TB627 FR-IX406]
def test_auto_col_widths_pairwise():
    cand = _expand_grid(data=["base", "short"], header=list(AW_HEADERS),
                        font=["NULL", "Courier New", "courier"], size=[18, 24],
                        width=["NULL", "wide", "narrow"], min=[720, 0, 2000], pad=[288, 0],
                        protect=["none", "1", "1,3", "9"])
    cand = [r for r in cand if not (r["min"] == 2000 and r["width"] != "NULL")]
    assert len(cand) == 3360
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < 70
    for r in rows:
        d = _aw_df_short() if r["data"] == "short" else _aw_df()
        font = None if r["font"] == "NULL" else r["font"]
        protect = [] if r["protect"] == "none" else [int(p) - 1 for p in r["protect"].split(",")]
        hdr = AW_HEADERS[r["header"]]
        labels = _aw_labels(hdr, d)
        nat = _aw_natural(d, labels, font, r["size"], r["pad"], r["min"])
        total = {"NULL": None, "wide": round(sum(nat) * 1.5),
                 "narrow": round(sum(nat) * 0.85)}[r["width"]]
        got = rr.auto_col_widths(d, col_header=hdr, font=font, font_size_half_points=r["size"],
                                 table_width_twips=total, min_col_width_twips=r["min"],
                                 col_padding_twips=r["pad"], protect_cols=protect)
        label = "/".join(str(v) for v in r.values())
        assert all(isinstance(g, int) for g in got)
        assert len(got) == len(d)
        if total is None:
            assert max(abs(g - n) for g, n in zip(got, nat, strict=False)) <= 1, label
        else:
            _aw_check_scaled(got, nat, total, protect, r["min"], label)


# R: FT-TB989 [FR-TB371 FR-TB372 FR-TB374 FR-IX406]
def test_auto_col_widths_protect_cols_against_the_table_width():
    d = _aw_df()
    nat = rr.auto_col_widths(d)
    assert min(nat) > 720
    s = sum(nat)

    def uniform(total):
        w = [round(v * total / s) for v in nat[:3]]
        return w + [total - sum(w)]

    for f in (1.5, 0.85):
        assert rr.auto_col_widths(d, table_width_twips=round(s * f)) == uniform(round(s * f))
    assert rr.auto_col_widths(d, protect_cols=[0]) == nat
    wide = round(s * 1.5)
    assert rr.auto_col_widths(d, table_width_twips=wide, protect_cols=[8]) == uniform(wide)
    got = rr.auto_col_widths(d, table_width_twips=wide, protect_cols=[0])
    assert got[0] == nat[0]
    assert sum(got) == wide
    assert all(g > n for g, n in zip(got[1:], nat[1:], strict=False))
    narrow = round(s * 0.85)
    got = rr.auto_col_widths(d, table_width_twips=narrow, protect_cols=[0])
    assert got[0] == nat[0]
    assert sum(got) == narrow
    assert all(g < n for g, n in zip(got[1:], nat[1:], strict=False)) and all(g >= 720 for g in got[1:])
    edge = nat[0] + 3 * 720 - 1
    got = rr.auto_col_widths(d, table_width_twips=edge, protect_cols=[0])
    assert got == uniform(edge)
    assert got[0] < nat[0]


# R: FT-TB990 [FR-TB371 FR-TB372 FR-TB374 FR-TB626 FR-TB627 FR-IX406]
def test_auto_col_widths_the_minimum_against_the_table_width():
    d = _aw_df_short()
    nat = rr.auto_col_widths(d)
    assert nat == [1588, 1588, 720, 720]

    def w(total, **kw):
        return rr.auto_col_widths(d, table_width_twips=total, **kw)

    assert w(4616) == nat
    assert w(4400) == [1480, 1480, 720, 720]
    assert w(3616) == [1088, 1088, 720, 720]
    assert w(2880) == [720] * 4
    assert w(2879) == [990, 990, 449, 450]
    assert w(2000) == [688, 688, 312, 312]
    assert w(3748, protect_cols=[0]) == [1588, 720, 720, 720]
    got = w(3747, protect_cols=[0])
    assert sum(got) == 3747
    assert all(g >= 720 for g in got)
    assert got[0] < 1588
    assert w(2000, protect_cols=[0]) == w(2000)
    got = w(6000, protect_cols=[0])
    assert got[0] == 1588
    assert sum(got) == 6000
    assert all(g >= 720 for g in got)
    got = rr.auto_col_widths(d, table_width_twips=3616, min_col_width_twips=0)
    assert sum(got) == 3616
    nat0 = rr.auto_col_widths(d, min_col_width_twips=0)
    assert min(nat0) < 720
    assert max(abs(g - n * 3616 / sum(nat0)) for g, n in zip(got[:3], nat0[:3], strict=False)) <= 1
    for tw in (3616, 4400):
        assert sum(w(tw)) == tw
    assert all(g >= 720 for g in w(3748, protect_cols=[0]))
