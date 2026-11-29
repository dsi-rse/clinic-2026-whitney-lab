"""Tests for the span and confidence metrics, using small hand-made spans.

Nothing here reads a report, a run folder or an annotation file.
"""

import pytest

from oncotrace_bench.metrics import (
    ABSTAINED_WRONG,
    CORRECT_ABSTAIN,
    CORRECT_VALUE,
    FABRICATED,
    FABRICATION_EXTRA_PENALTY,
    INVASION_ABSTAIN_VALUES,
    OUTCOMES,
    OVER_QUOTE_RATIO,
    WRONG_VALUE,
    answer_outcome,
    confidence_score,
    is_over_quoted,
    mean_confidence_score,
    mean_outcome_score,
    mean_span_scores,
    outcome_counts,
    outcome_score,
    quote_stats,
    score_spans,
    span_coverage,
    span_hit,
    span_precision,
)

DOC = "doc-1"


def span(start: int, end: int, document: str = DOC) -> dict:
    """Return a span dict in the form OncoTrace writes."""
    return {"document": document, "start": start, "end": end}


def test_span_hit_is_true_when_spans_share_a_character() -> None:
    """Spans that share even one character count as a hit."""
    assert span_hit(span(10, 20), [span(19, 30)])


def test_span_hit_is_false_when_spans_only_touch() -> None:
    """Spans that only touch at an edge share nothing."""
    assert not span_hit(span(10, 20), [span(20, 30)])


def test_span_hit_is_false_for_another_document() -> None:
    """Spans in different documents never overlap."""
    assert not span_hit(span(10, 20), [span(10, 20, document="doc-2")])


def test_coverage_is_intersection_over_annotated_length() -> None:
    """Coverage is the shared length over the annotated span's length."""
    assert span_coverage(span(0, 10), [span(5, 50)]) == pytest.approx(0.5)


def test_coverage_counts_overlapping_predictions_once() -> None:
    """Quotes that overlap each other cover each character once."""
    predicted = [span(0, 6), span(4, 10)]
    assert span_coverage(span(0, 10), predicted) == pytest.approx(1.0)


def test_coverage_does_not_penalize_a_longer_quote() -> None:
    """A long quote around the annotation still covers it fully."""
    assert span_coverage(span(10, 20), [span(0, 1000)]) == pytest.approx(1.0)


def test_score_spans_averages_over_annotated_spans() -> None:
    """Each annotated span is scored on its own, then averaged."""
    gold = [span(0, 10), span(100, 110)]
    predicted = [span(0, 10)]
    result = score_spans(gold, predicted)
    assert result == {
        "n_gold": 2,
        "any_hit": True,
        "all_hit": False,
        "hit_rate": 0.5,
        "mean_coverage": 0.5,
        "char_coverage": 0.5,
        "precision": 1.0,
        "mean_span_precision": 1.0,
        "quoted_chars": 10,
        "n_pred": 1,
    }


def test_coverages_differ_when_annotated_spans_differ_in_length() -> None:
    """A short span found and a long span missed: equal weight says half, characters say almost none."""
    gold = [span(0, 10), span(100, 1100)]
    predicted = [span(0, 10)]
    result = score_spans(gold, predicted)
    assert result is not None
    assert result["mean_coverage"] == pytest.approx(0.5)
    assert result["char_coverage"] == pytest.approx(10 / 1010)


def test_coverages_agree_when_annotated_spans_have_equal_length() -> None:
    """With equal lengths the two ways of weighting give the same number."""
    gold = [span(0, 10), span(100, 110)]
    predicted = [span(0, 10), span(100, 105)]
    result = score_spans(gold, predicted)
    assert result is not None
    assert result["mean_coverage"] == pytest.approx(0.75)
    assert result["char_coverage"] == pytest.approx(0.75)


def test_char_coverage_counts_overlapping_predictions_once() -> None:
    """Two predicted spans over the same characters do not count them twice."""
    result = score_spans([span(0, 10)], [span(0, 6), span(4, 10)])
    assert result is not None
    assert result["char_coverage"] == pytest.approx(1.0)


