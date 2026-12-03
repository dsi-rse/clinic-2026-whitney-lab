"""Take the answers the analysis needs out of OncoTrace run folders.

A run folder holds report excerpts (the model's rationale and tool events), so it
cannot be committed. This keeps only what the repeat analysis reads
for the annotated patients: whether the answer was given, the model's confidence,
the value of each field, where each quote sits (character offsets), and the counts
of what the patient cost (model calls, tokens, rejected answers). No report text
and no rationale are copied: every key is on an allow-list below.

It writes, into `inputs/`:

- `answers_<label>/units/<patient>.json`: one file per annotated patient, holding
  `unit`, `document_chars` (length of the report, a number), `answer` and `cost`. This is
  the layout of a run folder, so the analysis reads it with `records.load_run`;
- `run_provenance.json`: what OncoTrace recorded about each run (commit, contract
  digest, model provider), plus `folder_sha256`, a digest of the run's unit files,
  so a reader can tell whether a run folder is the one these answers came from.

Run it only if you have the run folders. The analysis does not need them. From the
repo root:

    PYTHONPATH=src python experiments/repeats_annotated66/extract_answers.py \
        --run agentic_r1=<run folder> --run oneshot_r1=<run folder> ...
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from oncotrace_bench.metrics import INVASION_ABSTAIN_VALUES
from oncotrace_bench.provenance import run_state
from oncotrace_bench.records import ANNOTATIONS_DIR, load_annotations, load_run

EXPERIMENT_DIR = Path(__file__).resolve().parent
FIELDS = tuple(INVASION_ABSTAIN_VALUES)
# The only keys copied from an answer, and from each quote.
ANSWER_KEYS = ("status", "confidence", *FIELDS)
QUOTE_KEYS = ("document", "start", "end", "source")


def parse_pairs(items: list[str]) -> dict[str, Path]:
    """Turn ["label=path", ...] into {label: Path}."""
    pairs = {}
    for item in items:
        label, sep, path = item.partition("=")
        if not sep or not label or not path:
            msg = f"--run needs LABEL=PATH, got {item!r}"
            raise SystemExit(msg)
        pairs[label] = Path(path)
    return pairs


def folder_digest(run_dir: Path) -> str:
    """Return one SHA-256 over the name and SHA-256 of every unit file, in order."""
    lines = [
        f"{path.name} {hashlib.sha256(path.read_bytes()).hexdigest()}"
        for path in sorted(run_dir.glob("units/*.json"))
    ]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def keep(answer: dict) -> dict:
    """Return the allow-listed part of one answer, with its quotes as offsets only."""
    kept = {key: answer[key] for key in ANSWER_KEYS if key in answer}
    kept["quotes"] = {
        field: [
            {key: quote[key] for key in QUOTE_KEYS if key in quote}
            for quote in answer.get("quotes", {}).get(field, [])
        ]
        for field in FIELDS
    }
    return kept


def cost_of(record: dict) -> dict:
    """Return the counts of what one patient cost: calls, tokens, rejected answers.

    Only numbers are kept. A rejected answer is a `recoverable_error` event: the
    submission was refused and the model sent it again.
    """
    events = record.get("events", [])
    responses = [e for e in events if e.get("kind") == "model_response"]
    return {
        "model_calls": record.get("model_calls"),
        "prompt_tokens": sum(int(e.get("prompt_tokens") or 0) for e in responses),
        "completion_tokens": sum(
            int(e.get("completion_tokens") or 0) for e in responses
        ),
        "rejected_answers": sum(e.get("kind") == "recoverable_error" for e in events),
    }


def extract_seconds(run_dir: Path) -> float | None:
    """Return the run's wall-clock seconds from its runner log, or None.

    The runner prints a last line with `extract_seconds`. It sits next to the run
    folder, as `<run folder>.runner.log`. It covers only the last stretch if the
    run was resumed (these runs were not).
    """
    log = run_dir.with_name(run_dir.name + ".runner.log")
    if not log.exists():
        return None
    found = re.findall(r'"extract_seconds": ([\d.]+)', log.read_text())
    return float(found[-1]) if found else None


def main() -> None:
    """Write the answers files and the run provenance for the annotated patients."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="append", required=True, metavar="LABEL=PATH")
    parser.add_argument("--annotations", type=Path, default=ANNOTATIONS_DIR)
    parser.add_argument("--out-dir", type=Path, default=EXPERIMENT_DIR / "inputs")
    args = parser.parse_args()

    runs = parse_pairs(args.run)
    annotated = sorted(load_annotations(args.annotations))
    args.out_dir.mkdir(parents=True, exist_ok=True)

    provenance = {}
    for label, run_dir in runs.items():
        records = load_run(run_dir)
        answers = {
            patient: {
                "unit": patient,
                "document_chars": records[patient].get("document_chars"),
                "answer": keep(records[patient]["answer"]),
                "cost": cost_of(records[patient]),
            }
            for patient in annotated
            if patient in records
        }
        out = args.out_dir / f"answers_{label}" / "units"
        out.mkdir(parents=True, exist_ok=True)
        for patient, record in answers.items():
            (out / f"{patient}.json").write_text(
                json.dumps(record, indent=1, sort_keys=True) + "\n"
            )
        state = run_state(run_dir)
        state.pop("raw", None)
        state["folder_sha256"] = folder_digest(run_dir)
        state["patients_extracted"] = len(answers)
        state["extract_seconds"] = extract_seconds(run_dir)
        provenance[label] = state
        print(
            f"{label}: {len(answers)} of {len(annotated)} annotated patients -> {out}"
        )
    (args.out_dir / "run_provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True, default=str) + "\n"
    )


if __name__ == "__main__":
    main()
