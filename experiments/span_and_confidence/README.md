# Span and confidence metrics on real runs

Applies the metrics from `src/oncotrace_bench/metrics.py` (issue #52, PR #62) to two
existing full-cohort runs of the myometrial-invasion task, scored against the
medical-student annotations in `annotations/endo_myometrial_invasion/`.

This experiment depends on PR #62 (the metrics module). It does not run a model: it
reads runs that already exist.

## Questions

1. The span score can be averaged per marked span (`mean_coverage`) or by marked
   characters (`char_coverage`). On these runs, do they differ?
2. How much do the model's quotes contain beyond the marked text (`precision`,
   `quoted_chars`), and does the 10 times over-quote cutoff ever apply?
3. How does the confidence score split answers into `correct_value`,
   `correct_abstain`, `wrong_value`, `fabricated` and `abstained_wrong`, and how
   does the mean score compare with the earlier symmetric table (+2 / -2)?

What would count as an answer: for question 1, the two agree if the averages differ
by less than 0.05 for every field, and `coverage_gaps.csv` lists the answers that
differ by more than 0.2. For question 3, the new table is working as intended if a
field where the model is often wrong at "high" confidence has a lower mean score
than under the symmetric table. **These criteria were not fixed in advance.** They
were written after an exploratory pass over the same two runs, so they describe
what was seen, not a test that could have failed.

## What is compared

Two runs, the same model and the same 546 patients, differing in one thing: the
mode, `agentic` (the model searches and reads the report in steps) against `one_shot`
(the model is given the whole report once). Only the 66 patients with annotations
are scored.

| | |
|---|---|
| Model | `z-ai/glm-5.3-flash` through OpenRouter, provider `wafer/us` (recorded in `provenance.json`) |
| OncoTrace commit | recorded in `provenance.json` (both runs the same) |
| Task contract | `tasks/endo_myometrial_invasion.yaml` |
| Configs | `configs/endometrial_openrouter_invasion_full.yaml` (agentic), `configs/endometrial_openrouter_invasion_oneshot.yaml` (one-shot); copies of the configs the runs were started with |

## How the runs were made

Both were made on a laptop, over OpenRouter, from the launch scripts kept locally in
`data/endometrial/` (not in Git). The scripts restart the run if no patient finishes
for 30 minutes and reuse the output folder, so **both runs were resumed more than
once**: a restarted run keeps the patients that already had a record. The agentic
run also has two earlier attempts that were moved aside (`.failed_attempt1`,
`.failed_attempt2`); this experiment uses the final folder only. Because of the
resumes, the timings in each run folder describe only the last stretch, not the
whole run, and are not used here.

The run folders hold report excerpts, so they are not in Git. They are on one
laptop, not in the shared space, so `provenance.json` carries an acknowledgment
(`<run>:not_shared`) saying where they will be copied once the cluster is
reachable. Until then a teammate cannot rerun this from the run folders. The
tables below are committed, so they can be read and checked.

## How to rerun

From a fresh clone of this branch, with the two run folders available:

```bash
git clone https://github.com/dsi-rse/clinic-2026-whitney-lab.git
cd clinic-2026-whitney-lab
git checkout span-confidence-experiment
pip install -e .          # numpy, pandas and the rest are declared in pyproject.toml
PYTHONPATH=src python experiments/span_and_confidence/analyze_span_confidence.py \
    --run agentic=<agentic run folder> \
    --run one_shot=<one-shot run folder> \
    --config agentic=experiments/span_and_confidence/configs/endometrial_openrouter_invasion_full.yaml \
    --config one_shot=experiments/span_and_confidence/configs/endometrial_openrouter_invasion_oneshot.yaml \
    --not-shared-to "<where the run folders are kept>"
```

It takes a few seconds and writes a new `results/<date_time>_span_confidence/`
folder each time. The tables (`per_answer.csv`, `summary_*.csv`, `coverage_gaps.csv`)
and `summary.txt` should reproduce exactly from the same run folders. The
timestamp, `provenance.json` and `README.md` in the results folder will differ.

The model outputs cannot be reproduced bit for bit; the runs are the evidence. The
analysis from the run folders is exact.

## What is in a results folder

| File | Holds |
|---|---|
| `per_answer.csv` | One row per run, patient and field: both values, the outcome, the confidence, the span scores, the quoted and marked lengths, and the score under three tables |
| `summary_spans.csv` | Span scores averaged over patients, per run and field |
| `summary_confidence.csv` | Outcome counts and mean scores, per run and field |
| `coverage_gaps.csv` | Answers whose two coverages differ by more than 0.2 |
| `summary.txt` | Every number from the tables, laid out for reading |
| `provenance.json` | What produced the folder (see `AGENTS.md`) |

Only patient IDs, labels, character offsets and counts are written. No report text.

## Limits

- **The annotations are not an adjudicated standard.** They are by medical students,
  one annotator per patient, and the repo README says 45 of them come from one
  tissue source site. A mark that is wrong shows as a model error here. In
  particular `fabricated` depends on the person's mark being right.
- **The repo README says 50 annotations; the folder holds 66.** This experiment does
  not resolve that.
- **Confidence is almost always "high".** The model reports one confidence per
  patient, and it is rarely anything else, so the table's "medium" and "low"
  entries are barely tested here and the "low" level is never used.
- **Fields with no marked span cannot be scored for spans.** For those answers only
  the quote length is reported.
- **The cutoffs and scores are choices** (see `docs/metrics.md`). The 10 times
  over-quote cutoff was chosen after seeing typical quote lengths on these runs, so
  how often it applies here is not an independent check of it.
- **One model, one provider, one task, one run each.** Nothing here says how the
  metrics behave on another model or task, or how much they vary between repeats.
