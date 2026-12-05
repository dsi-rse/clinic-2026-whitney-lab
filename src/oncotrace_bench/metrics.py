"""Span and confidence metrics for OncoTrace answers (issue #52).

Label metrics (accuracy, precision, recall) already come from
`oncotrace.score.summarize`; they are not repeated here. This module adds the
two metrics that are not there yet:

* span metrics: does a quote the model gave overlap the span a person
  annotated, and how much of the annotated span does it cover;
* a confidence score that rewards a confident correct answer and penalizes a
  confident wrong one.

Spans are dicts with "document", "start" and "end" (character offsets), the
form OncoTrace writes in `answer["quotes"]` and annotations hold in `spans`.
Overlap is measured with `records.overlap` and `records.covered_fraction`, so
there is one definition of overlap in the repo.

Only offsets, labels and scores come out of here. Report text is never read.
"""

from oncotrace_bench.records import covered_fraction, overlap

# Score for (the model's confidence, whether the label was correct). Helena Wu's
# proposal fixed the order (confident and right, unsure and right, unsure and
# wrong, confident and wrong) but gave no numbers. The numbers below, and the
# "medium" level, are choices made in this repo, not part of her proposal.
#
# Why the penalties are bigger than the rewards: with +2 for "high and right" and
# -2 for "high and wrong", saying "high" pays off whenever the model is right more
# than half the time, so a model that is right 56% of the time still scores above
# zero. With -4, "high" only pays off above 4 / (2 + 4), about 67% right. The same
# break-even for each level is: medium 2 / (1.5 + 2), about 57%; low 1 / (1 + 1),
# 50%. A more confident level has to be right more often to be worth saying.
CONFIDENCE_SCORES: dict[tuple[str, bool], float] = {
    ("high", True): 2.0,
    ("medium", True): 1.5,
    ("low", True): 1.0,
    ("low", False): -1.0,
    ("medium", False): -2.0,
    ("high", False): -4.0,
}

# The five things that can happen to one answer, see `answer_outcome`.
CORRECT_VALUE = "correct_value"
CORRECT_ABSTAIN = "correct_abstain"
WRONG_VALUE = "wrong_value"
FABRICATED = "fabricated"
ABSTAINED_WRONG = "abstained_wrong"
OUTCOMES = (CORRECT_VALUE, CORRECT_ABSTAIN, WRONG_VALUE, FABRICATED, ABSTAINED_WRONG)

# Score when the model answers "can't tell" or "not stated" but the person marked
# something else. The model was cautious, not overconfident, so the penalty is a
# small fixed amount and does not depend on the confidence it reported. A choice
# made in this repo.
ABSTAINED_WRONG_SCORE = -1.0

# Extra penalty, added to the "wrong" score, when the model names a definite
# finding where the person marked "the report does not say" (`fabricated`). A
# plain wrong answer picks the wrong one of two findings; a fabricated one makes up
# a finding the report does not support. The second is the over-commit this score
# exists to punish, so it costs one more point at every confidence level. A choice
# made in this repo.
FABRICATION_EXTRA_PENALTY = -1.0

# A right answer counts as over-quoted when the model quoted more than this many
# times the characters the person marked. Over-quoting does not make the answer
# wrong, but a model that quotes pages has not pinned down its evidence, so its
# reward is capped (see `outcome_score`). A choice made in this repo.
OVER_QUOTE_RATIO = 10

# Values that mean "the report does not say" or "cannot tell", per field of the
# endo_myometrial_invasion task (tasks/endo_myometrial_invasion.yaml). Answering
# one of these is declining to commit to a finding, which is a different thing
# from naming a wrong finding. A value that says something definite, such as
# "not_identified" (the report says there is no invasion), is NOT in this list.
# Another task needs its own table.
INVASION_ABSTAIN_VALUES: dict[str, set[str]] = {
    "myometrial_invasion": {"cannot_be_determined"},
    "myometrial_invasion_percent": {"cannot_be_determined"},
    "depth_basis": {"none_stated"},
    "adenomyosis_relation": {"not_mentioned", "cannot_be_determined"},
    "specimen_type": {"other_or_not_stated"},
}


