# How the span and confidence metrics are implemented

This page explains how [src/oncotrace_bench/metrics.py](../src/oncotrace_bench/metrics.py)
works, so you can read it, use it on a run, and change it. The short version, with
a table of every metric, is in the "Scoring spans and confidence" section of the
[README](../README.md). The metric set was proposed for issue #52.

## What OncoTrace has, and what this adds

Checked against OncoTrace commit `d4b7fd3`.

| Metric | In OncoTrace and TraceView today | In this repo |
|---|---|---|
| Label: accuracy, precision, recall (and F1, balanced accuracy, MCC, 95% intervals, McNemar, coverage) | Yes, in `oncotrace.score.summarize`; the command line and TraceView share it | Not repeated |
| Confidence | Recorded and shown (TraceView sorts, filters and exports it). **Not scored** against whether the label was right | **New:** the confidence score, with five outcomes (`correct_value`, `correct_abstain`, `wrong_value`, `fabricated`, `abstained_wrong`) |
| Span, yes or no | **Not there.** Annotations store spans, but `AnnotationReference` keeps only the value | **New:** `any_hit` (and `all_hit`, `hit_rate`) |
| Span, percent | **Not there** | **New:** `mean_coverage`, `char_coverage`, `precision`, `mean_span_precision`, `quoted_chars` |

## What it does, in one picture

```
 a run's answer for one patient          a person's annotation for the same patient
 ┌───────────────────────────────┐       ┌────────────────────────────────────┐
 │ label        "one_tumor"      │       │ value   "one_tumor"                │
 │ confidence   "high"           │       │ spans   [ place 1, place 2 ... ]   │
 │ quotes       [ place A, ... ] │       │         (where the evidence is)    │
 └───────────────┬───────────────┘       └─────────────────┬──────────────────┘
                 │                                         │
                 └──────────── compare ────────────────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          ▼                        ▼                        ▼
   label right or wrong?    did the quotes land      how sure was the model,
   (already in OncoTrace)   on the marked places?    and was it right?
                            (span scores)            (confidence score)
```

Only positions, labels and confidence levels are used. No report text is read.

## The logic, step by step

| Step | What happens | Takes in | Done by | Gives out |
|---|---|---|---|---|
| 1. Load the run | Read every patient's answer from a run folder | `runs/<run>/` | `records.load_run` | `{patient: record}` |
| 2. Load the annotations | Read every patient's annotation | `annotations/<task>/` | `records.load_annotations` | `{patient: annotation}` |
| 3. Pair them up | Keep patients that have an annotation and an answer, for one field | The two lists, a field name | Your loop (see "Using it on a run") | One answer and one annotation per patient |
| 4. Check the label | Is the model's label the person's value? | `answer[field]`, `fields[field]["value"]` | `==` here; accuracy, precision and recall in OncoTrace | Right or wrong |
| 5. Check the spans | Did the quotes land on the marked places? | Marked spans, quoted spans | `score_spans` | `n_gold`, `any_hit`, `all_hit`, `hit_rate`, `mean_coverage`, `char_coverage`, `precision`, `mean_span_precision`, `quoted_chars`, `n_pred` |
| 6. Score the confidence | Reward or penalize by confidence and right or wrong | `answer["confidence"]`, right or wrong | `answer_outcome`, `is_over_quoted`, `outcome_score` | One outcome and one score per patient and field |
| 7. Add up | Average over patients; count who was left out | Step 5 and 6 results | `mean_outcome_score`, `outcome_counts`, your own averages | Numbers to report |
| 8. Read | Low span score: look at the case. High confidence and wrong: look at the case | The numbers | You | Cases worth a look |

### Who is left out, and why

| Left out | Why | What to report |
|---|---|---|
| A patient with no annotation | Nothing to compare with | How many |
| A patient the model did not answer (status is not `answered`) | No label, quotes or confidence | How many, and the reason (for example server error) |
| A field with no marked span (`score_spans` returns `None`) | No place to compare against | How many fields |

