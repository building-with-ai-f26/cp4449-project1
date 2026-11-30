"""Build 4 eval runner: send the 10 test inputs through the real /api/options route and save every reply.

Run:  .venv/bin/python evals/run_evals.py before     (or: after)
Each run makes 10 live AI calls (~$0.02-0.05 each). Uses your local .env (dev), never touches the database.
Scoring is done by reading the saved replies against the rubric in evals/scorecard.md.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from app import MODEL, app, limiter  # noqa: E402

limiter.enabled = False  # the eval is one person running 10 calls on purpose, not a visitor


def run_case(case):
    start = time.time()
    with app.test_client() as client:
        res = client.post("/api/options", json={"trip": case["trip"], "decide": case["decide"]})
    return {"id": case["id"], "type": case["type"], "title": case["title"], "decide": case["decide"],
            "trip": case["trip"], "expect": case["expect"], "model": MODEL, "status": res.status_code,
            "seconds": round(time.time() - start, 1), "reply": res.get_json()}


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "before"
    only = set(sys.argv[2:])  # optional: re-run just some case ids
    cases = [c for c in json.loads((ROOT / "cases.json").read_text()) if not only or c["id"] in only]
    out_dir = ROOT / "results" / label
    out_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for result in pool.map(run_case, cases):
            (out_dir / f"{result['id']}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
            names = [o.get("name") for o in (result["reply"] or {}).get("options", [])]
            print(f"{result['id']:3} {result['status']} {result['seconds']:5}s  {names or result['reply']}")


if __name__ == "__main__":
    main()
