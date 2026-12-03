# Five repeats of agentic and one-shot on the 66 annotated patients

Issue #66. Each mode of the myometrial-invasion task was run five times on the 66
patients that have a person's annotation. This compares cost (model calls, tokens,
time) and stability (does the same patient get the same answer in all five
repeats?), and counts how many answers agree with the annotations in each repeat.

This experiment depends on PR #62 (`provenance.build()` takes `run_states`, and
`oncotrace_bench.metrics` holds the answer rules). Its branch is based on that
one.

## Question

On the same model and the same reports, does the mode (agentic or one-shot) change
how stable the answers are from one run to the next, and what does agentic's extra
cost buy?

What would count as an answer: the two modes are called different in stability only
if the number of patients with five identical repeats differs by more than 3 of 66.
Differences of 1 or 2 patients are noise (issue #28). **These criteria were written
after the ten runs were done and after a quick count**, so they describe what was
seen, not a test that could have failed.

## What is compared

| | |
|---|---|
| What differs | The mode: `agentic` (the model searches and reads the report in steps) or `one_shot` (it gets the whole report once) |
| Everything else | Same model (`z-ai/glm-5.3-flash` through OpenRouter, provider `wafer/us`), temperature 0, same task contract, same OncoTrace commit (recorded in `provenance.json`) |
| Patients | The 66 in `inputs/roster.csv` (every annotation in `annotations/endo_myometrial_invasion/`) |
| Repeats | 5 per mode, each in a new run folder, run one after the other |
| Configs | `config/endometrial_openrouter_repeat66_agentic.yaml` and `..._oneshot.yaml`. They match the full-cohort configs except for the roster |

## How the runs were made

On a laptop, over OpenRouter, with `launch/run_repeats.sh`:

    ONCOTRACE_DIR=<oncotrace clone at the commit in provenance.json> \
        bash experiments/repeats_annotated66/launch/run_repeats.sh

Repeat 1 and the start of repeat 2 ran under an earlier version of the script that
had no `START` setting; it is the same loop. Two agentic attempts stalled after the
laptop slept (the process did not recover) and were stopped: the first agentic
repeat 2 (no patient finished) and the first agentic repeat 4 (8 of 66 patients
finished). Each was set aside as `<run>.failed_attempt1` and the repeat was run
again from the start in a new folder. **No run folder used in the results was
resumed.** The set-aside attempts are not used.

The model outputs cannot be reproduced bit for bit; the ten runs are the evidence.
The analysis from them is exact.

## Where the model runs are

The run folders hold report excerpts (the model's rationale and tool events), so
they are not in Git. They are on one laptop, not in a shared folder; only the person
who ran them can read them. They will be copied to a shared workspace under
`/net/spaces/annawoodard/oncotrace/workspaces/` once the cluster is reachable.
Their SHA-256 folder digests are in `inputs/run_provenance.json`, under
`folder_sha256`.

So that the analysis does not need the run folders, `extract_answers.py` copies out
only what the analysis reads, for the 66 patients: whether the answer was given, the
confidence, the value of each field, the character offsets of the quotes, and the
counts of what each patient cost (model calls, tokens, rejected answers). Every key
it copies is on an allow-list in the script; no report text and no rationale is
copied.

## How to rerun

From a fresh clone, with nothing else: no run folders, no key, no cluster.

```bash
git clone https://github.com/dsi-rse/clinic-2026-whitney-lab.git
cd clinic-2026-whitney-lab
git checkout repeats-66-annotated
pip install -e ".[plots]" # dependencies are declared in pyproject.toml; "plots" (matplotlib) is only for layers.png
PYTHONPATH=src python experiments/repeats_annotated66/analyze_repeats.py \
    --compare-to experiments/repeats_annotated66/results/<committed results folder>
```

It takes a few seconds. The script reads the committed answers in `inputs/`, the
committed annotations and configs, and writes a new
`results/<date_time>_repeats/` folder. Then it checks that `per_patient.csv`,
`summary_consistency.csv`, `summary_correct.csv`, `summary_cost.csv`,
`changed_answers.csv` and `summary.txt` match the committed folder **byte for
byte**. It prints `MATCHES` or exits with an error naming the files that differ.
The timestamp, `provenance.json`, `README.md` and `layers.png` in the new folder
will differ; that is expected (image bytes depend on the matplotlib version).

To rebuild the inputs from the run folders (only possible where they are):

```bash
PYTHONPATH=src python experiments/repeats_annotated66/extract_answers.py \
    --run agentic_r1=<run folder> ... --run oneshot_r5=<run folder>
```

## Current results

**Use `results/2026-12-02_211644_repeats/`.** It was made by the bare command above
from the committed inputs, on a clean checkout (commit `199c631`, no uncommitted
files). `make check-provenance` reports 1 record checked and 0 problems, with notes
that the run folders are not shared and that no job log was kept.

Earlier attempt, kept as evidence: `results/2026-12-02_211543_repeats/` (commit
`303af3a`) was made before the always-guess reference rows were added to
`summary_correct.csv`. Its `per_patient.csv`, `summary_consistency.csv`,
`summary_cost.csv`, `changed_answers.csv` and the model rows of `summary_correct.csv`
are byte for byte the same as the current ones, and so are the first ten rows of
`summary_correct.csv` (the model rows). This was checked by hand with `cmp` and
`diff`, not by committed code.

Do not compare a rerun with the earlier folder: the files differ. Compare with the
current one.

## What is in this experiment

| Path | Holds |
|---|---|
| `analyze_repeats.py` | The analysis. Reads `inputs/`, writes a results folder |
| `extract_answers.py` | Copies the answers and cost counts out of run folders into `inputs/` |
| `inputs/roster.csv` | The 66 annotated patient IDs |
| `inputs/answers_<mode>_r<k>/units/<patient>.json` | One file per patient and run: the answer, quote offsets, and cost counts |
| `inputs/run_provenance.json` | What OncoTrace recorded about each run, its folder digest and its wall-clock seconds |
| `launch/run_repeats.sh` | The script that started the ten runs |
| `results/<date_time>_repeats/` | One folder per analysis run |

A results folder holds:

| File | Holds |
|---|---|
| `per_patient.csv` | One row per mode, patient and field: the value in each of the five repeats, how many distinct values, and whether all five are the same |
| `summary_consistency.csv` | Patients with five identical repeats, per mode and field |
| `summary_correct.csv` | Answers that agree with the person's mark in each repeat, with the smallest and largest |
| `summary_cost.csv` | Calls, tokens, rejected answers and minutes per run, averaged over the repeats with the range |
| `changed_answers.csv` | The rows of `per_patient.csv` where the repeats disagree |
| `summary.txt` | The headline counts and every table, laid out for reading |
| `layers.png` | The five repeats drawn as five layers |
| `provenance.json` | What produced the folder (see `AGENTS.md`) |

Only patient IDs, labels, counts and quote offsets are written. No report text.

## Limits

- **The annotations are not an adjudicated standard.** They are by medical students,
  one annotator per patient. "Right" means "agrees with the person's mark", and it
  counts "both say the report does not say" as right. A mark that is wrong shows as
  a model error here.
- **66 patients, one model, one provider, one task.** A difference of 1 or 2
  patients is noise.
- **Temperature is 0**, so the repeats are as alike as they can be. Higher
  temperature may vary more (see `experiments/temperature`).
- **Times are laptop wall-clock** with 5 workers over OpenRouter. They depend on
  the network and the provider and are not a speed ranking.
- **"Rejected answers"** are `recoverable_error` events in the run records: a
  submission the checker refused and the model sent again. This is read from the
  event name. On the two full 546-patient runs, counting that event gives 585 and
  587, the same as the refusal counts in the earlier comparison tables (#67); it
  was not checked against the OncoTrace documentation.
- **Stability is not accuracy.** Five identical repeats can all be wrong.
