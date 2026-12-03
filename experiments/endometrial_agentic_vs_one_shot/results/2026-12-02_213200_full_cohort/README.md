# Full cohort: agentic against one-shot

Made 2026-12-03T03:32:00+00:00 by `analyze_full_cohort.py --answers-dir experiments/endometrial_agentic_vs_one_shot/inputs`.

| | |
|---|---|
| Runs | `agentic`, `one_shot` |
| OncoTrace commit | d4b7fd32c44989d2e68d3c7790c23e33da0544b8 |
| Task contract | 0ae875aa09f6, 3d75c05160a7 |
| Clinic commit | `43390c49b83c0f5b8a34b2779da69a912abb963d` |

All numbers are in `summary.txt`; the tables are the CSV files here. The experiment
README says how to rerun this and what each column means.

## Where the model runs are

The answers in `inputs/` were taken from two model runs. Those run folders hold
report excerpts, so they are not in Git. They were made on one laptop over
OpenRouter and are **not in a shared folder yet**; the person who ran them can
read them. Their SHA-256 folder digests are in `inputs/run_provenance.json`,
under `folder_sha256`. `extract_full_cohort.py` regenerates the answers from the
run folders. Until the run folders are copied to a shared workspace, only someone
with the laptop can rerun that extraction step; the analysis step runs from this
repo alone.
