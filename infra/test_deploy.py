"""部署流程只使用記憶體替身，不連線。"""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import deploy
import owner_settings
import upgrade_backend


def package(version, migration=b"first"):
    content = BytesIO()
    with ZipFile(content, "w") as z:
        z.writestr("app/aws_entry.py", version)
        z.writestr("migrations/env.py", b"env")
        z.writestr("migrations/versions/first.py", migration)
    return content.getvalue()


class ReleaseTests(TestCase):
    def setUp(self):
        env = patch.dict("os.environ", GITHUB_SHA="")
        env.start()
        self.addCleanup(env.stop)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.old = package("old")
        self.new = package("new")
        (self.folder / "lambda.zip").write_bytes(self.new)
        root = self.folder / "site"
        (root / "assets").mkdir(parents=True)
        (root / "assets/app.js").write_bytes(b"script")
        (root / "index.html").write_bytes(b"/assets/app.js")
        (root / "logo.svg").write_bytes(b"logo")
        self.fn = Mock()
        self.s3 = Mock()
        self.cf = Mock()
        self.cf.create_invalidation.return_value = {"Invalidation": {"Id": "ok"}}
        self.files = {"index.html": b"old index", "logo.svg": b"old logo"}
        self.code = {key: self.old for key in deploy.HANDLERS}
        self.log = []
        self.owner = True

        def config(FunctionName):
            return {
                "Handler": "app.aws_entry." + deploy.HANDLERS[FunctionName],
                "Runtime": "python3.12",
                "LastUpdateStatus": "Successful",
                "RevisionId": "revision",
                "CodeSha256": deploy.digest(self.code[FunctionName]),
                "Environment": {
                    "Variables": {
                        "APP_ENV": "private_demo",
                        "SPECFLOW_LAMBDA": "1",
                        "SITE_ENABLED": "true",
                        "OWNER_SECRET_ARN": self.owner,
                    }
                },
            }

        def update(FunctionName, ZipFile, RevisionId):
            self.assertEqual(RevisionId, "revision")
            self.log.append(FunctionName)
            self.code[FunctionName] = ZipFile

        def write(Key, Body, **kw):
            self.assertEqual(kw["IfMatch"], deploy.digest(self.files[Key]))
            self.log.append(Key)
            self.files[Key] = Body
            return {"ETag": deploy.digest(Body)}

        self.fn.get_function.side_effect = lambda FunctionName: {
            "Configuration": config(FunctionName),
            "Code": {"Location": "mock"},
        }
        self.fn.get_function_configuration.side_effect = config
        self.fn.update_function_code.side_effect = update
        self.s3.get_object.side_effect = lambda Key, Bucket: {
            "Body": BytesIO(self.files[Key]),
            "ETag": deploy.digest(self.files[Key]),
        }
        self.s3.put_object.side_effect = write
        self.site = deploy.Site(
            {
                "functions": {key: key for key in deploy.HANDLERS},
                "bucket": "demo",
                "distribution": "cdn",
            },
            self.fn,
            self.s3,
            self.cf,
        )
        self.site.asset = lambda path: self.log.append(path.name)
        patcher = patch.object(deploy, "download", return_value=self.old)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_static_entry_point_last(self):
        self.site.release(self.folder)
        self.assertEqual(
            self.log, ["app.js", "Analysis", "Sync", "Http", "logo.svg", "index.html"]
        )
        self.assertTrue(all(v == self.new for v in self.code.values()))
        self.cf.create_invalidation.assert_called_once()

    def test_wrong_commit_stops_before_any_upload(self):
        with (
            patch.dict("os.environ", GITHUB_SHA="a" * 40),
            self.assertRaisesRegex(RuntimeError, "提交"),
        ):
            self.site.release(self.folder)
        self.assertFalse(self.log)
        self.fn.get_function.assert_not_called()

    def test_only_approved_migration_may_be_applied(self):
        with self.assertRaises(RuntimeError):
            upgrade_backend.verify_change(self.old, package("new", b"change"))
        root = Path(__file__).resolve().parents[1] / "backend"

        def archive(extra=False, modified=False):
            buf = BytesIO()
            with ZipFile(buf, "w") as output:
                for src in (root / "migrations").rglob("*.py"):
                    key = src.relative_to(root).as_posix()
                    if key in (upgrade_backend.ADDITION, upgrade_backend.ADVICE) and not extra:
                        continue
                    output.writestr(
                        key,
                        src.read_bytes()
                        + (
                            b"#"
                            if modified and key == upgrade_backend.ADDITION
                            else b""
                        ),
                    )
            return buf.getvalue()

        self.assertTrue(upgrade_backend.verify_change(archive(), archive(True)))
        with self.assertRaisesRegex(RuntimeError, "核准"):
            upgrade_backend.verify_change(archive(), archive(True, True))

    def test_password_change_does_not_move_admin_version(self):
        client = Mock()
        owner_settings.save(client, "test", "prior", "synthetic")
        pending = client.put_secret_value.call_args.kwargs
        change, cleanup = client.update_secret_version_stage.call_args_list
        self.assertEqual(change.kwargs["VersionStage"], "SPECFLOW_OWNER")
        self.assertEqual(change.kwargs["RemoveFromVersionId"], "prior")
        self.assertEqual(
            change.kwargs["MoveToVersionId"], pending["ClientRequestToken"]
        )
        self.assertEqual(cleanup.kwargs["VersionStage"], pending["VersionStages"][0])
        self.assertNotIn("AWSCURRENT", str(client.mock_calls))

    def test_stop_before_change_if_owner_disabled(self):
        self.owner = False
        with self.assertRaises(RuntimeError):
            self.site.release(self.folder)
        self.assertFalse(self.log)

    def test_schema_requires_review(self):
        (self.folder / "lambda.zip").write_bytes(package("new", b"second"))
        with self.assertRaisesRegex(RuntimeError, "資料庫"):
            self.site.release(self.folder)
        self.assertFalse(self.log)

    def test_restore_code_and_entry_on_cache_error(self):
        self.cf.create_invalidation.side_effect = [
            ValueError("cache"),
            {"Invalidation": {"Id": "ok"}},
        ]
        with self.assertRaises(ValueError):
            self.site.release(self.folder)
        self.assertTrue(all(v == self.old for v in self.code.values()))
        self.assertEqual(
            self.files, {"index.html": b"old index", "logo.svg": b"old logo"}
        )
        self.assertEqual(self.cf.create_invalidation.call_count, 2)

    def test_interrupted_lambda_restore_before_switch(self):
        self.fn.get_waiter.return_value.wait.side_effect = [
            None,
            ValueError("failure"),
            None,
            None,
        ]
        with self.assertRaises(ValueError):
            self.site.release(self.folder)
        self.assertEqual(self.log, ["app.js", "Analysis", "Sync", "Sync", "Analysis"])
        self.assertTrue(all(v == self.old for v in self.code.values()))
        self.s3.put_object.assert_not_called()