def merged(spans: list[dict]) -> list[dict]:
    """Return the spans with overlapping or touching ones joined, so no character repeats."""
    out: list[dict] = []
    for span in sorted(spans, key=lambda s: (s["document"], s["start"])):
        last = out[-1] if out else None
        if (
            last
            and last["document"] == span["document"]
            and span["start"] <= last["end"]
        ):
            last["end"] = max(last["end"], span["end"])
        else:
            out.append(dict(span))
    return out


def quote_stats(predicted: list[dict]) -> dict:
    """Return how much one answer quoted: `n_spans` and `chars` (overlaps counted once).

    This needs no annotation, so it also works for answers whose field has no
    annotated span. Average it over patients to see whether a model quotes a
    sentence or a whole page.
    """
    return {
        "n_spans": len(predicted),
        "chars": sum(span["end"] - span["start"] for span in merged(predicted)),
    }


def span_hit(gold: dict, predicted: list[dict]) -> bool:
    """Return True if any predicted span shares at least one character with `gold`."""
    return any(overlap(gold, span) > 0 for span in predicted)


def span_coverage(gold: dict, predicted: list[dict]) -> float:
    """Return the fraction of the annotated span `gold` that the predicted spans cover.

    This is intersection / length of the annotated span. Predicted spans that
    overlap each other are counted once. It does not penalize a predicted span
    for being longer than the annotation: a model that quotes the whole report
    covers every annotated span completely. Read it together with `span_hit`
    and the length of what was quoted.
    """
    return covered_fraction(gold, predicted)


def span_precision(gold_spans: list[dict], predicted: list[dict]) -> float | None:
    """Return the share of the quoted characters that lie inside an annotated span.

    Overlapping quotes are counted once. None when nothing was quoted. This is the
    counterpart of coverage: coverage asks "was the annotation found", precision
    asks "was what the model quoted useful". Quoting a whole report scores 1.0 on
    coverage and close to 0 here.
    """
    quoted = merged(predicted)
    chars = sum(span["end"] - span["start"] for span in quoted)
    if not chars:
        return None
    useful = sum(overlap(q, g) for q in quoted for g in merged(gold_spans))
    return useful / chars


def score_spans(gold_spans: list[dict], predicted: list[dict]) -> dict | None:
    """Score one answer's quotes against the spans a person annotated for it.

    Span scores are an approximation. The same fact can appear twice in a report,
    so a model that quotes the other copy scores as a miss, and an answer that
    needs two sentences together has no way to say so in the annotation. Treat a
    low score as a reason to look at the case, and read `any_hit` (lenient) next
    to `all_hit` (strict): the truth is between them.

    Args:
        gold_spans: The annotated spans for one field of one patient.
        predicted: The spans the model quoted for the same field.

    Returns:
        None when there is nothing to score (no annotated span, as when the
        annotated value is "none_stated"). Otherwise a dict with:
        `n_gold` (annotated spans), `any_hit` (the model overlapped at least one
        of them), `all_hit` (it overlapped every one), `hit_rate` (share of
        annotated spans it overlapped), `mean_coverage` (average fraction of an
        annotated span it covered, every span counting equally) and
        `char_coverage` (share of all annotated characters it covered, so a long
        span counts for more). Read the two coverages together: they differ when
        the annotated spans differ a lot in length. Also `precision` (share of
        the quoted characters inside an annotated span; None if nothing was
        quoted), `mean_span_precision` (the same for each quoted span, averaged,
        so every quote counts equally) and `quoted_chars` and `n_pred`, how much
        the model quoted.
    """
    if not gold_spans:
        return None
    hits = [span_hit(gold, predicted) for gold in gold_spans]
    coverage = [span_coverage(gold, predicted) for gold in gold_spans]
    lengths = [gold["end"] - gold["start"] for gold in gold_spans]
    total_length = sum(lengths)
    covered_chars = sum(c * n for c, n in zip(coverage, lengths, strict=True))
    per_quote = [span_precision(gold_spans, [q]) for q in predicted]
    useful_per_span = [x for x in per_quote if x is not None]
    return {
        "n_gold": len(gold_spans),
        "any_hit": any(hits),
        "all_hit": all(hits),
        "hit_rate": sum(hits) / len(hits),
        "mean_coverage": sum(coverage) / len(coverage),
        "char_coverage": covered_chars / total_length if total_length else 0.0,
        "precision": span_precision(gold_spans, predicted),
        "mean_span_precision": (
            sum(useful_per_span) / len(useful_per_span) if useful_per_span else None
        ),
        "quoted_chars": quote_stats(predicted)["chars"],
        "n_pred": len(predicted),
    }


