from datetime import date, timedelta
from types import SimpleNamespace

from app.rc.delay import impact

TODAY = date(2026, 12, 21)


def day(n):
    return TODAY + timedelta(days=n) if n is not None else None


def task(key, due=0, eta=None, days=None, status="todo"):
    return SimpleNamespace(
        id=key,
        title=key,
        owner="Eric Huang",
        status=status,
        due=day(due),
        forecast_due=day(eta),
        remaining_days=days,
    )


def assess(work, links=None, due=0, milestones=None):
    plan = SimpleNamespace(due=day(due), status="active", milestones=milestones or [])
    return impact(work, links or {}, plan, TODAY, {})


def test_on_time_and_done():
    assert assess([task("work", -1, status="done")]) is None
    assert assess([task("a", 1), task("b", 2)], {"b": ["a"]}, 2) is None


def test_single_slip_and_buffer():
    work = [task("a", -2, 3)]
    assert assess(work)["days"] == 3
    assert assess(work)["tasks"][0]["overdue"] == 2
    assert assess(work, due=5)["days"] == 0
    assert assess(work, due=5)["estimated"] == day(5)
    assert assess(work, due=5)["tasks"][0]["buffer_days"] == 2


def test_parallel_diamond_and_transitive_chain():
    work = [
        task("a", -1, 2),
        task("b", 2, days=2),
        task("c", 3, days=3),
        task("d", 4, days=1),
        task("e", 5, days=2),
        task("finished", 1, status="done"),
    ]
    links = {"b": ["a"], "c": ["a"], "d": ["b", "c", "b"], "e": ["d"], "finished": ["a"]}
    result = assess(work, links, 5)
    assert [x["id"] for x in result["tasks"]] == list("abcde")
    assert result["days"] == 3 and result["estimated"] == day(8)
    assert result["roots"] == ["a"]
    assert 1 <= len(result["advice"]) <= 3


def test_unknown_and_cycle():
    assert assess([task("a", -1)])["days"] is None
    assert assess([task("a", -1, 3)], due=None)["estimated"] is None
    assert assess([task("a", -1, 3), task("b", 5)], {"b": ["a"]}, 5)["days"] is None
    assert assess([task("a", days=1, status="blocked")])["estimated"] is None
    cycle = assess([task("a"), task("b")], {"a": ["b"], "b": ["a"]})
    assert cycle["cycle"] and cycle["days"] is None and len(cycle["tasks"]) == 2
    assert (
        assess([], milestones=[{"done": False, "title": "QA", "due": "2026-12-20"}])["estimated"] is None
    )


def test_delay_refresh_scope_and_assistant(client, pm, access, monkeypatch):
    from app.rc import copilot

    outsider = access(org="b")
    viewer = access("Viewer")

    def post(path, body, headers=pm):
        return client.post("/api/" + path, json=body, headers=headers)

    team = client.get("/api/tasks", headers=pm).json()
    owner = next(x["id"] for x in team["members"] if x["role"] == "Engineer")
    origin = date.fromisoformat(team["today"])

    def when(n):
        return (origin + timedelta(days=n)).isoformat()

    name = "Delivery time controls"
    pid = post("plans", {"name": name, "due": when(2)}).json()["id"]

    def project(headers=pm):
        projects = client.get("/api/briefing", headers=headers).json()["projects"]
        return next((x for x in projects if x["project_id"] == pid), None)

    def add(title, delta, days=None):
        return post(
            "tasks",
            {
                "title": title,
                "assignee_id": owner,
                "project_id": pid,
                "due": when(delta),
                "remaining_days": days,
            },
        ).json()

    a, b = add("auth", -1), add("frontend", 2, 2)
    dep = "/api/tasks/" + b["id"] + "/dependencies"
    assert (
        client.put(dep, json={"revision": b["revision"], "requires": [a["id"]]}, headers=pm).status_code
        == 200
    )
    assert project(outsider) is None
    assert project(viewer)["delay"]["days"] is None
    path = "/api/tasks/" + a["id"]

    def patch(headers=pm, **kw):
        return client.patch(path, json=dict(revision=a["revision"], **kw), headers=headers)

    assert patch(viewer, forecast_due=when(2)).status_code == 403
    assert patch(access("Engineer"), remaining_days=2).status_code == 403
    assert patch(outsider, forecast_due=when(2)).status_code == 404
    assert patch(remaining_days=-1).status_code == 422
    a = patch(status="blocked", comment="Need review", forecast_due=when(3)).json()
    assert project()["delay"]["days"] == 3
    assert project()["delay"]["tasks"][0]["reason"] == "Need review"
    body = {"project_id": pid}
    assert post("copilot/delay", body, outsider).status_code == 404
    assert post("copilot/delay", body).json()["source"] == "rules"
    assert post("copilot/delay", dict(**body, use_model=True)).status_code == 403
    answer = post("copilot", {"project": name, "question": "延遲影響"}).json()
    assert answer["tool"] == "get_delay_impact" and "3 天" in answer["conclusion"]
    monkeypatch.setattr(copilot, "modes", lambda *_: {"ai": "OpenAI"})
    monkeypatch.setenv("COPILOT_MODEL_ENABLED", "true")

    def select(terms, options, instruction):
        assert terms == ["slip", "blocked", "dependencies"] and "notify" in options
        return "notify"

    monkeypatch.setattr(copilot, "select_readonly", select)
    result = post("copilot/delay", dict(**body, use_model=True)).json()
    assert result["source"] == "OpenAI" and len(result["actions"]) <= 3
    assert patch(status="done").status_code == 200
    assert project()["delay"] is None and project()["due"] == when(2)
    stored = next(x for x in client.get("/api/tasks", headers=pm).json()["tasks"] if x["id"] == a["id"])
    assert stored["due"] == when(-1) and stored["forecast_due"] == when(3)
    assert patch(status="done").status_code == 409
