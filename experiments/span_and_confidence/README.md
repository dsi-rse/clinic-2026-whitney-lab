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
| Configs | `config/endometrial_openrouter_invasion_full.yaml` (agentic), `config/endometrial_openrouter_invasion_oneshot.yaml` (one-shot): the configs the runs were started with, unchanged |

## How the runs were made

Both were made on a laptop, over OpenRouter, with the launch scripts in `launch/`.
They are the scripts that were used. Only the `cd` and `PYTHONPATH` lines were
changed, because they named the launching person's own directories: the script now
changes to the repo root itself and reads the OncoTrace clone from `ONCOTRACE_DIR`. The
scripts restart the run if no patient finishes for 30 minutes and reuse the output
folder, so **both runs were resumed more than once**: a restarted run keeps the
patients that already had a record. The agentic run also has two earlier attempts
that were moved aside (`.failed_attempt1`, `.failed_attempt2`); this experiment
uses the final folder only. Because of the resumes, the timings in each run folder
describe only the last stretch, not the whole run, and are not used here.

What the runs read: the report text and the patient list (`data/endometrial/roster_ucec.csv`) are built by `scripts/endometrial_data/download.sh` from the public TCGA reports (see `docs/local-data.md`). The analysis here does not read either; it reads only the annotated patients' answers, so the patient list does not change any table.

## Where the model runs are

The run folders hold report excerpts (the model's rationale and tool events), so
they are not in Git. They are on one laptop, not in a shared folder; only the
person who ran them can read them. They will be copied to a shared workspace under
`/net/spaces/annawoodard/oncotrace/workspaces/` once the cluster is reachable.

Their SHA-256 folder digests (a digest of the unit files in each run) are in
`inputs/run_provenance.json`, under `folder_sha256`. To check that a run folder is
the one the answers came from, rerun `extract_answers.py` on it and compare the
digest.

So that the analysis does not need the run folders, `extract_answers.py` copies out
only what the analysis reads, for the 66 annotated patients, into `inputs/`:
whether the answer was given, the confidence, the value of each field, and the
character offsets of the quotes. Every key it copies is on an allow-list in the
script; no report text and no rationale is copied. The committed inputs are what
the committed results were made from.

## How to rerun

From a fresh clone, with nothing else: no run folders, no key, no cluster.

```bash
git clone https://github.com/dsi-rse/clinic-2026-whitney-lab.git
cd clinic-2026-whitney-lab
git checkout span-confidence-experiment
pip install -e .          # dependencies are declared in pyproject.toml
PYTHONPATH=src python experiments/span_and_confidence/analyze_span_confidence.py \
    --compare-to experiments/span_and_confidence/results/<committed results folder>
```

The folder to compare to is the one named under "Current results" below. It takes
a few seconds. The script reads the committed answers in `inputs/`, the committed
annotations and the committed configs, writes a new
`results/<date_time>_span_confidence/` folder, and then checks that
`per_answer.csv`, `summary_spans.csv`, `summary_confidence.csv`,
`coverage_gaps.csv` and `summary.txt` match the committed folder **byte for byte**.
It prints `MATCHES` or exits with an error naming the files that differ. The
timestamp, `provenance.json` and `README.md` in the new folder will differ; that is
expected.

To rebuild the inputs from the run folders (only possible where they are):

```bash
PYTHONPATH=src python experiments/span_and_confidence/extract_answers.py \
    --run agentic=<agentic run folder> --run one_shot=<one-shot run folder>
```

The model outputs cannot be reproduced bit for bit; the runs are the evidence. The
analysis from the committed answers is exact.

## Current results

**Use `results/2026-11-29_181910_span_confidence/`.** It was made by the bare command above, from the committed inputs only, on a clean checkout, and its provenance record passes `make check-provenance`.

Earlier attempts, kept as evidence:

- `results/2026-11-29_181011_span_confidence/` was made from the same committed inputs before `build()` took saved run states: its script filled the record's runs in after `build()`. Its five compared files are byte for byte the same as the current ones, and the runs recorded in the two `provenance.json` files are the same.
- `results/2026-11-29_174841_span_confidence/` was made from the run folders directly, by an earlier version of the script that wrote no headline counts and wrote CSV files with CRLF line endings. Its four CSV tables hold the same rows and values as the later ones; this was checked by hand, by reading both sets of CSV files and comparing the parsed rows, not by committed code.
- `results/2026-11-29_180510_span_confidence/` was made from the committed inputs, before the second round of fixes (configs moved, inputs read with `load_run`, a whole-report reference column, comparisons computed in `summary.txt`). Its tables hold the same values as the current ones in every column they share; `per_answer.csv` and `summary_spans.csv` lack the columns added later. This was checked by hand, by comparing the parsed CSV rows.
- `results/2026-11-29_180426_span_confidence/` was the first folder made from the committed inputs. Its provenance record had no runs recorded, so the checker rejected it, and it was **removed from the tree**; `git log --all -- experiments/span_and_confidence/results/2026-11-29_180426_span_confidence` finds it in this branch's history.

Do not compare a rerun with an earlier folder: the files differ. Compare with the current one.

## What is in this experiment

| Path | Holds |
|---|---|
| `analyze_span_confidence.py` | The analysis. Reads `inputs/`, writes a results folder |
| `extract_answers.py` | Copies the answers out of run folders into `inputs/` |
| `inputs/answers_<run>/units/<patient>.json` | One file per annotated patient, in the layout of a run folder: report length, answered or not, confidence, each field's value, quote offsets |
| `inputs/run_provenance.json` | What OncoTrace recorded about each run, and its folder digest |
| `../../config/endometrial_openrouter_invasion_*.yaml` | The configs the two runs were started with (in the repo's `config/` folder, because the paths inside them are relative to it) |
| `launch/` | The scripts that started and restarted the runs, with the two path lines changed (see above) |
| `results/<date_time>_span_confidence/` | One folder per analysis run (see below) |

A results folder holds:

| File | Holds |
|---|---|
| `per_answer.csv` | One row per run, patient and field: both values, the outcome, the confidence, the span scores, the quoted and marked lengths, and the score under three tables |
| `summary_spans.csv` | Span scores averaged over patients, per run and field |
| `summary_confidence.csv` | Outcome counts and mean scores, per run and field |
| `coverage_gaps.csv` | Answers whose two coverages differ by more than 0.2 |
| `summary.txt` | The headline counts and every table, laid out for reading |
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
