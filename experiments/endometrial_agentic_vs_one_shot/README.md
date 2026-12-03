# Endometrial: agentic vs one_shot

**Question.** OncoTrace can read a pathology report two ways. In `agentic` mode the
model searches and reads the report in pieces, then submits an answer with quoted
evidence. In `one_shot` mode the whole report is in the prompt and the model submits
once (it can still be refused and retry). Does the extra machinery of `agentic` mode
buy more answered patients, more agreement with the human annotations, or fewer
failures, and what does it cost?

**Why it matters.** `agentic` mode makes about 1.6 times as many model calls
(2,790 vs 1,711 on the baseline), so it is only worth keeping if it answers more
patients or answers them better. It also decides where to spend effort fixing
OncoTrace: if both modes lose patients for the same reason, the fix belongs in
OncoTrace's checks and limits, not in the choice of mode.

## What it does

`run_comparison.py` reads one `agentic` run and one `one_shot` run through TraceView,
pairs them by patient, and writes a labelled folder under `results/`. Every table is
over the patients **both** runs have a record for, so a run that finished more
patients is not flattered.

| File | What it counts |
|---|---|
| `outcome.csv` | Patients answered by both, only one, or neither mode |
| `not_answered.csv` | Why a patient got no answer, by OncoTrace's own reason code |
| `totals.csv` | Model calls, prompt and completion tokens (the server's counts), refusals |
| `refusals.csv` | What each mode was refused on, and for how many patients |
| `agreement_invasion.csv`, `agreement_depth.csv` | Agreement with the annotations: correct, wrong, over-committed, abstained, coverage, accuracy, and an exact McNemar p-value on the patients where the modes differ |
| `disagreements.csv` | Patient IDs where one mode answered and the other did not, or the values differ (the list to open in TraceView) |
| `report.md` | All of the above on one page |
| `provenance.json` | What the result was made from: run folders, each run's own provenance (code commit, config hash, model, temperature), task hash, OncoTrace and clinic-repo commits |

No report text is written anywhere: only counts, patient IDs and reason codes.
Accuracy charges an unanswered patient as wrong; `accuracy_if_answered` and `coverage`
are shown beside it because either alone misleads. "Always the commonest annotation"
is shown as a baseline so a score can be read against doing nothing clever.

## The two arms

| | agentic | one_shot |
|---|---|---|
| Config | [`config/endometrial.yaml`](../../config/endometrial.yaml) | [`one_shot.yaml`](one_shot.yaml) |
| Difference | | `mode: one_shot` and `one_shot.max_source_chars: 120000`, nothing else |

The longest report on the roster is 17,875 characters, so `max_source_chars` excludes
no patient. Same model, temperature, limits (24 calls, 8,192 completion tokens) and
roster (546 patients) in both arms.

## Run it

You need the clinic environment, an OncoTrace clone **that has `records.pair()`** in
`viewer/records.py` (OncoTrace pull request #8; until it is merged, check out branch
`yuxuang/paired-compare`), and two finished runs. Make the runs following
[OncoTrace's running guide](https://github.com/uchicago-dsi/oncotrace/blob/main/docs/running.md),
one per config, each with its own output folder, then:

```bash
python experiments/endometrial_agentic_vs_one_shot/run_comparison.py \
  --agentic /path/to/agentic_run --one-shot /path/to/one_shot_run \
  --label baseline
```

Results go to `results/<label>/`. A label that already exists is refused, so earlier
results are never overwritten. Options: `--oncotrace` (default `~/oncotrace`),
`--task`, `--annotations` (default `annotations/`), `--project`. It needs the
OncoTrace client environment (PyYAML and the packages TraceView imports).

## Re-run it later

**After an OncoTrace fix.** Make two new runs with the fixed OncoTrace, keeping the
task contract, roster, configs and annotations, and run the script with a new label
(for example `LABEL=after-fix`). Compare its folder with `results/baseline/`. Look at
whether the reasons in `not_answered.csv` that the fix targets shrink, whether the
refusal counts fall, and whether agreement holds. What counts as an improvement is
for you and your mentor to agree **before** the second run. `provenance.json` names
the OncoTrace commit that made each result.

**With more annotations.** Add files under `annotations/endo_myometrial_invasion/` and
run again with a new label. Compare only results with the same `scored` counts in
`provenance.json`.

**On a run still in progress.** Counts change as records arrive; use a new label and
read the record counts in `provenance.json`.

## Baseline (`results/baseline/`)

Made on 2026-10-19 from two complete 546-patient runs (GLM-5.3-Flash, OncoTrace
`e901b3f`). The agentic run used a personal copy of `config/endometrial.yaml` with an
added `serving` block (how the server was started), and no other change. The runs
themselves hold protected report text and stay outside Git, under
`/net/spaces/annawoodard/oncotrace/workspaces/yuxuang/runs/`.

| | agentic | one_shot |
|---|---|---|
| Answered (of 546) | 503 | 496 |
| No answer: calls used up | 26 | 19 |
| No answer: reply cut off at 8,192 tokens | 17 | 31 |
| Model calls | 2,790 | 1,711 |
| Prompt / completion tokens | 18.7M / 4.8M | 13.7M / 5.9M |
| Invasion agrees with annotation (of 50) | 46 | 43 |
| Depth agrees with annotation (of 50) | 37 | 34 |

What this says, and what it does not:

- Neither mode answers every patient, and they fail differently. `agentic` mostly runs
  out of calls; `one_shot` mostly has its reply cut off. So what: a patient with no
  answer is a lost patient, and the cut-off replies point at a token limit that a fix
  could change, not at hard cases.
- 466 patients are answered by both, with the same invasion value for every one and a
  different depth value for two. 37 patients are answered only by `agentic` and 30 only
  by `one_shot`: the two modes lose largely **different** patients.
- Against the 50 annotations, `agentic` is ahead by 3 patients on both questions, but
  only 4 vs 1 patients separate them (exact McNemar p = 0.375). So what: this does not
  show that either mode is better. It is also close to "always say present" for
  invasion (45/50).
- The 50 annotations are a development reference from medical students, 45 from one
  tissue source site, not an independently adjudicated test set.
- Three patients worth opening in TraceView, read by hand on 2026-10-18 (re-check them):
  `TCGA-A5-A0R7` (one_shot: a quote differed from the report by one character, then
  two replies hit the cap), `TCGA-A5-A0GR` (one_shot: three replies in a row hit the
  cap) and `TCGA-A5-A0VQ` (agentic: the same ambiguous quote submitted until the
  24 calls ran out).

## Updated OncoTrace on OpenRouter (`results/<date_time>_full_cohort/`)

Issue #67. The same comparison again on all 546 patients, with the OncoTrace of
16 November (`d4b7fd3`) instead of the baseline's `e901b3f`. Each mode was run once,
on a laptop over OpenRouter (GLM-5.3-Flash, provider `wafer/us`, temperature 0), with
the configs `config/endometrial_openrouter_invasion_full.yaml` (agentic) and
`..._oneshot.yaml`. The launch scripts are in `experiments/span_and_confidence/launch/`
(PR #65). They are the same two run folders PR #65 scored on the 66 annotated patients:
the folder digests in `inputs/run_provenance.json` are the same as in
`experiments/span_and_confidence/inputs/run_provenance.json`.

**This is not a controlled before/after.** Between the baseline and this run, two
things changed at once: the OncoTrace version, and where the model was served (the
cluster, then OpenRouter, where `wafer/us` serves the model compressed to 4 bits). The
annotations also grew from 50 to 66 patients. So a difference from the baseline cannot be
credited to the OncoTrace update alone.

Both modes were restarted by a watchdog script when no patient finished for 30 minutes,
so both runs were resumed more than once; the agentic run also has two earlier attempts
set aside. The model runs cannot be reproduced bit for bit; the analysis from the
extracted answers is exact.

**Use `results/2026-12-02_213200_full_cohort/`.** It was made by the bare command
below from the committed inputs, on a clean checkout (commit `43390c4`, no uncommitted
files). `make check-provenance` reports 1 record checked and 0 problems, with notes that
the run folders are not shared and that no job log was kept.

### Where the model runs are

The run folders hold report excerpts, so they are not in Git. They are on one laptop,
not in a shared folder; only the person who ran them can read them. They will be copied
to `/net/spaces/annawoodard/oncotrace/workspaces/` once the cluster is reachable. Their
SHA-256 folder digests are in `inputs/run_provenance.json`, under `folder_sha256`.

`extract_full_cohort.py` copies out only what the comparison reads, for all 546
patients: whether the answer was given, the confidence, the value of each field, and
counts of what each patient cost. Every key is on an allow-list; no report text, no
rationale and no quotes are copied.

### How to rerun

From a fresh clone, with no run folders, key or cluster:

```bash
git clone https://github.com/dsi-rse/clinic-2026-whitney-lab.git
cd clinic-2026-whitney-lab
git checkout full-cohort-546
pip install -e .          # dependencies are declared in pyproject.toml
PYTHONPATH=src python experiments/endometrial_agentic_vs_one_shot/analyze_full_cohort.py \
    --compare-to experiments/endometrial_agentic_vs_one_shot/results/<committed folder>
```

It takes a few seconds, writes a new `results/<date_time>_full_cohort/` folder and
prints `MATCHES` only if `who_answered.csv`, `cost.csv`, `refusals.csv`,
`agreement_invasion.csv`, `agreement_depth.csv`, `disagreements.csv` and `summary.txt`
are identical to the committed folder byte for byte. `provenance.json` and `README.md`
in the new folder will differ (they hold the time).

To rebuild the inputs from the run folders (only possible where they are):

```bash
PYTHONPATH=src python experiments/endometrial_agentic_vs_one_shot/extract_full_cohort.py \
    --run agentic=<agentic run folder> --run one_shot=<one-shot run folder>
```

| File | Holds |
|---|---|
| `who_answered.csv` | Patients answered by both modes, one, or neither |
| `cost.csv` | Model calls, tokens and refused answers per mode |
| `refusals.csv` | Refused answers by OncoTrace's reason code, with patients per reason |
| `agreement_invasion.csv`, `agreement_depth.csv` | Answers that agree with the person's mark, with an always-guess reference and an exact McNemar test |
| `disagreements.csv` | The answers where the two modes gave different values |

**Not the same as `results/baseline/`.** The agreement tables here score each answer with
`oncotrace_bench.metrics` (PR #62): the answers that are not right are split into a wrong
value, a made-up finding (the person marked "the report does not say") and held back
wrongly. The baseline used OncoTrace's own scoring, which splits them as "wrong" and
"over-committed". The count of right answers is the same under both; the split of the
rest differs by one to three patients. The `cost.csv` and `refusals.csv` tables match the
local tables made earlier from the same runs.

## Layout

```text
run_comparison.py        the entry point for the baseline (reads run folders)
extract_full_cohort.py   copies the answers out of two run folders into inputs/
analyze_full_cohort.py   the full-cohort comparison (reads inputs/)
one_shot.yaml            the one_shot arm's config
inputs/                  the extracted answers and run_provenance.json
results/<label>/         one folder per run of the experiment
```
