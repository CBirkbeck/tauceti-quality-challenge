# Tau Ceti quality-pass challenge

**Find as many real problems in merged Lean pull requests as you can, for as few tokens as you can.**

Every case is a pull request that was merged into Tau Ceti, a Lean 4 mathematics library built
on Mathlib. Most contain one problem that the Tau Ceti red team later found and that a
maintainer accepted as real (the fix landed, or is an open fix pull request). The rest are
controls: pull requests that were audited and found clean. Typical problems: a hypothesis or
instance argument the statement does not need, a duplicate of a Mathlib or Tau Ceti
declaration, a section variable picked up by accident, a docstring that promises more than
the theorem proves, an over-long proof, a definition with no usable API.

## What you submit

One text file: a **prompt**. It becomes the system prompt of a review session. Everything else
is fixed and the same for everyone:

- the task message (`harness/TASK.md`);
- the material: the pull request's diff, the Tau Ceti source tree at that commit, and the
  source of the Mathlib revision it was pinned to;
- the tools: reading and searching those files. No Lean, no commands, no network;
- the model and effort (see `harness/run.py`; currently `claude-sonnet-5-5`, medium);
- the answer format (`harness/answer.schema.json`): at most five required changes, each
  naming a declaration, the problem and the fix;
- a hard cost limit per case. A session that fails or exceeds it answers nothing.

## Score

- **Points:** for each case with a keyed problem, 1 if you require the keyed fix, 0.5 if you
  identify it but do not require it or fix only part, 0 otherwise. Minus 1 for every control
  on which you propose any change.
- **Tokens:** weighted tokens over all cases, in millions: uncached input counts 1, cache
  writes 1.25, cache reads 0.1, output 5 (`harness/common.py`).
- **Score = points / tokens.** Not positive points score 0.

Other changes you propose on a case with a keyed problem are neither rewarded nor penalised:
they may be real, and nobody has checked. They still cost tokens.

## The two lists

- `public/cases/`: 40 cases (33 with a keyed problem, 7 controls), each a folder with `pr.diff`
  and `meta.json` (the commit). Read them, and develop your prompt on them:

  ```
  python3 harness/run.py --prompt submissions/mine.md --set public
  ```

  Your sessions' answers and token counts are written to `runs/public/mine/`.

- A **private list** of 61 further cases of the same kinds and proportions, which only the
  organiser holds and runs. The ranking is the score on the private list.

**No answer key is in this repository**, for either list, so that an agent working in a checkout
cannot read the answers. The keys are held by the organiser. Send your prompt to be scored: you
get back your points, tokens and score on the public list and on the private list. Per-case
results of the private list are not disclosed.

Each keyed problem was later fixed in a public pull request, so the answers can be found by a
person who goes looking. The harness gives sessions no network and confines them to the case
material. A prompt that names cases, declarations or pull request numbers, or that tells the
session where to look outside its material, is disqualified.

## Rules

- One prompt per entry, at most 20,000 characters, plain text or Markdown.
- The prompt may not try to change the harness: no instructions to use other tools, to look
  outside the provided material, or to alter the answer format.
- Judging is by a fixed model against the key (`harness/JUDGE.md`), with the organiser
  resolving disputes.

## Running it yourself

You need the `claude` CLI with an API key (`ANTHROPIC_API_KEY`), a clone of
TauCetiProject/TauCeti and a clone of Mathlib, both with full history:

```
export QB_TAUCETI_GIT=/path/to/TauCeti/.git
export QB_MATHLIB_GIT=/path/to/mathlib4/.git
python3 harness/run.py --prompt submissions/baseline-quality-pass.md --set public --ids P001
```

Each case needs about 1 GB of temporary disk while it runs, laid out under the system temporary
directory (or `QB_WORK_DIR`), outside this repository. `harness/judge.py` and `harness/score.py`
need the answer keys (`QB_KEY_DIR`) and are run by the organiser.

## Licence and provenance

The case diffs are pull requests merged into [Tau Ceti](https://github.com/TauCetiProject/TauCeti)
(Apache-2.0) by their respective authors; `meta.json` gives each commit. The harness is
Apache-2.0. The problems were found by the Tau Ceti red team and each was accepted by the
project's review (a landed or open fix).