def test_score_spans_all_hit_needs_every_annotated_span() -> None:
    """The strict hit needs the model to overlap every annotated span."""
    gold = [span(0, 10), span(100, 110)]
    predicted = [span(0, 10), span(105, 108)]
    result = score_spans(gold, predicted)
    assert result is not None
    assert result["all_hit"]
    assert result["any_hit"]


def test_score_spans_misses_when_the_model_quoted_elsewhere() -> None:
    """A quote far from the annotation is no hit and covers nothing."""
    result = score_spans([span(0, 10)], [span(500, 600)])
    assert result is not None
    assert not result["any_hit"]
    assert result["mean_coverage"] == pytest.approx(0.0)


def test_score_spans_is_none_without_an_annotated_span() -> None:
    """With no annotated span there is nothing to score."""
    assert score_spans([], [span(0, 10)]) is None


def test_confidence_score_follows_the_proposed_order() -> None:
    """Scores run from a confident right answer to a confident wrong one."""
    assert (
        confidence_score("high", True)
        > confidence_score("low", True)
        > confidence_score("low", False)
        > confidence_score("high", False)
    )


def test_confidence_score_accepts_another_table() -> None:
    """A caller can pass its own score table."""
    table = {("high", True): 1.0}
    assert confidence_score("high", True, table) == pytest.approx(1.0)


def test_mean_confidence_score_averages_answers() -> None:
    """The mean is taken over the answers given."""
    answers = [("high", True), ("high", False)]
    assert mean_confidence_score(answers) == pytest.approx((2.0 - 4.0) / 2)


def test_mean_confidence_score_is_none_without_answers() -> None:
    """No answers means no mean."""
    assert mean_confidence_score([]) is None


def test_precision_is_the_useful_share_of_what_was_quoted() -> None:
    """Half of the quoted characters lie inside the annotated span."""
    assert span_precision([span(0, 10)], [span(5, 15)]) == pytest.approx(0.5)


def test_quoting_a_whole_report_has_full_coverage_but_tiny_precision() -> None:
    """The case coverage alone cannot catch: quote everything, cover everything."""
    result = score_spans([span(100, 120)], [span(0, 10000)])
    assert result is not None
    assert result["mean_coverage"] == pytest.approx(1.0)
    assert result["precision"] == pytest.approx(20 / 10000)
    assert result["quoted_chars"] == pytest.approx(10000)


def test_precision_counts_overlapping_quotes_once() -> None:
    """Two quotes over the same characters are one quote, not two."""
    assert span_precision([span(0, 10)], [span(0, 10), span(0, 10)]) == pytest.approx(
        1.0
    )


def test_precision_is_none_when_nothing_was_quoted() -> None:
    """No quote means no precision, not zero."""
    assert span_precision([span(0, 10)], []) is None
    result = score_spans([span(0, 10)], [])
    assert result is not None
    assert result["precision"] is None
    assert result["mean_span_precision"] is None
    assert result["n_pred"] == 0


def test_mean_span_precision_counts_each_quote_equally() -> None:
    """A tiny useful quote and a huge useless one: equal weight says half, characters say almost none."""
    result = score_spans([span(0, 10)], [span(0, 10), span(1000, 2000)])
    assert result is not None
    assert result["mean_span_precision"] == pytest.approx(0.5)
    assert result["precision"] == pytest.approx(10 / 1010)


def test_precision_ignores_another_document() -> None:
    """A quote in a different document is never useful."""
    assert span_precision(
        [span(0, 10)], [span(0, 10, document="doc-2")]
    ) == pytest.approx(0.0)


def test_quote_stats_counts_spans_and_characters_once() -> None:
    """Overlapping quotes add their characters once; it needs no annotation."""
    assert quote_stats([span(0, 10), span(5, 20)]) == {"n_spans": 2, "chars": 20}
    assert quote_stats([]) == {"n_spans": 0, "chars": 0}


# --- Outcomes: what kind of right or wrong an answer was -----------------------

ABSTAIN = {"cannot_be_determined", "none_stated"}


