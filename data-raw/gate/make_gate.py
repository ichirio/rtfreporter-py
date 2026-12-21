"""Write PARITY_GATE.md: the 0.8.0 parity gate against the R package.

The page is generated; never edit it by hand.  Its inputs:

- ``data-raw/gate/r_tests.csv``  -- every R test file (tests/testthat/test-*.R)
  set against the Python test file(s) covering it, with a status and reason;
- ``data-raw/gate/r_blocks.csv`` -- the cross-cutting R test files
  (tm-*, cov-*, coverage-*, validation-*), one row per test block: covered by
  a named Python test (complete, reviewed) or partly, or to port (P5d), or out
  of scope / R-only; ``data-raw/gate/p5d_<batch>_status.csv`` (written by each
  P5d batch: r_file, test_name, new_status = ported | covered-complete |
  skipped, python_test, note) is read over it;
- ``data-raw/gate/reports.csv``  -- every RTF report of R's samples
  (inst/rtf-examples), showcase (inst/rtf-examples/showcase) and articles
  (vignettes/), set against the Python result;
- the R repository at one commit (the test counts, read with ``git show``);
- this repository's tests (the counts, from ``pytest --collect-only``).

Usage (from the repository root):

    python data-raw/gate/make_gate.py --r-repo ../rtfreporter --r-ref <sha>

``--check`` fails (exit 1) when a mapping row is missing or stale instead of
writing the page.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "PARITY_GATE.md")

TEST_STATUS = {
    "ported": "ported",
    "p5b": "P5b, in progress",
    "out_of_scope": "not ported: ARD / table_plan, out of scope for 0.8.x",
    "r_only": "not ported: R-only",
    "r_difference": "not ported: an r-differences row",
    "p5d": "cross-cutting: mapped per block (P5d)",
}
BLOCK_STATUS = {
    "ported": "ported (P5d)",
    "covered": "covered by a Python test (complete, reviewed)",
    "partial": "partly covered: some of R's assertions are missing (to complete in P5d)",
    "to_port": "to port (P5d)",
    "skipped": "skipped in P5d (reason given)",
    "out_of_scope": "out of scope: ARD / table_plan",
    "r_only": "R-only",
}
REPORT_STATUS = {
    "identical": "byte-identical",
    "differs": "differs (accepted reason)",
    "figure": "byte-identical outside the picture",
    "fixed": "byte-identical after a Python fix",
    "out_of_scope": "out of scope: ARD / table_plan",
    "r_only": "out of scope: R-only table source",
    "waits_p5c": "waits for P5c (multi-data-frame rtftable)",
    "pending": "not compared yet",
    "open": "differs: open, waiting for the maintainer's decision",
    "bug": "differs: bug, no accepted reason (unresolved)",
}
SOURCES = [("sample", "Samples (inst/rtf-examples)"),
           ("showcase", "Showcase (inst/rtf-examples/showcase)"),
           ("article", "Articles (vignettes/)")]


# a P5d batch's data-raw/gate/p5d_<batch>_status.csv: new_status -> ours
P5D_STATUS = {"ported": "ported", "covered-complete": "covered", "skipped": "skipped"}


def read_blocks():
    """r_blocks.csv, with the P5d batches' p5d_<batch>_status.csv rows over it."""
    blocks = read_csv("r_blocks.csv")
    at = {(b["r_file"], b["test_name"]): b for b in blocks}
    errors = []
    for f in sorted(glob.glob(os.path.join(HERE, "p5d_*_status.csv"))):
        for u in read_csv(os.path.basename(f)):
            b = at.get((u["r_file"], u["test_name"]))
            if b is None or u["new_status"] not in P5D_STATUS:
                errors.append(f"{os.path.basename(f)}: {u['r_file']} / {u['test_name']}: "
                              f"no such block, or unknown new_status {u['new_status']!r}")
                continue
            b["status"] = P5D_STATUS[u["new_status"]]
            b["python_test"] = u["python_test"] if b["status"] != "skipped" else ""
            b["reason"] = u["note"] or b["reason"]
    return blocks, errors


