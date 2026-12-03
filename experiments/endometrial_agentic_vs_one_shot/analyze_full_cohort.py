"""Compare a full-cohort agentic run and a one-shot run on the same patients.

Reads the answers taken out of two OncoTrace run folders (`extract_full_cohort.py`)
and writes a timestamped results folder with count tables: how many patients each
mode answered, what each cost, what each was refused on, and how each agrees with
the human annotations on the two answers that have a person's mark. Only patient
IDs, labels, counts and OncoTrace's own reason codes are written. No report text is
read.

The input is the committed answers in `inputs/`, so this runs from a fresh clone
with no special access. From the repo root:

    PYTHONPATH=src python experiments/endometrial_agentic_vs_one_shot/analyze_full_cohort.py \
        --compare-to experiments/endometrial_agentic_vs_one_shot/results/<committed folder>

With no other arguments it reads the committed inputs and configs. `--compare-to`
checks that every table and `summary.txt` match that committed folder byte for
byte, and exits with an error if they do not.
"""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from math import comb
from pathlib import Path

from oncotrace_bench.metrics import (
    CORRECT_ABSTAIN,
    CORRECT_VALUE,
    FABRICATED,
    INVASION_ABSTAIN_VALUES,
    WRONG_VALUE,
    answer_outcome,
)
from oncotrace_bench.provenance import build, not_shared_tag
from oncotrace_bench.records import ANNOTATIONS_DIR, load_annotations, load_run

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parent.parent
DEFAULT_TASK = REPO_ROOT / "tasks" / "endo_myometrial_invasion.yaml"
INPUTS_DIR = EXPERIMENT_DIR / "inputs"
RUN_PROVENANCE = INPUTS_DIR / "run_provenance.json"
ARMS = ("agentic", "one_shot")
CONFIGS = {
    "agentic": REPO_ROOT / "config" / "endometrial_openrouter_invasion_full.yaml",
    "one_shot": REPO_ROOT / "config" / "endometrial_openrouter_invasion_oneshot.yaml",
}
# The two answers that are compared with the person's mark, as in the baseline.
COMPARED = {"invasion": "myometrial_invasion", "depth": "myometrial_invasion_percent"}
# The model runs are on one laptop. Recorded as the reason in provenance.json.
NOT_SHARED_TO = (
    "a shared workspace under /net/spaces/annawoodard/oncotrace/workspaces/ "
    "once the cluster is reachable"
)
# Files in a results folder that must match when a rerun is compared with it.
COMPARED_FILES = (
    "who_answered.csv",
    "cost.csv",
    "refusals.csv",
    "agreement_invasion.csv",
    "agreement_depth.csv",
    "disagreements.csv",
    "summary.txt",
)

README_TEMPLATE = """# Full cohort: agentic against one-shot

Made {created} by `{command}`.

| | |
|---|---|
| Runs | {runs} |
| OncoTrace commit | {commits} |
| Task contract | {contracts} |
| Clinic commit | `{clinic_commit}`{dirty} |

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
"""


