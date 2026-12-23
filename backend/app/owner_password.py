"""擁有者專用的密碼驗證資料，不沿用密碼作為登入憑證的簽署密鑰。"""

import hashlib
import json
import re
import secrets
import unicodedata
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .emails import normalize_email

STAGE = "SPECFLOW_OWNER"
hasher = PasswordHasher()


def normalize(password):
    if not isinstance(password, str):
        return ""
    text = unicodedata.normalize("NFC", password)
    if (
        not 15 <= len(text) <= 128
        or not text.strip()
        or any(unicodedata.category(c) in ("Cc", "Cs") for c in text)
    ):
        return ""
    return text


@dataclass(frozen=True, repr=False)
class Record:
    key: str
    password_hash: str | None
    email_digest: str | None = None
    initial_version: str | None = None


def email_digest(value):
    """只接受指定信箱。保留點號與加號，避免自動擴大可登入的帳號。"""
    if not isinstance(value, str):
        return None
    # 與工作區帳號相同的正規化；ASCII 信箱的摘要與既有紀錄一致。
    email = normalize_email(value)
    if (
        not email.isascii()
        or len(email) > 254
        or not re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]+", email)
    ):
        return None
    return hashlib.sha256(email.encode("ascii")).hexdigest()


def encode(password_hash, digest=None, initial_version=None):
    data = {
        "version": 2 if digest else 1,
        "password_hash": password_hash,
        "session_key": secrets.token_urlsafe(36),
    }
    if digest:
        data["email_digest"] = digest
        if initial_version:
            data["initial_version"] = initial_version
    return json.dumps(data)


def bind_email(raw, email, source_version):
    """保留密碼，換發工作階段金鑰。系統產生的密碼仍能由原本的本機工具取用。"""
    current = parse_record(raw)
    digest = email_digest(email)
    if not current or not digest or current.email_digest:
        raise ValueError("無法指定登入信箱")
    if current.password_hash:
        return encode(current.password_hash, digest)
    if not isinstance(source_version, str) or not re.fullmatch(r"[a-zA-Z0-9-]{32,64}", source_version):
        raise ValueError("密碼版本無效")
    return encode(hasher.hash(current.key), digest, source_version)


def new_record(password, *, current=None):
    text = normalize(password)
    if not text:
        raise ValueError("請設定 15 至 128 個字元的密碼，可使用中文和空格。")
    return encode(hasher.hash(text), current.email_digest if current else None)


def parse_record(raw):
    if not isinstance(raw, str):
        return None
    # 只在尚未自訂密碼時接受既有系統產生的單一登入密鑰。
    if re.fullmatch(r"[a-zA-Z0-9]{48}", raw):
        return Record(raw, None)
    try:
        data = json.loads(raw)
        if (
            isinstance(data, dict)
            and type(data["version"]) is int
            and re.fullmatch(r"[a-zA-Z0-9_-]{48}", data["session_key"])
            and isinstance(data["password_hash"], str)
            and data["password_hash"].startswith("$argon2id$")
        ):
            key, password_hash = data["session_key"], data["password_hash"]
            if data["version"] == 1 and set(data) == {"version", "session_key", "password_hash"}:
                return Record(key, password_hash)
            if data["version"] == 2 and re.fullmatch(r"[a-f0-9]{64}", data["email_digest"]):
                initial = data.get("initial_version")
                if initial is not None and not re.fullmatch(r"[a-zA-Z0-9-]{32,64}", initial):
                    return None
                return Record(key, password_hash, data["email_digest"], initial)
    except (ValueError, KeyError, TypeError):
        return None
    return None


def verify(record, username, password):
    key, password_hash = record.key, record.password_hash
    identity_ok = (
        secrets.compare_digest(record.email_digest, email_digest(username) or "")
        if record.email_digest
        else username == "owner"
    )
    if password_hash is None:
        return (
            identity_ok
            and isinstance(password, str)
            and len(password) == 48
            and password.isascii()
            and secrets.compare_digest(key, password)
        )
    text = normalize(password)
    try:
        # 相同格式的登入請求均執行密碼驗證，不因信箱不符而略過。
        return bool(text) and hasher.verify(password_hash, text) and identity_ok
    except (VerificationError, InvalidHashError):
        return False
