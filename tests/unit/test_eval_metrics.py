# Unit tests for the evaluation metrics. The expected numbers are worked out by hand in the
# comments, so a test checks the formula and not only that the code runs.

import math

import pytest

from mrag import eval_metrics as m


def test_answers_are_compared_without_case_punctuation_and_articles():
    assert m.normalize_answer("  The Eiffel-Tower, in Paris! ") == "eiffeltower in paris"
    assert m.exact_match("the Eiffel Tower.", ["Eiffel Tower"]) == 1.0
    assert m.exact_match("Eiffel", ["Eiffel Tower"]) == 0.0
    # The best reference counts
    assert m.exact_match("Paris", ["London", "paris"]) == 1.0


def test_word_f1():
    # 2 of 3 predicted words and 2 of 2 reference words: P 2/3, R 1, F1 0.8
    assert m.word_f1("red big car", ["big car"]) == pytest.approx(0.8)
    # A repeated word counts only as often as in the reference: P 1/2, R 1/1, F1 2/3
    assert m.word_f1("yes yes", ["yes"]) == pytest.approx(2 / 3)
    assert m.word_f1("nothing alike", ["big car", "other"]) == 0.0
    # Only articles left: no words, F1 0
    assert m.word_f1("the", ["a"]) == 0.0
    with pytest.raises(ValueError, match="no reference"):
        m.word_f1("x", [])


def test_search_metrics():
    ranked = ["d3", "d1", "d3", "d7", "d2"]
    # d3 listed twice counts once, so d7 is at place 3
    assert m.hit_at(ranked, ["d7"], 2) == 0.0
    assert m.hit_at(ranked, ["d7"], 3) == 1.0
    assert m.reciprocal_rank(ranked, ["d7", "d2"]) == pytest.approx(1 / 3)
    assert m.reciprocal_rank(ranked, ["d9"]) == 0.0
    # Relevant d1 at place 2 and d2 at place 4: DCG 1/log2(3) + 1/log2(5).
    # The best order has them at places 1 and 2: 1 + 1/log2(3)
    expected = (1 / math.log2(3) + 1 / math.log2(5)) / (1 + 1 / math.log2(3))
    assert m.ndcg_at(ranked, ["d1", "d2"]) == pytest.approx(expected)
    assert m.ndcg_at(["d1", "d2"], ["d1", "d2"]) == pytest.approx(1.0)
    # Only the first k places count
    assert m.ndcg_at(ranked, ["d2"], k=3) == 0.0
    with pytest.raises(ValueError, match="no relevant"):
        m.hit_at(ranked, [], 5)


def test_shares_and_claim_labels():
    assert m.share([True, False, True, True]) == 0.75
    labels = ["supported", "partly", "unsupported", "supported"]
    assert m.fully_supported_ratio(labels) == 0.5
    assert m.unsupported_rate(labels) == 0.25
    with pytest.raises(ValueError, match="nothing to count"):
        m.share([])


def test_extraction_fields():
    assert m.json_object('{"total": "12,000"}') == {"total": "12,000"}
    assert m.json_object("[1, 2]") is None
    assert m.json_object("total: 12") is None
    target = {"total": "12,000", "menu": [{"name": "Tea", "price": 5}, {"name": "Cake"}]}
    predicted = {"total": " 12,000 ", "menu": [{"name": "Tea", "price": "5"}], "extra": "x"}
    # total and menu[0].name match (spaces trimmed), menu[0].price matches as text "5",
    # menu[1].name is missing. The extra field is not counted
    assert m.field_matches(predicted, target) == [True, True, True, False]
    assert m.field_matches(None, {"a": 1}) == [False]
    # A key with a dot is not the same field as a nested key
    assert m.field_matches({"a.b": 3}, {"a": {"b": 3}}) == [False]
    assert m.field_matches({"a": [{"b": 3}]}, {"a": {"0": {"b": 3}}}) == [False]


