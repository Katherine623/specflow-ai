"""檢查 Jira 唯讀沙箱。預設僅驗證 Mock，Live 需顯式參數與伺服器授權。"""

import argparse
from types import SimpleNamespace

from .db import env
from .jira_read import ReadFailure, read_live, read_mock


def main():
    parser = argparse.ArgumentParser(description="SpecFlow Jira 唯讀驗證")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--key")
    args = parser.parse_args()
    if args.live:
        if not args.key:
            parser.error("請以 --key 指定已授權的沙箱工單")
        org = SimpleNamespace(slug=env("LIVE_ORG", "primary"))
        issue = SimpleNamespace(
            key=args.key, remote=env("JIRA_BASE_URL", "").rstrip("/") + "/" + env("JIRA_PROJECT_KEY", "")
        )
        try:
            data = read_live(org, issue, probe=True)
        except ReadFailure as error:
            raise SystemExit("Jira 檢查失敗 · " + error.code) from None
        print("Live · 身分、專案、瀏覽權限、工單欄位檢查成功", len(data))
    else:
        data = read_mock(
            SimpleNamespace(key="SPEC-101", id="test"),
            SimpleNamespace(
                requirement_id="test",
                result={"priority": {"value": "Should Have"}, "jira": {"summary": "工單欄位檢查"}},
            ),
            SimpleNamespace(remote_updated_at=None),
            "normal",
        )
        print("內建工單追蹤 · 本機欄位檢查成功", len(data))


if __name__ == "__main__":
    main()