## What goes in

A **span** is a stretch of a report: `document`, `start` and `end`, where `start`
and `end` are character positions in that document's text.

| Input | Where it comes from |
|---|---|
| The model's label, confidence and quotes | A run folder: `runs/<run>/units/<patient>.json`, under `answer` (`answer["tumor_count"]`, `answer["confidence"]`, `answer["quotes"][field]`) |
| The person's value and marked spans | An annotation file: `annotations/<task>/<patient>.json`, under `fields[field]` (`value` and `spans`) |

`oncotrace_bench.records.load_run` and `load_annotations` read these.

## How each score is worked out

### Span scores

For one field of one patient, take the spans the person marked (`marked`) and
the spans the model quoted (`quoted`).

1. **Overlap.** Two spans overlap by the number of characters they share. Spans
   in different documents share nothing. This is `records.overlap`, so the repo
   has one definition of overlap.
2. **`span_hit(marked_span, quoted)`.** Yes if any quote shares at least one
   character with the marked span.
3. **`span_coverage(marked_span, quoted)`.** The fraction of the marked span that
   the quotes cover. Quotes that overlap each other count once (this is
   `records.covered_fraction`):

   ```
   coverage = characters of the marked span that any quote covers
              ─────────────────────────────────────────────────────
                      length of the marked span
   ```
4. **`score_spans(marked, quoted)`.** Do steps 2 and 3 for every marked span, then
   summarize:

   | Result | How it is worked out |
   |---|---|
   | `n_gold` | Number of marked spans |
   | `any_hit` | At least one marked span was hit |
   | `all_hit` | Every marked span was hit |
   | `hit_rate` | Marked spans hit, divided by `n_gold` |
   | `mean_coverage` | Average of the coverage over the marked spans; every span counts equally |
   | `char_coverage` | Marked characters covered, divided by all marked characters; a long span counts for more |
   | `precision` | Quoted characters inside a marked span, divided by all quoted characters (overlaps once); `None` if nothing was quoted |
   | `mean_span_precision` | The useful share of each quote, averaged, so every quote counts equally |
   | `quoted_chars`, `n_pred` | Characters quoted (overlaps once) and number of quotes |

   To summarize one field over patients, pass the `score_spans` results to
   `mean_span_scores`. It gives the share of patients with `any_hit` and `all_hit`,
   the averages of the other scores, and the average quoted characters and number
   of quotes per patient. Patients who quoted nothing have no precision; they are
   counted in `n_no_quote` and left out of the two precision averages.

   It returns `None` when there is no marked span, so the field is skipped.

A worked example. The person marked two places, `100-200` and `500-600`. The model
quoted `90-150` and `700-800`.

| Marked span | Hit? | Coverage |
|---|---|---|
| 100-200 | yes (the quote 90-150 shares 100-150) | 50 of 100 characters = 0.5 |
| 500-600 | no (700-800 is elsewhere) | 0 |

So `any_hit` is true, `all_hit` is false, `hit_rate` is 0.5 and `mean_coverage` is
0.25. Both marked spans are 100 characters long, so `char_coverage` is also 0.25
(50 of 200 characters).

**Why two coverage numbers.** They differ when the marked spans differ in length.
Say the person marked a 10-character span and a 1000-character span, and the model
quoted only the short one. `mean_coverage` is 0.5 (one of two spans found, every
span counting equally); `char_coverage` is 10 / 1010, about 0.01 (almost none of
the marked text). Neither is "right". `mean_coverage` asks how many pieces of
evidence were found, and a person's choice of how much to highlight does not change
it. `char_coverage` asks how much of the marked text was found, and long marks
dominate it. When the two are close, the choice of weighting does not matter for
that field. When they are far apart, look at the case: the model found the short
evidence and missed the long one, or the reverse.

### Confidence score

