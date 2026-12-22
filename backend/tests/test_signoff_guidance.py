from app.rc.quality import pass_blockers


def test_signoff_guidance_distinguishes_steps_from_release_requirements():
    rows = [
        {"sit": "Pending", "gaps": ["missing_code", "unlinked_jira", "uat", "sit", "acceptance_pending"]}
    ]
    assert pass_blockers(rows, "SIT") == []
    assert pass_blockers(rows, "UAT") == ["acceptance_pending", "sit"]
    rows[0]["sit"] = "Passed"
    rows[0]["gaps"].remove("acceptance_pending")
    assert pass_blockers(rows, "UAT") == []
    rows.append({"sit": "Passed", "gaps": ["missing_case", "defect", "failed"]})
    for step in ("SIT", "UAT"):
        assert set(pass_blockers(rows, step)) == {"missing_case", "defect", "failed"}
