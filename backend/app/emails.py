"""電子郵件在儲存與比對前一律轉為同一形式，邀請、啟用與登入不會因大小寫或全形字元而不符。"""

import unicodedata
from typing import Annotated

from pydantic import BeforeValidator, Field

# 合法信箱最長 254 字元；更長的輸入不正規化（NFKC 可能放大十多倍），直接交給長度檢查拒絕。
MAX_INPUT = 320


def normalize_email(value):
    """去除前後空白，經 NFKC 正規化後轉為不分大小寫的形式。"""
    if not isinstance(value, str) or len(value) > MAX_INPUT:
        return value
    # casefold 可能產生未正規化的組合字元，再做一次 NFKC 讓結果穩定。
    return unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", value).strip().casefold())


EmailAddress = Annotated[
    str,
    BeforeValidator(normalize_email),
    Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=200),
]
