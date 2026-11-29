"""Score span and confidence metrics on OncoTrace runs against the annotations.

For each run and each annotated field: how well the quotes match the spans a
person marked (hit, two coverages, precision, quote length), and what the
confidence score gives, split by what kind of right or wrong each answer was.

Writes a timestamped results folder with every table, a summary of the numbers,
a provenance record and a README. Only patient IDs, labels, offsets and counts
are written, so the folder can be committed. No report text is read.

Run from the repo root. The runs are passed explicitly; there are no defaults:

    PYTHONPATH=src python experiments/span_and_confidence/analyze_span_confidence.py \
        --run agentic=<run folder> --run one_shot=<run folder> \
        --config agentic=<config yaml> --config one_shot=<config yaml> \
        --not-shared-to "<where the run folders will be copied>"
"""

import argparse
import csv
import json
import statistics
from datetime import datetime
from pathlib import Path

from oncotrace_bench.metrics import (
    CORRECT_ABSTAIN,
    CORRECT_VALUE,
    FABRICATED,
    INVASION_ABSTAIN_VALUES,
    OUTCOMES,
    answer_outcome,
    confidence_score,
    is_over_quoted,
    mean_outcome_score,
    mean_span_scores,
    outcome_score,
    quote_stats,
    score_spans,
)
from oncotrace_bench.metrics import merged as merged_spans
from oncotrace_bench.provenance import build, not_shared_tag
from oncotrace_bench.records import ANNOTATIONS_DIR, load_annotations, load_run

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parent.parent
DEFAULT_TASK = REPO_ROOT / "tasks" / "endo_myometrial_invasion.yaml"

FIELDS = tuple(INVASION_ABSTAIN_VALUES)
LEVELS = ("high", "medium", "low")
# Two coverages that differ by more than this are listed in coverage_gaps.csv.
GAP_THRESHOLD = 0.2

# The confidence table before the review changes (symmetric: a wrong answer cost
# what a right one earned). Kept only to show what the change did.
SYMMETRIC_TABLE = {
    ("high", True): 2.0,
    ("medium", True): 1.5,
    ("low", True): 1.0,
    ("low", False): -1.0,
    ("medium", False): -1.5,
    ("high", False): -2.0,
}

README_TEMPLATE = """# Span and confidence results

Made {created} by `{command}`.

| | |
|---|---|
| Runs | {runs} |
| OncoTrace commit | {commits} |
| Task contract | {contracts} |
| Clinic commit | `{clinic_commit}`{dirty} |

All numbers are in `summary.txt`; the tables are the CSV files here:
`per_answer.csv` (one row per run, patient and field), `summary_spans.csv`,
`summary_confidence.csv`, `coverage_gaps.csv`. What each column means is in
`docs/metrics.md`. The experiment README says how to rerun this.
"""


def parse_pairs(items: list[str], what: str) -> dict[str, Path]:
    """Turn ["label=path", ...] into {label: Path}."""
    pairs = {}
    for item in items:
        label, sep, path = item.partition("=")
        if not sep or not label or not path:
            msg = f"--{what} needs LABEL=PATH, got {item!r}"
            raise SystemExit(msg)
        pairs[label] = Path(path)
    return pairs


def score_run(label: str, run: dict, annotations: dict) -> tuple[list[dict], dict]:
    """Return one row per annotated answer, and counts of what was left out."""
    rows = []
    left_out = {"not_answered": 0, "no_person_value": 0}
    for patient, annotation in sorted(annotations.items()):
        record = run.get(patient)
        if record is None or record["answer"].get("status") != "answered":
            left_out["not_answered"] += 1
            continue
        answer = record["answer"]
        for field in FIELDS:
            person = annotation["fields"].get(field)
            if person is None:
                continue
            outcome = answer_outcome(
                answer.get(field), person["value"], INVASION_ABSTAIN_VALUES[field]
            )
            if outcome is None:
                left_out["no_person_value"] += 1
                continue
            marked = person["spans"]
            quoted = answer.get("quotes", {}).get(field, [])
            over = is_over_quoted(marked, quoted)
            spans = score_spans(marked, quoted) or {}
            right = outcome in (CORRECT_VALUE, CORRECT_ABSTAIN)
            rows.append(
                {
                    "run": label,
                    "patient": patient,
                    "field": field,
                    "model_value": answer.get(field),
                    "person_value": person["value"],
                    "outcome": outcome,
                    "confidence": answer["confidence"],
                    "over_quoted": over,
                    "score": outcome_score(answer["confidence"], outcome, None, over),
                    "score_without_cap": outcome_score(answer["confidence"], outcome),
                    "score_symmetric": confidence_score(
                        answer["confidence"], right, SYMMETRIC_TABLE
                    ),
                    "marked_chars": sum(
                        s["end"] - s["start"] for s in merged_spans(marked)
                    ),
                    "quoted_chars": quote_stats(quoted)["chars"],
                    "n_pred": len(quoted),
                    **{
                        key: spans.get(key)
                        for key in (
                            "n_gold",
                            "any_hit",
                            "all_hit",
                            "hit_rate",
                            "mean_coverage",
                            "char_coverage",
                            "precision",
                            "mean_span_precision",
                        )
                    },
                }
            )
    return rows, left_out


