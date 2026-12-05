# Common commands for oncotrace-bench. Run `make <target>` from the repo root.

# Environment variables from the ignored .env file, if there is one.
# DATA_DIR defaults to ./data/, the same default as .env.example.
-include .env
DATA_DIR ?= ./data/

.PHONY: lint test endometrial-failure-modes evidence-following temperature \
	evidence-buckets unresolved-conflicts issue13-contracts check-provenance \
	definite-disagreements

# Run ruff and the other pre-commit hooks on every file (the TA's lint check).
lint:
	pre-commit run --all-files

# Run the unit tests in tests/.
test:
	pytest


# Run the endometrial failure-modes experiment on one OncoTrace run.
# Usage: make endometrial-failure-modes RUN=/path/to/run LABEL=baseline
# Each LABEL gets its own folder under experiments/endometrial_failure_modes/results/.
endometrial-failure-modes:
ifndef RUN
	$(error RUN must be set to an OncoTrace run folder)
endif
ifndef LABEL
	$(error LABEL must be set to a new name for this result set)
endif
	PYTHONPATH=src python experiments/endometrial_failure_modes/run_experiment.py --run $(RUN) --label $(LABEL)


# Run the evidence-following experiment (issue 8) on the original run and its arms.
# Usage: make evidence-following [LABEL=after-fix] [ARGS="--original <run> ..."]
# Each run gets a timestamped folder under experiments/evidence_following/results/.
evidence-following:
	PYTHONPATH=src python experiments/evidence_following/run_experiment.py $(if $(LABEL),--label $(LABEL)) $(ARGS)

# Compare the temperature 0 and 1.0 runs on the annotated patients.
# Usage: make temperature [LABEL=name] [ARGS="--run t0=<run> --run t1_r1=<run> ..."]
# Each run gets a timestamped folder under experiments/temperature/results/.
temperature:
	PYTHONPATH=src python experiments/temperature/compare_temperature.py $(if $(LABEL),--label $(LABEL)) $(ARGS)

# Compare the evidence-buckets arms on the annotated patients (issue 55).
# Usage: make evidence-buckets [LABEL=name] ARGS="--run baseline_rep1=<run> --run evidence_rep1=<run> ..."
# Each run gets a timestamped folder under experiments/evidence_buckets/results/.
evidence-buckets:
	PYTHONPATH=src python experiments/evidence_buckets/compare_arms.py $(if $(LABEL),--label $(LABEL)) $(ARGS)

# Build the annotation-only tables for the unresolved_conflicts investigation (issue 15).
# Usage: make unresolved-conflicts [ARGS="--label name"]
# Each run gets a timestamped folder under experiments/unresolved_conflicts/results/.
unresolved-conflicts:
	PYTHONPATH=src python experiments/unresolved_conflicts/annotation_tables.py $(ARGS)

# Compare the two issue 13 task contracts (B and C) on the original and edited reports.
# Usage: make issue13-contracts [LABEL=name] [ARGS="--runs-dir <folder> --date <YYYY-MM-DD>"]
# Each run gets a timestamped folder under experiments/evidence_following/results/.
issue13-contracts:
	PYTHONPATH=src python experiments/evidence_following/compare_contracts.py $(if $(LABEL),--label $(LABEL)) $(ARGS)

# Check the provenance records your branch adds or changes (issue 31).
# Usage: make check-provenance [ARGS="experiments"]   # ARGS=experiments audits all
# With no ARGS it checks only records added or changed against origin/main.
check-provenance:
	PYTHONPATH=src python scripts/check_provenance.py $(ARGS)

# Review the two rows where OncoTrace disagrees with a definite annotation (issue 26).
# Usage: make definite-disagreements [LABEL=name] [ARGS="--run t0=<run> ..."]
# Each run gets a timestamped folder under experiments/definite_disagreements/results/.
definite-disagreements:
	PYTHONPATH=src python experiments/definite_disagreements/review_disagreements.py $(if $(LABEL),--label $(LABEL)) $(ARGS)