def read_csv(name):
    with open(os.path.join(HERE, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def r_test_counts(repo, ref):
    """{file stem without 'test-': number of test_that() blocks} at ref."""
    names = subprocess.run(
        ["git", "-C", repo, "ls-tree", "--name-only", ref, "tests/testthat/"],
        check=True, capture_output=True, text=True).stdout.split()
    counts = {}
    pat = re.compile(r"^\s*test_that\(", re.M)
    for path in names:
        base = os.path.basename(path)
        if not (base.startswith("test-") and base.endswith(".R")):
            continue
        src = subprocess.run(["git", "-C", repo, "show", f"{ref}:{path}"],
                             check=True, capture_output=True, text=True,
                             encoding="utf-8").stdout
        counts[base[5:-2]] = len(pat.findall(src))
    return counts


def py_test_counts():
    """{test file name: collected tests}."""
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
         "tests"], cwd=ROOT, capture_output=True, text=True).stdout
    counts = collections.Counter()
    for line in out.splitlines():
        if "::" in line:
            counts[os.path.basename(line.split("::", 1)[0])] += 1
            # each test function too ("file.py::name"), without its parameters
            f, name = line.split("::", 1)
            counts.setdefault("::".join([os.path.basename(f), name.split("[")[0]]), 0)
    return counts


def resolve_sha(repo, ref):
    return subprocess.run(["git", "-C", repo, "rev-parse", ref], check=True,
                          capture_output=True, text=True).stdout.strip()


def check(tests, blocks, reports, rcount, pycount):
    errors = []
    mapped = {r["r_file"] for r in tests}
    for f in sorted(set(rcount) - mapped):
        errors.append(f"R test file test-{f}.R has no row in r_tests.csv")
    for f in sorted(mapped - set(rcount)):
        errors.append(f"r_tests.csv row {f} names no R test file")
    for r in tests:
        if r["status"] not in TEST_STATUS:
            errors.append(f"{r['r_file']}: unknown status {r['status']!r}")
        if r["status"] == "ported":
            for p in filter(None, r["python"].split(";")):
                if p not in pycount:
                    errors.append(f"{r['r_file']}: {p} collects no test")
        elif r["status"] == "p5b":
            # a merged batch is noticed: its port is test_r_<name>.py
            port = "test_r_" + r["r_file"].replace("-", "_") + ".py"
            if port in pycount:
                errors.append(f"{r['r_file']}: {port} exists; set the row to ported")
        elif not r["reason"]:
            errors.append(f"{r['r_file']}: a {r['status']} row needs its reason")
    per_file = collections.Counter(b["r_file"] for b in blocks)
    for r in tests:
        if r["status"] == "p5d" and per_file[r["r_file"]] != rcount.get(r["r_file"], 0):
            errors.append(f"{r['r_file']}: r_blocks.csv has {per_file[r['r_file']]} rows, "
                          f"R has {rcount.get(r['r_file'], 0)} blocks")
    for b in blocks:
        if b["status"] not in BLOCK_STATUS:
            errors.append(f"{b['r_file']} / {b['test_name']}: unknown status {b['status']!r}")
        if b["status"] in ("covered", "partial", "ported"):
            for t in filter(None, (x.strip() for x in b["python_test"].split(";"))):
                t = t.removeprefix("tests/")
                f = t.split("::")[0]
                if f not in pycount:
                    errors.append(f"{b['r_file']} / {b['test_name']}: {f} collects no test")
                elif "::" in t and t.split("[")[0] not in pycount:
                    errors.append(f"{b['r_file']} / {b['test_name']}: no test {t}")
    for r in reports:
        if r["status"] not in REPORT_STATUS:
            errors.append(f"{r['report']}: unknown status {r['status']!r}")
        if r["status"] in ("identical", "differs", "fixed", "figure", "open"):
            g = os.path.join(ROOT, r["golden"]) if r["golden"] else ""
            if not g or not os.path.isfile(g):
                errors.append(f"{r['page']} {r['report']}: golden {r['golden']!r} is missing")
        if r["status"] in ("differs", "out_of_scope", "r_only", "bug", "open") and not r["reason"]:
            errors.append(f"{r['page']} {r['report']}: a {r['status']} row needs its reason")
    return errors


