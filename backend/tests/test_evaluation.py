import json

from evaluation.run import cost, evaluate


def test_csv(tmp_path, monkeypatch):
    rows = evaluate("mock", tmp_path)
    assert len(rows) == 30 and all(x["token_usage"] is None and x["estimated_usd"] is None for x in rows)
    assert (tmp_path / "mock.csv").read_text(encoding="utf-8-sig").startswith("case_id,")
    review = json.loads((tmp_path / "mock-raw.json").read_text(encoding="utf8"))[0]
    review.update(edited=review["raw"], scores=rows[0])
    file = tmp_path / "synthetic-fixture.json"
    file.write_text(json.dumps([review]))
    assert evaluate("human", tmp_path, file)[0]["human_edit_rate"] == 0
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "2")
    assert cost(10, 20) == 0.00005
