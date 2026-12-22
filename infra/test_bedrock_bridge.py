import unittest
from unittest.mock import MagicMock, patch

import bedrock_bridge as relay


class BridgeTest(unittest.TestCase):
    def test_all_tools_without_daily_counter(self):
        client = MagicMock()
        client.converse.return_value = {
            "output": {},
            "usage": {},
            "stopReason": "tool_use",
        }
        sdk = MagicMock()
        sdk.client.return_value = client
        with patch.dict("sys.modules", {"boto3": sdk, "botocore.config": MagicMock()}):
            for kind in [None, *relay.TASKS] * 2:
                event = (
                    {"original": "內容", "answers": {}}
                    if not kind
                    else {"kind": kind, "context": {"project": "甲"}, "language": "zh"}
                )
                self.assertEqual(relay.handler(event, None)["stopReason"], "tool_use")
                tool = client.converse.call_args.kwargs["toolConfig"]["tools"][0][
                    "toolSpec"
                ]
                if kind:
                    self.assertEqual(tool["name"], "emit_project_advice")
                    self.assertEqual(
                        tool["inputSchema"]["json"]["required"],
                        ["zh", "en"]
                        if kind == "weekly"
                        else ["title", "steps", "expected", "preconditions"]
                        if kind == "tests"
                        else ["text"],
                    )
            self.assertEqual(client.converse.call_count, 18)
            self.assertTrue(
                all(c.args == ("bedrock-runtime",) for c in sdk.client.call_args_list)
            )
            for bad in [
                {"kind": "bogus"},
                {**event, "url": "x"},
                {**event, "language": "fr"},
                {**event, "context": {"x": "x" * 50000}},
            ]:
                self.assertEqual(relay.handler(bad, None), {"error": "input"})

    def test_minimum_input(self):
        msg = {"original": "原文", "answers": {"問題": "答覆"}}
        self.assertTrue(relay.valid(msg))
        self.assertFalse(relay.valid({**msg, "project": "不可分享"}))