The model reports one confidence per patient ("high", "medium" or "low"). The score
rewards a confident right answer and penalizes a confident wrong one. It works in
two steps: first say what kind of right or wrong the answer was, then look up a
score.

**Step 1: the outcome (`answer_outcome`).** Some values mean "the report does not
say" or "cannot tell" (for example `none_stated`, `cannot_be_determined`). Call
them *abstain values*. `INVASION_ABSTAIN_VALUES` lists them for each field of the
invasion task. Naming a wrong finding and refusing to name one are different
mistakes, so there are five outcomes, found by comparing the model's value with the
person's:

| Outcome | When | Example (person / model) |
|---|---|---|
| `correct_value` | Same value, and it is a definite finding | `present` / `present` |
| `correct_abstain` | Same value, and it is an abstain value: the model was right to hold back | `none_stated` / `none_stated` |
| `wrong_value` | Two different definite findings | `not_identified` / `present` |
| `fabricated` | The person marked an abstain value, the model named a definite finding. This is the over-commit case | `cannot_be_determined` / `less_than_50` |
| `abstained_wrong` | The model gave an abstain value, the person marked something else (a finding, or a different abstain value) | `present` / `cannot_be_determined` |

**Telling the three mistakes apart.** Ask what the person marked and what the model
gave:

| The person marked | The model gave | Outcome | In words |
|---|---|---|---|
| "the report does not say" | a definite finding | `fabricated` | The model committed where the report gives no basis |
| a definite finding | "the report does not say" | `abstained_wrong` | The model held back where the report gives an answer |
| a definite finding | a different definite finding | `wrong_value` | Both committed, to different things |

"Commit" here means taking a definite position, not a git commit. `fabricated` is
the name of the category, not a claim about why the model answered as it did: the
code compares two values and cannot see the model's reasoning. It also depends on
the person's mark being right. If the person marked "not stated" and the report
did say, a model that gave the finding is counted as `fabricated`.

If the person has no value for the field (empty), there is no outcome and the
patient is left out for that field. A value that says something definite, such as
`not_identified` (the report says there is no invasion), is **not** an abstain
value.

**Step 2: the score (`outcome_score`).**

| Confidence | Right (`correct_value`, `correct_abstain`) | `wrong_value` | `fabricated` | `abstained_wrong` |
|---|---|---|---|---|
| high | +2 | -4 | -5 | -1 |
| medium | +1.5 | -2 | -3 | -1 |
| low | +1 | -1 | -2 | -1 |

- `abstained_wrong` is a small fixed penalty whatever the confidence. The model was
  cautious, not overconfident, so confidence does not change it.
- `fabricated` costs one point more than `wrong_value` at every level
  (`FABRICATION_EXTRA_PENALTY`). Making up a finding the report does not support is
  the over-commit this score exists to punish. `outcome_counts` also says how many
  wrong answers were fabrications.
- **Over-quoted right answers.** `is_over_quoted(gold_spans, predicted)` is True when
  the model quoted more than 10 times the characters the person marked
  (`OVER_QUOTE_RATIO`). Pass `over_quoted=True` to `outcome_score` and a right
  answer is rewarded at most as much as a "low" one (+1), whatever its confidence.
  A model that quotes pages has not pinned down its evidence, so its confidence is
  not fully earned. Over-quoting changes only rewards: a wrong answer is not made
  worse by it. Where the person marked no span (they answered "not stated"),
  `is_over_quoted` is False, because there is no length to compare with.
- The numbers are a choice made in this repo. Helena Wu's proposal fixed only the
  order: confident and right, then unsure and right, then unsure and wrong, then
  confident and wrong. The table is a parameter, so a reviewer can change it.