def test_wilson_interval():
    # 8 of 10 with z 1.96: centre (0.8 + 0.19208) / 1.38416 = 0.71678,
    # margin 1.96 / 1.38416 * sqrt(0.016 + 0.009604) = 0.22658
    found = m.wilson(8, 10)
    assert found.value == 0.8
    assert found.low == pytest.approx(0.4902, abs=1e-4)
    assert found.high == pytest.approx(0.9433, abs=1e-4)
    assert m.wilson(0, 5).low == 0.0 and m.wilson(5, 5).high == 1.0
    with pytest.raises(ValueError):
        m.wilson(1, 0)


@pytest.mark.parametrize(
    ("prediction", "reference", "language", "score"),
    [
        ("The total is 1,234.5 dollars", "1234.5", "en", 1.0),
        ("12.34", "12.3", "en", 1.0),
        ("12.35", "12.3", "en", 0.0),  # half up gives 12.4
        ("0.125", "0.13", "en", 1.0),  # exact half, where a float would round down
        ("From 3 and 4 we get 7", "7", "en", 1.0),  # the last number counts
        ("7 is close, 8", "7", "en", 0.0),
        ("5, 6, 7", "7", "en", 1.0),  # a list is not read as 567
        ("−2.5 %", "-2.5%", "en", 1.0),
        ("Svaret är 1 234,5 kronor", "1234,5", "sv", 1.0),
        ("1 234", "1 234", "sv", 1.0),
        ("ungefär 16 procent", "16", "sv", 1.0),
        ("no number", "7", "en", 0.0),
        ("The total is 7 [S1]", "7", "en", 1.0),  # a source marker is not a number
        ("The total is 7 [S1]", "1", "en", 0.0),
        ("It grew to 12.5 [S1, S3][W2].", "12.5", "en", 1.0),
        ("1e3", "1000", "en", 1.0),
        ("1.5E-2", "0.015", "en", 1.0),
        ("Summan är 2,5e3 [S2]", "2 500", "sv", 1.0),
        # A reference in exponent form has no decimals, so 1e3 and 1000 give the same result
        ("1001", "1e3", "en", 0.0),
        ("1001", "1000", "en", 0.0),
        ("1000.4", "1e3", "en", 1.0),
        ("1e3", "1e3", "en", 1.0),
        ("12.5", "1.25e1", "en", 1.0),  # 1.25e1 is 12.5, with one decimal
        ("12.6", "1.25e1", "en", 0.0),
        # A huge or tiny wrong answer scores 0 and does not crash
        ("1e100", "7", "en", 0.0),
        ("1e999999999", "7", "en", 0.0),
        ("-1e999999999", "7.5", "en", 0.0),
        ("1e-999999999", "0", "en", 1.0),
    ],
)
def test_numeric_match(prediction, reference, language, score):
    assert m.numeric_match(prediction, reference, language) == score


def test_numeric_match_needs_a_reference_number():
    with pytest.raises(ValueError, match="no number"):
        m.numeric_match("7", "seven")


def test_refusal_scores():
    refused = [True, True, False, False, True]
    unanswerable = [True, False, True, False, True]
    # Right refusals 2 of 3 refusals, 2 of 3 unanswerable: P = R = F1 = 2/3
    found = m.refusal_scores(refused, unanswerable)
    assert (found.precision, found.recall, found.f1) == pytest.approx((2 / 3, 2 / 3, 2 / 3))
    assert m.refusal_scores([True, False], [False, True]).f1 == 0.0
    # A model that never refuses: no precision, recall 0, F1 0
    assert m.refusal_scores([False, False], [True, False]) == m.Refusal(None, 0.0, 0.0)
    # Without an unanswerable question only precision is defined
    assert m.refusal_scores([True, False], [False, False]) == m.Refusal(0.0, None, None)
    with pytest.raises(ValueError, match="one flag per question"):
        m.refusal_scores([], [])