def mean_span_scores(results: list[dict]) -> dict | None:
    """Average `score_spans` results over patients, for ONE field.

    `results` holds the dicts `score_spans` returned, one per patient; leave out
    the `None` ones (no marked span) and report how many you left out. Returns
    None for an empty list. The keys:

    * `n`: patients averaged.
    * `any_hit`, `all_hit`: the share of patients for whom it is True.
    * `hit_rate`, `mean_coverage`, `char_coverage`: plain averages over patients.
    * `precision`, `mean_span_precision`: averages over the patients that quoted
      something (they are None when nothing was quoted); `n_no_quote` is how many
      quoted nothing and so were left out of these two.
    * `quoted_chars`, `n_pred`: average characters and number of quotes per
      patient: how much the model quotes.
    """
    if not results:
        return None

    def average(key: str, rows: list[dict]) -> float | None:
        """Return the mean of `key` over `rows`, or None if there are no rows."""
        return sum(row[key] for row in rows) / len(rows) if rows else None

    quoted = [row for row in results if row["precision"] is not None]
    return {
        "n": len(results),
        "any_hit": average("any_hit", results),
        "all_hit": average("all_hit", results),
        "hit_rate": average("hit_rate", results),
        "mean_coverage": average("mean_coverage", results),
        "char_coverage": average("char_coverage", results),
        "precision": average("precision", quoted),
        "mean_span_precision": average("mean_span_precision", quoted),
        "n_no_quote": len(results) - len(quoted),
        "quoted_chars": average("quoted_chars", results),
        "n_pred": average("n_pred", results),
    }


def confidence_score(
    confidence: str,
    correct: bool,
    table: dict[tuple[str, bool], float] | None = None,
) -> float:
    """Return the reward or penalty for one answer.

    Args:
        confidence: "high", "medium" or "low", as the model reported it.
        correct: Whether the answer's label matched the reference.
        table: Scores to use instead of `CONFIDENCE_SCORES`.

    Raises:
        KeyError: If the table has no entry for this confidence and outcome.
    """
    return (table or CONFIDENCE_SCORES)[(confidence, correct)]


def mean_confidence_score(
    answers: list[tuple[str, bool]],
    table: dict[tuple[str, bool], float] | None = None,
) -> float | None:
    """Return the average confidence score over (confidence, correct) pairs.

    Units the model did not answer have no confidence; leave them out of
    `answers` and report how many were left out next to this number.
    """
    if not answers:
        return None
    scores = [confidence_score(conf, ok, table) for conf, ok in answers]
    return sum(scores) / len(scores)


def is_over_quoted(
    gold_spans: list[dict], predicted: list[dict], max_ratio: float = OVER_QUOTE_RATIO
) -> bool:
    """Return True if the model quoted more than `max_ratio` times what was marked.

    Compares the characters quoted with the characters the person marked (each
    counted once). Returns False when the person marked nothing, since there is no
    reference length to compare with: a field the person answered "not stated"
    has no span, so over-quoting cannot be judged there.
    """
    marked = sum(span["end"] - span["start"] for span in merged(gold_spans))
    if not marked:
        return False
    return quote_stats(predicted)["chars"] > max_ratio * marked


