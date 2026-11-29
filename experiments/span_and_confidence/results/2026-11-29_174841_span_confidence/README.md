# Span and confidence results

Made 2026-11-29T23:48:41+00:00 by `analyze_span_confidence.py --run agentic=/Users/rebecca/clinic-2026-whitney-lab/runs/2026-11-19_invasion_full_agentic --run one_shot=/Users/rebecca/clinic-2026-whitney-lab/runs/2026-11-19_invasion_full_oneshot`.

| | |
|---|---|
| Runs | `agentic`, `one_shot` |
| OncoTrace commit | d4b7fd32c44989d2e68d3c7790c23e33da0544b8 |
| Task contract | 0ae875aa09f6, 3d75c05160a7 |
| Clinic commit | `3d952a72ecc40670245232027b0aba41dee9a0d1` |

All numbers are in `summary.txt`; the tables are the CSV files here:
`per_answer.csv` (one row per run, patient and field), `summary_spans.csv`,
`summary_confidence.csv`, `coverage_gaps.csv`. What each column means is in
`docs/metrics.md`. The experiment README says how to rerun this.
