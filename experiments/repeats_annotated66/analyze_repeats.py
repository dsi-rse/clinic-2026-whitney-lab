"""Compare five repeats of the same run: do the answers stay the same?

For each mode (agentic, one_shot), each annotated patient and each field: the
model's value in each of the five repeats, and whether all five agree. Also how
many answers each repeat got right against the person's mark, so the spread
between repeats is visible.

Writes a timestamped results folder with every table, a summary of the numbers,
a provenance record and a README. Only patient IDs, labels and counts are
written. No report text is read.

The input is the committed answers in `inputs/` (labels and confidence, taken
from the model runs by `extract_answers.py`), so this runs from a fresh clone
with no special access. From the repo root:

    PYTHONPATH=src python experiments/repeats_annotated66/analyze_repeats.py \
        --compare-to experiments/repeats_annotated66/results/<committed folder>

With no other arguments it reads the committed inputs and configs. `--compare-to`
checks that every table and `summary.txt` match that committed folder byte for
byte, and exits with an error if they do not.
"""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from oncotrace_bench.metrics import (
    CORRECT_ABSTAIN,
    CORRECT_VALUE,
    INVASION_ABSTAIN_VALUES,
    answer_outcome,
)
from oncotrace_bench.provenance import build, not_shared_tag
from oncotrace_bench.records import ANNOTATIONS_DIR, load_annotations, load_run

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parent.parent
DEFAULT_TASK = REPO_ROOT / "tasks" / "endo_myometrial_invasion.yaml"
INPUTS_DIR = EXPERIMENT_DIR / "inputs"
RUN_PROVENANCE = INPUTS_DIR / "run_provenance.json"
MODES = ("agentic", "oneshot")
REPEATS = 5
CONFIGS = {
    mode: REPO_ROOT / "config" / f"endometrial_openrouter_repeat66_{mode}.yaml"
    for mode in MODES
}
# The model runs are on one laptop. Recorded as the reason in provenance.json.
NOT_SHARED_TO = (
    "a shared workspace under /net/spaces/annawoodard/oncotrace/workspaces/ "
    "once the cluster is reachable"
)
# Files in a results folder that must match when a rerun is compared with it.
COMPARED_FILES = (
    "per_patient.csv",
    "summary_consistency.csv",
    "summary_correct.csv",
    "summary_cost.csv",
    "changed_answers.csv",
    "summary.txt",
)
FIELDS = tuple(INVASION_ABSTAIN_VALUES)
# "confidence" is not a field of the task, but it is compared the same way.
COMPARED = (*FIELDS, "confidence")
ALL_FIELDS = "all five fields"

README_TEMPLATE = """# Five repeats: are the answers the same?

Made {created} by `{command}`.

| | |
|---|---|
| Runs | {runs} |
| OncoTrace commit | {commits} |
| Task contract | {contracts} |
| Clinic commit | `{clinic_commit}`{dirty} |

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
"""


def run_labels(mode: str) -> list[str]:
    """Return the labels of the repeats of one mode, in order."""
    return [f"{mode}_r{k}" for k in range(1, REPEATS + 1)]


def value_of(answer: dict, field: str) -> str:
    """Return the value of a field (or the confidence) as a string for comparing."""
    return str(answer.get(field))


def per_patient_rows(runs: dict[str, dict]) -> list[dict]:
    """Return one row per mode, patient and compared field, with each repeat's value."""
    rows = []
    for mode in MODES:
        labels = run_labels(mode)
        patients = sorted(set.intersection(*(set(runs[label]) for label in labels)))
        for patient in patients:
            for field in COMPARED:
                values = [value_of(runs[l][patient]["answer"], field) for l in labels]
                rows.append(
                    {
                        "mode": mode,
                        "patient": patient,
                        "field": field,
                        "values": " | ".join(values),
                        "n_distinct": len(set(values)),
                        "identical": len(set(values)) == 1,
                    }
                )
    return rows


def consistency_summary(rows: list[dict], runs: dict[str, dict]) -> list[dict]:
    """Return, per mode and field, how many patients had identical repeats."""
    out = []
    for mode in MODES:
        mode_rows = [r for r in rows if r["mode"] == mode]
        patients = sorted({r["patient"] for r in mode_rows})
        for field in (*COMPARED, ALL_FIELDS):
            if field == ALL_FIELDS:
                same = sum(
                    all(
                        r["identical"]
                        for r in mode_rows
                        if r["patient"] == p and r["field"] in FIELDS
                    )
                    for p in patients
                )
            else:
                same = sum(r["identical"] for r in mode_rows if r["field"] == field)
            out.append(
                {
                    "mode": mode,
                    "field": field,
                    "patients": len(patients),
                    "identical_in_all_5": same,
                    "share": same / len(patients),
                }
            )
    return out