def template(name):
    """CloudFormation 短標記轉為一般字典，供離線核對參照。"""
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    def tag(loader, suffix, node):
        if isinstance(node, yaml.ScalarNode):
            value = loader.construct_scalar(node)
        elif isinstance(node, yaml.SequenceNode):
            value = loader.construct_sequence(node, deep=True)
        else:
            value = loader.construct_mapping(node, deep=True)
        return {"Fn::" + suffix if suffix not in ("Ref", "Condition") else suffix: value}

    Loader.add_multi_constructor("!", tag)
    return yaml.load((Path(__file__).parent / name).read_text(encoding="utf-8"), Loader=Loader)


class TemplateTests(TestCase):
    def test_serverless_references_resolve(self):
        import re

        data = template("serverless.yaml")
        names = set(data["Parameters"]) | set(data["Resources"])
        conditions = set(data["Conditions"])
        missing, used = [], set()

        def visit(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    refs = []
                    if key == "Ref" and not value.startswith("AWS::"):
                        refs = [value]
                    elif key == "Fn::GetAtt":
                        refs = [value[0] if isinstance(value, list) else value.split(".")[0]]
                    elif key == "Fn::Sub":
                        text = value if isinstance(value, str) else value[0]
                        found = re.findall(r"\$\{([^}!]+)\}", text)
                        refs = [x.split(".")[0] for x in found if not x.startswith("AWS::")]
                    elif key in ("Fn::If", "Condition") and isinstance(value, (str, list)):
                        label = value[0] if isinstance(value, list) else value
                        missing.extend([label] if label not in conditions else [])
                    used.update(refs)
                    missing.extend(x for x in refs if x not in names)
                    visit(value)
            elif isinstance(node, list):
                for item in node:
                    visit(item)

        visit({k: data[k] for k in ("Conditions", "Globals", "Resources", "Outputs")})
        self.assertEqual(missing, [])
        # 每個參數都要接到資源；只有 ViewerIPv4 為既有堆疊相容而保留。
        self.assertEqual(set(data["Parameters"]) - used, {"ViewerIPv4"})
        # 未填通知信箱時不建立預算，既有堆疊沿用原參數即可更新。
        self.assertEqual(data["Parameters"]["BudgetEmail"]["Default"], "")
        self.assertEqual(data["Resources"]["CostBudget"]["Condition"], "Budget")
        self.assertEqual(
            data["Conditions"]["Budget"],
            {"Fn::Not": [{"Fn::Equals": [{"Ref": "BudgetEmail"}, ""]}]},
        )
        # Bedrock 設定只能由範本參數提供，預設不啟用，sam deploy 不會悄悄清掉線上值。
        for name in ("OwnerBedrockEnabled", "BedrockModelId", "BedrockBridgeArn"):
            self.assertIn(data["Parameters"][name]["Default"], ("", "false"))
        variables = {
            key: set(data["Resources"][key]["Properties"]["Environment"]["Variables"])
            for key in ("Http", "Analysis")
        }
        self.assertLessEqual({"OWNER_BEDROCK_ENABLED", "BEDROCK_MODEL_ID"}, variables["Http"])
        self.assertLessEqual(
            {"OWNER_BEDROCK_ENABLED", "BEDROCK_MODEL_ID", "BEDROCK_BRIDGE_ARN"}, variables["Analysis"]
        )

    def test_cloudfront_sends_nginx_security_headers(self):
        import re

        nginx = (Path(__file__).parents[1] / "frontend/nginx.conf").read_text(encoding="utf-8")
        expected = dict(re.findall(r'add_header (\S+) "([^"]+)" always;', nginx))
        data = template("serverless.yaml")
        config = data["Resources"]["SecurityHeaders"]["Properties"]["ResponseHeadersPolicyConfig"]
        security = config["SecurityHeadersConfig"]
        sent = {
            "Content-Security-Policy": security["ContentSecurityPolicy"]["ContentSecurityPolicy"],
            "X-Content-Type-Options": "nosniff" if "ContentTypeOptions" in security else None,
            "X-Frame-Options": security["FrameOptions"]["FrameOption"],
            "Referrer-Policy": security["ReferrerPolicy"]["ReferrerPolicy"],
            "Strict-Transport-Security": "max-age="
            + str(security["StrictTransportSecurity"]["AccessControlMaxAgeSec"]),
            **{x["Header"]: x["Value"] for x in config["CustomHeadersConfig"]["Items"]},
        }
        self.assertEqual(sent, expected)
        distribution = data["Resources"]["Distribution"]["Properties"]["DistributionConfig"]
        for behavior in [distribution["DefaultCacheBehavior"], *distribution["CacheBehaviors"]]:
            self.assertEqual(behavior["ResponseHeadersPolicyId"], {"Ref": "SecurityHeaders"})