def test_same_definite_value_is_correct_value() -> None:
    """Model and person agree on a definite finding."""
    assert answer_outcome("present", "present", ABSTAIN) == CORRECT_VALUE


def test_same_abstain_value_is_correct_abstain() -> None:
    """Both say the report does not settle it: the model was right to hold back."""
    assert answer_outcome("none_stated", "none_stated", ABSTAIN) == CORRECT_ABSTAIN


def test_two_different_definite_values_is_wrong_value() -> None:
    """An ordinary mistake between two findings."""
    assert answer_outcome("present", "not_identified", ABSTAIN) == WRONG_VALUE


def test_definite_value_when_the_report_does_not_say_is_fabricated() -> None:
    """The over-commit case: the person marked "not stated", the model named a finding."""
    assert answer_outcome("present", "none_stated", ABSTAIN) == FABRICATED


def test_abstaining_when_the_person_marked_a_finding_is_abstained_wrong() -> None:
    """The model held back where the person found an answer."""
    assert answer_outcome("cannot_be_determined", "present", ABSTAIN) == ABSTAINED_WRONG


def test_two_different_abstain_values_is_abstained_wrong() -> None:
    """Both decline, but for different reasons; not a match, and not a fabrication."""
    assert (
        answer_outcome("none_stated", "cannot_be_determined", ABSTAIN)
        == ABSTAINED_WRONG
    )


def test_empty_person_value_has_no_outcome() -> None:
    """No person value means nothing to compare against."""
    assert answer_outcome("present", "", ABSTAIN) is None
    assert answer_outcome("present", None, ABSTAIN) is None


def test_a_definite_negative_finding_is_not_an_abstain_value() -> None:
    """Saying there is no invasion is a finding, so naming it wrongly is wrong_value."""
    abstain = INVASION_ABSTAIN_VALUES["myometrial_invasion"]
    assert "not_identified" not in abstain
    assert answer_outcome("present", "not_identified", abstain) == WRONG_VALUE


# --- Scores per outcome --------------------------------------------------------


def test_correct_outcomes_use_the_reward_column() -> None:
    """Right answers, definite or abstain, score the same."""
    assert outcome_score("high", CORRECT_VALUE) == pytest.approx(2.0)
    assert outcome_score("high", CORRECT_ABSTAIN) == pytest.approx(2.0)


def test_wrong_value_uses_the_penalty_column() -> None:
    """An ordinary mistake between two findings costs the table's wrong score."""
    assert outcome_score("high", WRONG_VALUE) == pytest.approx(-4.0)
    assert outcome_score("medium", WRONG_VALUE) == pytest.approx(-2.0)


def test_fabricated_costs_one_more_point_than_wrong_value_at_every_level() -> None:
    """Making up a finding the report does not support is the over-commit: punished extra."""
    assert FABRICATION_EXTRA_PENALTY == pytest.approx(-1.0)
    for level in ("high", "medium", "low"):
        assert outcome_score(level, FABRICATED) == pytest.approx(
            outcome_score(level, WRONG_VALUE) + FABRICATION_EXTRA_PENALTY
        )
    assert outcome_score("high", FABRICATED) == pytest.approx(-5.0)


def test_fabricated_is_still_ordered_below_wrong_value_for_the_same_confidence() -> (
    None
):
    """The order stays: the more confident the model, the worse a wrong answer is."""
    assert outcome_score("high", FABRICATED) < outcome_score("medium", FABRICATED)
    assert outcome_score("medium", FABRICATED) < outcome_score("low", FABRICATED)


def test_abstained_wrong_is_a_small_fixed_penalty_whatever_the_confidence() -> None:
    """Holding back is not overconfidence, so confidence does not change the score."""
    assert outcome_score("high", ABSTAINED_WRONG) == pytest.approx(-1.0)
    assert outcome_score("low", ABSTAINED_WRONG) == pytest.approx(-1.0)


def test_unknown_outcome_raises() -> None:
    """A typo in an outcome name fails loudly instead of scoring zero."""
    with pytest.raises(KeyError):
        outcome_score("high", "made_up")