def correct_summary(runs: dict[str, dict], annotations: dict) -> list[dict]:
    """Return, per mode and field, the right answers in each repeat and their spread."""
    out = []
    for mode in MODES:
        for field in FIELDS:
            counts, scored = [], None
            for label in run_labels(mode):
                right = total = 0
                for patient, annotation in sorted(annotations.items()):
                    person = annotation["fields"].get(field)
                    record = runs[label].get(patient)
                    if person is None or record is None:
                        continue
                    outcome = answer_outcome(
                        record["answer"].get(field),
                        person["value"],
                        INVASION_ABSTAIN_VALUES[field],
                    )
                    if outcome is None:
                        continue
                    total += 1
                    right += outcome in (CORRECT_VALUE, CORRECT_ABSTAIN)
                counts.append(right)
                scored = total
            out.append(
                {
                    "mode": mode,
                    "field": field,
                    "scored_per_repeat": scored,
                    "right_per_repeat": " | ".join(str(c) for c in counts),
                    "min_right": min(counts),
                    "max_right": max(counts),
                }
            )
    return out


def draw_layers(rows: list[dict], path: Path) -> None:
    """Draw one 3D figure per mode: five stacked layers, one per repeat.

    Each layer is a grid of patients (rows) by compared fields (columns). A cell is
    grey when that repeat gave the value most of the five repeats gave, and red when
    it did not. A patient who never changed is grey in every layer; a red cell marks
    the repeat that disagreed. Patients are sorted so the ones that changed come
    first. matplotlib is only needed for this figure, not for the tables.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    fig = plt.figure(figsize=(17, 9))
    for index, mode in enumerate(MODES, start=1):
        mode_rows = [r for r in rows if r["mode"] == mode]
        patients = sorted({r["patient"] for r in mode_rows})
        # off[patient, field, repeat] is True where that repeat is not the common value
        off = np.zeros((len(patients), len(COMPARED), REPEATS), dtype=bool)
        for row in mode_rows:
            values = row["values"].split(" | ")
            common = Counter(values).most_common(1)[0][0]
            off[patients.index(row["patient"]), COMPARED.index(row["field"])] = [
                value != common for value in values
            ]
        order = sorted(range(len(patients)), key=lambda i: (-off[i].sum(), patients[i]))
        shown = [i for i in order if off[i].any()]
        changed = len(shown)
        off = off[shown]
        patients = [patients[i] for i in shown]

        ax = fig.add_subplot(1, 2, index, projection="3d")
        xs, ys = np.meshgrid(np.arange(len(COMPARED) + 1), np.arange(len(patients) + 1))
        total = len({r["patient"] for r in mode_rows})
        for repeat in range(REPEATS):
            colors = np.where(
                off[:, :, repeat][..., None],
                [0.78, 0.09, 0.09, 1.0],
                [0.82, 0.82, 0.82, 0.55],
            )
            ax.plot_surface(
                xs,
                ys,
                np.full(xs.shape, float(repeat)),
                facecolors=colors,
                shade=False,
                antialiased=False,
                rstride=1,
                cstride=1,
                linewidth=0.6,
                edgecolor="white",
            )
        ax.set_xticks(np.arange(len(COMPARED)) + 0.5)
        ax.set_xticklabels(
            [f.replace("myometrial_", "").replace("_", "\n") for f in COMPARED],
            fontsize=7,
        )
        ax.set_yticks(np.arange(len(patients)) + 0.5)
        ax.set_yticklabels([p.replace("TCGA-", "") for p in patients], fontsize=6)
        ax.set_zticks(range(REPEATS))
        ax.set_zticklabels([f"repeat {k}" for k in range(1, REPEATS + 1)], fontsize=8)
        ax.set_ylabel("patients that changed", fontsize=9, labelpad=18)
        ax.set_title(
            f"{mode}: {changed} of {total} patients changed (an answer or the confidence)",
            fontsize=11,
        )
        ax.view_init(elev=24, azim=-62)
    fig.suptitle(
        "Five repeats as five layers; only patients that changed are shown. "
        "Red = this repeat differs from the value most repeats gave.",
        fontsize=12,
    )
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def guess_baseline(annotations: dict) -> list[dict]:
    """Return, per field, how many answers match always guessing the commonest mark.

    A reference row: a model that ignored the report and always gave the value
    most patients have would get this many right. It is scored the same way as the
    model's answers, so the numbers are out of the same count. It is computed from
    the annotations alone.
    """
    out = []
    for field in FIELDS:
        marks = [
            a["fields"][field]["value"]
            for _, a in sorted(annotations.items())
            if a["fields"].get(field) is not None
        ]
        common = Counter(marks).most_common(1)[0][0]
        outcomes = [
            answer_outcome(common, mark, INVASION_ABSTAIN_VALUES[field])
            for mark in marks
        ]
        scored = [o for o in outcomes if o is not None]
        right = sum(o in (CORRECT_VALUE, CORRECT_ABSTAIN) for o in scored)
        out.append(
            {
                "mode": f"always {common!r}",
                "field": field,
                "scored_per_repeat": len(scored),
                "right_per_repeat": str(right),
                "min_right": right,
                "max_right": right,
            }
        )
    return out


def cost_summary(runs: dict[str, dict], seconds: dict[str, float | None]) -> list[dict]:
    """Return, per mode, what a run cost: the mean over the repeats and the range."""
    out = []
    for mode in MODES:
        per_run = []
        for label in run_labels(mode):
            costs = [record["cost"] for record in runs[label].values()]
            per_run.append(
                {
                    "model_calls": sum(c["model_calls"] for c in costs),
                    "prompt_tokens": sum(c["prompt_tokens"] for c in costs),
                    "completion_tokens": sum(c["completion_tokens"] for c in costs),
                    "rejected_answers": sum(c["rejected_answers"] for c in costs),
                    "most_calls_one_patient": max(c["model_calls"] for c in costs),
                    "minutes": (seconds[label] or 0) / 60,
                    "patients": len(costs),
                }
            )
        for measure in per_run[0]:
            values = [run[measure] for run in per_run]
            out.append(
                {
                    "mode": mode,
                    "measure": measure,
                    "mean_over_repeats": round(sum(values) / len(values), 2),
                    "min": round(min(values), 2),
                    "max": round(max(values), 2),
                }
            )
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write rows as CSV with plain newlines, so a rerun matches byte for byte."""
    columns = list(rows[0]) if rows else ["empty"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def text_table(rows: list[dict], columns: list[str]) -> str:
    """Return rows as a plain-text table with aligned columns."""
    cells = [
        [str(r[c]) if not isinstance(r[c], float) else f"{r[c]:.2f}" for c in columns]
        for r in rows
    ]
    widths = [
        max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)
    ]
    lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths))]
    lines += ["  ".join(v.ljust(w) for v, w in zip(row, widths)) for row in cells]
    return "\n".join(lines)


