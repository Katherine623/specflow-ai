"""脫機批次評估，輸出原始樣本、人工評分與 Power BI CSV。"""

import argparse
import csv
import json
import time
from pathlib import Path

from app import ai
from app.db import env

CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf8"))


def ratio(n, d):
    return round(n / d, 5) if d else None


def metrics(case, result):
    fr = result.functional
    expected = case["expected"]
    hits = [{word for word in expected if word.lower() in f.content.lower()} for f in fr]
    found = set().union(*hits)
    gaps = " ".join(x.content for x in result.missing + result.questions)
    explicit = [x for _, x in ai.items(result) if x.classification == "explicit"]
    return {
        "precision": ratio(sum(bool(x) for x in hits), len(fr)),
        "recall": ratio(len(found), len(expected)),
        "missing_detection": ratio(sum(word in gaps for word in case["missing"]), len(case["missing"])),
        "ac_coverage": ratio(len({a.fr_id for a in result.criteria}), len(fr)),
        "unsupported_claim_rate": ratio(
            sum(x.content not in case["original"] for x in explicit), len(explicit)
        ),
    }


def cost(tin, tout):
    rates = [env("AI_INPUT_USD_PER_MILLION"), env("AI_OUTPUT_USD_PER_MILLION")]
    if tin is None or tout is None or not all(rates):
        return None
    return (tin * float(rates[0]) + tout * float(rates[1])) / 1_000_000


def evaluate(mode, out, source=None):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    if mode == "human":
        if not source:
            raise ValueError("Supply --reviews JSON")
        reviews = json.loads(source.read_text(encoding="utf8"))
        if not reviews:
            raise ValueError("No human reviews")
        for review in reviews:
            case = next(x for x in CASES if x["id"] == review["id"])
            raw = ai.Result.model_validate(review["raw"])
            edited = ai.Result.model_validate(review["edited"])
            before = {x.id: x.model_dump(exclude={"review_status"}) for _, x in ai.items(raw)}
            after = {x.id: x.model_dump(exclude={"review_status"}) for _, x in ai.items(edited)}
            ids = set(before) | set(after)
            scores = metrics(case, raw)
            for key in scores:
                score = review["scores"][key]
                if score is not None and not 0 <= score <= 1:
                    raise ValueError("Invalid score")
                scores[key] = score
            rows.append(
                dict(
                    case_id=case["id"],
                    category=case["category"],
                    mode=mode,
                    model=review["model"],
                    **scores,
                    human_edit_rate=ratio(sum(before.get(k) != after.get(k) for k in ids), len(ids)),
                    latency_ms=None,
                    input_tokens=None,
                    output_tokens=None,
                    token_usage=None,
                    estimated_usd=None,
                )
            )
        (out / "human-results.json").write_text(
            json.dumps(reviews, ensure_ascii=False, indent=2), encoding="utf8"
        )
    else:
        if mode == "live" and not (
            env("OPENAI_API_KEY") and env("OPENAI_MODEL") and env("AI_MODE") == "openai"
        ):
            raise ValueError("Explicit Live configuration required")
        provider = ai.provider("OpenAI" if mode == "live" else "Mock")
        raw = []
        for case in CASES:
            inputs = {"title": case["id"], "original": case["original"], "answers": {}}
            start = time.perf_counter()
            result, tin, tout = provider.generate(inputs)
            elapsed = round((time.perf_counter() - start) * 1000, 3)
            ai.validate(result, inputs)
            raw.append(
                {
                    "id": case["id"],
                    "model": provider.model,
                    "mode": mode,
                    "prompt": ai.PROMPT,
                    "raw": result.model_dump(),
                }
            )
            rows.append(
                dict(
                    case_id=case["id"],
                    category=case["category"],
                    mode=mode,
                    model=provider.model,
                    **metrics(case, result),
                    human_edit_rate=None,
                    latency_ms=elapsed,
                    input_tokens=tin,
                    output_tokens=tout,
                    token_usage=tin + tout if tin is not None else None,
                    estimated_usd=cost(tin, tout),
                )
            )
        (out / (mode + "-raw.json")).write_text(
            json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf8"
        )
    with (out / (mode + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["mock", "live", "human"], default="mock")
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    print(args.mode, len(evaluate(args.mode, args.out, args.reviews)), "cases")
