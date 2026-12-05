# Metrics of the evaluation. Pure functions of answers, sources and labels, so the same saved
# answers always give the same numbers. A metric raises ValueError when it is not defined for
# its input, for example a precision without any citation, so a caller never averages a
# made-up zero. The refusal scores give None for such a score instead. Where a dataset has
# an official scorer, the matching function here is checked against it on the same answers

import json
import math
import random
import re
import string
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import MAX_EMAX, MIN_EMIN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any, Literal

# Answers: exact match and word F1 as in the SQuAD v1.1 scorer, which the scorers of QASPER,
# MuSiQue and 2WikiMultihopQA build on


def normalize_answer(text: str) -> str:
    # Lower case, no punctuation, no English articles, single spaces
    text = "".join(char for char in text.lower() if char not in string.punctuation)
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())


def references_of(references: Sequence[str]) -> Sequence[str]:
    if not references:
        raise ValueError("no reference answer")
    return references


def exact_match(prediction: str, references: Sequence[str]) -> float:
    found = normalize_answer(prediction)
    return max(float(found == normalize_answer(ref)) for ref in references_of(references))


def word_f1(prediction: str, references: Sequence[str]) -> float:
    def f1(reference: str) -> float:
        predicted = normalize_answer(prediction).split()
        expected = normalize_answer(reference).split()
        same = sum((Counter(predicted) & Counter(expected)).values())
        if same == 0:
            return 0.0
        precision, recall = same / len(predicted), same / len(expected)
        return 2 * precision * recall / (precision + recall)

    return max(f1(ref) for ref in references_of(references))


# Search: ranked source ids against the ids that hold the answer. A source listed twice counts
# only at its first place


def first_places(ranked: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(ranked))


def relevant_set(relevant: Sequence[str]) -> set[str]:
    if not relevant:
        raise ValueError("no relevant source")
    return set(relevant)


def hit_at(ranked: Sequence[str], relevant: Sequence[str], k: int) -> float:
    wanted = relevant_set(relevant)
    return float(any(source in wanted for source in first_places(ranked)[:k]))


def reciprocal_rank(ranked: Sequence[str], relevant: Sequence[str]) -> float:
    # The mean of this over the questions is the MRR
    wanted = relevant_set(relevant)
    for place, source in enumerate(first_places(ranked), start=1):
        if source in wanted:
            return 1 / place
    return 0.0


def ndcg_at(ranked: Sequence[str], relevant: Sequence[str], k: int = 10) -> float:
    # Every relevant source counts 1. The best order puts all relevant sources first
    wanted = relevant_set(relevant)
    found = sum(
        1 / math.log2(place + 1)
        for place, source in enumerate(first_places(ranked)[:k], start=1)
        if source in wanted
    )
    best = sum(1 / math.log2(place + 1) for place in range(1, min(len(wanted), k) + 1))
    return found / best


# Shares of yes or no labels: citation precision (does the cited source support the
# sentence), key-point coverage of a summary, accuracy of chosen answers


def share(flags: Sequence[bool]) -> float:
    if not flags:
        raise ValueError("nothing to count")
    return sum(flags) / len(flags)


# Grounding: each claim of an answer is labelled by the judge or the claim check

Support = Literal["supported", "partly", "unsupported"]


def fully_supported_ratio(labels: Sequence[Support]) -> float:
    # FSCR, the fully supported claims ratio. A partly supported claim does not count
    return share([label == "supported" for label in labels])


def unsupported_rate(labels: Sequence[Support]) -> float:
    return share([label == "unsupported" for label in labels])


# Extraction


def json_object(text: str) -> dict[str, Any] | None:
    # The parsed object, or None when the text is not one JSON object
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


Path = tuple[str | int, ...]


def leaf_fields(value: Any, path: Path = ()) -> dict[Path, str]:
    # Every value with its path of keys and list places, for example ("menu", 0, "price"). A
    # key that holds a dot stays one key. Values are compared as text
    if isinstance(value, dict):
        return {
            found: text
            for key, item in value.items()
            for found, text in leaf_fields(item, (*path, str(key))).items()
        }
    if isinstance(value, list):
        return {
            found: text
            for index, item in enumerate(value)
            for found, text in leaf_fields(item, (*path, index)).items()
        }
    text = value if isinstance(value, str) else json.dumps(value)
    return {path: " ".join(unicodedata.normalize("NFKC", text).split())}


def field_matches(predicted: dict[str, Any] | None, target: dict[str, Any]) -> list[bool]:
    # One flag per field of the target. A missing field is wrong, an extra field is not counted
    found = leaf_fields(predicted or {})
    return [found.get(path) == text for path, text in leaf_fields(target).items()]


@dataclass(frozen=True)
class Interval:
    value: float
    low: float
    high: float


def wilson(successes: int, total: int, z: float = 1.96) -> Interval:
    # The share with its Wilson score interval, 95% for z = 1.96
    if total <= 0 or not 0 <= successes <= total:
        raise ValueError(f"no interval for {successes} of {total}")
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    margin = z / (1 + z * z / total) * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return Interval(p, max(0.0, centre - margin), min(1.0, centre + margin))


# Calculations: the last number of the answer, rounded half up to the decimals of the
# reference, must equal the reference. So 12.34 matches 12.3 while 12.35 and 12.4 do not.
# Source markers such as [S1], [W2] or [S1, S3] are not numbers of the answer. A number
# written after the answer, for example "7 (table 3)", still counts as the last one, so a
# route must end its answer with the result