def test_word_error_rate():
    # One substitution (sat -> sit) and one deletion (the) over 6 + 2 reference words
    hypotheses = ["The cat sit on mat.", "hello world"]
    references = ["the cat sat on the mat", "Hello, world!"]
    assert m.word_error_rate(hypotheses, references) == pytest.approx(2 / 8)
    # An insertion counts too, so the rate can be above 1
    assert m.word_error_rate(["a b c"], ["a"]) == 2.0
    assert m.speech_words("Don't stop") == ["don't", "stop"]


def test_character_error_rate():
    # Line breaks and repeated spaces are one space. Case, punctuation and Swedish letters count
    assert m.ocr_characters("  Hej\n\nvärlden \t!") == "Hej världen !"
    assert m.character_errors("Hej varlden", "Hej\nvärlden") == (1, 11)
    # One wrong letter in 11 characters and one missing letter in 5 give 2 of 16
    assert m.character_error_rate(["Hej varlden", "Tota"], ["Hej världen", "Total"]) == 2 / 16
    # Extra recognised text counts, so the rate can be above 1
    assert m.character_error_rate(["abc"], ["a"]) == 2.0
    with pytest.raises(ValueError, match="no characters"):
        m.character_error_rate([""], [" \n"])
    with pytest.raises(ValueError, match="differ in length"):
        m.character_error_rate(["a"], [])


def test_paired_bootstrap_is_fixed_and_covers_the_difference():
    a = [0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0] * 10
    b = [1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0, 0.0] * 10
    first = m.paired_bootstrap(a, b, resamples=2000)
    assert first == m.paired_bootstrap(a, b, resamples=2000)
    # b is better on 3 of 10 questions and never worse: mean difference 0.3
    assert first.value == pytest.approx(0.3)
    assert 0.0 < first.low < 0.3 < first.high <= 0.5
    # The same scores give no difference at all
    same = m.paired_bootstrap(a, a, resamples=500)
    assert (same.value, same.low, same.high) == (0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="same questions"):
        m.paired_bootstrap([1.0], [1.0, 0.0])


@pytest.mark.parametrize(
    ("args", "label"),
    [
        ({"answerable": True, "refused": True, "searched": True}, "wrong refusal"),
        ({"answerable": False, "refused": False, "searched": False}, "answer instead of refusal"),
        (
            {"answerable": False, "refused": False, "searched": True, "unsupported_claims": True},
            "answer instead of refusal",
        ),
        (
            {"answerable": True, "refused": False, "searched": True, "unsupported_claims": True},
            "made-up claim",
        ),
        ({"answerable": True, "refused": False, "searched": False}, "wrong answer without search"),
        ({"answerable": True, "refused": False, "searched": True}, "wrong search"),
        (
            {"answerable": True, "refused": False, "searched": True, "evidence_found": True},
            "wrong answer from correct evidence",
        ),
    ],
)
def test_error_labels(args, label):
    assert m.error_label(**args) == label


def test_a_right_refusal_has_no_error_label():
    with pytest.raises(ValueError, match="is right"):
        m.error_label(answerable=False, refused=True, searched=False)


# The expected values below are the outputs of the official scorers for these inputs, so the
# rules stay checked in CI, where the official scorers are not downloaded
@pytest.mark.parametrize(
    ("dataset", "prediction", "reference", "em", "f1"),
    [
        ("musique", "the", "a", 1.0, 1.0),  # both empty after the clean-up
        ("musique", "", ".", 1.0, 1.0),
        ("qasper", "", ".", 1.0, 0.0),
        ("2wikimultihopqa", "the", "a", 1.0, 0.0),
        ("2wikimultihopqa", "yes it is", "yes", 0.0, 0.0),
        ("musique", "yes it is", "yes", 0.0, 0.5),
        ("mkqa", "en ett", "ett", 1.0, 1.0),  # Swedish articles
        ("mkqa", "An apple", "apple", 0.0, 2 / 3),
        ("mkqa", "", "the", 0.0, 0.0),
        ("qasper", "An apple", "apple", 1.0, 1.0),
    ],
)
def test_answer_rules_of_each_dataset(dataset, prediction, reference, em, f1):
    rule = m.ANSWER_RULES.get(dataset, m.SQUAD)
    # Only MuSiQue leaves unanswerable questions out of its mean answer scores
    assert rule.answerable_only == (dataset == "musique")
    assert m.exact_match(prediction, [reference], rule) == em
    assert m.word_f1(prediction, [reference], rule) == pytest.approx(f1)


