"""Register bundled fonts for this process so Tk can use them."""

from __future__ import annotations

import ctypes
import sys
from ctypes import POINTER, byref, c_bool, c_char_p, c_long, c_void_p
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONT_FILES = (
    "IBMPlexSans-Regular.ttf",
    "IBMPlexSans-SemiBold.ttf",
    "IBMPlexSans-Bold.ttf",
    "IBMPlexMono-Regular.ttf",
    "LibreBodoni-Regular.ttf",
    "LibreBodoni-Bold.ttf",
)

_REGISTERED = False


def register_bundled_fonts() -> bool:
    """Load OFL fonts into the current process. Safe to call more than once."""
    global _REGISTERED
    if _REGISTERED:
        return True
    if sys.platform != "darwin":
        return False
    paths = [FONT_DIR / name for name in FONT_FILES if (FONT_DIR / name).is_file()]
    if not paths:
        return False
    try:
        cf = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        ct = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreText.framework/CoreText")
    except OSError:
        return False

    cf.CFURLCreateFromFileSystemRepresentation.restype = c_void_p
    cf.CFURLCreateFromFileSystemRepresentation.argtypes = [c_void_p, c_char_p, c_long, c_bool]
    cf.CFRelease.argtypes = [c_void_p]
    ct.CTFontManagerRegisterFontsForURL.restype = c_bool
    ct.CTFontManagerRegisterFontsForURL.argtypes = [c_void_p, ctypes.c_uint32, POINTER(c_void_p)]

    loaded = 0
    for path in paths:
        raw = str(path).encode("utf-8")
        url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
        if not url:
            continue
        error = c_void_p()
        ok = ct.CTFontManagerRegisterFontsForURL(url, 1, byref(error))
        cf.CFRelease(url)
        if ok or error.value:
            loaded += 1
    _REGISTERED = loaded > 0
    return _REGISTERED
