"""Take the answers the full-cohort comparison needs out of two OncoTrace run folders.

A run folder holds report excerpts (the model's rationale and tool events), so it
cannot be committed. This keeps only what the comparison reads, for every patient:
whether the answer was given, the model's confidence, the value of each field, and
counts of what the patient cost (model calls, tokens, and how often each kind of
rejected answer happened). No report text, no rationale and no quotes are copied:
every key is on an allow-list below.

It writes, into `inputs/`:

- `answers_<label>/units/<patient>.json`: one file per patient, holding `unit`,
  `answer` and `cost`. This is the layout of a run folder, so the analysis reads it
  with `records.load_run`;
- `run_provenance.json`: what OncoTrace recorded about each run (commit, contract
  digest, model provider), plus `folder_sha256`, a digest of the run's unit files,
  so a reader can tell whether a run folder is the one these answers came from.

Run it only if you have the run folders. The analysis does not need them. From the
repo root:

    PYTHONPATH=src python experiments/endometrial_agentic_vs_one_shot/extract_full_cohort.py \
        --run agentic=<run folder> --run one_shot=<run folder>
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from oncotrace_bench.provenance import run_state
from oncotrace_bench.records import load_run

EXPERIMENT_DIR = Path(__file__).resolve().parent
FIELDS = (
    "myometrial_invasion",
    "myometrial_invasion_percent",
    "depth_basis",
    "adenomyosis_relation",
    "specimen_type",
)
# The only keys copied from an answer.
ANSWER_KEYS = ("status", "confidence", *FIELDS)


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


def cost_of(record: dict) -> dict:
    """Return what one patient cost: calls, tokens and rejected answers by reason.

    A rejected answer is a `recoverable_error` event: the checker refused a
    submission, with a reason code (`signature`), and the model sent it again.
    Only counts and OncoTrace's reason codes are kept.
    """
    events = record.get("events", [])
    responses = [e for e in events if e.get("kind") == "model_response"]
    refused = Counter(
        e.get("signature") for e in events if e.get("kind") == "recoverable_error"
    )
    return {
        "model_calls": record.get("model_calls"),
        "prompt_tokens": sum(int(e.get("prompt_tokens") or 0) for e in responses),
        "completion_tokens": sum(
            int(e.get("completion_tokens") or 0) for e in responses
        ),
        "rejected_by_reason": dict(sorted(refused.items())),
    }


def main() -> None:
    """Write the answers files and the run provenance for every patient."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="append", required=True, metavar="LABEL=PATH")
    parser.add_argument("--out-dir", type=Path, default=EXPERIMENT_DIR / "inputs")
    args = parser.parse_args()

    runs = parse_pairs(args.run)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    provenance = {}
    for label, run_dir in runs.items():
        records = load_run(run_dir)
        out = args.out_dir / f"answers_{label}" / "units"
        out.mkdir(parents=True, exist_ok=True)
        for patient, record in records.items():
            kept = {
                "unit": patient,
                "answer": {
                    key: record["answer"][key]
                    for key in ANSWER_KEYS
                    if key in record["answer"]
                },
                "cost": cost_of(record),
            }
            (out / f"{patient}.json").write_text(
                json.dumps(kept, indent=1, sort_keys=True) + "\n"
            )
        state = run_state(run_dir)
        state.pop("raw", None)
        state["folder_sha256"] = folder_digest(run_dir)
        state["patients_extracted"] = len(records)
        provenance[label] = state
        print(f"{label}: {len(records)} patients -> {out}")
    (args.out_dir / "run_provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True, default=str) + "\n"
    )


if __name__ == "__main__":
    main()
