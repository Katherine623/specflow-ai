"""獨立合成標註集，僅離線執行，無任何服務授權需求。"""

import json
import re
from collections import Counter
from pathlib import Path
from time import perf_counter

from app.ai import MockProvider
from app.rc.impact import static
from app.rc.knowledge import conflict
from app.rc.quality import templates

ROOT = Path(__file__).parent
DATA = ROOT / "rc_labels.json"
OUTPUT = ROOT / "rc_results.json"


def predict(task, x):
    if task in {"analysis", "missing"}:
        result, *_ = MockProvider().generate({"original": x, "title": "驗證"})
        if task == "missing":
            return [
                "blocking" if any(q.priority == "Blocking" for q in result.questions) else "sufficient"
            ], []
        return [a.content for a in result.functional], [
            (a.content, a.source_reference, x) for a in result.functional
        ]
    if task == "conflict":
        return ["conflict" if conflict(*x) else "consistent"], []
    if task == "impact":
        matches = static(*x)
        return [k for pair in matches for k in pair], [(a, a.split(" ")[-1], x[1]) for _, a in matches]
    if task == "cases":
        drafts = templates(
            [{"ac": "AC-1", "ac_id": "fixture", "category": x["category"], "criterion": x["criterion"]}]
        )
        draft = next((d for d in drafts if d["category"] == x["category"]), None)
        return (
            (
                [draft["category"], draft["expected"]],
                [(draft["expected"], draft["expected"], x["criterion"])],
            )
            if draft
            else ([], [])
        )
    raise ValueError("Unknown task")


# 不含任何規則的對照組。對照組分數接近時，代表該任務的標註無法區分系統品質。
BASELINES = {
    "analysis": ("echo_sentences", lambda x: [p for p in re.split("[。；;]", x) if p.strip()]),
    "missing": ("always_blocking", lambda x: ["blocking"]),
    "conflict": ("text_differs", lambda x: ["conflict" if x[0] != x[1] else "consistent"]),
    "cases": ("echo_input", lambda x: [x["category"], x["criterion"]]),
}


def evaluate():
    fixtures = json.loads(DATA.read_text(encoding="utf8"))
    samples = []
    total = correct = expected = found = refs = good = claims = supported = 0
    elapsed = 0.0
    for item in fixtures:
        start = perf_counter()
        prediction, citations = predict(item["task"], item["input"])
        elapsed += perf_counter() - start
        truth = set(item["labels"])
        guessed = set(prediction)
        correct += len(truth & guessed)
        expected += len(truth)
        found += len(guessed)
        total += int(bool(guessed))
        for claim, quote, source in citations:
            refs += 1
            good += int(bool(quote) and quote in source)
            claims += 1
            supported += int(claim in truth and quote in source)
        samples.append({"id": item["id"], "prediction": prediction, "exact": truth == guessed})
    groups = Counter(x["task"] for x in fixtures)
    n = len(fixtures)
    baselines = {
        task: {
            "name": name,
            "exact": sum(
                set(guess(x["input"])) == set(x["labels"]) for x in fixtures if x["task"] == task
            ),
        }
        for task, (name, guess) in BASELINES.items()
    }

    def rate(a, b):
        return round(a / b, 5) if b else None

    metrics = {
        "Samples": n,
        "Precision": rate(correct, found),
        "Recall": rate(correct, expected),
        "F1": rate(2 * correct, found + expected),
        "UnsupportedClaimRate": rate(claims - supported, claims),
        "CitationAccuracy": rate(good, refs),
        "Coverage": rate(total, n),
        "LatencyMs": round(elapsed * 1000 / n, 3),
        "TokenUsage": None,
        "CostPerRequest": None,
        "HumanEditRate": None,
    }
    return {
        "mode": "Mock",
        "metrics": metrics,
        "groups": dict(groups),
        "per_group_exact": {
            task: sum(x["exact"] for x in samples if x["id"].startswith(task + "-")) for task in groups
        },
        "baselines": baselines,
        "samples": samples,
        "live": None,
        "human": None,
    }


if __name__ == "__main__":
    result = evaluate()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(result["metrics"], result["per_group_exact"])
