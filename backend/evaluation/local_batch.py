"""僅對版本庫內的虛構案例做本機推論。每案落盤，失敗保留在分母。"""

import json
import os
import time
from pathlib import Path

import httpx


def main():
    os.environ.update(PYTHON_DOTENV_DISABLED="1", AI_MODE="ollama", DATABASE_URL="sqlite://")
    from app.ollama import OllamaProvider, enabled
    from evaluation.run import CASES

    if not enabled():
        raise RuntimeError("僅供本機開發")
    out = Path("../.local/final-eval")
    out.mkdir(exist_ok=True, parents=True)
    for c in CASES:
        file = out / (c["id"] + ".json")
        if file.exists():
            continue
        model = OllamaProvider()
        row = {"id": c["id"], "original": c["original"], "prompt": model.prompt_version}
        start = time.monotonic()
        try:
            result, _, _ = model.generate({"title": c["category"], "original": c["original"]})
            row["result"] = result.model_dump(mode="json")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
            row["error"] = type(exc).__name__
        row.update(seconds=round(time.monotonic() - start, 3), trace=model.trace)
        file.with_suffix(".tmp").write_text(json.dumps(row, ensure_ascii=False), encoding="utf8")
        file.with_suffix(".tmp").replace(file)
        print(row["id"], row["seconds"], row.get("error", "ok"), flush=True)


if __name__ == "__main__":
    main()
