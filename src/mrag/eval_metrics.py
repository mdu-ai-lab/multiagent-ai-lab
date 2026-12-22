# Metrics of the evaluation. Pure functions of answers, sources and labels, so the same saved
# answers always give the same numbers. A metric raises ValueError when it is not defined for
# its input, for example a precision without any citation, so a caller never averages a
# made-up zero. The refusal scores give None for such a score instead. Where a dataset has
# an official scorer, the matching function here is checked against it on the same answers

import ast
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

# Answers: exact match and word F1. Each dataset is scored with the rules of its official
# scorer. All of them start from the SQuAD v1.1 scorer and differ only in the points of
# AnswerRule


@dataclass(frozen=True)
class AnswerRule:
    # Words removed after lower case and punctuation. The MKQA scorer removes en and ett in
    # Swedish
    articles: str = r"\b(a|an|the)\b"
    # MuSiQue and MKQA: when the answer or the reference is empty after the clean-up, F1 is 1
    # if both are empty and 0 otherwise. SQuAD v1.1 and QASPER give 0
    empty_agrees: bool = False
    # 2WikiMultihopQA: when either side is yes, no or noanswer, F1 is 0 unless both are equal
    yes_no: bool = False
    # MuSiQue: the mean exact match and F1 count only answerable questions. The unanswerable
    # ones are scored by the refusal metrics
    answerable_only: bool = False


SQUAD = AnswerRule()
ANSWER_RULES = {
    "musique": AnswerRule(empty_agrees=True, answerable_only=True),
    "2wikimultihopqa": AnswerRule(yes_no=True),
    "mkqa": AnswerRule(articles=r"\b(en|ett)\b", empty_agrees=True),
}


def normalize_answer(text: str, rule: AnswerRule = SQUAD) -> str:
    # Lower case, no punctuation, no articles, single spaces
    text = "".join(char for char in text.lower() if char not in string.punctuation)
    text = re.sub(rule.articles, " ", text)
    return " ".join(text.split())


def references_of(references: Sequence[str]) -> Sequence[str]:
    if not references:
        raise ValueError("no reference answer")
    return references


def exact_match(prediction: str, references: Sequence[str], rule: AnswerRule = SQUAD) -> float:
    found = normalize_answer(prediction, rule)
    return max(float(found == normalize_answer(ref, rule)) for ref in references_of(references))


def word_f1(prediction: str, references: Sequence[str], rule: AnswerRule = SQUAD) -> float:
    def f1(reference: str) -> float:
        found, expected = normalize_answer(prediction, rule), normalize_answer(reference, rule)
        if rule.yes_no and found != expected and {found, expected} & {"yes", "no", "noanswer"}:
            return 0.0
        predicted, wanted = found.split(), expected.split()
        if rule.empty_agrees and not (predicted and wanted):
            return float(predicted == wanted)
        same = sum((Counter(predicted) & Counter(wanted)).values())
        if same == 0:
            return 0.0
        precision, recall = same / len(predicted), same / len(wanted)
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


# TAT-DQA: the rules of the scorer in Doc2SoarGraph, the code the TAT-DQA authors released
# for the dataset (tatqa_metric.py and tatqa_utils.py). It differs from the older TAT-QA
# scorer: a plain number is not also read as a percentage and (12%) counts as negative. An
# answer comes with its scale: "", thousand, million, billion or percent.
# Every number is written with its scale as one value with four decimals, so 1.5 with scale
# million matches 1500000. Spans of a list are sorted and joined into one text. F1 counts
# shared words and is rounded to two decimals. For a calculation or a count F1 equals exact
# match

TAT_SCALES = {
    "hundred": 100,
    "thousand": 1000,
    "million": 1000000,
    "billion": 1000000000,
    "percent": 0.01,
}
TAT_NOT_IN_NUMBER = "'\"\\$€£¥%(),[]"
TAT_NUMBER = re.compile(r"([+-]?\d+(\.\d+)?)|([+-]?\.\d+)")


def tat_scale(text: str) -> float:
    # The first scale word found in the text. 1 when there is none. Kept as int where it is one
    # so that a value prints as the official scorer prints it, for example 5 and not 5.0
    return next((value for word, value in TAT_SCALES.items() if word in text.lower()), 1)


def tat_is_number(text: str) -> bool:
    # A number, maybe followed by a scale word: 1023 or 1 million
    words = " ".join(
        "".join(char for char in word if char not in TAT_NOT_IN_NUMBER) for word in text.split()
    ).split()
    try:
        value = float(words[0]) if words else math.nan
    except ValueError:
        return False
    return not math.isnan(value) and (len(words) < 2 or tat_scale(words[1]) != 1)


