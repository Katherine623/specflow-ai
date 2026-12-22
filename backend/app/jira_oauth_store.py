"""Windows 本機使用者的 Jira OAuth 密鑰檔。沒有明文備援。"""

import ctypes
import json
import os
import tempfile
from ctypes import wintypes
from pathlib import Path


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def directory():
    if os.name != "nt" or not os.getenv("LOCALAPPDATA"):
        raise OSError("Windows user profile required")
    folder = Path(os.environ["LOCALAPPDATA"]) / "SpecFlowAI" / "JiraOAuth"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def protect(data, *, decrypt=False):
    api = ctypes.windll.crypt32
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    buf = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buf, ctypes.c_void_p))
    result = Blob()
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows credential storage unavailable")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def get(key):
    path = directory() / (key + ".dpapi")
    if not path.exists():
        return None
    return json.loads(protect(path.read_bytes(), decrypt=True))


def put(key, value):
    folder = directory()
    data = protect(json.dumps(value).encode())
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(path, folder / (key + ".dpapi"))
        finally:
            tmp.close()
            path.unlink(missing_ok=True)