**Why the penalty is larger than the reward.** With +2 for "high and right" and -2
for "high and wrong", saying "high" pays off whenever the model is right more than
half the time. Then a model right only 56% of the time still scored above zero
(0.56 × 2 − 0.44 × 2 = +0.24), and a model that always said "high" at
60% right (score 0.4) beat one that honestly said "low" (score 0.2). With -4,
"high" only pays off above 4 / (2 + 4), about 67%. The break-even for "medium" is
2 / (1.5 + 2), about 57%, and for "low" 1 / (1 + 1), 50%. A more confident level
has to be right more often to be worth saying.

**How to add it up (`mean_outcome_score`).** The model gives one confidence per
patient but answers several fields. Score each field on its own with that
confidence, and report one average per field, with `outcome_counts` next to it. Do
not add a patient's fields together: the same confidence would count once per
field. Leave out patients the model did not answer, and fields with no person value,
and report how many were left out.

`confidence_score(confidence, correct)` and `mean_confidence_score` are the
simpler form: one cell of the right/wrong table for a yes-or-no "correct", with no
outcomes. Use `outcome_score` when the field has abstain values.

**Not distinguished.** For ordered values (for example `less_than_50` against
`fifty_or_greater`), a near miss and a far miss score the same. The person's value
is taken as the truth; the annotations are not adjudicated (see the README).

## Why it is built this way

| Choice | Reason |
|---|---|
| Reuse `records.overlap` and `records.covered_fraction` | One definition of overlap in the repo, nothing to keep in step |
| Character positions, not words | Positions in OncoTrace and in annotations are characters. Counting words would need the report text and a rule for splitting it |
| Report `any_hit` and `all_hit` together | The same fact can appear twice in a report, and an answer can need two sentences together. The annotation cannot say which, so the truth is between the lenient and the strict number |
| Score each marked span, then average | Each marked place counts the same, long or short |
| Skip fields with no marked span and patients with no answer | There is nothing to compare, or no confidence to judge |
| The confidence table is a parameter | Helena's proposal fixed only the order, so the numbers and the medium level are choices; they can change without touching the code |
| Five outcomes instead of right or wrong | Naming a finding the report does not support (`fabricated`) and refusing to name one (`abstained_wrong`) are different mistakes. The first is overconfidence, the second is caution |
| One average per field, not per patient | The model gives one confidence per patient; summing a patient's fields would count it once for each |

### Why each number and each rule, in more detail

These answer the review comments on this PR. Each row says what was decided, what
else was possible, and why this one. None of the numbers comes from a medical or
statistical standard; they are choices, listed so a reviewer can disagree with a
specific one.

