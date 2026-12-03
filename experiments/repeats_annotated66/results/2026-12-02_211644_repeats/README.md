# Five repeats: are the answers the same?

Made 2026-12-03T03:16:44+00:00 by `analyze_repeats.py --answers-dir experiments/repeats_annotated66/inputs`.

| | |
|---|---|
| Runs | `agentic_r1`, `agentic_r2`, `agentic_r3`, `agentic_r4`, `agentic_r5`, `oneshot_r1`, `oneshot_r2`, `oneshot_r3`, `oneshot_r4`, `oneshot_r5` |
| OncoTrace commit | d4b7fd32c44989d2e68d3c7790c23e33da0544b8 |
| Task contract | 100d106323f2, 3f36a9802246 |
| Clinic commit | `199c631675210e4e0e6b45695b174fe5a560a23f` |

All numbers are in `summary.txt`; the tables are the CSV files here:
`per_patient.csv` (one row per mode, patient and field, with the value in each
repeat), `summary_consistency.csv`, `summary_correct.csv`, `summary_cost.csv`, `changed_answers.csv`
(the rows where the repeats disagree). `layers.png` draws the same rows as five
stacked layers (needs matplotlib; it is not compared on a rerun, because image
bytes can differ between matplotlib versions). The experiment README says how to rerun
this and what each column means.

## Where the model runs are

The answers in `inputs/` were taken from ten model runs. Those run folders hold
report excerpts, so they are not in Git. They were made on one laptop over
OpenRouter and are **not in a shared folder yet**; the person who ran them can
read them. Their SHA-256 folder digests are in `inputs/run_provenance.json`,
under `folder_sha256`. `extract_answers.py` regenerates the answers from the run
folders. Until the run folders are copied to a shared workspace, only someone
with the laptop can rerun that extraction step; the analysis step runs from this
repo alone.
