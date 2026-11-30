# Span and confidence results

Made 2026-11-30T00:05:10+00:00 by `analyze_span_confidence.py --answers agentic=/Users/rebecca/clinic-2026-whitney-lab-exp/experiments/span_and_confidence/inputs/answers_agentic.json --answers one_shot=/Users/rebecca/clinic-2026-whitney-lab-exp/experiments/span_and_confidence/inputs/answers_one_shot.json`.

| | |
|---|---|
| Answers | `agentic`, `one_shot` |
| OncoTrace commit | d4b7fd32c44989d2e68d3c7790c23e33da0544b8 |
| Task contract | 0ae875aa09f6, 3d75c05160a7 |
| Clinic commit | `704ccec53a773f5a85b351cbaec4ed6124479de0` |

All numbers are in `summary.txt`; the tables are the CSV files here:
`per_answer.csv` (one row per run, patient and field), `summary_spans.csv`,
`summary_confidence.csv`, `coverage_gaps.csv`. What each column means is in
`docs/metrics.md`. The experiment README says how to rerun this.

## Where the model runs are

The answers in `inputs/` were taken from two model runs. Those run folders hold
report excerpts, so they are not in Git. They were made on one laptop over
OpenRouter and are **not in a shared folder yet**; the person who ran them can
read them. Their SHA-256 folder digests are in `inputs/run_provenance.json`,
under `folder_sha256`. `extract_answers.py` regenerates the answers from the run
folders. Until the run folders are copied to a shared workspace, only someone
with the laptop can rerun that extraction step; the analysis step runs from this
repo alone.