| Decision | Other options | Why this one |
|---|---|---|
| Report two coverages: `mean_coverage` (every marked span counts equally) and `char_coverage` (long spans count more) | Pick one | Which is better depends on what you ask. `mean_coverage` asks "how many pieces of evidence were found", and a person's choice of how much to highlight does not change it. `char_coverage` asks "how much of the marked text was found". Reporting both costs one extra number, and when they are far apart the field is worth a look |
| Add `precision` (useful share of the quoted characters) | Coverage only | Coverage cannot see a model that quotes a whole report: it covers every marked span. Precision is the other side of that, so the pair tells "found it" from "found it by quoting everything" |
| Report `precision` and `mean_span_precision` | One of them | Same reason as the two coverages: one counts characters, the other counts quotes equally |
| `quote_stats` needs no annotation | Fold it into `score_spans` | A field with no marked span (the person wrote "none stated") returns `None` from `score_spans`, but a model can still quote too much for it. Length is worth knowing there too |
| Five outcomes, not right or wrong | Right or wrong only | A model that names a finding the report does not support (`fabricated`) and a model that says "cannot tell" when the person found an answer (`abstained_wrong`) both get the label wrong, but they are different mistakes. The first is overconfidence, which the confidence score exists to punish. The second is caution, which it should not punish as hard |
| `fabricated` costs one point more than `wrong_value` | Same score (counted separately); a much heavier penalty | A reviewer asked how over-committing should be scored when the model is not simply wrong. Making up a finding is worse than choosing wrongly between two findings, so it costs more. One extra point keeps the order intact (more confident is still worse) and does not dominate the table. The size of the step is a choice |
| Over-quoted right answers are rewarded at most as much as "low" | No effect on the confidence score; a smaller reward scaled by precision | A reviewer's comment on quote length. A right answer that quotes pages has not shown where its evidence is, so confidence should not be fully rewarded. Scaling by precision would shrink every reward, because precision is below 1 whenever a person marks less than the whole sentence the model quoted. A cap triggers only on extreme cases. It limits rewards only, so one mistake is never punished twice |
| Over-quote ratio 10 | Another ratio; a ratio per field | A person may mark only part of a sentence and the model quote the whole sentence, so some difference in length is normal. Ten times is meant to be well past that. It was set before looking at how often it triggers on a full run, so it may need changing once there are committed results. 10 is a choice, and `max_ratio` is a parameter |
| `abstained_wrong` is a fixed -1, whatever the confidence | Use the "wrong" column; no penalty at all | Using the "wrong" column would punish "high confidence that the report does not say" like a confident wrong finding. No penalty would let a model that always says "cannot tell" score zero. -1 is the smallest penalty in the table, the same as "low and wrong" |
| `correct_abstain` scores like `correct_value` | A smaller reward | Saying "the report does not say" when it does not is a correct answer, and rewarding it less would teach a model to guess. Not distinguished, to keep the table small |
| Wrong answers cost more than right answers earn: -4, -2, -1 against +2, +1.5, +1 (and -5, -3, -2 for `fabricated`) | Symmetric (+2 / -2) | See "Why the penalty is larger than the reward" above. With -4, "high" pays off above about 67% right |
| "medium" is -2 (and +1.5) | Halfway between high and low (-2.5 / +1.5) | "Medium" has to sit between the other two levels in both columns. The medium break-even, about 57%, falls between 50% (low) and 67% (high). The exact number is a choice |
| One confidence per patient, scored per field, averaged per field | One score per patient over all its fields | The model gives one confidence per patient. Summing a patient's fields would count it once for each field, and a patient with many annotated fields would weigh more |
| A field with no person value is left out | Count it as right or wrong | There is nothing to compare against. The count of patients left out is reported next to the number |
| Near misses are not told apart from far misses | Partial credit for ordered values | Which values are "near" would need a rule per field. Written down as a limit instead |

### Why each field's abstain values are what they are

An abstain value is one the task's own contract offers for "the report does not say"
or "cannot tell" (`tasks/endo_myometrial_invasion.yaml`). The table follows those
words; `INVASION_ABSTAIN_VALUES` in `metrics.py` is the code form of it.

| Field | Abstain values | Reason |
|---|---|---|
| `myometrial_invasion` | `cannot_be_determined` | The other values are findings: `present`, `not_identified` (the report says there is no invasion) and `not_applicable` |
| `myometrial_invasion_percent` | `cannot_be_determined` | `less_than_50` and `fifty_or_greater` are findings. `not_applicable` means there was no invasion to measure, which is a definite statement |
| `depth_basis` | `none_stated` | The other values name how the depth was given (a fraction, an estimate, a description), all definite |
| `adenomyosis_relation` | `not_mentioned`, `cannot_be_determined` | `not_mentioned` says the report does not discuss adenomyosis, and `cannot_be_determined` says it does but does not say how it relates. Both are "the report does not settle it". A model that names a relation where the person marked either one is `fabricated` |
| `specimen_type` | `other_or_not_stated` | `hysterectomy` and `biopsy_or_curettage_only` are findings |

Two things a reviewer might question:

- `not_mentioned` and `cannot_be_determined` are both abstain values for
  `adenomyosis_relation`, so answering one when the person marked the other is
  `abstained_wrong`, not a match. They mean different things, so this is not
  `correct_abstain`.