def write_summary(
    path: Path,
    consistency: list[dict],
    correct: list[dict],
    cost: list[dict],
    changed: list[dict],
) -> None:
    """Write the headline counts and every table, laid out for reading."""
    lines = ["Five repeats of the same run on the 66 annotated patients.", ""]
    for mode in MODES:
        whole = next(
            r for r in consistency if r["mode"] == mode and r["field"] == ALL_FIELDS
        )
        lines.append(
            f"{mode}: {whole['identical_in_all_5']} of {whole['patients']} patients "
            "had the same answer for all five fields in all five repeats."
        )
    lines += [
        "",
        (
            f"{len(changed)} rows below changed between repeats "
            "(one row = one mode, patient and field)."
        ),
        "",
        "Patients with identical answers in all 5 repeats (summary_consistency.csv)",
        text_table(
            consistency, ["mode", "field", "patients", "identical_in_all_5", "share"]
        ),
        "",
        "Right answers per repeat, against the person's mark (summary_correct.csv)",
        text_table(
            correct,
            [
                "mode",
                "field",
                "scored_per_repeat",
                "right_per_repeat",
                "min_right",
                "max_right",
            ],
        ),
        "",
        (
            "What one run cost, averaged over the 5 repeats (summary_cost.csv). "
            "Minutes are wall-clock on a laptop with 5 workers; they are not a "
            "speed ranking."
        ),
        text_table(cost, ["mode", "measure", "mean_over_repeats", "min", "max"]),
        "",
        (
            "A field's value is compared as written. A repeat that gives the same "
            "value with a different quote counts as the same answer."
        ),
    ]
    path.write_text("\n".join(lines) + "\n")


