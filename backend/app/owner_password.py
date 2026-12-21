"""擁有者專用的密碼驗證資料，不沿用密碼作為登入憑證的簽署密鑰。"""

import json
import re
import secrets
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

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


def new_record(password):
    text = normalize(password)
    if not text:
        raise ValueError("請設定 15 至 128 個字元的密碼，可使用中文和空格。")
    return json.dumps(
        {"version": 1, "password_hash": hasher.hash(text), "session_key": secrets.token_urlsafe(36)}
    )


def parse_record(raw):
    if not isinstance(raw, str):
        return None
    # 只在尚未自訂密碼時接受既有系統產生的單一登入密鑰。
    if re.fullmatch(r"[a-zA-Z0-9]{48}", raw):
        return raw, None
    try:
        data = json.loads(raw)
        if (
            isinstance(data, dict)
            and data["version"] == 1
            and re.fullmatch(r"[a-zA-Z0-9_-]{48}", data["session_key"])
            and isinstance(data["password_hash"], str)
            and data["password_hash"].startswith("$argon2id$")
        ):
            return data["session_key"], data["password_hash"]
    except (ValueError, KeyError, TypeError):
        return None
    return None


def verify(record, password):
    key, password_hash = record
    if password_hash is None:
        return (
            isinstance(password, str)
            and len(password) == 48
            and password.isascii()
            and secrets.compare_digest(key, password)
        )
    text = normalize(password)
    try:
        return bool(text) and hasher.verify(password_hash, text)
    except (VerificationError, InvalidHashError):
        return False
