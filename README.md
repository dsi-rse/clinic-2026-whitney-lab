# Whitney Lab clinical extraction benchmark

Evaluate how reliably [OncoTrace](https://github.com/dsi-rse/oncotrace)
extracts clinical labels from pathology reports, whether its citations support
those labels, and what retrieval adds compared with reading the whole record.
We use TCGA endometrial cancer reports and one label: how deep the tumor invades
the uterine wall (myometrial invasion).

The repository holds the task definition, reference annotations, run configs,
and one folder per experiment with its analysis code and result tables. OncoTrace
itself (the extraction tool) is a separate repository; this one measures it.

## Contributors

| Name | GitHub | Role |
|---|---|---|
| Kaden Hyatt | [@Nedak23](https://github.com/Nedak23) | Student |
| Helena Wu | [@nicebucket](https://github.com/nicebucket) | Student |
| Yuxuan Gou | [@Xuanxuan-zi](https://github.com/Xuanxuan-zi) | Student |
| Matthew Rossi | [@ross-i](https://github.com/ross-i) | Contributor |
| Anna Woodard | [@annawoodard](https://github.com/annawoodard) | Mentor |
| Mariam Hassan | [@marihassan](https://github.com/marihassan) | Earlier contributor |

Mariam Hassan built the initial endometrial adaptation and made the first 50
annotations (see [docs/endometrial-data.md](docs/endometrial-data.md)).

## Prerequisites

Some steps need access that a fresh clone does not give you. Ask the mentor for it.

| What | Needed for | Without it |
|---|---|---|
| The OncoTrace repository, [dsi-rse/oncotrace](https://github.com/dsi-rse/oncotrace) (private) | Running extractions, and the analyses in `contract_guidelines`, `endometrial_agentic_vs_one_shot`, `endometrial_determinism`, `endometrial_failure_modes`, `evidence_buckets` and `evidence_following`, which import OncoTrace's code | Lint, tests and the other analyses still run |
| A DSI cluster account in the `__oncotrace` group | The shared report store, model weights, GPU server and run folders under `/net/spaces/annawoodard/oncotrace/` | Rebuild the report store from public data with `scripts/endometrial_data/download.sh` |
| An OpenRouter key, from the mentor | Running extractions without the cluster | Use the cluster |

## Repository layout

```text
.
├── README.md                 this file
├── AGENTS.md, CLAUDE.md      rules for coding agents (and people) working here
├── Dockerfile                analysis environment (see "Environment")
├── environment.yml           the same environment for the cluster, with micromamba
├── pyproject.toml            Python package, pinned dependencies, ruff rules
├── Makefile                  one target per analysis, plus lint and test
├── annotations/              reference labels for 66 patients
├── config/                   OncoTrace run configs (cluster and OpenRouter)
├── tasks/                    the task contract: what OncoTrace is asked to extract
├── docs/                     data sources, setup, and the CAP protocol mapping
├── experiments/<name>/       one experiment each: README, code, inputs, results
├── scripts/                  repo-wide scripts: provenance check, data download
├── src/oncotrace_bench/      shared helpers that experiments import
├── tests/                    unit tests for the shared helpers
└── notebooks/                short exploratory notebooks (none yet)
```

### Non-code files

| File | What it is | Where it came from | How it is used |
|---|---|---|---|
| [tasks/endo_myometrial_invasion.yaml](tasks/endo_myometrial_invasion.yaml) | The task contract: the question, the allowed answers (CAP's wording), and the rules for evidence | Mariam Hassan's adaptation, rewritten by the team (see [docs/cap-mapping.md](docs/cap-mapping.md)) | Every run config points to it |
| [tasks/endo_tumor_count.yaml](tasks/endo_tumor_count.yaml) | Draft task contract that counts how many separate tumors a report describes (issue #50) | Team | Not yet used by a committed experiment |
| [annotations/endo_myometrial_invasion/](annotations/endo_myometrial_invasion/) | One JSON file per patient (66): the human answer for invasion and depth, with quoted evidence from the report | Saved from TraceView, OncoTrace's review tool. 50 by Mariam Hassan (a medical student), 16 by Helena Wu | The reference that runs are compared against |
| [config/endometrial.yaml](config/endometrial.yaml) | Run config for the cluster: data paths, model, task | Team | `python -m oncotrace.runner extract --config ...` |
| [config/endometrial_openrouter.yaml](config/endometrial_openrouter.yaml) | The same config for OpenRouter, with the changes marked `CHANGED` | Team | See "Running on OpenRouter" |
| [config/endometrial_openrouter_invasion_full.yaml](config/endometrial_openrouter_invasion_full.yaml), [config/endometrial_openrouter_invasion_oneshot.yaml](config/endometrial_openrouter_invasion_oneshot.yaml) | OpenRouter configs for the full-cohort agentic and one_shot runs that `span_and_confidence` scores | Team | The launch scripts in `experiments/span_and_confidence/launch/` |
| `experiments/*/` configs, rosters, inputs | Each experiment's own configs (`*.yaml`), patient lists (`roster*.csv`), and edited-report specs | Team | Listed and explained in each experiment's README |
| `experiments/*/results/` | Result tables (CSV), a summary or report, and `provenance.json` saying what made them | Written by that experiment's scripts | Cited by the experiment's README and PR |
| [.env.example](.env.example) | Template for your ignored `.env`: `DATA_DIR` and your OpenRouter key | Team | Copy to `.env` |
| [docs/](docs/) | [student-setup.md](docs/student-setup.md) (cluster setup), [endometrial-data.md](docs/endometrial-data.md) and [local-data.md](docs/local-data.md) (data), [cap-mapping.md](docs/cap-mapping.md) (CAP protocol to task contract), [task-contract-guidelines.md](docs/task-contract-guidelines.md) (how to write a task contract), [metrics.md](docs/metrics.md) (how the span and confidence scores work), [PYTHON_DEVELOPMENT_GUIDELINES.md](docs/PYTHON_DEVELOPMENT_GUIDELINES.md) (clinic Python rules) | Team and clinic template | Reference |
| [Dockerfile](Dockerfile), [.dockerignore](.dockerignore) | The Docker image, and what stays out of it (`.env`, data, runs) | Team | See "Running in Docker" |
| [environment.yml](environment.yml) | The same environment for micromamba on the cluster | Team | See "Environment" |
| [.devcontainer/devcontainer.json](.devcontainer/devcontainer.json) | VS Code dev container built from the Dockerfile | Clinic template, updated | "Reopen in Container" in VS Code |
| [.pre-commit-config.yaml](.pre-commit-config.yaml) | The lint hooks: ruff (pinned 0.7.2), formatting, whitespace, YAML and file-size checks | Clinic template | `make lint`, and on every commit after `pre-commit install` |
| [.gitattributes](.gitattributes), [.gitignore](.gitignore) | Line-ending settings, and what Git ignores (`.env`, `data/`, `runs/`, caches) | Clinic template and team | Git |
| [.github/](.github/) | Issue and experiment-PR templates, and the CI workflow that runs lint and tests | Clinic template and team | GitHub |
| [.claude/skills/whitney-lab-pr-review/](.claude/skills/whitney-lab-pr-review/) | A coding-agent skill for reviewing experiment PRs | Matthew Rossi | `/whitney-lab-pr-review` in Claude Code |
| [DataPolicy.md](DataPolicy.md), [LICENSE](LICENSE) | Clinic data policy and the license | Clinic template | Reference |
| [agents.local.example.md](agents.local.example.md) | Template for personal agent preferences | Team | Copy to ignored `agents.local.md` |

## Data

| Data | Source | Access |
|---|---|---|
| TCGA-UCEC pathology reports: 546 patients, OCR text of the scanned reports | [NCI Genomic Data Commons](https://portal.gdc.cancer.gov/projects/TCGA-UCEC) (open access); OCR from [TCGA-Reports, Kefeli & Tatonetti, *Patterns* 2024](https://doi.org/10.1016/j.patter.2024.100933) | Public. Shared copy on the DSI cluster, or rebuild it with `scripts/endometrial_data/download.sh` |
| Reference annotations (66 patients) | Made by hand in TraceView, in this repo | Committed in `annotations/` |
| CAP Endometrium protocol (the answer categories) | [College of American Pathologists](https://www.cap.org/protocols-and-guidelines/cancer-reporting-tools/cancer-protocol-templates) | Public; version used is in [docs/cap-mapping.md](docs/cap-mapping.md) |
| OncoTrace run folders (model answers) | Made by running OncoTrace with a config here | Not in Git. Shared on the cluster under `/net/spaces/annawoodard/oncotrace/workspaces/` (group `__oncotrace`) |

Details: [docs/endometrial-data.md](docs/endometrial-data.md) (source commits,
shared paths, checksums, limitations) and [docs/local-data.md](docs/local-data.md)
(rebuilding the store from public data, step by step). Reports and run outputs
stay out of Git; `data/` and `runs/` are ignored.

The 50 annotations from Mariam Hassan are a reference for development, with 45
from one tissue source site; they are not an independently adjudicated test set.
Keep invasion, depth, clinical indeterminacy, and pipeline non-completion separate
in evaluation.

## Scoring spans and confidence

OncoTrace already scores an answer's **label** against a person's annotation
(accuracy, precision and recall; see `oncotrace.score`). Two other checks live
in [src/oncotrace_bench/metrics.py](src/oncotrace_bench/metrics.py):

- **Did the model quote the right place in the report?** (span scores)
- **Was the model sure when it was right, and unsure when it was wrong?**
  (confidence score)

These are small helper functions. They read no report text: they work on
character positions, labels and confidence levels only.

How they are implemented, step by step, with a worked example and the code to use
them on a run: [docs/metrics.md](docs/metrics.md).

### All the metrics at a glance

Three kinds of check, each answering a different question. An answer can have the
right label and still quote the wrong place, which is worth a look.

| Kind | Metric | Question it answers | How it is worked out | Where it is computed |
|---|---|---|---|---|
| Label | Accuracy | How many labels are right? | Right answers divided by all patients | OncoTrace (`oncotrace.score`) |
| Label | Precision | When the model says "this class", how often is it? | Per class: right divided by all the model put in that class | OncoTrace |
| Label | Recall | Of the patients really in a class, how many did the model find? | Per class: right divided by all a person put in that class | OncoTrace |
| Span | `any_hit` | Did the model quote any place the person marked? | A quote overlaps at least one marked span: yes or no | `metrics.py` |
| Span | `all_hit` | Did it quote every place the person marked? | Quotes overlap every marked span: yes or no | `metrics.py` |
| Span | `hit_rate` | How many of the marked places did it quote? | Marked spans quoted divided by all marked spans | `metrics.py` |
| Span | `mean_coverage` | How much of each marked stretch do the quotes cover? | Shared length divided by the marked span's length, averaged; every marked span counts equally | `metrics.py` |
| Span | `char_coverage` | How much of all the marked text do the quotes cover? | Marked characters covered divided by all marked characters; a long span counts for more | `metrics.py` |
| Span | `precision` | How much of what the model quoted was useful? | Quoted characters inside a marked span divided by all quoted characters; overlapping quotes counted once | `metrics.py` |
| Span | `mean_span_precision` | The same, with every quote counting equally | The useful share of each quote, averaged over quotes | `metrics.py` |
| Span | `quoted_chars`, `n_pred` | How much did the model quote? | Characters quoted (overlaps once) and number of quotes. `quote_stats` gives them without an annotation | `metrics.py` |
| Confidence | Reward or penalty | Was the model sure when it was right, and unsure when it was wrong? | Confident and right scores most; confident and wrong scores least | `metrics.py` |

The sections below explain the span and confidence rows, and what each can and
cannot tell you.

### Span scores

A *span* is a stretch of a report, written as `document`, `start` and `end`
(character positions). OncoTrace writes the spans the model quoted in each
answer, and each annotation holds the spans a person marked.

`score_spans(annotated_spans, model_spans)` compares them for one field of one
patient:

| Result | What it means |
|---|---|
| `n_gold` | How many places the person marked. |
| `any_hit` | The model quoted at least one place the person marked. The lenient check. |
| `all_hit` | The model quoted every place the person marked. The strict check. |
| `hit_rate` | The share of marked places the model quoted. |
| `mean_coverage` | On average, how much of each marked stretch the model's quotes cover (0 to 1). Every marked stretch counts equally. |
| `char_coverage` | How much of all the marked text the quotes cover (0 to 1). A long stretch counts for more. Close to `mean_coverage` when the marked stretches are similar in length. |
| `precision` | The share of the quoted characters that lie inside a marked stretch. Catches a model that quotes a whole page: full coverage, tiny precision. |
| `mean_span_precision` | The same, with every quote counting equally rather than by length. |
| `quoted_chars`, `n_pred` | How many characters and how many quotes the model gave. |

```python
from oncotrace_bench.metrics import score_spans

marked = [
    {"document": "d1", "start": 100, "end": 200},
    {"document": "d1", "start": 500, "end": 600},
]
quoted = [
    {"document": "d1", "start": 90, "end": 150},   # covers half of the first
    {"document": "d1", "start": 700, "end": 800},  # near neither
]
score_spans(marked, quoted)
# {'n_gold': 2, 'any_hit': True, 'all_hit': False,
#  'hit_rate': 0.5, 'mean_coverage': 0.25, 'char_coverage': 0.25,
#  'precision': 0.3125, 'mean_span_precision': 0.4167,
#  'quoted_chars': 160, 'n_pred': 2}
```

**How to read it.** Look at `any_hit` and `all_hit` together; the truth is
between them. A low score means "go and look at this case", not "the model is
wrong". These scores are approximate, for three reasons:

- The same fact can appear twice in a report. If the model quotes the other
  copy, it scores as a miss.
- An answer may need two sentences together. The annotation has no way to say
  so.
- A long quote is not penalized: quoting a whole report covers every marked
  stretch.

Fields with no marked span (for example the annotation says "none stated") are
skipped; `score_spans` returns `None` for them.

### Confidence score

`outcome_score(confidence, outcome)` gives a reward or a penalty for one answer,
depending on how confident the model said it was and what kind of right or wrong
the answer was. `answer_outcome` finds the kind by comparing the model's value
with the person's:

| Outcome | Meaning |
|---|---|
| `correct_value` | Same definite finding |
| `correct_abstain` | Both say the report does not say or cannot tell |
| `wrong_value` | Two different definite findings |
| `fabricated` | The report does not say, the model named a finding (over-commit) |
| `abstained_wrong` | The model said it cannot tell, the person marked something else |

| Confidence | Right | `wrong_value` | `fabricated` | `abstained_wrong` |
|---|---|---|---|---|
| high | +2 | -4 | -5 | -1 |
| medium | +1.5 | -2 | -3 | -1 |
| low | +1 | -1 | -2 | -1 |

A right answer whose quotes are more than 10 times the marked text
(`is_over_quoted`) is rewarded at most +1, the "low" reward, because it has not
pinned down its evidence. It never makes a wrong answer worse.

Most rewarded is confident and right; most penalized is confident and wrong. The
penalty is bigger than the reward so that saying "high" only pays off when the
model is right more than about 67% of the time. Score each field separately and
report one average per field (`mean_outcome_score`) with `outcome_counts`. A
patient the model did not answer has no confidence, so leave them out and report
how many you left out. The full explanation and the reasons for each number are in
[docs/metrics.md](docs/metrics.md#confidence-score).

### Choices made here

The metric set was proposed for issue #52. Helena Wu's proposal gave the idea of each
metric but not every detail. This table says what Helena's proposal gave and what was
chosen here, so a reviewer can change any of it.

| Metric | What Helena's proposal gave | What was chosen here |
|---|---|---|
| Span, yes or no | Do the spans intersect | `any_hit` as given. `all_hit` and `hit_rate` were added because a field can have several marked spans |
| Span, percent | Intersection divided by the length of the marked span | `mean_coverage`, averaged over the marked spans, in characters rather than words (OncoTrace positions are characters). `char_coverage` is added next to it: the same intersection, summed over all marked characters instead of averaged per span (a reviewer asked whether spans should count equally or by length, so both are reported) |
| Confidence | The order: confident and right, then unsure and right, then unsure and wrong, then confident and wrong | The numbers (+2, +1.5, +1 for right; -4, -2, -1 for wrong), a medium level, five outcomes so that a fabricated finding and a refusal to commit are told apart, and a fixed -1 for a refusal that was wrong, one extra point for a fabricated finding, and a reward cap for right answers that quote more than 10 times the marked text. Reasons in `docs/metrics.md` |
| Missing data | Nothing | A field with no marked span is skipped for span scores. A patient the model did not answer is skipped for the confidence score |
| Long quotes | Nothing | Not penalized, so `mean_coverage` is read with `any_hit` and `all_hit` |

The confidence table is a parameter; the other choices are one-line changes.

### Not done yet

- There is no script that applies these to a run, and no result tables yet. They
  need model runs on patients that have annotated spans; the annotations here
  are for the invasion task.
- They are not part of OncoTrace or TraceView.

Run the tests with `python3 -m pytest tests/test_metrics.py`.

## Environment

There are two ways to get the same Python 3.12 environment. Dependencies and
their versions are in [pyproject.toml](pyproject.toml).

- **Docker** (any machine; this is what the final submission is checked with):
  see "Running in Docker" below.
- **Cluster** (micromamba, as the clinic guidelines ask), inside a CPU Slurm
  allocation from the repo root:

  ```bash
  export MAMBA_ROOT_PREFIX="$WORKSPACE/micromamba"
  micromamba create -y -p "$WORKSPACE/envs/clinic-client" -f environment.yml
  ```

  This environment also runs the OncoTrace client. See
  [docs/student-setup.md](docs/student-setup.md) for the full setup (Claude Code,
  shared model weights, TraceView).

Copy `.env.example` to `.env` and fill it in. Scripts read these locations
through `oncotrace_bench.settings` instead of hard-coding paths:

| Variable | What it points to | Default |
|---|---|---|
| `DATA_DIR` | The report store and roster, in `<DATA_DIR>/endometrial/` | `./data/` (on the cluster, `/net/spaces/annawoodard/oncotrace/data`) |
| `WORKSPACE_DIR` | The shared workspace whose `runs/` folder an analysis reads | none; e.g. `/net/spaces/annawoodard/oncotrace/workspaces/khyatt` |
| `ONCOTRACE_REPO` | Your OncoTrace clone | `~/oncotrace` |
| `OPENROUTER_API_KEY` | Your OpenRouter key (see "Running on OpenRouter") | none |

## Running in Docker

```bash
git clone https://github.com/dsi-rse/clinic-2026-whitney-lab.git
cd clinic-2026-whitney-lab
docker build -t oncotrace-bench .
docker run --rm -it -v "$PWD":/project oncotrace-bench
```

The last command opens a shell in the container with the repo at `/project`.
On Linux, add `--user "$(id -u):$(id -g)"` so files the container writes belong
to you. Inside it:

```bash
make lint    # ruff and the other pre-commit checks
make test    # unit tests
make unresolved-conflicts   # an analysis that needs only the committed annotations
```

`make unresolved-conflicts` writes a new timestamped folder under
`experiments/unresolved_conflicts/results/`; its tables should match those of
any earlier folder made from the same annotation files.

You can also skip the shell: `docker run --rm oncotrace-bench make test` runs
the tests on the copy of the repo inside the image. To develop in the same
image from VS Code, use "Reopen in Container" (see `.devcontainer/`).

The other analyses read OncoTrace run folders, which are not in Git, and some
import OncoTrace (see "Prerequisites"). Mount the workspace that holds the runs
(and your OncoTrace clone, if needed) and point the settings at them, for example:

```bash
docker run --rm -it -v "$PWD":/project \
  -v /net/spaces/annawoodard/oncotrace/workspaces/khyatt:/workspace -e WORKSPACE_DIR=/workspace \
  -v ~/oncotrace:/oncotrace -e ONCOTRACE_REPO=/oncotrace \
  oncotrace-bench
make temperature
```

Each experiment's README gives its exact command and which tables should come
out identical.

**What Docker does not cover.** Running OncoTrace itself needs the OncoTrace
repository and either the lab's GPU server on the cluster or an OpenRouter key
(see below). Those runs cannot be reproduced bit for bit: a language model's
output can change between runs. That is why the run folders are kept on the
shared drive and every result folder records them in `provenance.json`.

## Running OncoTrace on the cluster

1. Follow [student setup](docs/student-setup.md) for Claude Code, both skills
   collections, and one Python 3.12 environment for analysis and the OncoTrace client.
   Follow the [clinic Python guidelines](docs/PYTHON_DEVELOPMENT_GUIDELINES.md)
   and set `DATA_DIR` in your ignored `.env`.
2. Follow [OncoTrace's synthetic first-run recipe](https://github.com/dsi-rse/oncotrace#getting-started),
   reusing that client environment. Each student runs the smoke test and inspects
   their own three patient records in [TraceView](docs/student-setup.md#run-traceview).
   Use the [shared weights](docs/student-setup.md#shared-model-weights) when serving;
   check access from your own account.
3. Use [config/endometrial.yaml](config/endometrial.yaml) for your endometrial run.
   It points to the [shared report store and roster](docs/student-setup.md#shared-endometrial-data),
   readable by `__oncotrace`, and attaches to the lab's GLM-5.3-Flash server.
   If the cluster is unavailable, build the same data on your own machine with
   [local data](docs/local-data.md).
   Update the input paths in older personal configs and obtain the active server's
   endpoint/job details from the mentor. Follow [OncoTrace's running guide](https://github.com/dsi-rse/oncotrace/blob/main/docs/running.md)
   for validation, running on the server's compute node, and producing outputs.
4. Give your run its own output directory. Check progress against the roster;
   546 records can include unanswered cases. Start analysis while the run proceeds.

The clinic config has no serving block: use an existing endpoint rather than
`--serve`. A different model or dataset path requires a personal config.

## Running on OpenRouter

Use this on your laptop, or whenever the cluster is down. OpenRouter is a paid
service that hosts GLM-5.3-Flash, the model the cluster runs, so no GPU is
needed. The TCGA reports are public, so sending them there is allowed.

1. Build the data once: `bash scripts/endometrial_data/download.sh`
   (see [local data](docs/local-data.md)).
2. Your mentor sends you your own OpenRouter key. Copy `.env.example` to `.env`,
   paste the key after `OPENROUTER_API_KEY=`, run `chmod 600 .env`, and delete
   the message that carried the key. Never commit the key or post it anywhere.
3. Get an OncoTrace clone at its current `main` (it has to include the
   `endpoint` setting) and a Python environment with `httpx`, `pydantic` and
   `pyyaml`, as in OncoTrace's `envs/oncotrace-client.yml`.
4. From this repo's root:

   ```bash
   set -a; source .env; set +a
   PYTHONPATH=~/oncotrace python -m oncotrace.runner extract \
     --config config/endometrial_openrouter.yaml \
     --output runs/<YYYY-MM-DD>_<experiment>_<arm>
   ```

   For a quick try, copy the config and point its `roster` at a CSV with a
   `unit` column listing a few patients.

[config/endometrial_openrouter.yaml](config/endometrial_openrouter.yaml) is
[config/endometrial.yaml](config/endometrial.yaml) with the changes marked
`CHANGED`: the local data paths, OpenRouter's address and key variable, its name
for the model, and one pinned provider. Every request goes to that one provider
so all answers come from the same copy of the model; each unit record names the
provider that answered. A 50-patient agentic run costs about $0.15 there:
the token counts per patient in
[the full-cohort baseline](experiments/endometrial_agentic_vs_one_shot/results/baseline/totals.csv)
times the provider's price on 16 November 2026.

Results from OpenRouter are not the same as results from the cluster: the
provider runs its own compressed copy of the model on its own software. Say
which one you used when you compare runs. Run folders stay on your machine, out
of Git (`runs/` is ignored); copy them to the shared workspace when the cluster
is back (see "Reproducibility" in [AGENTS.md](AGENTS.md)).

## Experiments

Each experiment is a self-contained folder with a README that states the
question, how it was run, the findings, and how to rerun the analysis. Start
with [endometrial_failure_modes](experiments/endometrial_failure_modes/README.md).

| Experiment | Question | Rerun the analysis |
|---|---|---|
| [endometrial_failure_modes](experiments/endometrial_failure_modes/README.md) | Why does OncoTrace sometimes give no answer, and does its confidence mean anything? | `make endometrial-failure-modes RUN=... LABEL=...` |
| [endometrial_agentic_vs_one_shot](experiments/endometrial_agentic_vs_one_shot/README.md) | Does searching the report in pieces (agentic) beat reading it whole (one_shot)? | see its README |
| [endometrial_baseline_full](experiments/endometrial_baseline_full/README.md) | How often does OncoTrace answer on all 546 patients, and at what cost? | see its README |
| [endometrial_determinism](experiments/endometrial_determinism/README.md) | Do repeated identical runs give the same answers? | `experiments/endometrial_determinism/run_analysis.sh` |
| [evidence_following](experiments/evidence_following/README.md) | Does the answer follow the report text, or a prior? | `make evidence-following`, `make issue13-contracts` |
| [temperature](experiments/temperature/README.md) | Does sampling temperature change the answers? | `make temperature` |
| [definite_disagreements](experiments/definite_disagreements/README.md) | When OncoTrace disagrees with a definite annotation, who is right? | `make definite-disagreements` |
| [unresolved_conflicts](experiments/unresolved_conflicts/README.md) | How do the annotations handle conflicting statements in a report? | `make unresolved-conflicts` |
| [openrouter_providers](experiments/openrouter_providers/README.md) | Which OpenRouter provider of the model should students pin? | see its README |
| [issue42_depth_rules](experiments/issue42_depth_rules/README.md) | Do two new depth rules in the task contract fix the disagreements traced to it? | see its README |
| [contract_guidelines](experiments/contract_guidelines/README.md) | Do written guidelines help a coding agent revise a task contract well? | see its README |
| [evidence_buckets](experiments/evidence_buckets/README.md) | Can each answer say how well the report supports it, so only shaky answers go to a person? | `make evidence-buckets ARGS=...` |
| [span_and_confidence](experiments/span_and_confidence/README.md) | On two full-cohort runs, how do the span and confidence scores in `metrics.py` behave? | see its README |

Shell scripts that serve the model or loop over arms (`run_*.sh`, `*.sbatch`)
use `set -euo pipefail`. Where one failed arm or patient should not stop the
others, the script says so explicitly (`|| rc=$?`, `|| true`, with a comment)
and exits non-zero at the end if any arm failed; check each arm's log either way.

## Exceptions to the clinic coding standard

These follow the project's own rules in [AGENTS.md](AGENTS.md) and conflict
with a line of the clinic standard. Each is deliberate.

| Standard | Where this repo differs | Why |
|---|---|---|
| No `subprocess` without permission | [src/oncotrace_bench/provenance.py](src/oncotrace_bench/provenance.py) and [scripts/check_provenance.py](scripts/check_provenance.py) call `git` (read-only), and the latter `gh` to confirm commits exist on GitHub; [experiments/endometrial_determinism/analyze_repeats.py](experiments/endometrial_determinism/analyze_repeats.py) calls Slurm's `sacct` (read-only); [tests/test_provenance.py](tests/test_provenance.py) builds throwaway git repos | Every result folder must record the exact commit and uncommitted files that made it (AGENTS.md, "Experiments and provenance"), and Python has no standard-library way to ask git or Slurm. Arguments are fixed, never user input |
| No dates in file names | `results/<YYYY-MM-DD_HHMMSS>[_label]/` folders, and run folders named `<date>_<experiment>_<arm>` | AGENTS.md requires a new timestamped folder for every result, so earlier results are never overwritten |
| Relative paths | Run configs (`config/endometrial.yaml`, `experiments/*/configs/*.yaml`) name absolute paths on the DSI cluster | OncoTrace reads these configs on the cluster, where the shared data, weights and run folders live at those paths. Python scripts take their locations from `.env` instead (see "Environment") |
| Bash scripts end in `.sh` | Two Slurm batch scripts end in `.sbatch` | They are submitted with `sbatch`, not run directly; the extension says so. Both follow the other bash rules |

## Development process

- **Issues first.** Each piece of work starts as a GitHub issue, using the
  [clinic task template](.github/ISSUE_TEMPLATE/clinic-task.md).
- **One branch per issue**, named for the author and topic, usually with the
  issue number (for example `yuxuang/issue17-determinism`,
  `hw/unresolved_conflicts`), opened as a pull request against `main`. Experiment PRs use the
  [experiment template](.github/PULL_REQUEST_TEMPLATE/experiment.md):
  findings, design, and results at the top.
- **Review before merge.** The mentor or TA reviews each PR, rerunning the
  analysis from a fresh clone. CI runs lint and tests on every PR.
- **Provenance.** Every result folder holds a `provenance.json` written by
  `oncotrace_bench.provenance.build()`, recording the code, inputs, and runs
  that made it. Run `make check-provenance` before opening a PR
  ([scripts/check_provenance.py](scripts/check_provenance.py)).
- **Where code goes.** Experiment code stays in its experiment's folder. Only
  general helpers that teammates reuse go in `src/oncotrace_bench/`; other
  command-line scripts go in `scripts/` ([scripts/README.md](scripts/README.md)).
  General extraction improvements belong in OncoTrace, dataset-specific
  analysis here.
- **Coding agents.** Students may use coding agents. Read [AGENTS.md](AGENTS.md)
  first; it holds the reproducibility and provenance rules for everyone. Copy
  `agents.local.example.md` to ignored `agents.local.md` for personal
  preferences. An agent asks before changing code a student wrote.

Before committing, run `make lint` (or `pre-commit install` once, so it runs on
every commit) and `make test`.
