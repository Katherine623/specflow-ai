"""只更新現有私用站程式。無建立資源、資料庫遷移、調整存取設定的權限。"""

import base64
import hashlib
import io
import json
import mimetypes
import os
import sys
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HANDLERS = {"Analysis": "analyze_batch", "Sync": "synchronize", "Http": "http"}
STABLE = ("logo.svg", "index.html")


def ensure(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode()


def schema(code):
    with zipfile.ZipFile(io.BytesIO(code)) as package:
        files = {
            f: package.read(f).replace(b"\r\n", b"\n")
            for f in package.namelist()
            if f.startswith("migrations/") and f.endswith(".py")
        }
        ensure("migrations/env.py" in files and len(files) > 1, "缺少資料庫版本")
        return files


def download(url):
    with urllib.request.urlopen(url, timeout=40) as response:
        return response.read()


class Site:
    def __init__(self, targets, fn, s3, cf):
        self.names = targets["functions"]
        self.bucket = targets["bucket"]
        self.dist = targets["distribution"]
        self.fn, self.s3, self.cf = fn, s3, cf

    def existing(self, code):
        migrations = schema(code)
        backup = {}
        versions = {}
        for key, handler in HANDLERS.items():
            result = self.fn.get_function(FunctionName=self.names[key])
            conf = result["Configuration"]
            env = conf["Environment"]["Variables"]
            ensure(
                conf["Handler"] == "app.aws_entry." + handler
                and conf["Runtime"] == "python3.12"
                and conf["LastUpdateStatus"] == "Successful"
                and env.get("APP_ENV") == "private_demo"
                and env.get("SPECFLOW_LAMBDA") == "1"
                and (
                    key != "Http"
                    or (
                        env.get("SITE_ENABLED") == "true"
                        and env.get("OWNER_SECRET_ARN")
                    )
                ),
                "站台設定或函式狀態不符",
            )
            checksum = conf["CodeSha256"]
            if checksum not in versions:
                old = download(result["Code"]["Location"])
                ensure(digest(old) == checksum, "舊版雜湊不符")
                ensure(
                    schema(old) == migrations,
                    "資料庫版本有變更，請先審核並另行部署遷移",
                )
                versions[checksum] = old
            backup[key] = (versions[checksum], conf["RevisionId"])
        return backup

    def read(self, key):
        result = self.s3.get_object(Bucket=self.bucket, Key=key)
        return result["Body"].read(), result["ETag"]

    def asset(self, path):
        from botocore.exceptions import ClientError

        key = "assets/" + path.name
        data = path.read_bytes()
        try:
            self.s3.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                IfNoneMatch="*",
                ContentType=mimetypes.guess_type(key)[0] or "application/octet-stream",
                CacheControl="public,max-age=31536000,immutable",
            )
        except ClientError as error:
            if error.response["Error"]["Code"] != "PreconditionFailed":
                raise
            ensure(self.read(key)[0] == data, "同名資產內容不同，停止覆寫")

    def publish(self, key, data, etag):
        return self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            IfMatch=etag,
            ContentType="text/html; charset=utf-8"
            if key == "index.html"
            else "image/svg+xml",
            CacheControl="no-cache",
        )["ETag"]

    def invalidate(self):
        paths = ["/", "/index.html", "/logo.svg"]
        request = self.cf.create_invalidation(
            DistributionId=self.dist,
            InvalidationBatch={
                "Paths": {"Quantity": len(paths), "Items": paths},
                "CallerReference": str(uuid.uuid4()),
            },
        )
        self.cf.get_waiter("invalidation_completed").wait(
            DistributionId=self.dist,
            Id=request["Invalidation"]["Id"],
            WaiterConfig={"Delay": 5, "MaxAttempts": 48},
        )

    def state(self, key):
        return self.fn.get_function_configuration(FunctionName=self.names[key])

    def update(self, key, code, revision):
        self.fn.update_function_code(
            FunctionName=self.names[key], ZipFile=code, RevisionId=revision
        )
        self.fn.get_waiter("function_updated_v2").wait(
            FunctionName=self.names[key], WaiterConfig={"Delay": 2, "MaxAttempts": 60}
        )
        ensure(self.state(key)["CodeSha256"] == digest(code), "Lambda 程式驗證失敗")

    def release(self, folder):
        code = (folder / "lambda.zip").read_bytes()
        site = folder / "site"
        files = {name: (site / name).read_bytes() for name in STABLE}
        if revision := os.getenv("GITHUB_SHA"):
            ensure(
                f'name="specflow-release" content="{revision}"'.encode() in files["index.html"],
                "前端建置版本與本次提交不符",
            )
        assets = sorted((site / "assets").iterdir())
        ensure(
            assets and all(x.is_file() and not x.is_symlink() for x in assets),
            "前端檔案不完整",
        )
        ensure(
            b"/assets/" in files["index.html"] and len(code) < 50 * 1024 * 1024,
            "發行檔案異常",
        )
        backup = self.existing(code)
        previous = {key: self.read(key) for key in STABLE}
        # 帶雜湊的靜態檔先到位，不覆寫仍有使用者開著的舊版資產。
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(self.asset, assets))
        print("已核對站台、資料庫版本和前端靜態檔。", flush=True)
        touched, published = [], {}
        try:
            for key, (old, revision) in backup.items():
                if digest(old) != digest(code):
                    touched.append(key)
                    self.update(key, code, revision)
                    print(f"{key} 更新通過", flush=True)
            for key, data in files.items():
                if data != previous[key][0]:
                    published[key] = self.publish(key, data, previous[key][1])
                ensure(self.read(key)[0] == data, "前端內容驗證失敗")
            self.invalidate()
        except Exception:
            print("更新失敗，嘗試回復這次變更。", flush=True)
            errors = []
            for key in reversed(published):
                try:
                    self.publish(key, previous[key][0], published[key])
                except Exception:  # noqa: BLE001 - 必須繼續嘗試回復其他元件
                    errors.append(key)
            for key in reversed(touched):
                try:
                    current = self.state(key)
                    if current["CodeSha256"] == digest(code):
                        self.update(key, backup[key][0], current["RevisionId"])
                    elif current["CodeSha256"] != digest(backup[key][0]):
                        errors.append(key)
                except Exception:  # noqa: BLE001 - 必須繼續嘗試回復其他元件
                    errors.append(key)
            if published:
                try:
                    self.invalidate()
                except Exception:  # noqa: BLE001 - 必須繼續嘗試回復其他元件
                    errors.append("CloudFront")
            if errors:
                print("請人工核對 " + ", ".join(errors), flush=True)
            raise
        print("新版已發布，Lambda、網站入口以及快取更新均已核對。")


def main():
    import boto3
    from botocore.config import Config

    ensure(
        os.getenv("GITHUB_REF") == "refs/heads/main"
        and os.getenv("GITHUB_EVENT_NAME") == "push",
        "只允許 main 推送",
    )
    config = Config(
        region_name="ap-northeast-1", retries={"max_attempts": 3, "mode": "standard"}
    )
    clients = [
        boto3.client(name, config=config) for name in ("lambda", "s3", "cloudfront")
    ]
    Site(json.loads(os.environ["SPECFLOW_TARGETS"]), *clients).release(Path("release"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - 公開日誌只記錄錯誤類型
        # 不輸出預簽下載網址、資源名稱、請求標頭與憑證。
        msg = (
            getattr(exc, "response", {})
            .get("Error", {})
            .get("Code", type(exc).__name__)
        )
        if type(exc) is RuntimeError:
            msg = str(exc)
        sys.exit("部署未完成：" + msg)