def span_summary(rows: list[dict]) -> list[dict]:
    """Return one row per run and field: the span scores averaged over patients."""
    out = []
    for run in dict.fromkeys(row["run"] for row in rows):
        for field in FIELDS:
            mine = [r for r in rows if r["run"] == run and r["field"] == field]
            scored = [r for r in mine if r["n_gold"] is not None]
            summary = mean_span_scores(scored) or {}
            no_span = [r for r in mine if r["n_gold"] is None]
            gaps = [abs(r["mean_coverage"] - r["char_coverage"]) for r in scored]
            out.append(
                {
                    "run": run,
                    "field": field,
                    "answers": len(mine),
                    "with_marked_span": len(scored),
                    "without_marked_span": len(no_span),
                    **{
                        key: summary.get(key)
                        for key in (
                            "any_hit",
                            "all_hit",
                            "hit_rate",
                            "mean_coverage",
                            "char_coverage",
                            "precision",
                            "mean_span_precision",
                            "n_no_quote",
                            "quoted_chars",
                            "n_pred",
                        )
                    },
                    "max_coverage_gap": max(gaps) if gaps else None,
                    "gap_over_threshold": sum(g > GAP_THRESHOLD for g in gaps),
                    "over_quoted": sum(r["over_quoted"] for r in scored),
                    "quoted_chars_when_no_span": (
                        statistics.mean(r["quoted_chars"] for r in no_span)
                        if no_span
                        else None
                    ),
                }
            )
    return out


def confidence_summary(rows: list[dict]) -> list[dict]:
    """Return one row per run and field: outcome counts and mean scores."""
    out = []
    for run in dict.fromkeys(row["run"] for row in rows):
        for field in FIELDS:
            mine = [r for r in rows if r["run"] == run and r["field"] == field]
            if not mine:
                continue
            counts = {o: sum(r["outcome"] == o for r in mine) for o in OUTCOMES}
            pairs = [(r["confidence"], r["outcome"], r["over_quoted"]) for r in mine]
            out.append(
                {
                    "run": run,
                    "field": field,
                    "answers": len(mine),
                    **{
                        f"confidence_{lvl}": sum(r["confidence"] == lvl for r in mine)
                        for lvl in LEVELS
                    },
                    **counts,
                    "share_right": (counts[CORRECT_VALUE] + counts[CORRECT_ABSTAIN])
                    / len(mine),
                    "mean_score": mean_outcome_score(pairs),
                    "mean_score_without_cap": statistics.mean(
                        r["score_without_cap"] for r in mine
                    ),
                    "mean_score_symmetric": statistics.mean(
                        r["score_symmetric"] for r in mine
                    ),
                    "capped_answers": sum(
                        1 for r in mine if r["score"] != r["score_without_cap"]
                    ),
                }
            )
    return out