def exact_mcnemar(only_a: int, only_b: int) -> float:
    """Two-sided exact McNemar p-value from the two discordant counts."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(only_a, only_b) + 1))
    return min(1.0, 2 * tail / 2**n)


def is_answered(record: dict | None) -> bool:
    """Return whether a run has a finished answer for the patient."""
    return record is not None and record["answer"].get("status") == "answered"


def who_answered(runs: dict[str, dict], patients: list[str]) -> list[dict]:
    """Return how many patients each combination of the two modes answered."""
    counts = Counter(
        (
            is_answered(runs["agentic"].get(p)),
            is_answered(runs["one_shot"].get(p)),
        )
        for p in patients
    )
    labels = {
        (True, True): "both answered",
        (True, False): "only agentic answered",
        (False, True): "only one_shot answered",
        (False, False): "neither answered",
    }
    return [{"group": labels[key], "patients": counts[key]} for key in labels]


def cost_table(runs: dict[str, dict]) -> list[dict]:
    """Return what each mode spent: calls, tokens and rejected answers."""
    rows = []
    for arm in ARMS:
        records = list(runs[arm].values())
        costs = [r["cost"] for r in records]
        calls = sum(c["model_calls"] for c in costs)
        rows.append(
            {
                "arm": arm,
                "units": len(records),
                "answered": sum(is_answered(r) for r in records),
                "model_calls": calls,
                "calls_per_patient": round(calls / len(records), 2),
                "prompt_tokens": sum(c["prompt_tokens"] for c in costs),
                "completion_tokens": sum(c["completion_tokens"] for c in costs),
                "refusals": sum(sum(c["rejected_by_reason"].values()) for c in costs),
            }
        )
    return rows


def refusal_table(runs: dict[str, dict]) -> list[dict]:
    """Return, per reason code, how many rejected answers and how many patients."""
    count = {arm: Counter() for arm in ARMS}
    patients = {arm: Counter() for arm in ARMS}
    for arm in ARMS:
        for record in runs[arm].values():
            for reason, n in record["cost"]["rejected_by_reason"].items():
                count[arm][reason] += n
                patients[arm][reason] += 1
    reasons = sorted(
        set(count["agentic"]) | set(count["one_shot"]),
        key=lambda r: (-(count["agentic"][r] + count["one_shot"][r]), r),
    )
    return [
        {
            "refusal": reason,
            "agentic_refusals": count["agentic"][reason],
            "agentic_patients": patients["agentic"][reason],
            "one_shot_refusals": count["one_shot"][reason],
            "one_shot_patients": patients["one_shot"][reason],
        }
        for reason in reasons
    ]


def outcome_of(record: dict | None, field: str, mark: dict) -> str:
    """Return the outcome of one answer, with an unanswered patient as a miss."""
    if not is_answered(record):
        return "unanswered"
    return answer_outcome(
        record["answer"].get(field), mark["value"], INVASION_ABSTAIN_VALUES[field]
    )


def agreement_table(
    runs: dict[str, dict], annotations: dict, field: str
) -> tuple[list[dict], dict[str, set[str]]]:
    """Return the agreement rows for one answer, and the patients each mode got right."""
    marks = {
        p: a["fields"][field]
        for p, a in sorted(annotations.items())
        if a["fields"].get(field) is not None
    }
    guess = Counter(m["value"] for m in marks.values()).most_common(1)[0][0]
    rows, right = [], {}
    arms = {arm: runs[arm] for arm in ARMS}
    arms[f"always {guess!r}"] = {
        p: {"answer": {"status": "answered", field: guess}} for p in marks
    }
    for name, run in arms.items():
        outcomes = {p: outcome_of(run.get(p), field, m) for p, m in marks.items()}
        scored = {p: o for p, o in outcomes.items() if o is not None}
        counts = Counter(scored.values())
        right[name] = {
            p for p, o in scored.items() if o in (CORRECT_VALUE, CORRECT_ABSTAIN)
        }
        rows.append(
            {
                "arm": name,
                "scored": len(scored),
                "right": len(right[name]),
                "wrong_value": counts[WRONG_VALUE],
                "made_up": counts[FABRICATED],
                "unanswered": counts["unanswered"],
                "held_back_wrongly": len(scored)
                - len(right[name])
                - counts[WRONG_VALUE]
                - counts[FABRICATED]
                - counts["unanswered"],
                "accuracy": round(len(right[name]) / len(scored), 3),
            }
        )
    only_a = len(right["agentic"] - right["one_shot"])
    only_b = len(right["one_shot"] - right["agentic"])
    rows.append(
        {
            "arm": "only agentic right / only one_shot right",
            "scored": only_a,
            "right": only_b,
            "wrong_value": "",
            "made_up": "",
            "unanswered": "",
            "held_back_wrongly": "",
            "accuracy": f"McNemar exact p={exact_mcnemar(only_a, only_b):.3f}",
        }
    )
    return rows, right


def disagreement_rows(
    runs: dict[str, dict], patients: list[str], annotations: dict
) -> list[dict]:
    """Return one row per patient and answer where the two modes gave different values."""
    rows = []
    for patient in patients:
        both = [runs[arm].get(patient) for arm in ARMS]
        if not all(is_answered(r) for r in both):
            continue
        for name, field in COMPARED.items():
            values = [r["answer"].get(field) for r in both]
            if values[0] != values[1]:
                mark = annotations.get(patient, {}).get("fields", {}).get(field)
                rows.append(
                    {
                        "patient": patient,
                        "answer": name,
                        "agentic": values[0],
                        "one_shot": values[1],
                        "person_mark": mark["value"] if mark else "not annotated",
                    }
                )
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write rows as CSV with plain newlines, so a rerun matches byte for byte."""
    columns = list(rows[0]) if rows else ["empty"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def text_table(rows: list[dict]) -> str:
    """Return rows as a plain-text table with aligned columns."""
    if not rows:
        return "(none)"
    columns = list(rows[0])
    cells = [[str(r[c]) for c in columns] for r in rows]
    widths = [
        max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)
    ]
    lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths, strict=True))]
    lines += [
        "  ".join(v.ljust(w) for v, w in zip(row, widths, strict=True)) for row in cells
    ]
    return "\n".join(lines)