NUMBERS = {
    # English: 1,234.5, 1234.5 or 1.5e3. Swedish: 1 234,5, 1234,5 (also with a no-break
    # space) or 1,5e3
    "en": re.compile(r"[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+−]?\d+)?"),
    "sv": re.compile(r"[-−]?(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:,\d+)?(?:[eE][-+−]?\d+)?"),
}
SOURCE_MARKER = re.compile(r"\[[SW]\d+(?:\s*,\s*[SW]\d+)*\]")


def last_number(text: str, language: str = "en") -> Decimal | None:
    text = SOURCE_MARKER.sub(" ", text)
    found = NUMBERS["sv" if language == "sv" else "en"].findall(text)
    if not found:
        return None
    raw = found[-1].replace("−", "-")
    if language == "sv":
        raw = re.sub(r"[ \u00a0\u202f]", "", raw).replace(",", ".")
    else:
        raw = raw.replace(",", "")
    return Decimal(raw)


def numeric_match(prediction: str, reference: str, language: str = "en") -> float:
    expected = last_number(reference, language)
    if expected is None:
        raise ValueError(f"the reference has no number: {reference!r}")
    found = last_number(prediction, language)
    if found is None:
        return 0.0
    # The decimals of the reference value: 1e3 has none (the same as 1000) and 1.25e1 has one
    # (12.5)
    places = max(0, -int(expected.as_tuple().exponent))
    step = Decimal(1).scaleb(-places)
    with localcontext() as context:
        # Enough digits for the rounded reference, so it is exact. An answer that needs more
        # digits after rounding, for example 1e100 against 7, cannot be equal to it
        context.prec = max(expected.adjusted(), 0) + places + 3
        context.Emax, context.Emin = MAX_EMAX, MIN_EMIN
        try:
            rounded = found.quantize(step, rounding=ROUND_HALF_UP)
            return float(rounded == expected.quantize(step, rounding=ROUND_HALF_UP))
        except InvalidOperation:
            return 0.0


# Refusal: a refusal is the positive class. Precision: refusals that were right. Recall:
# unanswerable questions that were refused. None marks a score that is not defined: no
# precision without a refusal, no recall or F1 without an unanswerable question. A model that
# answers every unanswerable question gets recall 0 and F1 0


@dataclass(frozen=True)
class Refusal:
    precision: float | None
    recall: float | None
    f1: float | None


def refusal_scores(refused: Sequence[bool], unanswerable: Sequence[bool]) -> Refusal:
    if len(refused) != len(unanswerable) or not refused:
        raise ValueError("refused and unanswerable need one flag per question")
    right = sum(r and u for r, u in zip(refused, unanswerable, strict=True))
    precision = right / sum(refused) if any(refused) else None
    recall = right / sum(unanswerable) if any(unanswerable) else None
    if recall is None:
        return Refusal(precision, None, None)
    if precision is None or right == 0:
        return Refusal(precision, recall, 0.0)
    return Refusal(precision, recall, 2 * precision * recall / (precision + recall))


# Speech: word error rate over all answers, so a long reference weighs more


def speech_words(text: str) -> list[str]:
    # Lower case without punctuation. Apostrophes inside words stay (don't)
    text = unicodedata.normalize("NFKC", text).lower()
    return re.findall(r"\w+(?:'\w+)*", text)


def edit_distance(found: Sequence[str], expected: Sequence[str]) -> int:
    row = list(range(len(expected) + 1))
    for i, word in enumerate(found, start=1):
        previous, row[0] = row[0], i
        for j, target in enumerate(expected, start=1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (word != target))
    return row[-1]


def word_error_rate(hypotheses: Sequence[str], references: Sequence[str]) -> float:
    if len(hypotheses) != len(references):
        raise ValueError("hypotheses and references differ in length")
    pairs = [
        (speech_words(h), speech_words(r)) for h, r in zip(hypotheses, references, strict=True)
    ]
    words = sum(len(expected) for _, expected in pairs)
    if words == 0:
        raise ValueError("the references have no words")
    return sum(edit_distance(found, expected) for found, expected in pairs) / words


# Comparing two setups on the same questions


def paired_bootstrap(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    resamples: int = 10_000,
    seed: int = 0,
    confidence: float = 0.95,
) -> Interval:
    # Mean of b minus a with a percentile interval. The questions are drawn again with
    # replacement and each draw keeps the pair together. A fixed seed gives the same interval
    if len(scores_a) != len(scores_b) or not scores_a:
        raise ValueError("the two setups need scores for the same questions")
    differences = [b - a for a, b in zip(scores_a, scores_b, strict=True)]
    count = len(differences)
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(differences, k=count)) / count for _ in range(resamples))
    tail = (1 - confidence) / 2
    low = means[math.floor(tail * (resamples - 1))]
    high = means[math.ceil((1 - tail) * (resamples - 1))]
    return Interval(sum(differences) / count, low, high)


# Error label of a wrong answer

ErrorLabel = Literal[
    "wrong search",
    "wrong answer from correct evidence",
    "made-up claim",
    "wrong refusal",
    "wrong answer without search",
]


def error_label(
    answerable: bool,
    refused: bool,
    searched: bool,
    evidence_found: bool = False,
    unsupported_claims: bool = False,
) -> ErrorLabel:
    # Only for a wrong answer. evidence_found: a source that holds the answer was retrieved.
    # unsupported_claims: the claim check found a claim that no source supports
    if refused:
        if not answerable:
            raise ValueError("a refusal of an unanswerable question is right")
        return "wrong refusal"
    if not answerable or unsupported_claims:
        return "made-up claim"
    if not searched:
        return "wrong answer without search"
    return "wrong answer from correct evidence" if evidence_found else "wrong search"