- `not_identified` is not an abstain value, though it sounds like "nothing". The
  report says there is no invasion, which is a finding; naming `present` when the
  person marked it is `wrong_value`.

## Known cases where a metric looks bad

A metric should be tried on examples where the model behaves well but the score is
low, or badly but the score is high. These are the ones found so far. Each has a
test in `tests/test_metrics.py` (the name begins `test_known_case_`), so the
numbers below are checked by code. They are limits, not bugs to fix; they say how
to read a number.

| Situation | Model behavior | What the metric says | Why | How to read it |
|---|---|---|---|---|
| The same fact appears twice in the report and the model quoted the other copy | Good | `any_hit` False, coverage 0, precision 0 | Spans are positions, so a different copy of the same text is a different place | Look at the case before calling it a miss; read `any_hit` with `all_hit` |
| The person marked a long paragraph, the model quoted its key sentence | Good | `any_hit` True, `mean_coverage` 0.1 (50 of 500 characters), `precision` 1.0 | Coverage measures how much of the mark was quoted, not whether the quote is enough | Low coverage with high precision means a short, accurate quote; read the two together |
| The model quotes a whole report | Bad | Coverage 1.0, `precision` close to 0 | Coverage cannot see extra text | `precision` and `quoted_chars` expose it |
| The person answered "not stated", so no span is marked, and the model quotes 50,000 characters | Bad | `score_spans` returns None; `is_over_quoted` is False | There is no marked length to compare with | `quote_stats` still gives the quoted characters; report it for these fields too |
| A model that always says "high" and is right 60% of the time | Overconfident | With +2 / -2 it scored 0.4, above an honest "low" (0.2); with +2 / -4 it scores -0.4 | A symmetric table pays for saying "high" whenever the model is right more than half the time | This is why wrong answers cost more than right answers earn |
| The model says "low" confidence and makes up a finding | Over-commits | Still -2, not 0 | `fabricated` costs one more point than a wrong answer at every level | Low confidence reduces the penalty, it does not remove it |
| A right answer quotes 201 characters for a 20-character mark, against 200 | Nearly the same | Reward +1 instead of +2 | The 10 times cutoff is a line, not a slope | A change in `max_ratio` can move answers across it |

Not caught at all: a right answer given with high confidence for the wrong reason,
and a wrong mark by the person. The annotations in this repo are medical-student
annotations and have not been adjudicated.

## Using it on a run

There is no script that does this for you yet. This is how to do it by hand. The
field name and folders below are examples; use the field and folders of your own
task.

```python
from pathlib import Path

from oncotrace_bench.metrics import (
    INVASION_ABSTAIN_VALUES,
    answer_outcome,
    mean_outcome_score,
    outcome_counts,
    score_spans,
)
from oncotrace_bench.records import load_annotations, load_run

run = load_run(Path("runs/<your run folder>"))
annotations = load_annotations(Path("annotations/<your task folder>"))
field = "myometrial_invasion"  # the field you want to score

pairs = []
for patient, record in run.items():
    answer = record["answer"]
    if answer.get("status") != "answered" or patient not in annotations:
        continue
    marked = annotations[patient]["fields"][field]
    quoted = answer["quotes"].get(field, [])
    print(patient, score_spans(marked["spans"], quoted))
    outcome = answer_outcome(answer[field], marked["value"], INVASION_ABSTAIN_VALUES[field])
    if outcome is not None:  # None: the person left this field empty
        pairs.append((answer["confidence"], outcome))

print(outcome_counts([outcome for _, outcome in pairs]))
print(mean_outcome_score(pairs))
```

Only patient IDs and numbers come out, so the result is safe to share. A run
folder and annotations hold report excerpts, so keep them out of Git.

## Limits to keep in mind

- **Span scores are approximate.** If the same fact is in the report twice and the
  model quotes the other copy, it scores as a miss. A low score means "look at
  this case", not "the model is wrong".
