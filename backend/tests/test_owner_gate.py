import json

from app import aws_entry, owner_gate


def test_owner_guard_at_origin(monkeypatch):
    monkeypatch.setenv("SITE_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "private_demo")
    monkeypatch.setattr(aws_entry, "origin_key", lambda: "a" * 48)
    monkeypatch.setattr(aws_entry, "owner_key", lambda: "b" * 48)
    monkeypatch.setattr(aws_entry, "configure", lambda: None)

    def app(event, context):
        assert "cookies" not in event and "x-specflow-owner" not in event["headers"]
        return {"statusCode": 204}

    monkeypatch.setattr(aws_entry, "adapter", lambda: app)

    def call(path, key="", cookies=None, method="POST", origin=True, username="owner"):
        return aws_entry.http(
            {
                "headers": {
                    "x-specflow-origin": "a" * 48 if origin else "",
                    "x-specflow-owner": key,
                    "x-specflow-username": username,
                },
                "rawPath": "/api/" + path,
                "requestContext": {"http": {"method": method}},
                "cookies": cookies or [],
            },
            None,
        )

    for path in [
        "access",
        "accounts",
        "demo-login",
        "showcase",
        "requirements",
        "members",
        "copilot",
        "owner/present",
    ]:
        assert call(path)["statusCode"] == 401
    assert call("owner/unlock", "b" * 48, origin=False)["statusCode"] == 403
    assert call("owner/unlock", "x" * 48)["statusCode"] == 403
    assert call("owner/unlock", "b" * 48, method="GET")["statusCode"] == 405
    assert call("owner/unlock", "b" * 48, username="admin")["statusCode"] == 403
    assert json.loads(call("access", method="GET")["body"]) == {"owner_locked": True}
    assert call("owner/present", method="GET")["statusCode"] == 405
    admitted = call("owner/unlock", "b" * 48)
    cookie = admitted["cookies"][0]
    assert all(x in cookie for x in ("SameSite=Strict", "HttpOnly", "Secure", "Max-Age=3600"))
    assert "b" * 48 not in str(admitted)
    pair = cookie.split(";")[0]
    assert json.loads(call("access", cookies=[pair], method="GET")["body"])["owner"] is True
    presented = call("owner/present", cookies=[pair])
    assert presented["statusCode"] == 200 and "Max-Age=0" in presented["cookies"][0]
    assert presented["headers"]["cache-control"] == "no-store"
    sample = json.loads(presented["body"])
    assert len(sample["records"]) == 3 and set(sample) == {"records", "date", "weekly"}
    assert all(
        x not in presented["body"].lower()
        for x in ("token", "secret", "password", "arn:aws", "https:", "@")
    )
    assert call("accounts", cookies=[pair])["statusCode"] == 204
    assert call("accounts", cookies=[pair + "x"])["statusCode"] == 401
    assert call("accounts", cookies=[pair], origin=False)["statusCode"] == 403
    assert "Max-Age=0" in call("owner/lock")["cookies"][0]
    start = owner_gate.time.time()
    monkeypatch.setattr(owner_gate.time, "time", lambda: start + 3601)
    assert call("accounts", cookies=[pair])["statusCode"] == 401


def test_presentation_dates_remain_relative():
    from datetime import date, timedelta

    day = date(2030, 1, 2)
    result = owner_gate.presentation(day)
    assert result["date"] == day.isoformat()
    late = next(r for r in result["records"] if r["late"])
    assert date.fromisoformat(late["due"]) == day - timedelta(days=1)
    assert day.isoformat() in result["weekly"]["en"] and day.isoformat() in result["weekly"]["zh"]
    assert all(r["uat"] != "Passed" for r in result["records"])
