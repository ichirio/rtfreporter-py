"""R tests/testthat/test-validation-pairwise-assemble.R, ported (P5d batch d).

Assembling a folder of reports -- assemble_folder() and assemble_rtf() with a
cover, the shapes and levels of a table of contents, files with and without
a table number, the number read from the header or from the rtf_titles()
title block, files of several sections, an output file and a spec file -- a
pairwise set and a decision table, every case checked on the files written.
"""

import csv
import itertools
import os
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
        out.append(dict(zip(reversed(names), combo, strict=True)))
    return [{n: r[n] for n in names} for r in out]


_TABLES = {"A": ("14.2.1", "Adverse Events"), "B": ("14.1.10", "Vital Signs"),
           "C": ("14.1.2", "Demographics")}
_IDS = ["A", "B", "C"]


def _read(f):
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _tok(x, rx):
    return re.findall(rx, x)


def _report(f, id_, num, title, src, sections):
    """One report: `num` None for a listing; `src` where its number is
    written (R's .va_report())."""
    tb = rr.rtftable({"Parameter": [f"body {id_}"], "Value": ["x"]})
    doc = rr.rtf_tables(rr.rtf_document(), [tb] * sections)
    if num is not None and src in ("header", "both"):
        hdr = rr.rtf_header([{"c": f"Table {num}"}, {"c": title}])
    else:
        hdr = rr.rtf_header({"l": "Example Pharma STUDY-01"})
    doc = rr.rtf_section(doc, page=1, header=hdr)
    if sections > 1:
        doc = rr.rtf_section(doc, page=2, header=rr.rtf_header({"l": f"Second section {id_}"}))
    if num is None:
        doc = rr.rtf_titles(doc, [["Listing 16.2.1", title]])
    elif src == "titles":
        doc = rr.rtf_titles(doc, [[f"Table {num}", title]])
    elif src == "both":
        doc = rr.rtf_titles(doc, [[f"Table 9.9.{_IDS.index(id_) + 1}", "Other title"]])
    rr.generate_rtfreport(doc, f, overwrite=True)
    return f


def _folder(d, cs):
    """The folder of one case; the expected table, in order (R's .va_folder())."""
    sec = int(cs["sections"])
    ord_ = ["C", "B", "A"]                      # the number order
    nm = ord_ if cs["names"] == "agree" else ord_[::-1]
    files = {k: f"t-{j:02d}.rtf" for j, k in enumerate(nm, start=1)}
    for id_ in ord_:
        num, title = _TABLES[id_]
        _report(os.path.join(d, files[id_]), id_, num, title, cs["src"], sec)
    want = []
    for id_ in ord_:
        num, title = _TABLES[id_]
        # the label is the file's title rows (#1030): "Table 9.9.k  Other
        # title" when the titles and the header both have a number
        lab = (f"Table 9.9.{_IDS.index(id_) + 1}  Other title" if cs["src"] == "both"
               else f"Table {num}  {title}")
        want.append({"file": files[id_], "id": id_, "table": num, "label": lab})
    if cs["listing"] == "yes":
        _report(os.path.join(d, "l-01.rtf"), "L", None, "Listing of Subjects", cs["src"], sec)
        want.append({"file": "l-01.rtf", "id": "L", "table": None,
                     "label": "Listing 16.2.1  Listing of Subjects"})
    return want


def _entries(x):
    return _tok(x, r"HYPERLINK [^}]*\}\{\\fldrslt ([^}]*)")


