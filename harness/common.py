"""Shared pieces of the harness: paths, case material, the headless model call, token weights."""
import io, json, os, shutil, subprocess, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness"
# Git repositories the case material is cut from (read-only use: `git archive`). Set both:
#   QB_TAUCETI_GIT  the .git directory of a clone of TauCetiProject/TauCeti with full history
#   QB_MATHLIB_GIT  the .git directory of a clone of Mathlib with full history
TAUCETI_GIT = os.environ.get("QB_TAUCETI_GIT", "")
MATHLIB_GIT = os.environ.get("QB_MATHLIB_GIT", "")
# Answer keys are NOT kept beside the cases. QB_KEY_DIR names a directory holding
# public.KEY.json and private.KEY.json; only the organiser has it.
KEY_DIR = os.environ.get("QB_KEY_DIR", "")
# Case material is laid out under a fresh directory outside this repository (QB_WORK_DIR, or the
# system temporary directory), so a session's working directory has no path to anything else here.
WORK_DIR = Path(os.environ.get("QB_WORK_DIR") or tempfile.gettempdir()) / "tauceti-quality-bench-work"
# One weighted token = one uncached input token, at Anthropic's price ratios.
WEIGHTS = {"input_tokens": 1.0, "cache_creation_input_tokens": 1.25, "cache_read_input_tokens": 0.1, "output_tokens": 5.0}


def key_for(name):
    """The answer key of the list ``name`` as {case: entry}; fails clearly when it is not available."""
    path = Path(KEY_DIR) / f"{name}.KEY.json" if KEY_DIR else None
    if path is None or not path.exists():
        raise SystemExit("no answer key: set QB_KEY_DIR to the directory holding "
                         f"{name}.KEY.json (the keys are held by the organiser, not in this repository)")
    return {k["case"]: k for k in json.loads(path.read_text())}


def weighted_tokens(usage):
    return sum(w * (usage or {}).get(k, 0) for k, w in WEIGHTS.items())


def api_env():
    """The environment of a session: ANTHROPIC_API_KEY, or the output of QB_API_KEY_HELPER."""
    env = dict(os.environ)
    helper = env.get("QB_API_KEY_HELPER")
    if not env.get("ANTHROPIC_API_KEY") and helper:
        env["ANTHROPIC_API_KEY"] = subprocess.check_output([helper], text=True).strip()
    return env


def _archive(git_dir, rev, paths, dest):
    dest.mkdir(parents=True)
    p = subprocess.run(["git", "--git-dir", git_dir, "archive", rev, *paths], capture_output=True)
    if p.returncode:
        shutil.rmtree(dest)
        return False
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tar:
        tar.extractall(dest, filter="data")
    return True


def materialise(case_dir, work):
    """Lay out one case's read-only material under ``work``; returns that directory."""
    if not TAUCETI_GIT or not MATHLIB_GIT:
        raise RuntimeError("set QB_TAUCETI_GIT and QB_MATHLIB_GIT (see harness/common.py)")
    sha = json.loads((case_dir / "meta.json").read_text())["sha"]
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    shutil.copyfile(case_dir / "pr.diff", work / "pr.diff")
    if not _archive(TAUCETI_GIT, sha, ["TauCeti", "lake-manifest.json", "lean-toolchain"], work / "repo"):
        raise RuntimeError(f"commit {sha} is not in {TAUCETI_GIT}")
    manifest = json.loads((work / "repo/lake-manifest.json").read_text())
    rev = next(p["rev"] for p in manifest["packages"] if p["name"] == "mathlib")
    _archive(MATHLIB_GIT, rev, ["Mathlib"], work / "mathlib")  # absent when the revision is not available
    return work


def claude(system_file, message, schema, cwd, model, effort, budget, timeout, tools="Read,Grep,Glob"):
    """One headless session with structured output. Returns (answer, raw result event)."""
    cmd = ["claude", "-p", "--model", model, "--effort", effort, "--permission-mode", "dontAsk",
           "--safe-mode", "--restricted", "--no-session-persistence", "--system-prompt-file", str(system_file),
           "--json-schema", schema, "--max-budget-usd", str(budget), "--output-format", "stream-json", "--verbose"]
    cmd += ["--tools", tools] if tools else ["--tools", ""]
    p = subprocess.run(cmd, input=message, capture_output=True, text=True, cwd=cwd, env=api_env(), timeout=timeout)
    raw = None
    for line in p.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            raw = event
    if raw is None:
        raise RuntimeError(f"no result (exit {p.returncode}): {p.stderr[-400:]}")
    answer = raw.get("structured_output")
    if p.returncode or raw.get("is_error") or not isinstance(answer, dict):
        raise RuntimeError(f"{raw.get('subtype')}: {str(raw.get('result'))[:400]}")
    return answer, raw