@pytest.mark.parametrize(
    ("prediction", "prediction_scale", "answer", "answer_type", "scale", "scores"),
    [
        ("0.2342", "", 23.42, "arithmetic", "percent", (0.0, 0.0)),  # not read as a percentage
        ("0.0105", "", "1.05%", "arithmetic", "", (0.0, 0.0)),
        ("23.42%", "", 23.42, "arithmetic", "percent", (1.0, 1.0)),
        ("(12%)", "", -0.12, "arithmetic", "", (1.0, 1.0)),  # brackets make it negative
        ([], "", ["b"], "span", "", (0.0, 0.0)),
        ([], "", ["a"], "span", "", (1.0, 1.0)),  # "a" is an article, so both sides are empty
        (
            ["Banana", "apple"],
            "",
            ["apple", "banana"],
            "multi-span",
            "",
            (0.0, 1.0),
        ),  # sorted as text
        ([5, "a b"], "", ["a b", "5"], "multi-span", "", (1.0, 1.0)),
        ("(134)", "", -134, "arithmetic", "", (1.0, 1.0)),
        ("1.5 million", "", 1.5, "arithmetic", "million", (1.0, 1.0)),
        ("1,500", "thousand", 1500, "arithmetic", "thousand", (1.0, 1.0)),
        ("1500", "", 1500, "arithmetic", "thousand", (0.0, 0.0)),  # the scale is missing
        (["b", "a"], "", ["a", "b"], "multi-span", "", (1.0, 1.0)),
        (["the a b"], "", ["a b c"], "span", "", (0.0, 0.67)),  # F1 rounded to two decimals
        ("", "", "4", "count", "", (0.0, 0.0)),  # an empty text is no answer
    ],
)
def test_tat_scores(prediction, prediction_scale, answer, answer_type, scale, scores):
    assert m.tat_scores(prediction, prediction_scale, answer, answer_type, scale) == scores


@pytest.mark.parametrize(
    ("answer", "prediction", "answer_format", "score"),
    [
        ("Simile", "si", "String", 0.0),  # "simile" loses the letters of "mile": "s"
        ("10 mm", "10", "Integer", 1.0),
        ("https://example.org", "https://example.org/", "String", 0.0),  # links must be equal
        ("45%", "0.45", "Float", 1.0),  # the same value as a percentage
        ("3.14159", "3.14", "Float", 1.0),  # within 1%
        (["1", "2"], "[1, 2]", "List", 1.0),
        (["Alpha", "Beta"], "['alpha', 'beta', 'gamma']", "List", (2 / 3) ** 0.5),
        ("Not answerable", "not answerable", "None", 1.0),
    ],
)
def test_longdoc_scores(answer, prediction, answer_format, score):
    assert m.longdoc_score(answer, prediction, answer_format) == pytest.approx(score)


def test_longdoc_never_runs_the_answer_as_code():
    # The official script would run this text with eval(). Here it stays text and scores 0
    attack = "[__import__('os').getcwd()]"
    assert m.longdoc_list(attack) == [attack]
    assert m.longdoc_score(["a"], attack, "List") == 0.0


def test_anls():
    # Edit distance 1 over length 4: 0.75. Distance 2 over 4 is 0.5, at the threshold: 0
    assert m.anls("abcd", "abce") == 0.75
    assert m.anls("abcd", "abef") == 0.0
    assert m.anls("", "") == 1.0
