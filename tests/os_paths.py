"""The goldens were written on Linux: a program path in them is ``/studies/...``.
On Windows ``{PROGRAM_FULL}`` is that path with a drive and backslashes, as R
gives it there too, so the comparison puts it back in the Linux form."""

import re
import sys

_WIN_PATH = re.compile(r"[A-Za-z]:((?:\\\\[\w.-]+)+)")


def linux_paths(rtf: str) -> str:
    """The RTF with each Windows program path in the Linux form (Windows only)."""
    if sys.platform != "win32":
        return rtf
    return _WIN_PATH.sub(lambda m: m.group(1).replace("\\\\", "/"), rtf)