def _check_folder(cs, root):
    """The failures of one case of FT-AS138 (R's .va_check_folder())."""
    d = os.path.join(root, f"in-{cs['i']}")
    os.mkdir(d)
    want = _folder(d, cs)
    sec = int(cs["sections"])
    out = os.path.join(root, f"book-{cs['i']}.rtf") if cs["output"] in ("out", "both") else None
    sf = os.path.join(root, f"spec-{cs['i']}.csv") if cs["output"] in ("spec", "both") else None
    kw = {"output_file": out, "spec_file": sf}
    if cs["cover"] == "yes":
        kw["cover"] = {"title": "Example Pharma STUDY-01 Tables"}
    if cs["toc_title"] == "custom":
        kw["toc_title"] = "Contents of the Example Pharma tables"
    res = rr.assemble_folder(d, **kw)
    bad = []
    spec = res if out is None else res["spec"]
    if out is not None and list(res) != ["output", "spec"]:
        bad.append("return")
    if out is None and not isinstance(res, list):
        bad.append("return table")
    if [os.path.basename(r["file"]) for r in spec] != [w["file"] for w in want]:
        bad.append("order")
    if [r["table"] for r in spec] != [w["table"] for w in want]:
        bad.append("table")
    if [r["label"] for r in spec] != [w["label"] for w in want]:
        bad.append("label")
    if not all(r["level"] == 2 for r in spec):
        bad.append("level")
    if not all(r["pages"] == sec for r in spec):
        bad.append("pages")
    if sf is not None:
        with open(sf, newline="", encoding="utf-8") as fh:
            s2 = list(csv.DictReader(fh))
        if ([os.path.basename(r["file"]) for r in s2] != [w["file"] for w in want]
                or [r["label"] for r in s2] != [w["label"] for w in want]):
            bad.append("spec file")
    if out is None:
        if any(re.match(rf"^book-{cs['i']}[.]", f) for f in os.listdir(root)):
            bad.append("wrote a book")
        return bad
    x = _read(out)
    if _entries(x) != [w["label"] for w in want]:
        bad.append("entries")
    bk = _tok(x, r"\\bkmkstart ([^}]*)")
    # the bookmark: the prefix and the file name, "-" made "_" (FR-AS133)
    if bk != ["tfl_" + re.sub(r"[.]rtf$", "", w["file"]).replace("-", "_") for w in want]:
        bad.append("bookmarks")
    if _tok(x, r"body ([A-Z])") != [w["id"] for w in want for _ in range(sec)]:
        bad.append("body order")
    if sec > 1 and _tok(x, r"Second section ([A-Z])") != [w["id"] for w in want]:
        bad.append("second headers")
    if ("\\fs44 Example Pharma STUDY-01 Tables" in x) != (cs["cover"] == "yes"):
        bad.append("cover")
    tt = ("Contents of the Example Pharma tables" if cs["toc_title"] == "custom"
          else "Table of Contents")
    if f"\\b\\fs28 {tt}\\par" not in x:
        bad.append("toc title")
    if _tok(x, r"\\pgn[a-z]+"):
        bad.append("numbering")
    return bad


# R: FT-AS138 [FR-AS148 FR-AS149 FR-AS150 FR-AS151 FR-AS152 FR-AS153 FR-AS157 FR-AS158 FR-AS242 FR-AS243]
def test_pairwise_assemble_folder_source_listing_sections_names_cover_output_toc_title(tmp_path):
    cand = _expand_grid(src=["header", "titles", "both"], listing=["no", "yes"],
                        sections=["1", "2"], names=["agree", "reversed"],
                        cover=["no", "yes"], output=["out", "both", "spec", "none"],
                        toc_title=["default", "custom"])
    assert len(cand) == 384
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < 20
    for i, r in enumerate(rows, start=1):
        cs = {**r, "i": i}
        assert _check_folder(cs, str(tmp_path)) == [], " / ".join(map(str, cs.values()))


