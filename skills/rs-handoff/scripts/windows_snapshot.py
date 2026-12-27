"""Exclusive snapshot creation on Windows, which lacks os.open(dir_fd=...)."""
from __future__ import annotations

import ctypes
import os
import stat
from contextlib import ExitStack
from ctypes import wintypes
from pathlib import Path


def write_exclusive(target: Path, content: str) -> None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    # Pin each resolved directory against rename until exclusive creation completes.
    # No FILE_SHARE_DELETE. Open reparse points themselves, then reject them.
    share_read_write = 0x1 | 0x2
    open_existing = 3
    directory_flags = 0x02000000 | 0x00200000
    with ExitStack() as stack:
        for folder in reversed(target.parents):
            if folder == folder.parent:
                continue
            handle = create(str(folder), 0, share_read_write, None, open_existing, directory_flags, None)
            if handle == wintypes.HANDLE(-1).value:
                raise ctypes.WinError(ctypes.get_last_error())
            stack.callback(close, handle)
            info = folder.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError("snapshot directory cannot be a reparse point")
        if target.parent.resolve() != target.parent:
            raise ValueError("snapshot directory changed during validation")
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_BINARY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