def test_high_confidence_needs_more_than_two_thirds_right_to_score_above_zero() -> None:
    """The reason for -4: at 56% right, saying "high" must not pay off (it did at +2/-2)."""
    right, wrong = 56, 44
    score = (
        right * outcome_score("high", CORRECT_VALUE)
        + wrong * outcome_score("high", WRONG_VALUE)
    ) / 100
    assert score < 0
    right, wrong = 70, 30
    score = (
        right * outcome_score("high", CORRECT_VALUE)
        + wrong * outcome_score("high", WRONG_VALUE)
    ) / 100
    assert score > 0


def test_a_model_that_always_says_high_does_not_beat_one_that_says_low_when_it_is_often_wrong() -> (
    None
):
    """At 60% right, honest "low" now beats always-"high"; with +2/-2 it lost (0.4 vs 0.2)."""
    always_high = 0.6 * outcome_score("high", CORRECT_VALUE) + 0.4 * outcome_score(
        "high", WRONG_VALUE
    )
    always_low = 0.6 * outcome_score("low", CORRECT_VALUE) + 0.4 * outcome_score(
        "low", WRONG_VALUE
    )
    assert always_low > always_high


def test_outcome_counts_lists_every_outcome() -> None:
    """Outcomes that did not happen show as zero, so tables always have the same columns."""
    counts = outcome_counts([CORRECT_VALUE, CORRECT_VALUE, FABRICATED])
    assert counts == {
        "correct_value": 2,
        "correct_abstain": 0,
        "wrong_value": 0,
        "fabricated": 1,
        "abstained_wrong": 0,
    }
    assert set(counts) == set(OUTCOMES)


def test_mean_outcome_score_averages_one_field() -> None:
    """One (confidence, outcome) pair per patient, averaged."""
    answers = [("high", CORRECT_VALUE), ("high", FABRICATED), ("high", ABSTAINED_WRONG)]
    assert mean_outcome_score(answers) == pytest.approx((2.0 - 5.0 - 1.0) / 3)


def test_mean_outcome_score_is_none_without_answers() -> None:
    """No answers means no mean."""
    assert mean_outcome_score([]) is None


# --- Over-quoting: a right answer whose evidence is not pinned down ------------


def test_is_over_quoted_when_the_quote_is_far_longer_than_the_marked_span() -> None:
    """Quoting more than the ratio times the marked characters counts as over-quoted."""
    gold = [span(100, 120)]  # 20 marked characters
    assert OVER_QUOTE_RATIO == pytest.approx(10)
    assert is_over_quoted(gold, [span(0, 201)])  # 201 > 10 x 20
    assert not is_over_quoted(gold, [span(0, 200)])  # exactly 10 x 20 is allowed


def test_is_over_quoted_counts_overlapping_quotes_once() -> None:
    """Two quotes over the same text are one quote."""
    gold = [span(100, 120)]
    assert not is_over_quoted(gold, [span(0, 150), span(0, 150)])


def test_is_over_quoted_is_false_without_a_marked_span() -> None:
    """With no reference length (the person answered "not stated"), nothing can be judged."""
    assert not is_over_quoted([], [span(0, 100000)])


def test_over_quoted_right_answer_is_rewarded_no_more_than_low_confidence() -> None:
    """High confidence is only fully rewarded when the evidence is pinned down."""
    assert outcome_score("high", CORRECT_VALUE, over_quoted=True) == pytest.approx(1.0)
    assert outcome_score("medium", CORRECT_ABSTAIN, over_quoted=True) == pytest.approx(
        1.0
    )
    assert outcome_score("high", CORRECT_VALUE, over_quoted=False) == pytest.approx(2.0)


def test_over_quoting_never_lowers_a_reward_below_the_low_reward() -> None:
    """A low-confidence right answer keeps its +1; the cap cannot make it worse."""
    assert outcome_score("low", CORRECT_VALUE, over_quoted=True) == pytest.approx(1.0)


