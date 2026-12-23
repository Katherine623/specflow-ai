import json

import pytest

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


def test_password_change_keeps_legacy_access_until_switch():
    from app.owner_password import new_record

    legacy = "d" * 48
    password = "測試專用的中文密碼，含有空格 12345"
    custom = new_record(password)

    def login(record, provided, old=False):
        return owner_gate.authorize(
            {
                "rawPath": "/api/owner/unlock",
                "headers": {"x-specflow-username": "owner", "x-specflow-owner": provided} if old else {},
                "body": "" if old else json.dumps({"username": "owner", "password": provided}),
                "requestContext": {"http": {"method": "POST"}},
            },
            record,
        )

    assert login(legacy, legacy, old=True)["statusCode"] == 200
    original = login(legacy, legacy)
    assert original["statusCode"] == 200
    assert login(custom, legacy, old=True)["statusCode"] == 403
    assert login(custom, legacy)["statusCode"] == 403
    assert login(custom, password)["statusCode"] == 200
    assert password not in custom
    event = {
        "rawPath": "/api/access",
        "requestContext": {"http": {"method": "GET"}},
        "cookies": [original["cookies"][0].split(";")[0]],
    }
    assert json.loads(owner_gate.authorize(event, custom)["body"]) == {"owner_locked": True}
    assert owner_gate.authorize(event, "invalid")["statusCode"] == 403


def test_owner_version_stage(monkeypatch):
    calls = []

    def secret(key, **opts):
        calls.append((key, opts))
        return "a" * 48

    monkeypatch.setattr(aws_entry, "secret", secret)
    monkeypatch.setattr(aws_entry, "owner_cache", {})
    aws_entry.owner_key()
    assert calls == [("OWNER_SECRET_ARN", {"VersionStage": "SPECFLOW_OWNER"})]