def link_reason(text):
    # "r-differences.md#anchor (...)" -> a link to the docs page
    return re.sub(r"r-differences\.md(#[\w-]+)?",
                  lambda m: f"[r-differences{m.group(1) or ''}](docs/r-differences.md{m.group(1) or ''})",
                  text)


def write(tests, blocks, reports, rcount, pycount, sha, today, progress):
    L = []
    w = L.append
    w("# Parity gate for 0.8.0: R tests and R reports")
    w("")
    w("<!-- Generated by data-raw/gate/make_gate.py from data-raw/gate/*.csv; "
      "do not edit by hand. -->")
    w("")
    w(f"- **R:** rtfreporter `{sha}` (the goldens and the test counts).")
    w(f"- **Python:** this branch; {sum(pycount.values())} tests collected.")
    w(f"- **Generated:** {today}.  Status: {progress}.")
    w("- The rule: Python runs R's tests and writes the same report bytes. "
      "Where it cannot, the reason is a row of "
      "[Differences from the R package](docs/r-differences.md).")
    w("")
    # ---- summary
    w("## Summary")
    w("")
    st = collections.Counter()
    sn = collections.Counter()
    for r in tests:
        st[r["status"]] += 1
        sn[r["status"]] += rcount.get(r["r_file"], 0)
    w("| R tests | files | test_that blocks |")
    w("|---|---:|---:|")
    for k, label in TEST_STATUS.items():
        if st[k]:
            w(f"| {label} | {st[k]} | {sn[k]} |")
    w(f"| **all** | **{len(tests)}** | **{sum(rcount.values())}** |")
    w("")
    p5d = {r["r_file"] for r in tests if r["status"] == "p5d"}
    bs = collections.Counter(b["status"] for b in blocks if b["r_file"] in p5d)
    w("| cross-cutting blocks (P5d) | blocks |")
    w("|---|---:|")
    for k, label in BLOCK_STATUS.items():
        w(f"| {label} | {bs[k]} |")
    w(f"| **all** | **{sum(bs.values())}** |")
    w("")
    w("| R reports | " + " | ".join(lab.split(" (")[0] for _, lab in SOURCES) + " | all |")
    w("|---|" + "---:|" * (len(SOURCES) + 1))
    by = collections.Counter((r["source"], r["status"]) for r in reports)
    for k, label in REPORT_STATUS.items():
        n = [by[(s, k)] for s, _ in SOURCES]
        if sum(n):
            w(f"| {label} | " + " | ".join(map(str, n)) + f" | {sum(n)} |")
    tot = [sum(by[(s, k)] for k in REPORT_STATUS) for s, _ in SOURCES]
    w("| **all** | " + " | ".join(f"**{n}**" for n in tot) + f" | **{sum(tot)}** |")
    w("")
    # ---- tests
    w("## 1. R tests")
    w("")
    w("One row per R test file (`tests/testthat/test-<name>.R`).  "
      "\"Python tests\" counts the tests collected from the named files.")
    w("")
    w("| R test file | R tests | status | Python file(s) | Python tests | reason |")
    w("|---|---:|---|---|---:|---|")
    for r in sorted(tests, key=lambda r: r["r_file"]):
        files = [p for p in r["python"].split(";") if p]
        if r["status"] == "p5b":
            pyf, pyn = f"branch `{files[0]}`" if files else "", ""
        elif r["status"] == "p5d":
            c = collections.Counter(b["status"] for b in blocks if b["r_file"] == r["r_file"])
            pyf = ", ".join(f"{c[k]} {k.replace('_', ' ')}" for k in BLOCK_STATUS if c[k])
            pyn = ""
        else:
            pyf = ", ".join(f"`{p}`" for p in files)
            pyn = str(sum(pycount.get(p, 0) for p in files)) if files else ""
        w(f"| {r['r_file']} | {rcount.get(r['r_file'], 0)} | {TEST_STATUS[r['status']]} "
          f"| {pyf} | {pyn} | {link_reason(r['reason'])} |")
    w("")
    # ---- P5d blocks
    w("### Cross-cutting files, block by block (P5d)")
    w("")
    w("The files above marked P5d, one row per `test_that()` block, from "
      "`data-raw/gate/r_blocks.csv`, updated by the P5d batches' "
      "`data-raw/gate/p5d_<batch>_status.csv`.  \"Covered\" means a reviewer found "
      "that a Python test checks the same behaviour with every assertion of R's "
      "block (the same input and the same expected value or property), not only "
      "the same function.  A block a Python test checks only in part, or that "
      "no reviewer has checked yet, is \"partly covered\": the table never "
      "claims more than was checked.")
    w("")
    w("| R test file | R test | status | Python test | reason |")
    w("|---|---|---|---|---|")
    for b in blocks:
        if b["r_file"] not in p5d:
            continue
        name = b["test_name"].replace("|", "\\|")
        why = b["reason"].replace("|", "\\|")
        pt = f"`{b['python_test']}`" if b["python_test"] else ""
        w(f"| {b['r_file']} | {name} | {BLOCK_STATUS[b['status']]} | {pt} | {why} |")
    w("")
    # ---- reports
    w("## 2. R reports")
    w("")
    w("One row per RTF file R's code writes.  An article's reports are the "
      "files its chunks write when the page is knitted (each table it shows "
      "through its hidden `.keep()`, and each `generate_rtfreport()` file).  "
      "The goldens are R's output at the commit above, written by "
      "`data-raw/xcheck/gate_*_r.R`; the tests compare Python's bytes with them "
      "(`tests/test_gate_*_vs_r.py`, in CI with no R).  A figure whose picture "
      "R draws with ggplot2 or R graphics passes when every byte outside the "
      "picture data is R's: only the embedded picture may differ "
      "([r-differences](docs/r-differences.md#pictures-drawn-by-each-ecosystem-case-1-cannot-be-the-same)).")
    for s, lab in SOURCES:
        w("")
        w(f"### {lab}")
        w("")
        w("| page | report | status | golden | Python counterpart | reason / pages |")
        w("|---|---|---|---|---|---|")
        for r in reports:
            if r["source"] != s:
                continue
            g = f"`{r['golden']}`" if r["golden"] else ""
            w(f"| {r['page']} | {r['report']} | {REPORT_STATUS[r['status']]} | {g} "
              f"| {r.get('python', '')} | {link_reason(r['reason'])} |")
    w("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--r-repo", required=True)
    ap.add_argument("--r-ref", required=True)
    ap.add_argument("--progress", default="",
                    help='the status line, e.g. "inventory 100%%, done 12-17"')
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    tests, reports = read_csv("r_tests.csv"), read_csv("reports.csv")
    blocks, berrors = read_blocks()
    rcount = r_test_counts(a.r_repo, a.r_ref)
    pycount = py_test_counts()
    errors = berrors + check(tests, blocks, reports, rcount, pycount)
    for e in errors:
        print("gate:", e, file=sys.stderr)
    if errors:
        return 1
    if a.check:
        return 0
    text = write(tests, blocks, reports, rcount, pycount, resolve_sha(a.r_repo, a.r_ref),
                 a.date, a.progress)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
