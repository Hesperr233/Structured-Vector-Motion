"""Publish completed local bundles without replacing an existing destination."""

from __future__ import annotations

import ctypes
import errno
import os
import sys
from pathlib import Path


def publish_directory(staging: Path, output: Path) -> None:
    """Atomically move a staged directory to an absent path on the same filesystem."""
    if os.name == "nt":
        os.rename(staging, output)
        return

    source, destination = os.fsencode(staging), os.fsencode(output)
    if b"\0" in source or b"\0" in destination:
        raise ValueError("embedded null byte")

    # Plain POSIX rename can replace an empty directory that arrived during staging.
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        if sys.platform == "linux":
            rename = libc.renameat2
            rename.argtypes = (
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_uint,
            )
            at_fdcwd, rename_noreplace = -100, 1
            result = rename(at_fdcwd, source, at_fdcwd, destination, rename_noreplace)
        elif sys.platform == "darwin":
            rename = libc.renamex_np
            rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
            rename_excl = 0x00000004
            result = rename(source, destination, rename_excl)
        else:
            raise OSError(
                errno.ENOTSUP, "Atomic no-replace directory rename is unavailable", output
            )
    except AttributeError as exc:
        raise OSError(
            errno.ENOTSUP, "Atomic no-replace directory rename is unavailable", output
        ) from exc
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), staging, None, output)