def tat_number(text: str) -> float | None:
    # The first number with the first scale word after a number. (134) is -134 and 12% is 0.12
    found = TAT_NUMBER.findall("".join(char for char in text if char not in TAT_NOT_IN_NUMBER))
    if not found or not found[0][0]:
        return None
    raw = found[0][0]
    value: float = float(raw) if "." in raw else int(raw)
    scale = next((tat_scale(m.group(0)) for m in re.finditer(r"[\d.]+\s?[a-zA-Z]+", text)), 1)
    negative = -1 if re.search(r"\([\d.\s%]+\)", text.strip()) else 1
    percent = 0.01 if re.search(r"[\d.\s]+%", text.strip()) else 1
    return round(value * scale * negative * percent, 4)


def tat_normalize(text: str) -> str:
    # Word by word: lower case, no punctuation unless the word is a number, numbers as values,
    # no English articles
    words = []
    for word in text.split(" "):
        word = word.lower()
        if not tat_is_number(word):
            word = "".join(char for char in word if char not in string.punctuation)
        if tat_is_number(word):
            word = str(tat_number(word))
        word = " ".join(re.sub(r"\b(a|an|the)\b", " ", word).split())
        if word.strip():
            words.append(word)
    return " ".join(words).strip()


def tat_text(answers: list[Any], scale: str) -> str:
    # One text for all spans of an answer, sorted as text, with the scale applied to numbers.
    # Empty when a number cannot be written, as in the official scorer
    texts = []
    try:
        for answer in sorted(answers, key=str):
            text = str(answer)
            value = tat_number(text) if tat_is_number(text) else None
            if value is not None:
                number = value if "%" in text else round(value, 2) * tat_scale(scale)
                text = f"{number:.4f}"
            elif scale:
                text = f"{text} {scale}"
            texts.append(text)
    except (ValueError, TypeError, ArithmeticError):
        return ""
    return " ".join(texts)


def tat_pair(prediction: str, reference: str) -> tuple[float, float]:
    found, expected = tat_normalize(prediction), tat_normalize(reference)
    predicted, wanted = set(found.split()), set(expected.split())
    same = len(predicted & wanted)
    precision = same / len(predicted) if predicted else 1.0
    recall = same / len(wanted) if wanted else 1.0
    f1 = 0.0 if precision == recall == 0 else 2 * precision * recall / (precision + recall)
    # Rounded as numpy rounds: half to even on the value times 100
    return float(found == expected), round(f1 * 100) / 100


def tat_scores(
    prediction: str | list[Any], prediction_scale: str, answer: Any, answer_type: str, scale: str
) -> tuple[float, float]:
    # Exact match and F1 of one question. Only an empty text counts as no answer
    if prediction == "":
        return 0.0, 0.0
    if answer_type in ("span", "multi-span"):
        gold = list(answer)
    else:
        gold = [str(int(answer) if answer_type == "count" else answer)]
    predicted = prediction if isinstance(prediction, list) else [prediction]
    em, f1 = tat_pair(tat_text(predicted, prediction_scale), tat_text(gold, scale))
    return em, em if answer_type in ("arithmetic", "count") else f1


# LongDocURL: the rules of utils_score_v3.py of the authors. A whole number must be equal. A
# decimal may differ by 1% or be the same value as a percentage. Text gets ANLS. A list gets
# the mean ANLS of its reference items, lowered when the answer lists more items. The
# official script reads a list with eval(), which runs the text of the answer as code. Here
# it is read with ast.literal_eval, so only a plain list of values counts as a list

LONGDOC_UNITS = (
    "kg", "mm", "m", "meters", "acres", "minutes", "mile", "miles", "million", "thousand",
    "billion",
)  # fmt: skip
LONGDOC_EXACT_ONLY = (
    r"\b\d+(-\d+|\s\d+)?\b",  # a telephone number
    r"\b\d{4}[-\s]\d{2}[-\s]\d{2}\b",  # YYYY-MM-DD
    r"\b\d{4}[-\s]\d{2}\b",  # YYYY-MM
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",  # an e-mail address
)


def longdoc_clean(value: Any) -> str:
    text = str(value).lower().strip().replace(",", "")
    for unit in LONGDOC_UNITS:
        if text.endswith(unit):
            # rstrip drops every trailing letter that is in the unit, as the official script
            text = text.rstrip(unit).strip()
    text = re.sub(r"\s*\([^)]*\)", "", text).strip()
    text = re.sub(r"^['\"]|['\"]$", "", text).strip()
    return text.lstrip("$").strip().lstrip("£").strip().rstrip("%").strip()


