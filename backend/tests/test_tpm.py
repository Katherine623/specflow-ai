from uuid import uuid4


def test_showcase(client, pm, access):
    other = access(org="b")
    viewer = access("Viewer")
    assert client.post("/api/showcase", headers=viewer).status_code == 403
    url = "/api/showcase?copy_id=" + str(uuid4())
    rid = client.post(url, headers=pm).json()["id"]
    assert client.post(url, headers=pm).json()["id"] == rid
    path = "/api/requirements/" + rid
    r = client.get(path, headers=pm).json()
    assert r["status"] == "Pending Clarification"
    data = {"proposal": "代理主管也能下載，但權限只有七天。", "revision": r["revision"]}
    base = "/api/changes/" + rid
    assert client.post(base, headers=other, json=data).status_code == 404
    x = client.post(base, headers=pm, json=data).json()
    assert x["signals"] == ["access", "time"] and len(x["work"]) == 2 and not x["commits"]
    body = {**data, "option": "phase", "reason": "先釐清代理人", "apply": True}
    assert client.post(base + "/decision", headers=viewer, json=body).status_code == 403
    assert client.post(base + "/decision", headers=pm, json=body).status_code == 200
    assert client.post(base + "/decision", headers=pm, json=body).status_code == 409
    r = client.get(path, headers=pm).json()
    assert r["status"] == "Draft" and "七天" in r["input"]["original"]
    assert client.get(base, headers=pm).json()[0]["reason"] == body["reason"]
    assert client.get(base, headers=other).status_code == 404
    client.post(path + "/analyze", headers=pm, json={"revision": r["revision"]})
    r = client.get(path, headers=pm).json()
    assert r["status"] == "Pending Review"
    assert (
        client.post(
            path + "/decision?approve=true", headers=pm, json={"revision": r["revision"]}
        ).status_code
        == 200
    )
    r = client.get(path, headers=pm).json()
    assert (
        client.post(base, headers=pm, json={**data, "revision": r["revision"]}).json()["approved"]
        == r["version"]
    )
    check = "/api/checklist/" + rid
    assert client.get(check, headers=other).status_code == 404
    row = client.get(check, headers=pm).json()
    mark = {
        "ordinal": 0,
        "version_id": row["version_id"],
        "code": row["items"][0]["code"],
        "state": "failed",
    }
    assert client.post(check, headers=pm, json=mark).status_code == 422
    mark["reason"] = "未下載成功"
    assert client.post(check, headers=viewer, json=mark).status_code == 403
    assert client.post(check, headers=pm, json=mark).status_code == 200
    assert client.post(check, headers=pm, json=mark).status_code == 409
    assert client.get(check, headers=pm).json()["uat"] != "Passed"
    edit = {**r["input"], "original": "新增限制", "revision": r["revision"]}
    assert client.put(path, headers=pm, json=edit).status_code == 200
    assert client.post(check, headers=pm, json={**mark, "ordinal": 1}).status_code == 409
    assert client.get(check, headers=pm).json()["previous"]
    tasks = [
        x for x in client.get("/api/tasks", headers=pm).json()["tasks"] if x["requirement_id"] == rid
    ]
    after = next(x for x in tasks if x["requires"])
    before = after["requires"][0]
    dep = "/api/tasks/" + before + "/dependencies"
    request = {"revision": 1, "requires": [after["id"]]}
    assert client.put(dep, headers=pm, json=request).status_code == 409
    assert client.put(dep, headers=other, json=request).status_code == 404
    assert (
        client.patch(
            "/api/tasks/" + after["id"], headers=pm, json={"revision": 1, "status": "done"}
        ).status_code
        == 409
    )
    item = next(x for x in client.get("/api/briefing", headers=pm).json()["items"] if x["id"] == rid)
    assert item["late"] and item["blocked"] and "dependency" in item["alerts"]


def test_projects(client, pm, access):
    name = "Test-" + str(uuid4())
    body = {"name": name, "start": "2026-07-01", "due": "2026-06-01"}
    assert client.post("/api/plans", headers=pm, json=body).status_code == 422
    body["due"] = "2026-07-22"
    assert client.post("/api/plans", headers=access("Engineer"), json=body).status_code == 403
    pid = client.post("/api/plans", headers=pm, json=body).json()["id"]
    assert (
        client.post("/api/plans", headers=access(org="b"), json={**body, "project_id": pid}).status_code
        == 404
    )
    p = next(x for x in client.get("/api/briefing", headers=pm).json()["projects"] if x["name"] == name)
    assert p["project_id"] == pid and not p["units"]
    assert client.post("/api/plans", headers=pm, json={**body, "project_id": pid}).status_code == 409
    assert (
        client.get("/api/briefing/weekly", params={"project": name}, headers=access(org="b")).status_code
        == 404
    )


def test_conflicting_permissions_and_report_period(client, pm):
    from test_requests import data

    r = client.post(
        "/api/requirements",
        headers=pm,
        json={**data, "original": "允許主管下載文件，同時禁止主管下載同一份文件。"},
    ).json()
    row = client.post(
        "/api/requirements/" + r["id"] + "/analyze", headers=pm, json={"revision": r["revision"]}
    ).json()
    assert row["status"] == "Pending Clarification"
    assert any(
        "允許與禁止" in q["content"] and q["priority"] == "Blocking" for q in row["result"]["questions"]
    )
    assert (
        client.get("/api/briefing/weekly?start=2024-05-01&end=2024-04-30", headers=pm).status_code == 422
    )
    report = client.get("/api/briefing/weekly?start=2020-05-02&end=2020-05-06", headers=pm).json()
    assert "New requests: 0" in report["en"] and "2020-05-06" in report["zh"]
    assert "Sources" in report["en"] and "里程碑" in report["zh"]
