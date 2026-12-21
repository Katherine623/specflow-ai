"""以本機遮蔽視窗設定站台擁有者密碼。絕不接收命令列密碼。"""

import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = "SPECFLOW_OWNER"


def connect():
    import boto3

    cfg = json.loads((ROOT / ".local/owner-site.json").read_text(encoding="utf-8-sig"))
    aws = boto3.Session(profile_name="default", region_name="ap-northeast-1")
    account = aws.client("sts").get_caller_identity()["Account"]
    suffix = str(cfg["AccountSuffix"])
    if not (len(suffix) == 4 and suffix.isdigit() and account.endswith(suffix)):
        raise ValueError("帳號不符")
    stack = aws.client("cloudformation").describe_stacks(StackName="specflow-showcase")[
        "Stacks"
    ][0]
    outputs = {row["OutputKey"]: row["OutputValue"] for row in stack["Outputs"]}
    params = {row["ParameterKey"]: row["ParameterValue"] for row in stack["Parameters"]}
    if (
        outputs["SiteUrl"] != cfg["SiteUrl"]
        or params["DemoWorkspace"] != "true"
        or params["EnableSite"] != "true"
    ):
        raise ValueError("站台不符")
    client = aws.client("secretsmanager")
    secret = outputs["AdminSecretArn"]
    versions = client.describe_secret(SecretId=secret)["VersionIdsToStages"]
    (previous,) = [version for version, stages in versions.items() if STAGE in stages]
    return client, secret, previous


def save(client, secret, previous, record):
    # 先寫入獨立候選版本。比對舊版本後才切換，不移動 AWSCURRENT。
    version = str(uuid.uuid4())
    label = "candidate-" + version
    client.put_secret_value(
        SecretId=secret,
        SecretString=record,
        ClientRequestToken=version,
        VersionStages=[label],
    )
    try:
        client.update_secret_version_stage(
            SecretId=secret,
            VersionStage=STAGE,
            MoveToVersionId=version,
            RemoveFromVersionId=previous,
        )
    finally:
        client.update_secret_version_stage(
            SecretId=secret, VersionStage=label, RemoveFromVersionId=version
        )


def run():
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    sys.path.insert(0, str(ROOT / "backend"))
    sys.path.append(str(ROOT / ".local/deploy-lib"))
    from app.owner_password import new_record, normalize

    if sys.argv[1:] == ["--check"]:
        connect()
        print("帳號、站台及登入版本已確認，未變更密碼。")
        return
    if len(sys.argv) != 1:
        raise SystemExit("此工具不接受密碼參數。")
    root = tk.Tk()
    root.withdraw()
    title = "SpecFlow AI · 設定私人網站密碼"
    try:
        target = connect()
        first = simpledialog.askstring(
            title,
            "帳號 owner。輸入 15 至 128 個字元，可含中文或空格。",
            show="*",
            parent=root,
        )
        if first is None:
            return
        if not normalize(first):
            messagebox.showerror(title, "長度或格式不符，未變更密碼。", parent=root)
            return
        again = simpledialog.askstring(
            title,
            "再次輸入後按確定，立即更新 AWS 登入密碼並讓舊登入失效。",
            show="*",
            parent=root,
        )
        if again is None:
            return
        if first != again:
            messagebox.showerror(title, "兩次輸入不同，未變更密碼。", parent=root)
            return
        save(*target, new_record(first))
        messagebox.showinfo(
            title, "密碼已更新。請用 owner 及新密碼重新登入。", parent=root
        )
    except Exception:  # noqa: BLE001 - 不顯示 AWS 機密或帳號
        messagebox.showerror(
            title,
            "無法確認更新結果。請核對 AWS 登入和站台設定，再確認密碼版本。",
            parent=root,
        )
    finally:
        root.destroy()


if __name__ == "__main__":
    try:
        run()
    except Exception as error:  # noqa: BLE001 - 不顯示 AWS 機密或帳號
        sys.exit(type(error).__name__)