def parse_args() -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--answers-dir", type=Path, default=INPUTS_DIR)
    parser.add_argument("--task", type=Path, default=DEFAULT_TASK)
    parser.add_argument("--annotations", type=Path, default=ANNOTATIONS_DIR)
    parser.add_argument("--run-provenance", type=Path, default=RUN_PROVENANCE)
    parser.add_argument("--out-root", type=Path, default=EXPERIMENT_DIR / "results")
    parser.add_argument(
        "--label", default="repeats", help="suffix of the results folder"
    )
    parser.add_argument(
        "--compare-to",
        type=Path,
        help="a committed results folder: exit with an error unless the tables match it",
    )
    return parser.parse_args()


def relative(path: Path) -> Path:
    """Return `path` relative to the repo root when it is inside it."""
    try:
        return Path(path).resolve().relative_to(REPO_ROOT)
    except ValueError:
        return Path(path)


def compare_folders(new: Path, old: Path) -> list[str]:
    """Return the compared files that differ between two results folders."""
    return [
        name
        for name in COMPARED_FILES
        if (new / name).read_bytes() != (old / name).read_bytes()
    ]


def main() -> None:
    """Compare the repeats and write the results folder."""
    args = parse_args()
    labels = [label for mode in MODES for label in run_labels(mode)]
    folders = {label: args.answers_dir / f"answers_{label}" for label in labels}
    annotations = load_annotations(args.annotations)
    run_states = json.loads(args.run_provenance.read_text())

    inputs = {
        f"answers:{label}:{unit.stem}": unit
        for label, folder in folders.items()
        for unit in sorted((folder / "units").glob("*.json"))
    }
    inputs.update({f"config:{mode}": path for mode, path in CONFIGS.items()})
    inputs["run_provenance"] = args.run_provenance
    inputs.update(
        {f"annotation:{p}": args.annotations / f"{p}.json" for p in annotations}
    )
    # Call build() before writing the output folder, or the folder shows up as
    # uncommitted in the record. The model runs are not read here: the answers
    # files were taken from them, and what OncoTrace recorded about each run was
    # saved in run_provenance.json when they were extracted.
    prov = build(
        inputs=inputs,
        runs={},
        repo_root=REPO_ROOT,
        task=args.task,
        acknowledged={not_shared_tag(label): NOT_SHARED_TO for label in labels},
        run_states=run_states,
        annotated_patients=len(annotations),
    )

    runs = {label: load_run(folder) for label, folder in folders.items()}
    rows = per_patient_rows(runs)
    consistency = consistency_summary(rows, runs)
    correct = correct_summary(runs, annotations) + guess_baseline(annotations)
    cost = cost_summary(runs, {l: run_states[l]["extract_seconds"] for l in labels})
    changed = [r for r in rows if not r["identical"]]

    out = args.out_root / f"{datetime.now().strftime('%Y-%m-%d_%H%M%S')}_{args.label}"
    out.mkdir(parents=True)
    write_csv(out / "per_patient.csv", rows)
    write_csv(out / "summary_consistency.csv", consistency)
    write_csv(out / "summary_correct.csv", correct)
    write_csv(out / "summary_cost.csv", cost)
    write_csv(out / "changed_answers.csv", changed)
    write_summary(out / "summary.txt", consistency, correct, cost, changed)
    draw_layers(rows, out / "layers.png")

    (out / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    facts = prov["runs"].values()
    dirty = prov["clinic_repo"]["uncommitted_files"]
    (out / "README.md").write_text(
        README_TEMPLATE.format(
            created=prov["created_utc"],
            command=f"analyze_repeats.py --answers-dir {relative(args.answers_dir)}",
            runs=", ".join(f"`{label}`" for label in labels),
            commits=", ".join(
                sorted({c for f in facts for c in f["oncotrace_commits"]})
            ),
            contracts=", ".join(
                sorted({d[:12] for f in facts for d in f["contract_digests"]})
            ),
            clinic_commit=prov["clinic_repo"]["commit"],
            dirty=f" (uncommitted files: {len(dirty)})" if dirty else "",
        )
    )
    print(f"wrote {out}")
    if args.compare_to:
        differ = compare_folders(out, args.compare_to)
        if differ:
            raise SystemExit(f"DIFFERS from {args.compare_to}: {', '.join(differ)}")
        print(f"MATCHES {args.compare_to}: {', '.join(COMPARED_FILES)}")


if __name__ == "__main__":
    main()