def answer_outcome(
    model_value: str, gold_value: str | None, abstain_values: set[str]
) -> str | None:
    """Say which of five things happened when the model answered one field.

    "Abstain values" are the field's way of saying "the report does not say" or
    "cannot tell" (see `INVASION_ABSTAIN_VALUES`). Compare the model's value with
    the person's value:

    * `correct_value`: same value, and it is a definite finding.
    * `correct_abstain`: same value, and it is an abstain value. The model was
      right to say the report does not settle it.
    * `wrong_value`: two different definite findings.
    * `fabricated`: the person marked an abstain value (the report does not say)
      but the model named a definite finding. This is the over-commit case.
    * `abstained_wrong`: the model gave an abstain value but the person marked
      something else, a definite finding or a different abstain value. The model
      declined to commit when it should not have, or declined for another reason.

    Returns None when the person has no value for this field (None or ""), since
    there is nothing to compare against.
    """
    if gold_value in (None, ""):
        return None
    if model_value == gold_value:
        return CORRECT_ABSTAIN if gold_value in abstain_values else CORRECT_VALUE
    if model_value in abstain_values:
        return ABSTAINED_WRONG
    if gold_value in abstain_values:
        return FABRICATED
    return WRONG_VALUE


def outcome_score(
    confidence: str,
    outcome: str,
    table: dict[tuple[str, bool], float] | None = None,
    over_quoted: bool = False,
) -> float:
    """Return the reward or penalty for one answer, given its outcome.

    * `correct_value` and `correct_abstain` use the "label correct" column of the
      confidence table. If `over_quoted` is True (see `is_over_quoted`), the
      reward is at most the "low" reward: confidence is only fully rewarded when
      the model also pinned down its evidence.
    * `wrong_value` uses the "label wrong" column.
    * `fabricated` uses the "label wrong" column plus `FABRICATION_EXTRA_PENALTY`.
    * `abstained_wrong` scores `ABSTAINED_WRONG_SCORE` whatever the confidence.

    `over_quoted` changes only rewards. A wrong answer is not made worse by long
    quotes, which would punish one mistake twice.

    Raises:
        KeyError: If the outcome is not one of `OUTCOMES`, or the table has no
            entry for this confidence.
    """
    if outcome == ABSTAINED_WRONG:
        return ABSTAINED_WRONG_SCORE
    if outcome not in OUTCOMES:
        raise KeyError(outcome)
    right = outcome in (CORRECT_VALUE, CORRECT_ABSTAIN)
    score = confidence_score(confidence, right, table)
    if right and over_quoted:
        return min(score, confidence_score("low", True, table))
    if outcome == FABRICATED:
        return score + FABRICATION_EXTRA_PENALTY
    return score


def outcome_counts(outcomes: list[str]) -> dict[str, int]:
    """Return how many answers had each outcome, with every outcome listed."""
    return {name: outcomes.count(name) for name in OUTCOMES}


def mean_outcome_score(
    answers: list[tuple[str, str] | tuple[str, str, bool]],
    table: dict[tuple[str, bool], float] | None = None,
) -> float | None:
    """Return the average score over answers of ONE field.

    Each answer is `(confidence, outcome)`, or `(confidence, outcome, over_quoted)`
    to apply the over-quoting cap.

    A model reports one confidence per patient, not per field. Score each field on
    its own with that confidence, and report one average per field. Do not add
    the fields of a patient together: the same confidence would then count once
    for every field.

    Leave out patients the model did not answer and fields where `answer_outcome`
    gave None, and report how many were left out next to this number.
    """
    if not answers:
        return None
    scores = [
        outcome_score(conf, outcome, table, *rest) for conf, outcome, *rest in answers
    ]
    return sum(scores) / len(scores)