def test_anonymous_requests_skip_owner_record(monkeypatch):
    calls = []
    clock = [1000.0]
    monkeypatch.setenv("SITE_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "private_demo")
    monkeypatch.setattr(aws_entry, "origin_key", lambda: "a" * 48)
    monkeypatch.setattr(aws_entry, "secret", lambda key, **opts: calls.append(key) or "b" * 48)
    monkeypatch.setattr(aws_entry, "owner_cache", {})
    monkeypatch.setattr(aws_entry.time, "monotonic", lambda: clock[0])

    def call(path, method="GET", cookies=None):
        return aws_entry.http(
            {
                "headers": {"x-specflow-origin": "a" * 48},
                "rawPath": "/api/" + path,
                "requestContext": {"http": {"method": method, "sourceIp": "198.51.100.1"}},
                "cookies": cookies or [],
            },
            None,
        )

    forged = owner_gate.NAME + "=" + str(int(owner_gate.time.time()) + 600) + ".x." + "0" * 64
    for path, method, cookies in [
        ("requirements", "GET", None),
        ("access", "POST", None),
        ("members", "GET", [owner_gate.NAME + "=junk"]),
        ("members", "GET", [owner_gate.NAME + "=1.x." + "0" * 64]),
    ]:
        assert call(path, method, cookies)["statusCode"] == 401
    assert calls == []
    assert call("members", cookies=[forged])["statusCode"] == 401
    assert json.loads(call("access")["body"]) == {"owner_locked": True}
    assert calls == ["OWNER_SECRET_ARN"]
    clock[0] += aws_entry.OWNER_CACHE_SECONDS - 1
    call("access")
    assert len(calls) == 1
    clock[0] += 2
    call("access")
    assert len(calls) == 2


def test_unlock_attempts_limited_per_viewer(monkeypatch):
    monkeypatch.setenv("SITE_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "private_demo")
    monkeypatch.setattr(aws_entry, "origin_key", lambda: "a" * 48)
    monkeypatch.setattr(aws_entry, "owner_key", lambda: "b" * 48)
    owner_gate.unlocks.clear()
    seen = []

    def call(forwarded, password="x" * 48):
        event = {
            "headers": {
                "x-specflow-origin": "a" * 48,
                "x-forwarded-for": forwarded,
                "x-specflow-username": "owner",
                "x-specflow-owner": password,
            },
            "rawPath": "/api/owner/unlock",
            "requestContext": {"http": {"method": "POST", "sourceIp": "130.176.0.9"}},
        }
        result = aws_entry.http(event, None)
        seen.append(event["requestContext"]["http"]["sourceIp"])
        return result["statusCode"]

    # 用戶端自帶的前段位址會被忽略，以 CloudFront 附加的連線位址計數。
    attempts = [call(f"10.0.0.{n}, 203.0.113.7, 130.176.0.9") for n in range(owner_gate.UNLOCK_ATTEMPTS)]
    assert attempts == [403] * owner_gate.UNLOCK_ATTEMPTS
    assert set(seen) == {"203.0.113.7"}
    limited = aws_entry.http(
        {
            "headers": {"x-specflow-origin": "a" * 48, "x-forwarded-for": "9.9.9.9, 203.0.113.7"},
            "rawPath": "/api/owner/unlock",
            "requestContext": {"http": {"method": "POST", "sourceIp": "130.176.0.9"}},
        },
        None,
    )
    assert limited["statusCode"] == 429 and limited["headers"]["retry-after"] == "60"
    assert call("203.0.113.8, 130.176.0.9", "b" * 48) == 200
    owner_gate.unlocks.clear()


@pytest.mark.parametrize("custom", [False, True])
def test_email_binding_preserves_password_only_and_survives_reset(custom):
    from app.owner_password import bind_email, new_record, parse_record

    address = "private@example.test"
    password = "A synthetic password 42" if custom else "P" * 48
    before = new_record(password) if custom else password
    after = bind_email(before, address, "b" * 36)

    def login(raw, username, pw=password, header=False):
        return owner_gate.authorize(
            {
                "rawPath": "/api/owner/unlock",
                "headers": {"x-specflow-username": "owner", "x-specflow-owner": pw} if header else {},
                "body": None if header else json.dumps({"username": username, "password": pw}),
                "requestContext": {"http": {"method": "POST"}},
            },
            raw,
        )

    def access(raw, session):
        result = owner_gate.authorize(
            {
                "rawPath": "/api/access",
                "requestContext": {"http": {"method": "GET"}},
                "cookies": [session["cookies"][0].split(";")[0]],
            },
            raw,
        )
        return json.loads(result["body"])

    assert password not in after and address not in after
    assert parse_record(after).initial_version == (None if custom else "b" * 36)
    locked = {"owner_locked": True, "owner_login": "email"}
    assert access(after, login(before, "owner")) == locked
    for wrong in ["owner", "other@example.test", "private+alias@example.test", None, [], {}, ""]:
        assert (
            login(after, wrong)
            == login(after, address, "incorrect")
            == {
                "statusCode": 403,
                "headers": {"content-type": "application/json", "cache-control": "no-store"},
                "body": json.dumps({"detail": "Invalid credentials"}),
            }
        )
    assert login(after, address, header=True)["statusCode"] == 403
    current = login(after, "  PRIVATE@example.test  ")
    assert access(after, current)["owner"]
    replacement = "Another example password!"
    reset = new_record(replacement, current=parse_record(after))
    assert access(reset, current) == locked
    assert parse_record(reset).initial_version is None
    assert login(reset, address)["statusCode"] == 403
    assert login(reset, "owner", replacement)["statusCode"] == 403
    assert login(reset, address, replacement)["statusCode"] == 200
    with pytest.raises(ValueError):
        bind_email(after, "someone@example.test", "b" * 36)


def test_malformed_email_record_cannot_fall_back_to_owner():
    from app.owner_password import bind_email, parse_record

    for bad in ("", "owner", "a@@example.test", "user @example.test", "*.test", "a" * 300):
        with pytest.raises(ValueError):
            bind_email("x" * 48, bad, "b" * 36)
    data = json.loads(bind_email("x" * 48, "user@example.test", "b" * 36))
    for bad in (None, "", [], "short", "a" * 65):
        assert parse_record(json.dumps({**data, "email_digest": bad})) is None
    assert parse_record(json.dumps({**data, "version": 1})) is None