# R: FT-AS139 [FR-AS101 FR-AS109 FR-AS111 FR-AS112 FR-AS113 FR-AS115 FR-AS116 FR-AS117 FR-AS125 FR-AS128 FR-AS135]
def test_decision_table_assemble_rtf_contents_shape_and_levels_x_cover_x_leader(tmp_path):
    d = tmp_path

    def tb(id_):
        return rr.rtftable({"Parameter": [f"body {id_}"], "Value": ["x"]})

    f1, f2, f3 = (str(d / f"t{k}.rtf") for k in (1, 2, 3))
    rr.generate_rtfreport(rr.rtf_titles(rr.rtf_tables(rr.rtf_document(), [tb("P")]),
                                        [["Table 14.1.1", "Demographics"]]), f1, overwrite=True)
    rr.generate_rtfreport(rr.rtf_section(rr.rtf_tables(rr.rtf_document(), [tb("Q")]),
                                         header=rr.rtf_header([{"c": "Table 14.2.1"},
                                                               {"c": "Adverse Events"}])),
                          f2, overwrite=True)
    doc3 = rr.rtf_tables(rr.rtf_document(), [tb("R"), tb("R")])
    doc3 = rr.rtf_section(doc3, page=1, header=rr.rtf_header("First band R"))
    doc3 = rr.rtf_section(doc3, page=2, header=rr.rtf_header("Second band R"))
    rr.generate_rtfreport(doc3, f3, overwrite=True)
    tbl = [{"file": f, "label": lab, "heading": h, "level": lv}
           for f, lab, h, lv in zip([f1, f2, f3], ["L1", "L2", "L3"], ["H1", "H1", "H2"],
                                    [1, 2, 3], strict=True)]
    csv_path = str(d / "toc.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tbl[0]))
        w.writeheader()
        w.writerows(tbl)
    reord = [{**r, "order": o} for r, o in zip(tbl, [3, 1, 2], strict=True)]
    kinds = {
        "null": dict(toc=None, files=True, labels=[], li=[], heads=[], body=["P", "Q", "R"]),
        "auto": dict(toc="auto", files=True,
                     labels=["Table 14.1.1  Demographics", "Table 14.2.1  Adverse Events", "t3"],
                     li=[0, 0, 0], heads=[], body=["P", "Q", "R"]),
        "labels": dict(toc=["L1", "L2", "L3"], files=True, labels=["L1", "L2", "L3"],
                       li=[0, 0, 0], heads=[], body=["P", "Q", "R"]),
        "table": dict(toc=tbl, files=False, labels=["L1", "L2", "L3"], li=[0, 0, 0],
                      heads=["H1", "H2"], body=["P", "Q", "R"]),
        "csv": dict(toc=csv_path, files=False, labels=["L1", "L2", "L3"], li=[0, 0, 0],
                    heads=["H1", "H2"], body=["P", "Q", "R"]),
        "order": dict(toc=reord, files=False, labels=["L2", "L3", "L1"], li=[0, 0, 0],
                      heads=["H1", "H2", "H1"], body=["Q", "R", "P"]),
    }
    dt = _expand_grid(kind=list(kinds), cover=[False, True], leader=["dot", "none"])
    assert len(dt) == 24
    for i, r in enumerate(dt, start=1):
        k = kinds[r["kind"]]
        lab = f"{r['kind']} / {r['cover']} / {r['leader']}"
        out = str(d / f"book-{i:02d}.rtf")
        kw = {"output_file": out, "toc_leader": r["leader"]}
        if k["files"]:
            kw["input_files"] = [f1, f2, f3]
        if k["toc"] is not None:
            kw["toc"] = k["toc"]
        if r["cover"]:
            kw["cover"] = {"title": "Example Pharma STUDY-01 Tables", "meta": "Draft"}
        rr.assemble_rtf(**kw)
        x = _read(out)
        assert _entries(x) == k["labels"], lab
        ent = _tok(x, r"\{\\pard[^\n{]*\{\\field\{\\\*\\fldinst HYPERLINK")
        li = [int(m.group(1)) if (m := re.search(r"\\li([0-9]+)", e)) else 0 for e in ent]
        assert li == k["li"], lab
        heads = _tok(x, r"\{\\pard\\b\\fs22 ([^\\]*)\\par\}")
        assert heads == k["heads"], lab
        body = list(dict.fromkeys(_tok(x, r"body ([PQR])")))
        assert body == k["body"], lab
        toc = len(k["labels"]) > 0
        assert len(_tok(x, r"\\bkmkstart ")) == (3 if toc else 0), lab
        assert (len(_tok(x, r"\\outlinelevel")) > 0) == toc, lab
        assert ("Table of Contents" in x) == toc, lab
        assert ("\\tldot" in x) == (toc and r["leader"] == "dot"), lab
        assert ("\\fs44 Example Pharma STUDY-01 Tables" in x) == r["cover"], lab
        # both bands of the file of two sections are kept
        assert "First band R" in x and "Second band R" in x, lab
