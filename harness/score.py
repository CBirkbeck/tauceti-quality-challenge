#!/usr/bin/env python3
"""The score of one or more judged runs.

usage: score.py --set public|private [--run NAME ...]     (default: every run of the set)

points  = sum of the keyed scores (1, 0.5 or 0 per case with a keyed defect)
          minus 1 for every control case on which any change was proposed
tokens  = weighted tokens over ALL cases of the set, in millions (common.WEIGHTS: one unit is one
          uncached input token; cache writes count 1.25, cache reads 0.1, output tokens 5)
score   = points / tokens  (0 when points are not positive)
A run is complete only when every case of the set has an answer; an incomplete run is marked.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

ap = argparse.ArgumentParser()
ap.add_argument("--set", required=True, choices=["public", "private"])
ap.add_argument("--run", action="append")
args = ap.parse_args()
base = common.ROOT / "runs" / args.set
key = common.key_for(args.set)
defects = sum(k["kind"] == "defect" for k in key.values())
rows = []
for run in sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []:
    if args.run and run.name not in args.run:
        continue
    judged = json.loads((run / "JUDGED.json").read_text()) if (run / "JUDGED.json").exists() else {}
    answers = [json.loads(p.read_text()) for p in run.glob("[PX][0-9]*.json")]
    found = sum(j.get("score", 0) for j in judged.values() if j["kind"] == "defect")
    alarms = sum(bool(j.get("false_alarm")) for j in judged.values() if j["kind"] == "control")
    tokens = sum(common.weighted_tokens(a.get("usage")) for a in answers) / 1e6
    points = found - alarms
    rows.append((points / tokens if tokens and points > 0 else 0.0, run.name, found, alarms, points, tokens,
                 sum(a.get("cost_usd") or 0 for a in answers), len(judged) == len(key),
                 sum("error" in a for a in answers)))
print(f"set: {args.set} ({len(key)} cases, {defects} with a keyed defect)")
print(f"{'run':28} {'found':>7} {'alarms':>6} {'points':>7} {'Mtok':>7} {'USD':>7} {'score':>8}")
for score, name, found, alarms, points, tokens, usd, complete, errors in sorted(rows, reverse=True):
    note = ("" if complete else "  INCOMPLETE") + (f"  {errors} failed session(s)" if errors else "")
    print(f"{name:28} {found:7.1f} {alarms:6d} {points:7.1f} {tokens:7.2f} {usd:7.2f} {score:8.2f}{note}")