def test_over_quoting_does_not_change_a_wrong_answer() -> None:
    """A mistake is not punished twice: long quotes only limit rewards."""
    assert outcome_score("high", WRONG_VALUE, over_quoted=True) == pytest.approx(-4.0)
    assert outcome_score("high", FABRICATED, over_quoted=True) == pytest.approx(-5.0)
    assert outcome_score("high", ABSTAINED_WRONG, over_quoted=True) == pytest.approx(
        -1.0
    )


def test_mean_outcome_score_applies_the_over_quote_cap_when_given_a_third_value() -> (
    None
):
    """(confidence, outcome, over_quoted) triples work; pairs mean not over-quoted."""
    answers = [("high", CORRECT_VALUE, True), ("high", CORRECT_VALUE)]
    assert mean_outcome_score(answers) == pytest.approx((1.0 + 2.0) / 2)


# --- Summaries over patients ---------------------------------------------------


def test_mean_span_scores_averages_over_patients() -> None:
    """Two patients: one found and tight, one missed and long."""
    tight = score_spans([span(0, 10)], [span(0, 10)])
    missed = score_spans([span(0, 10)], [span(500, 600)])
    assert tight is not None
    assert missed is not None
    result = mean_span_scores([tight, missed])
    assert result is not None
    assert result["n"] == pytest.approx(2)
    assert result["any_hit"] == pytest.approx(0.5)
    assert result["mean_coverage"] == pytest.approx(0.5)
    assert result["precision"] == pytest.approx(0.5)
    assert result["quoted_chars"] == pytest.approx((10 + 100) / 2)
    assert result["n_pred"] == pytest.approx(1.0)


def test_mean_span_scores_leaves_patients_who_quoted_nothing_out_of_precision() -> None:
    """Precision has no value when nothing was quoted, so those patients are counted apart."""
    found = score_spans([span(0, 10)], [span(0, 10)])
    silent = score_spans([span(0, 10)], [])
    assert found is not None
    assert silent is not None
    result = mean_span_scores([found, silent])
    assert result is not None
    assert result["precision"] == pytest.approx(1.0)
    assert result["n_no_quote"] == 1
    assert result["mean_coverage"] == pytest.approx(0.5)


def test_mean_span_scores_is_none_without_results() -> None:
    """No patients means no summary."""
    assert mean_span_scores([]) is None


# --- Cases that make the metrics look bad (see "Known cases" in docs/metrics.md) --


def test_known_case_the_model_quotes_the_other_copy_of_the_same_fact() -> None:
    """Good behavior, bad score: the fact appears twice and the model quoted the other one."""
    result = score_spans([span(0, 20)], [span(900, 920)])
    assert result is not None
    assert not result["any_hit"]
    assert result["mean_coverage"] == pytest.approx(0.0)
    assert result["precision"] == pytest.approx(0.0)


def test_known_case_the_model_quotes_only_the_key_sentence_of_a_long_marked_span() -> (
    None
):
    """Good behavior, low coverage: the person marked a paragraph, the model quoted its key line."""
    result = score_spans([span(0, 500)], [span(200, 250)])
    assert result is not None
    assert result["any_hit"]
    assert result["mean_coverage"] == pytest.approx(0.1)
    assert result["precision"] == pytest.approx(1.0)


def test_known_case_span_scores_cannot_see_over_quoting_when_nothing_is_marked() -> (
    None
):
    """Bad behavior, no span score: the person answered "not stated", so there is no span."""
    assert score_spans([], [span(0, 50000)]) is None
    assert not is_over_quoted([], [span(0, 50000)])
    assert quote_stats([span(0, 50000)])["chars"] == pytest.approx(50000)


def test_known_case_the_over_quote_cutoff_is_sharp() -> None:
    """One character can move an answer across the 10 times line, so its reward changes."""
    gold = [span(100, 120)]
    assert not is_over_quoted(gold, [span(0, 200)])
    assert is_over_quoted(gold, [span(0, 201)])


def test_known_case_a_fabrication_is_penalized_even_at_low_confidence() -> None:
    """Saying "low" does not make a made-up finding free: it still costs -2."""
    assert outcome_score("low", FABRICATED) == pytest.approx(-2.0)
