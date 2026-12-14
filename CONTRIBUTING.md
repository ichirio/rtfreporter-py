# Contributing to rtfreporter (Python)

Thanks for your interest in improving `rtfreporter`.  This is a focused,
opinionated toolkit for one clinical TFL house style — contributions that keep
that scope small and the RTF output faithful are the most welcome.

## Ground rule: the same as the R package first

The project lead's rule (2026-12-12):

> 基本R版と同じにするのが第１選択肢です。対象パケージがないなど、同じにできない場合に、Pythonのコミュニティで求められているものPythonらしさを考えます。同じにできるところは基本同じにして、コネペアでテストするのが大切です。これはグランドルールです。まずはR版と同じ機能です。できない所だけPythonらしく。

> R版とは同じにできないもの、R版と同じ仕様にするとPython使いずらい、Pythonのマナーに反する　⇒　Pythonならではで設計を検討　です。Pythonでも自然に使えるものはR版の移植をします。

In practice:

- **Port from R whatever is natural in Python.** Use the same function names, argument names and positional order, defaults, behaviour and output. Check them against R with the cross-check (`tests/test_xcheck_vs_r.py` and the other `*_vs_r` tests, byte-identical RTF) and the formals test (`tests/test_r_formals_parity.py`).
- **A Python-specific design is allowed in three cases only:**
  1. **Cannot be the same.** R's form cannot exist in Python, e.g. `...`, argument names with a dot such as `.plan`, or R graphics devices with no Python counterpart.
     A value Python cannot do is not offered as a choice: the argument keeps R's name and takes only the values Python can do (any other value is a plain invalid-value error), and the R-only values are named once, in `docs/r-differences.md`, not in the type hints or the docstrings' lists of choices.
  2. **Awkward in Python.** R's form would be hard to use from Python.
  3. **Against Python conventions.** R's form would break Python's manners.
- **Each exception names its case (1, 2 or 3) and its reason.** List it in `docs/r-differences.md` and in the formals test's known list, and test it.
- **The ARD builders** (`rtfreporter.ard`) are new. R rtfreporter has none, so they fall under case 1. They follow the decided design and keep cards / cardx's data shapes and the cards oracle.
- **`normalize_ard()` and the plan layer** (`table_plan()`, `plan_*`) use R's names and behaviour, except for the listed cases.

## Development setup

Create a virtual environment **outside** any slow network/bind mount, then
install in editable mode with the dev extras:

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev,docs]"
```

## Running the checks

```bash
ruff check .          # lint
pytest -q             # tests
mkdocs build          # docs build (must succeed with no errors)
```

`pytest -q` must be green before you open a pull request.

## Guidelines

- **Faithful RTF semantics matter most.** When porting behaviour from the R
  package, match the emitted RTF tokens rather than the exact R API.
- **Test the output structure, not brittle whole-file equality.** Assert on the
  presence/shape of RTF tokens (`\trowd`, `\cellx`, `\clbrdrb`, …).
- **Type hints and docstrings** on every public symbol; snake_case, dataclasses.
- Keep the public surface documented in `docs/` and exported from
  `rtfreporter/__init__.py`.

## Releasing

Releases are published to PyPI by GitHub Actions with Trusted Publishing; the
maintainer's steps are in [docs/releasing.md](docs/releasing.md).

## Reporting issues

Please include the input data, the code you ran, and either the generated RTF
or a description of how it renders in your word processor.

## Code of Conduct

Be kind and constructive.  We follow the spirit of the
[Contributor Covenant](https://www.contributor-covenant.org/).
