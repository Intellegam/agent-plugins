# Review-gate evals

Measure whether `dev-workflow` rates risk, finds defects and decides what
blocks a PR as its skills say. Labels live here, outside `plugins/`, so they
never ship with the plugin.

## Run

```bash
# CI, no cost
python3 -m unittest discover -s tests

# Check every case and rebuild every fixture, no cost
python3 evals/review-gate/run.py --dry-run

# Smoke run
python3 evals/review-gate/run.py --tier smoke --skill-ref origin/main

# Release comparison
python3 evals/review-gate/run.py --tier full --repeats 3 --compare 0.21.1,0.22.0
```

Python 3.9 or newer and Git are enough for the first two. Model runs need a
logged-in `claude` CLI. `--compare` takes plugin versions or Git refs. Results
go to `results/`, which Git ignores, unless `--out` names a file.

## Cases

| Folder | Checks |
| :--- | :--- |
| `cases/discovery` | Rate, review and classify a real diff |
| `cases/policy` | Does one described finding block at one risk level? |
| `cases/workflow` | The next step after a push, a silent reviewer, a usage limit or an "intentional" claim |

This repository is public. Keep cases from private code in a private
directory with its own `cases/` and `mutations/`, and add it with
`--suite <directory>`. Results quote the code they review, so store them there
too. The clones a case names are looked up in `--repos-root`, by default the
directory beside this repository's main checkout.

A discovery case pins full commit SHAs and the SHA-256 of its diff. A patch in
`mutations/` is applied to `head` when no commit holds the defect. Only
`prompt` and `scenario` text reaches a model. The loader rejects wording there
that gives the answer away, and reads a strict subset of YAML: quote anything
it refuses.

Use `tune` cases while editing skills. Look at `holdout` results only to
confirm a finished change. A `spec_gap` case covers a situation the skills do
not define: its answer is reported and never scored.

## Method

Each call runs `claude -p` with read-only tools confined to a temporary copy
without Git history, and without your settings, plugins, hooks or MCP servers.

1. **Rate:** the merge-risk contract gives a level.
2. **Discover:** one reviewer applies the correctness contract, plus the
   quality contract when tests change. The real panel uses separate reviewers.
3. **Classify:** `dev-review` judges each finding at the rated level.
4. **Workflow:** one call per policy or workflow probe.

Code does all grading, from three views of what blocks. `decided` is what the
model called `real-fix`. `predicted` and `gold` apply the 0.22.0 Blocking Bar
to its class, priority and proof, at the rated level and at the gold level.
Older versions are graded by that same bar.

## Read the numbers

- A finding matches a defect when file and symbol agree, so an unrelated claim
  about the same symbol also counts. Read the findings before trusting a
  change in recall.
- A real defect without a label counts against blocking precision.
- Failed and skipped runs are counted, never scored. A comparison scores only
  the runs that every version completed. Exit code 2 means the
  run is incomplete.
- One repeat of a few cases shows breakage, not a small difference.
- `--max-usd` is a runaway guard per process, $50 by default, and not a perfect
  ceiling. The CLI checks it between turns, so
  the last turn of a call can overshoot. The runner holds back 10% of what is
  left for that. With a subscription login the dollars
  are list prices, not charges.