- **`mean_coverage` does not penalize a long quote.** Quoting a whole report covers
  every marked span. Read coverage together with `precision`, which falls toward
  zero for a quote that is mostly not the marked text.
- **A confidence score needs an answer.** Patients with no answer (for example a
  server error) are left out, so report how many were left out.

## Tests

`tests/test_metrics.py` has 58 tests on small hand-made spans. Run them with:

```bash
python3 -m pytest tests/test_metrics.py
```

They read no report, run folder or annotation. The repo's lint rules
(`ruff check`, `ruff format --check`) pass on both files.

## How this would fit into OncoTrace (a proposal)

Nothing here changes OncoTrace. The metrics sit beside it, in this repo. This
section says what would have to change if OncoTrace's maintainers want them inside
OncoTrace and TraceView. It is a proposal, written from reading OncoTrace's
`oncotrace/score.py` and `viewer/` code; the maintainers decide.

### What OncoTrace does today

- `oncotrace.score.summarize` is the one place that works out scored numbers
  (coverage, agreement, confusion matrix, per-class precision and recall). Its own
  notes say the command line and TraceView both use it, so they cannot disagree.
- `viewer/scoring.py` scores one run against the annotations for one field's
  label. It splits the scored patients into a *prospective* and a *development*
  scope and never averages them, and it counts everything it leaves out (server
  errors, annotations in progress, patients nobody annotated).
- The annotation reference it reads (`AnnotationReference` in `viewer/annotate.py`)
  holds each patient's **value** and status, but not the marked **spans**.

### What would change

| Place in OncoTrace | What it does today | What would change | Why |
|---|---|---|---|
| `AnnotationReference` (`viewer/annotate.py`) | Holds value, status and a blank count per patient | Also hold the marked spans per patient | Span scores need the marked places; today only the value is kept |
| `score_run` (`viewer/scoring.py`) | Scores one field's label; splits into prospective and development; counts exclusions | Also work out span and confidence scores, over the same patients and with the same exclusions, scope by scope | One rule for who is left out, and prospective and development stay apart |
| `Row` (`viewer/scoring.py`) | One line per patient: label, state, reason, scope | Add confidence, `any_hit`, `all_hit` and `mean_coverage` | So the Score page can show each patient, not only totals |
| `summarize` (`oncotrace/score.py`) | Label numbers only | Either a sibling function for span and confidence, or extend it. Its notes say it owns every scored number, so the numbers should be worked out here | Keeps the command line and TraceView on one set of numbers |
| Score page and export (`viewer/app.py`, `viewer/export.py`) | Show label tables and a spreadsheet | Add span and confidence tables and a sheet | So people can see them without code |
| Command-line scoring (`oncotrace.score.score`) | Reads reference values from files | Also read marked spans from them | Same numbers on the command line as in TraceView |

### What stays the same

- The task contract: it needs no new key for these metrics.
- The label metrics: accuracy, precision and recall are already there.
- The exclusion accounting and the prospective and development split: the new
  scores follow them, they do not replace them.

### Questions for the maintainers

| Question | Why it matters |
|---|---|
| Should span and confidence go into OncoTrace, or stay in this repo? | Inside OncoTrace they show in TraceView; here they need no change to anyone else's code |
| A sibling function, or extend `summarize`? | `summarize` is the single owner of scored numbers today |
| Where does "unclear" belong? | OncoTrace keeps a fixed set of labels that mean "the source does not support a call". The tumor count's `unclear` is not in it, so it is scored as an ordinary label |
| Should annotations store which marked spans are alternatives and which are needed together? | Today one field's spans are a plain list, so the lenient and strict hits are the best the scores can say |

## Not done yet

- A script that applies these to a run and writes tables, with a provenance
  record.
- Model runs on patients that have annotated spans (the annotations that exist
  are for the invasion task).
- Putting the metrics into OncoTrace's scoring function and TraceView, if its
  maintainers want that.
