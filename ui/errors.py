"""Ľudské chybové hlášky pre mac-settings."""

from __future__ import annotations

import errno
from pathlib import Path


def _name(path: str | Path | None) -> str:
    if not path:
        return ""
    return Path(path).name or str(path)


def explain_os_error(exc: OSError, path: str | Path | None = None, action: str = "dokončiť akciu") -> str:
    name = _name(path)
    where = f" pri „{name}“" if name else ""
    code = exc.errno

    if code in {errno.EACCES, errno.EPERM}:
        return (
            f"macOS nedovolil {action}{where}. "
            "Zatvor aplikácie, ktoré tie súbory používajú, alebo v Nastaveniach systému "
            "povoľ plný prístup k disku. Potom to skús znova."
        )
    if code == errno.ENOENT:
        return (
            f"Položka{where} už na disku nie je. "
            "Obnov sken cez ⌘R a vyber ju znova, ak tam ešte bude."
        )
    if code in {errno.EEXIST, errno.ENOTEMPTY}:
        return (
            f"V Koši už je položka s podobným názvom{where}. "
            "Vyprázdni Kôš vo Finderi, alebo ju premenuj, a skús to znova."
        )
    if code == errno.ENOSPC:
        return (
            f"Na disku nie je voľné miesto, preto sa nepodarilo {action}{where}. "
            "Presun do Koša miesto neuvoľní — vyprázdni Kôš vo Finderi."
        )
    if code in {errno.EBUSY, errno.ETXTBSY}:
        return (
            f"Súbor{where} je práve používaný. "
            "Zatvor danú aplikáciu a skús presun znova."
        )
    if code == errno.EROFS:
        return f"Disk je len na čítanie, preto sa nedá {action}{where}."
    if code == errno.EXDEV:
        return (
            f"Položku{where} sa nepodarilo presunúť na iný disk. "
            "Skús to znova, alebo ju presuň ručne vo Finderi."
        )
    detail = exc.strerror or str(exc)
    return f"Nepodarilo sa {action}{where}: {detail}."


def explain_scan_error(exc: BaseException) -> str:
    if isinstance(exc, OSError):
        return explain_os_error(exc, action="dokončiť meranie disku")
    text = str(exc).strip() or exc.__class__.__name__
    return f"Sken sa zastavil: {text}. Skús Obnoviť sken cez ⌘R."


def explain_trash_errors(errors: list[str], moved: int, total: int) -> str:
    if moved and errors:
        head = f"Do Koša sa podarilo dať {moved} z {total} položiek."
    elif errors:
        head = "Do Koša sa nepodarilo presunúť nič."
    else:
        head = f"Do Koša išlo {moved} položiek."
    details = " ".join(errors[:3])
    extra = f" Ďalšie chyby: {len(errors) - 3}." if len(errors) > 3 else ""
    return f"{head} {details}{extra} Nič sa nemazalo natvrdo.".strip()
