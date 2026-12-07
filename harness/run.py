#!/usr/bin/env python3
"""Run one submission (a prompt file) on a list of cases.

usage: run.py --prompt submissions/NAME.md --set public|private [--ids P001,P002] [--jobs 2]
              [--model claude-sonnet-5-5] [--effort medium] [--budget 3] [--timeout 1800]

The prompt is the session's system prompt. Every submission gets the same user message
(harness/TASK.md), the same tools (read and search only), the same model and the same
answer format (harness/answer.schema.json). Results go to runs/<set>/<prompt name>/<case>.json
with the token usage of the session. A case already answered is skipped, so a run can be resumed.
"""
import argparse, concurrent.futures, json, shutil, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

ap = argparse.ArgumentParser()
ap.add_argument("--prompt", required=True, type=Path)
ap.add_argument("--set", required=True, choices=["public", "private"])
ap.add_argument("--ids", default="")
ap.add_argument("--jobs", type=int, default=2)
ap.add_argument("--model", default="claude-sonnet-5-5")
ap.add_argument("--effort", default="medium")
ap.add_argument("--budget", type=float, default=3.0, help="hard cost limit per case, USD")
ap.add_argument("--timeout", type=int, default=1800)
args = ap.parse_args()
cases = sorted(p for p in (common.ROOT / args.set / "cases").iterdir() if p.is_dir())
if args.ids:
    wanted = set(args.ids.split(","))
    cases = [c for c in cases if c.name in wanted]
out = common.ROOT / "runs" / args.set / args.prompt.stem
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(args.prompt, out / "PROMPT.md")
(out / "CONFIG.json").write_text(json.dumps({"model": args.model, "effort": args.effort, "budget": args.budget}) + "\n")
task = (common.HARNESS / "TASK.md").read_text()
schema = (common.HARNESS / "answer.schema.json").read_text()


def one(case):
    dest = out / f"{case.name}.json"
    if dest.exists():
        return case.name, "kept"
    work = common.WORK_DIR / args.set / args.prompt.stem / case.name
    try:
        common.materialise(case, work)
        started = time.time()
        try:
            answer, raw = common.claude(args.prompt.resolve(), task, schema, work, args.model, args.effort,
                                        args.budget, args.timeout)
            record = {"case": case.name, "changes": answer["changes"], "usage": raw.get("usage"),
                      "cost_usd": raw.get("total_cost_usd"), "turns": raw.get("num_turns")}
        except Exception as error:  # a failed or over-budget session answers nothing and still costs its tokens
            record = {"case": case.name, "changes": [], "error": str(error)[:500], "usage": None}
        record["seconds"] = round(time.time() - started)
        record["mathlib_provided"] = (work / "mathlib").exists()
        dest.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
        return case.name, "error" if "error" in record else f"{len(record['changes'])} change(s)"
    finally:
        shutil.rmtree(work, ignore_errors=True)


with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
    for name, status in pool.map(one, cases):
        print(name, status, flush=True)
