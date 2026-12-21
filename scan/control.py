"""Zrušenie skenu a beh `du` tak, aby sa dal zastaviť."""

from __future__ import annotations

import subprocess
import threading
from collections.abc import Sequence


class ScanCancelled(Exception):
    """Sken bol zrušený používateľom."""


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._procs: list[subprocess.Popen] = []

    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self.cancelled():
            raise ScanCancelled()

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            procs = list(self._procs)
        for proc in procs:
            if proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass

    def run(self, args: Sequence[str], timeout: float) -> subprocess.CompletedProcess:
        self.check()
        proc = subprocess.Popen(
            list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        with self._lock:
            self._procs.append(proc)
        try:
            try:
                stdout, stderr = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                raise
            self.check()
            return subprocess.CompletedProcess(list(args), proc.returncode or 0, stdout, stderr)
        finally:
            with self._lock:
                if proc in self._procs:
                    self._procs.remove(proc)