def longdoc_exact_only(text: str) -> bool:
    # Links, code files, page names, times, dates, phone numbers and e-mail addresses
    return (
        "https://" in text
        or text.endswith((".py", "ipynb"))
        or text.startswith("page")
        or "a.m." in text
        or "p.m." in text
        or any(re.fullmatch(pattern, text) for pattern in LONGDOC_EXACT_ONLY)
    )


def anls(reference: str, prediction: str, threshold: float = 0.5) -> float:
    # 1 minus the edit distance in characters over the longer length. 0 at or below threshold
    length = max(len(reference.upper()), len(prediction.upper()))
    value = 1.0 - (0.0 if length == 0 else edit_distance(reference, prediction) / length)
    return 0.0 if value <= threshold else value


def longdoc_float_equal(reference: str, prediction: str) -> bool:
    def decimals(value: float) -> int:
        text = str(value)
        return len(text.split(".")[-1]) if "." in text else 3

    expected = float(reference.strip().rstrip("%").strip())
    try:
        found = float(prediction.strip().rstrip("%").strip())
    except ValueError:
        return False
    for item in (expected / 100, expected, expected * 100):
        if math.isclose(item, found, rel_tol=0.01):
            return True
        places = max(min(decimals(found), decimals(item)), 2)
        if round(found, places) == round(item, places):
            return True
    return False


def longdoc_list(value: Any) -> list[Any]:
    if isinstance(value, str) and value.startswith("["):
        try:
            value = ast.literal_eval(value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            pass
    items = value if isinstance(value, list) else [value]
    if items and isinstance(items[0], dict):
        # A list of records: the values of each record joined with "-"
        items = [
            "-".join(str(v) for v in item.values()) if isinstance(item, dict) else item
            for item in items
        ]
    return items


def longdoc_is_float(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def longdoc_score(answer: Any, prediction: Any, answer_format: str) -> float:
    if answer_format == "Integer":
        expected: int | str = longdoc_clean(answer)
        found: int | str = longdoc_clean(prediction)
        try:
            expected = int(expected)
        except ValueError:
            pass
        try:
            found = int(found)
        except ValueError:
            found = ""
        return float(expected == found)
    if answer_format == "Float":
        try:
            return float(longdoc_float_equal(longdoc_clean(answer), longdoc_clean(prediction)))
        except ValueError:
            return 0.0
    if answer_format in ("String", "None"):
        expected, found = longdoc_clean(answer), longdoc_clean(prediction)
        return float(expected == found) if longdoc_exact_only(expected) else anls(expected, found)
    wanted, given = longdoc_list(answer), longdoc_list(prediction)
    if not given:
        return 0.0
    wanted = [longdoc_clean(item) for item in wanted]
    given = [longdoc_clean(item) for item in given]
    if longdoc_is_float(wanted[0]) or longdoc_exact_only(wanted[0]):
        return float("-".join(wanted) == "-".join(given))
    best = [max(anls(str(w), str(g)) for g in given) for w in wanted]
    return float(sum(best) / len(wanted) * min(1, len(wanted) / len(given)) ** 0.5)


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


# OCR: character error rate over all pages, so a page with more text weighs more


def ocr_characters(text: str) -> str:
    # Every run of white space (also a line break) becomes one space. Case and punctuation count
    return " ".join(unicodedata.normalize("NFKC", text).split())


def character_errors(found: str, expected: str) -> tuple[int, int]:
    # Edits needed to turn the recognised text into the true text plus the true length
    found, expected = ocr_characters(found), ocr_characters(expected)
    return edit_distance(found, expected), len(expected)


def character_error_rate(hypotheses: Sequence[str], references: Sequence[str]) -> float:
    if len(hypotheses) != len(references):
        raise ValueError("hypotheses and references differ in length")
    counts = [character_errors(h, r) for h, r in zip(hypotheses, references, strict=True)]
    characters = sum(length for _, length in counts)
    if characters == 0:
        raise ValueError("the references have no characters")
    return sum(edits for edits, _ in counts) / characters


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
    "answer instead of refusal",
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
    # unsupported_claims: the claim check found a claim that no source supports.
    # Any answer other than a refusal to a question without an answer is an answer instead of
    # a refusal, also "I don't know" in other words. Only an unsupported claim is a made-up one
    if refused:
        if not answerable:
            raise ValueError("a refusal of an unanswerable question is right")
        return "wrong refusal"
    if not answerable:
        return "answer instead of refusal"
    if unsupported_claims:
        return "made-up claim"
    if not searched:
        return "wrong answer without search"
    return "wrong answer from correct evidence" if evidence_found else "wrong search"
