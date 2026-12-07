#!/usr/bin/env python3
"""Score the answers of one run against the answer key.

usage: judge.py --set public|private --run NAME [--model claude-sonnet-5-5]

A control case needs no judge: any proposed change is a false alarm. A case with a keyed
defect is judged by a fixed model with no tools (harness/JUDGE.md): 1, 0.5 or 0.
Writes runs/<set>/<NAME>/JUDGED.json. A case already judged is kept.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

ap = argparse.ArgumentParser()
ap.add_argument("--set", required=True, choices=["public", "private"])
ap.add_argument("--run", required=True)
ap.add_argument("--model", default="claude-sonnet-5-5")
args = ap.parse_args()
run = common.ROOT / "runs" / args.set / args.run
key = common.key_for(args.set)
dest = run / "JUDGED.json"
judged = json.loads(dest.read_text()) if dest.exists() else {}
schema = (common.HARNESS / "judge.schema.json").read_text()
common.WORK_DIR.mkdir(parents=True, exist_ok=True)
for case, k in sorted(key.items()):
    answer_file = run / f"{case}.json"
    if case in judged or not answer_file.exists():
        continue
    changes = json.loads(answer_file.read_text())["changes"]
    if k["kind"] == "control":
        judged[case] = {"kind": "control", "false_alarm": bool(changes), "proposed": len(changes)}
    elif not changes:
        judged[case] = {"kind": "defect", "score": 0, "why": "no change proposed", "proposed": 0}
    else:
        message = json.dumps({"keyed_declaration": k["decl"], "keyed_defect": k["defect"],
                              "proposed_changes": changes}, indent=1, ensure_ascii=False)
        verdict, _ = common.claude(common.HARNESS / "JUDGE.md", message, schema, common.WORK_DIR, args.model, "medium", 1.0, 600,
                                   tools="")
        judged[case] = {"kind": "defect", "score": verdict["score"], "why": verdict["why"], "proposed": len(changes)}
    dest.write_text(json.dumps(judged, indent=1, ensure_ascii=False) + "\n")
    print(case, judged[case].get("score", "false alarm" if judged[case].get("false_alarm") else "clean"), flush=True)