def coverage_gaps(rows: list[dict]) -> list[dict]:
    """Return the answers whose two coverages differ by more than the threshold."""
    gaps = []
    for r in rows:
        if r["n_gold"] is None:
            continue
        gap = abs(r["mean_coverage"] - r["char_coverage"])
        if gap > GAP_THRESHOLD:
            gaps.append(
                {
                    "run": r["run"],
                    "patient": r["patient"],
                    "field": r["field"],
                    "mean_coverage": r["mean_coverage"],
                    "char_coverage": r["char_coverage"],
                    "gap": gap,
                    "n_gold": r["n_gold"],
                    "marked_chars": r["marked_chars"],
                }
            )
    return sorted(gaps, key=lambda g: -g["gap"])


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write dict rows to a CSV file with the keys of the first row as columns."""
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: object) -> str:
    """Format one table cell."""
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def text_table(rows: list[dict], columns: list[str]) -> str:
    """Return rows as an aligned plain-text table with the given columns."""
    cells = [columns] + [[fmt(r.get(c)) for c in columns] for r in rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(columns))]
    return "\n".join(
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True))
        for row in cells
    )


def write_summary(
    path: Path, spans: list[dict], conf: list[dict], gaps: list[dict], left_out: dict
) -> None:
    """Write summary.txt: every number the findings can cite."""
    parts = ["# Left out of every table below (patients annotated, per run)"]
    for run, counts in left_out.items():
        parts.append(
            f"{run}: not answered {counts['not_answered']}, "
            f"field without a person value {counts['no_person_value']}"
        )
    parts += [
        "",
        "# Span scores per run and field (averages over answers that have a marked span)",
        text_table(
            spans,
            [
                "run",
                "field",
                "with_marked_span",
                "any_hit",
                "all_hit",
                "mean_coverage",
                "char_coverage",
                "precision",
                "mean_span_precision",
                "n_no_quote",
                "quoted_chars",
                "n_pred",
            ],
        ),
        "",
        f"# Where the two coverages differ by more than {GAP_THRESHOLD}, and over-quoting",
        text_table(
            spans,
            [
                "run",
                "field",
                "max_coverage_gap",
                "gap_over_threshold",
                "over_quoted",
                "without_marked_span",
                "quoted_chars_when_no_span",
            ],
        ),
        "",
        "# Confidence outcomes and mean scores per run and field",
        text_table(
            conf,
            [
                "run",
                "field",
                "answers",
                "confidence_high",
                "confidence_medium",
                "confidence_low",
                *OUTCOMES,
                "share_right",
            ],
        ),
        "",
        text_table(
            conf,
            [
                "run",
                "field",
                "mean_score",
                "mean_score_without_cap",
                "mean_score_symmetric",
                "capped_answers",
            ],
        ),
        "",
        f"# Answers with a coverage gap over {GAP_THRESHOLD}: {len(gaps)} (see coverage_gaps.csv)",
        f"# Fabricated answers, all runs and fields together: {sum(c[FABRICATED] for c in conf)}",
        "",
    ]
    path.write_text("\n".join(parts))


def parse_args() -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--run",
        action="append",
        required=True,
        metavar="LABEL=PATH",
        help="an OncoTrace run folder",
    )
    parser.add_argument(
        "--config",
        action="append",
        default=[],
        metavar="LABEL=PATH",
        help="the config that made that run",
    )
    parser.add_argument(
        "--task", type=Path, default=DEFAULT_TASK, help="the task contract"
    )
    parser.add_argument("--annotations", type=Path, default=ANNOTATIONS_DIR)
    parser.add_argument("--out-root", type=Path, default=EXPERIMENT_DIR / "results")
    parser.add_argument(
        "--label", default="span_confidence", help="suffix of the results folder"
    )
    parser.add_argument(
        "--not-shared-to",
        help="where the run folders will be copied; they are on a laptop now",
    )
    return parser.parse_args()


def main() -> None:
    """Score the runs and write the results folder."""
    args = parse_args()
    runs = parse_pairs(args.run, "run")
    configs = parse_pairs(args.config, "config")
    annotations = load_annotations(args.annotations)

    inputs = {f"config:{label}": path for label, path in configs.items()}
    inputs.update(
        {f"annotation:{p}": args.annotations / f"{p}.json" for p in annotations}
    )
    acknowledged = {}
    if args.not_shared_to:
        acknowledged = {not_shared_tag(label): args.not_shared_to for label in runs}
    # Call build() before writing the output folder, or the folder shows up as
    # uncommitted in the record.
    prov = build(
        inputs=inputs,
        runs=runs,
        repo_root=REPO_ROOT,
        task=args.task,
        acknowledged=acknowledged or None,
        annotated_patients=len(annotations),
    )

    rows, left_out = [], {}
    for label, path in runs.items():
        run_rows, left_out[label] = score_run(label, load_run(path), annotations)
        rows += run_rows
    spans = span_summary(rows)
    conf = confidence_summary(rows)
    gaps = coverage_gaps(rows)

    out = args.out_root / f"{datetime.now().strftime('%Y-%m-%d_%H%M%S')}_{args.label}"
    out.mkdir(parents=True)
    write_csv(out / "per_answer.csv", rows)
    write_csv(out / "summary_spans.csv", spans)
    write_csv(out / "summary_confidence.csv", conf)
    write_csv(out / "coverage_gaps.csv", gaps)
    write_summary(out / "summary.txt", spans, conf, gaps, left_out)

    (out / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    run_states = prov["runs"].values()
    dirty = prov["clinic_repo"]["uncommitted_files"]
    (out / "README.md").write_text(
        README_TEMPLATE.format(
            created=prov["created_utc"],
            command=f"analyze_span_confidence.py {' '.join(f'--run {k}={v}' for k, v in runs.items())}",
            runs=", ".join(f"`{k}`" for k in runs),
            commits=", ".join(
                sorted({c for s in run_states for c in s["oncotrace_commits"]})
            ),
            contracts=", ".join(
                sorted({d[:12] for s in run_states for d in s["contract_digests"]})
            ),
            clinic_commit=prov["clinic_repo"]["commit"],
            dirty=f" (uncommitted files: {len(dirty)})" if dirty else "",
        )
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