def write_summary(path: Path, tables: dict[str, list[dict]], patients: int) -> None:
    """Write the headline counts and every table, laid out for reading."""
    who = {r["group"]: r["patients"] for r in tables["who_answered"]}
    cost = {r["arm"]: r for r in tables["cost"]}
    lines = [
        f"Agentic and one-shot, each run once on {patients} patients.",
        "",
        f"Both answered: {who['both answered']} of {patients} patients.",
        (
            f"Model calls: agentic {cost['agentic']['model_calls']}, "
            f"one_shot {cost['one_shot']['model_calls']} "
            f"({cost['agentic']['model_calls'] / cost['one_shot']['model_calls']:.1f} times)."
        ),
        (
            f"Prompt tokens: agentic {cost['agentic']['prompt_tokens']}, "
            f"one_shot {cost['one_shot']['prompt_tokens']} "
            f"({cost['agentic']['prompt_tokens'] / cost['one_shot']['prompt_tokens']:.1f} times)."
        ),
        (
            f"The two modes gave different values on {len(tables['disagreements'])} "
            "answers (disagreements.csv)."
        ),
        "",
        "Who answered (who_answered.csv)",
        text_table(tables["who_answered"]),
        "",
        "What each mode spent (cost.csv)",
        text_table(tables["cost"]),
        "",
        "What each mode was refused on (refusals.csv)",
        text_table(tables["refusals"]),
        "",
        "Agreement with the annotations: is there invasion (agreement_invasion.csv)",
        text_table(tables["agreement_invasion"]),
        "",
        "Agreement with the annotations: how deep (agreement_depth.csv)",
        text_table(tables["agreement_depth"]),
        "",
        (
            "'right' counts a value that matches the person's mark and a 'the report "
            "does not say' that matches. 'made_up' is a value where the person marked "
            "'the report does not say'. 'held_back_wrongly' is 'cannot tell' where the "
            "person found a value. Only patients with a mark are scored for agreement."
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
        "--label", default="full_cohort", help="suffix of the results folder"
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
    """Compare the two runs and write the results folder."""
    args = parse_args()
    folders = {arm: args.answers_dir / f"answers_{arm}" for arm in ARMS}
    annotations = load_annotations(args.annotations)
    run_states = json.loads(args.run_provenance.read_text())

    inputs = {
        f"answers:{arm}:{unit.stem}": unit
        for arm, folder in folders.items()
        for unit in sorted((folder / "units").glob("*.json"))
    }
    inputs.update({f"config:{arm}": path for arm, path in CONFIGS.items()})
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
        acknowledged={not_shared_tag(arm): NOT_SHARED_TO for arm in ARMS},
        run_states=run_states,
        annotated_patients=len(annotations),
    )

    runs = {arm: load_run(folder) for arm, folder in folders.items()}
    patients = sorted(set(runs["agentic"]) | set(runs["one_shot"]))
    invasion, _ = agreement_table(runs, annotations, COMPARED["invasion"])
    depth, _ = agreement_table(runs, annotations, COMPARED["depth"])
    tables = {
        "who_answered": who_answered(runs, patients),
        "cost": cost_table(runs),
        "refusals": refusal_table(runs),
        "agreement_invasion": invasion,
        "agreement_depth": depth,
        "disagreements": disagreement_rows(runs, patients, annotations),
    }

    out = args.out_root / f"{datetime.now().strftime('%Y-%m-%d_%H%M%S')}_{args.label}"
    out.mkdir(parents=True)
    for name, rows in tables.items():
        write_csv(out / f"{name}.csv", rows)
    write_summary(out / "summary.txt", tables, len(patients))

    (out / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    facts = prov["runs"].values()
    dirty = prov["clinic_repo"]["uncommitted_files"]
    (out / "README.md").write_text(
        README_TEMPLATE.format(
            created=prov["created_utc"],
            command=f"analyze_full_cohort.py --answers-dir {relative(args.answers_dir)}",
            runs=", ".join(f"`{arm}`" for arm in ARMS),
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
