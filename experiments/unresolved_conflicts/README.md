# Unresolved conflicts

Investigation for issue #15: how the annotations (and later OncoTrace) handle
multiple or conflicting reports of myometrial invasion.

## Files

| File | What it is |
|---|---|
| `annotation_tables.py` | Reads `annotations/endo_myometrial_invasion` and writes the tables below into a new folder `results/<YYYY-MM-DD_HHMMSS>[_label]/`, with `provenance.json` and a README |
| `audit_14_patients.csv` | Hand-made audit of the 14 patients with an `unresolved_conflicts` note in the first 50 annotations. The OncoTrace columns (`oncotrace_cited`, `oncotrace_submitted`, `oncotrace_notes`) were never filled in |
| `results/*.csv` (directly in `results/`) | The first version of the tables, made on 2026-10-22 from the first 50 annotations (Mariam Hassan's), before this script wrote timestamped folders. Kept as made; rerunning the script now covers all 66 annotations and writes a new folder instead |

Each set of tables holds:

| Table | What it is |
|---|---|
| `annotation_overview.csv` | One row per patient: the annotator's values, whether the annotator wrote a note, and any percents found in the evidence |
| `percent_check.csv` | Patients with a number in the evidence, and whether the annotated percent matches the worst case |
| `presence_vs_percent.csv` | Patients whose presence and percent labels do not fit together |
| `cannot_be_determined_breakdown.csv` | The `cannot_be_determined` percents, split by `depth_basis` and numbers found |

No report text is written; only values, counts and computed percents.

## Run it

From the repository root (seconds, needs only the committed annotations):

```bash
make unresolved-conflicts
```

The tables in a new folder should match those of an earlier folder made from
the same annotation files; `provenance.json` records a SHA-256 of each one.

## Caveat

Percents are found by pattern matching on the evidence spans, so every row in
`percent_check.csv` with `matches_worst_case` False must be checked by hand. A
span that is cut off in the middle can give a wrong number.
