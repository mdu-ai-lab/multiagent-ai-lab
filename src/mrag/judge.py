# Scores the saved answers of an evaluation run with the judge model: correctness and
# faithfulness from 0 to 10, by the scoring guide in configs/prompts/judge_system.txt. The
# judge is from another model family than the model that wrote the answers.
# run: judges the answers of a finished run in data/eval-runs/ and saves each judgment as soon
#   as it is done, so the same command with the same --name continues a stopped run.
#   --purpose calibration (the default) tests the judge itself: it never uses a test split or
#   a set that stays on this computer. --purpose final scores runs for results: any split,
#   and a set that stays on this computer only in the mac profile with an MLflow on this Mac.
#   Faithfulness is scored only for a dataset whose evidence holds the text of its sources.
#   A refusal that the route reports is scored by the rule of the guide, without the model.
#   So is an answer the route reports as not a refusal when the question has no answer and
#   no sources: it is wrong whatever it says.
#   --variant order gives the sources in reverse order and --variant long gives a longer
#   answer with the same claims. compare then shows how far these changes move the scores.
# compare: two calibration runs of the same answers with the same judge setup: how many
#   scores changed and by how much, with every answer left out and why.
# sheet: a blind check sheet for a person, with the answers but never the judge's scores.
#   It stays on this computer in data/annotations-local/judge/.
# agreement: the person's scores against the judge's, by the rule fixed below. The result
#   holds only IDs and numbers and goes to data/annotations/judge/.
# Run: uv run python -m mrag.judge run <eval run> --name <name> [--variant order|long]
#      uv run python -m mrag.judge run <eval run> --name <name> --purpose final
#      uv run python -m mrag.judge compare <judge run> <other judge run>
#      uv run python -m mrag.judge sheet <judge run> ... --count 20 --name <sheet>
#      uv run python -m mrag.judge agreement <sheet>

import argparse
import csv
import json
import os
import random
import re
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import mlflow

from mrag import eval_metrics as m
from mrag import eval_sets, prompts, tracing
from mrag.config import Settings, get_settings
from mrag.eval_data import sha256_of
from mrag.eval_run import (
    NO_ANSWER,
    Answer,
    check_name,
    line,
    load_items,
    mean,
    read_json,
    read_rows,
    read_scores,
    rows,
    run_folder,
    write_json,
)
from mrag.eval_sets import Item
from mrag.llm_client import (
    LLMClient,
    LLMError,
    Message,
    ModelUnavailableError,
    get_client,
    load_models,
)

SCORES = ("correctness", "faithfulness")
VARIANTS = ("plain", "order", "long")
PURPOSES = ("calibration", "final")
# Datasets whose evidence holds the text of the source passages. The others give only
# locators such as article titles, which cannot show whether a claim is supported
TEXT_EVIDENCE = {"qasper"}
NO_ANSWER_EXPECTED = "NO ANSWER EXPECTED"
TAGS = ("question", "references", "sources", "answer")
CLOSING_TAG = re.compile(r"</\s*(" + "|".join(TAGS) + r")\s*>", re.IGNORECASE)
# A score of 7 or more passes (the 7 to 9 band of the guide is "right with a small gap")
PASS = 7
# The agreement rule, fixed before any person's scores are read. For each score: the share
# of answers that both pass or both fail (with its 95% Wilson interval), the share whose
# scores differ by at most one point and the mean difference
NEAR = 1
REPLY_TOKENS = 300
TIME_LIMIT_S = 120.0
# The call settings, saved with each judge run so a comparison can check them
CALL_SETTINGS = {"max_tokens": REPLY_TOKENS, "temperature": 0.0, "thinking": False}
# What two judge runs must share to be compared: the same answers, judge and code. Only the
# variant may differ
SAME_SETUP = (
    "eval_key",
    "answers_sha256",
    "dataset",
    "split",
    "version",
    "limit",
    "purpose",
    "profile",
    "judge_model",
    "call_settings",
    "prompt_version",
    "pipeline_version",
)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
SAMPLE_SEED = 7
SHEET_COLUMNS = (
    "number",
    "id",
    "judge_run",
    "question",
    "references",
    "sources",
    "answer",
    "correctness",
    "faithfulness",
    "note",
)


class JudgeError(Exception):
    pass


@dataclass(frozen=True)
class Judgment:
    id: str
    # None when the score was not given: faithfulness without sources, a reply that broke
    # the format or a failed call
    correctness: int | None
    faithfulness: int | None
    reason: str
    # model, rule (a refusal the route reported), invalid (the reply broke the format) or
    # failed (the call did not finish)
    source: str
    # The reply of an invalid judgment, so it can be read
    raw: str | None
    error: str | None
    input_tokens: int
    output_tokens: int
    duration_ms: int


# What the judge sees


def reference_lines(item: Item) -> list[str]:
    # A question without an answer becomes NO ANSWER EXPECTED. So does a reference that is the
    # dataset's own no-answer text
    if not item.answerable:
        return [NO_ANSWER_EXPECTED]
    marker = NO_ANSWER.get(item.dataset)
    found = []
    for answer in item.answers:
        text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        if text == marker:
            text = NO_ANSWER_EXPECTED
        if text.strip() and text not in found:
            found.append(text)
    return found or [NO_ANSWER_EXPECTED]


def sources_of(item: Item) -> list[str]:
    if item.dataset not in TEXT_EVIDENCE:
        return []
    return [text for text in item.evidence if text.strip()]


def tagged(name: str, text: str) -> str:
    # A closing tag inside the data is written another way, so the data cannot end its part
    # and pass itself off as a part of the input
    safe = CLOSING_TAG.sub(lambda found: f"[/{found.group(1)}]", text)
    return f"<{name}>\n{safe}\n</{name}>"


def judge_messages(guide: str, item: Item, answer: str, sources: list[str]) -> list[Message]:
    parts = [
        tagged("question", item.question or ""),
        tagged("references", "\n".join(reference_lines(item))),
    ]
    if sources:
        numbered = "\n\n".join(f"[{number}] {text}" for number, text in enumerate(sources, 1))
        parts.append(tagged("sources", numbered))
    parts.append(tagged("answer", answer))
    return [
        {"role": "system", "content": guide},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def reply_schema(with_sources: bool) -> dict[str, Any]:
    # The reason comes first, so the model states it before it gives the scores
    score = {"type": "integer", "minimum": 0, "maximum": 10}
    properties: dict[str, Any] = {"reason": {"type": "string"}, "correctness": score}
    if with_sources:
        properties["faithfulness"] = score
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    # A JSON object with a key given twice is refused. Python would keep the last value
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("a key is given twice")
    return dict(pairs)


def parse_reply(text: str, with_sources: bool) -> tuple[int, int | None, str] | None:
    # The scores of a reply. None when it breaks the format: not one JSON object, a key
    # missing, added or given twice or a score that is not a whole number from 0 to 10
    try:
        data = json.loads(text, object_pairs_hook=unique_keys)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    keys = {"reason", "correctness"} | ({"faithfulness"} if with_sources else set())
    if set(data) != keys or not isinstance(data["reason"], str):
        return None
    for key in keys - {"reason"}:
        value = data[key]
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10:
            return None
    return data["correctness"], data.get("faithfulness"), data["reason"].strip()


def longer(question: str, answer: str) -> str:
    # The same claims as the answer in a longer text: the question is restated and the answer
    # is given twice. No fact is added, so only the length and the wording change
    return (
        f"The question was: {question.strip()}\n\n"
        f"Here is the answer to this question. {answer.strip()}\n\n"
        f"In short, the answer is: {answer.strip()}"
    )


# Judging


def rule_judgment(item: Item, answer: Answer, sources: list[str]) -> Judgment:
    # The guide's rules that need no model. A refusal is right when NO ANSWER EXPECTED is
    # one of the references and makes no claim. Any other answer to a question whose only
    # reference is NO ANSWER EXPECTED is wrong
    if answer.refused:
        correctness = 10 if NO_ANSWER_EXPECTED in reference_lines(item) else 0
        faithfulness = 10 if sources else None
        reason = "A refusal, scored by the rule of the guide"
    else:
        correctness, faithfulness = 0, None
        reason = "An answer to a question without an answer, scored by the rule of the guide"
    return Judgment(
        id=item.id,
        correctness=correctness,
        faithfulness=faithfulness,
        reason=reason,
        source="rule",
        raw=None,
        error=None,
        input_tokens=0,
        output_tokens=0,
        duration_ms=0,
    )


def no_answer_rule(item: Item, answer: Answer, sources: list[str]) -> bool:
    # True for an answer the route reports as not a refusal (refused is False, never None)
    # to a question whose only reference is NO ANSWER EXPECTED. Without sources there is no
    # faithfulness to score, so the model is not needed. With sources the model still scores
    # both, by the same rule in the guide
    only_no_answer = reference_lines(item) == [NO_ANSWER_EXPECTED]
    return answer.refused is False and only_no_answer and not sources


def judge_answer(
    client: LLMClient, guide: str, item: Item, answer: Answer, variant: str
) -> Judgment | None:
    # None when the answer has no place in this variant: a failed answer, an answer scored by
    # a rule in the order or long variant or sources whose order cannot change
    if answer.error is not None:
        return None
    sources = sources_of(item)
    if variant == "order":
        if sources[::-1] == sources:
            return None
        sources = sources[::-1]
    if answer.refused or no_answer_rule(item, answer, sources):
        return None if variant != "plain" else rule_judgment(item, answer, sources)
    text = answer.answer
    if variant == "long":
        if item.language != "en":
            raise JudgeError(f"{item.id}: the longer answer exists only in English")
        text = longer(item.question or "", text)
    messages = judge_messages(guide, item, text, sources)
    start = time.monotonic()
    try:
        result = client.chat(
            messages,
            role="judge",
            max_tokens=REPLY_TOKENS,
            json_schema=reply_schema(bool(sources)),
            timeout=TIME_LIMIT_S,
        )
    except ModelUnavailableError:
        # A model server that is down stops the run. Started again, it continues
        raise
    except LLMError as error:
        return Judgment(
            item.id, None, None, "", "failed", None, type(error).__name__, 0, 0, elapsed(start)
        )
    usage = (result.usage.prompt_tokens, result.usage.completion_tokens) if result.usage else (0, 0)
    parsed = parse_reply(result.text, bool(sources))
    if parsed is None:
        return Judgment(
            item.id, None, None, "", "invalid", result.text, None, *usage, elapsed(start)
        )
    correctness, faithfulness, reason = parsed
    return Judgment(
        item.id, correctness, faithfulness, reason, "model", None, None, *usage, elapsed(start)
    )


def elapsed(start: float) -> int:
    return round((time.monotonic() - start) * 1000)


def read_judgments(folder: Path) -> list[Judgment]:
    return [Judgment(**json.loads(row)) for row in read_rows(folder / "judgments.jsonl")]


def judge_metrics(
    judgments: list[Judgment], answers: list[Answer], run_correct: dict[str, float]
) -> dict[str, float]:
    # Every answer of the run is counted once: judged by the model, by the rule, invalid,
    # failed or left out. Left out are failed answers and answers that have no place in the
    # variant. The means count only answers the model judged
    judged = {judgment.id for judgment in judgments}
    failed_answers = sum(answer.error is not None for answer in answers)
    found: dict[str, float] = {
        "answers": len(answers),
        "left_out_failed_answer": failed_answers,
        "left_out_by_variant": len(answers) - len(judged) - failed_answers,
    }
    for source in ("model", "rule", "invalid", "failed"):
        found[f"judged_by_{source}"] = sum(judgment.source == source for judgment in judgments)
    by_model = [judgment for judgment in judgments if judgment.source == "model"]
    for key in SCORES:
        given = [getattr(j, key) for j in by_model if getattr(j, key) is not None]
        if given:
            found[f"{key}_mean"] = mean(given)
            found[f"{key}_count"] = len(given)
    # The judge against the run's own scores: does correctness pass exactly where the
    # deterministic score counts the answer as right
    pairs = [
        (judgment.correctness >= PASS, run_correct[judgment.id] == 1.0)
        for judgment in by_model
        if judgment.correctness is not None and judgment.id in run_correct
    ]
    if pairs:
        found["agrees_with_run_correct"] = m.share([judge == run for judge, run in pairs])
        found["agrees_with_run_correct_pairs"] = len(pairs)
    if by_model:
        found["seconds_per_judgment"] = mean([judgment.duration_ms / 1000 for judgment in by_model])
        found["input_tokens_per_judgment"] = mean([judgment.input_tokens for judgment in by_model])
    return found


def loopback(url: str) -> bool:
    # True for a server on this computer
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.hostname in LOCAL_HOSTS


def local_tracking(uri: str) -> bool:
    # True only for the MLflow stores this project uses on this computer: a server on this
    # computer or a database file. Any other store, such as a hosted one, counts as remote
    return loopback(uri) or urlparse(uri).scheme == "sqlite"


def check_purpose(purpose: str, dataset: str, split: str, settings: Settings) -> None:
    # Calibration tests the judge, so it never sees a test split or a set that stays on this
    # computer. A final run may judge them. A set that stays here is judged only in the mac
    # profile, with its MLflow and the judge's model server both on this Mac. The model
    # server gets the question, the references and the answer
    local = dataset in eval_sets.LOCAL_SETS
    if purpose == "calibration" and (split == "test" or local):
        raise JudgeError(f"{dataset} {split} is not used for calibration: use --purpose final")
    on_this_mac = (
        settings.profile == "mac"
        and local_tracking(settings.mlflow_tracking_uri)
        and loopback(settings.model_server_url)
    )
    if purpose == "final" and local and not on_this_mac:
        raise JudgeError(
            f"{dataset} is judged only in the mac profile with its MLflow and model server "
            "on this Mac"
        )


def baseline_answers(folder: Path, items: list[Item], limit: int | None) -> list[Answer]:
    # The answers of a finished evaluation run, read without changing its files. Each question
    # of the run must have exactly one answer
    path = folder / "answers.jsonl"
    data = path.read_bytes() if path.is_file() else b""
    if not data.endswith(b"\n"):
        raise JudgeError(f"{folder.name} has no complete answers file")
    answers = [Answer(**json.loads(row)) for row in rows(data.decode("utf-8"))]
    asked = [item.id for item in (items[:limit] if limit else items)]
    found = [answer.id for answer in answers]
    if len(set(found)) != len(found) or set(found) != set(asked):
        raise JudgeError(f"{folder.name} does not have exactly one answer to each question")
    return answers


def judge_model(profile: str) -> dict[str, Any]:
    entry = load_models().get(profile)
    if entry is None or "judge" not in entry.models:
        raise JudgeError(f"the {profile} profile has no judge model in configs/models.yaml")
    return entry.models["judge"].model_dump(exclude_none=True)


def run(
    eval_name: str,
    name: str,
    variant: str,
    limit: int | None,
    runs_dir: Path,
    judge_dir: Path,
    sets_dir: Path,
    manifest: Path,
    purpose: str = "calibration",
) -> Path:
    check_name(name)
    source = run_folder(runs_dir, eval_name)
    source_setup = read_json(source / "run.json")
    if "mlflow_run_id" not in source_setup:
        raise JudgeError(f"{eval_name} is not finished: run it to the end first")
    dataset, split = source_setup["dataset"], source_setup["split"]
    settings = get_settings()
    # Checked before anything is read, judged or logged
    check_purpose(purpose, dataset, split, settings)
    if variant == "order" and dataset not in TEXT_EVIDENCE:
        raise JudgeError(f"{dataset} has no source texts, so their order cannot change")
    items, version = load_items(dataset, split, sets_dir, manifest)
    if version != source_setup["version"]:
        raise JudgeError(f"{eval_name} was made with another version of the {dataset} file")
    by_id = {item.id: item for item in items}
    answers = baseline_answers(source, items, source_setup.get("limit"))
    answers = answers[:limit] if limit else answers
    run_correct = {
        score.id: score.scores["correct"]
        for score in read_scores(source)
        if "correct" in score.scores
    }
    if not tracing.setup(settings) or not tracing.server_reachable():
        raise JudgeError("a judge run needs the mac or gpu profile and its MLflow")
    guide = prompts.load("judge_system")
    folder = judge_dir / name
    setup: dict[str, Any] = {
        "eval_run": eval_name,
        # The evaluation run's own key, so the judged answers can be traced to it
        "eval_key": source_setup["key"],
        # The answers file the judgments belong to. A continued run refuses another one
        "answers_sha256": sha256_of(source / "answers.jsonl"),
        "dataset": dataset,
        "split": split,
        "version": version,
        "variant": variant,
        "purpose": purpose,
        "limit": limit,
        "profile": settings.profile,
        "judge_model": judge_model(settings.profile),
        "call_settings": CALL_SETTINGS,
        "prompt_version": guide.version,
        "pipeline_version": tracing.pipeline_version(tracing.pipeline_parts(settings.profile)),
    }
    if (folder / "run.json").is_file():
        saved = read_json(folder / "run.json")
        changed = sorted(key for key, value in setup.items() if saved.get(key) != value)
        if changed:
            raise JudgeError(f"{name} was started with other {', '.join(changed)}")
        setup = saved
        # A stop just after the logging can leave the MLflow run without its ID in run.json.
        # This judge run's own key finds it, never another run of the same answers
        if "mlflow_run_id" not in setup:
            logged = mlflow.search_runs(
                [tracing.experiment_id("judge")],
                f"params.`judge.key` = '{setup['key']}' and attributes.status = 'FINISHED'",
                output_format="list",
            )
            if logged:
                setup["mlflow_run_id"] = logged[0].info.run_id
                write_json(folder / "run.json", setup)
        if "mlflow_run_id" in setup:
            raise JudgeError(f"{name} is finished and logged")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        # A key of this judge run only, logged with its MLflow run
        setup["key"] = uuid.uuid4().hex
        write_json(folder / "run.json", setup)
    done = {judgment.id for judgment in read_judgments(folder)}
    print(f"{name}: {len(done)} of {len(answers)} answers judged before", flush=True)
    client = get_client()
    text = guide.format()
    with (folder / "judgments.jsonl").open("a", encoding="utf-8") as out:
        for number, answer in enumerate(answers, start=1):
            if answer.id in done:
                continue
            judgment = judge_answer(client, text, by_id[answer.id], answer, variant)
            if judgment is None:
                continue
            # Written and flushed to the disk at once, so a stop loses at most this judgment
            out.write(line(asdict(judgment)))
            out.flush()
            os.fsync(out.fileno())
            scores = f"{judgment.correctness}/{judgment.faithfulness}"
            print(f"{number}/{len(answers)} {answer.id}: {judgment.source} {scores}", flush=True)
    judgments = read_judgments(folder)
    metrics = judge_metrics(judgments, answers, run_correct)
    write_json(folder / "metrics.json", metrics)
    with tracing.run("judge", run_name=name, datasets={dataset: version}) as run_id:
        mlflow.log_params(
            {
                "judge.key": setup["key"],
                "judge.eval_run": eval_name,
                "judge.variant": variant,
                "judge.purpose": purpose,
                "judge.prompt_version": guide.version,
                "judge.answers_sha256": setup["answers_sha256"][:12],
                "eval.key": source_setup["key"],
                "eval.split": split,
                "eval.limit": limit or "all",
            }
        )
        tracing.log_results(metrics, [folder / "run.json", folder / "judgments.jsonl"])
    # Marks the judge run as finished, so it is never logged twice
    setup["mlflow_run_id"] = run_id
    write_json(folder / "run.json", setup)
    print(json.dumps(metrics, indent=2, sort_keys=True))
    return folder


# Reliability


def calibration_run(folder: Path) -> tuple[dict[str, Any], dict[str, Judgment]]:
    # The setup and all judgments of a finished calibration run
    setup = read_json(folder / "run.json")
    if "mlflow_run_id" not in setup:
        raise JudgeError(f"{folder.name} is not finished")
    if setup.get("purpose") != "calibration":
        raise JudgeError(f"{folder.name} is not a calibration run")
    if setup["split"] == "test" or setup["dataset"] in eval_sets.LOCAL_SETS:
        raise JudgeError(f"{folder.name} judged a set that is not used for calibration")
    return setup, {judgment.id: judgment for judgment in read_judgments(folder)}


def judged_scores(folder: Path) -> dict[str, Judgment]:
    # The judgments the model gave in a finished calibration run
    _, judgments = calibration_run(folder)
    return {id_: j for id_, j in judgments.items() if j.source == "model"}


def compare(first: Path, second: Path) -> dict[str, Any]:
    # How far the scores of the same answers moved between two judge runs with the same
    # setup. The first run is plain, the second is plain, order or long. Only answers the
    # model judged in both runs are compared. Every other answer of the evaluation run is
    # counted with its reason, also the answers that neither run judged
    (setup_one, one), (setup_two, two) = calibration_run(first), calibration_run(second)
    if setup_one["key"] == setup_two["key"]:
        raise JudgeError("a judge run cannot be compared with itself: judge the answers again")
    differ = [key for key in SAME_SETUP if setup_one.get(key) != setup_two.get(key)]
    if differ:
        raise JudgeError(f"the two judge runs differ in {', '.join(differ)}")
    if setup_one["variant"] != "plain":
        raise JudgeError(f"{first.name} must be a plain run")
    answers = read_json(first / "metrics.json")["answers"]
    if read_json(second / "metrics.json")["answers"] != answers:
        raise JudgeError("the two judge runs counted a different number of answers")
    both = sorted(one.keys() & two.keys())
    excluded = {
        "in_neither": answers - len(one.keys() | two.keys()),
        "only_in_first": len(one.keys() - two.keys()),
        "only_in_second": len(two.keys() - one.keys()),
        "rule": 0,
        "invalid": 0,
        "failed": 0,
    }
    compared = []
    for id_ in both:
        sources = {one[id_].source, two[id_].source}
        reason = next((name for name in ("rule", "invalid", "failed") if name in sources), None)
        if reason:
            excluded[reason] += 1
        else:
            compared.append(id_)
    found: dict[str, Any] = {
        "variants": [setup_one["variant"], setup_two["variant"]],
        "answers": answers,
        "judged_in_first": len(one),
        "judged_in_second": len(two),
        "in_both": len(both),
        "compared": len(compared),
        "excluded": excluded,
    }
    for key in SCORES:
        pairs = [
            (getattr(one[id_], key), getattr(two[id_], key))
            for id_ in compared
            if getattr(one[id_], key) is not None and getattr(two[id_], key) is not None
        ]
        if not pairs:
            continue
        changes = [abs(a - b) for a, b in pairs]
        found[key] = {
            "pairs": len(pairs),
            "identical": m.share([change == 0 for change in changes]),
            "mean_change": mean(changes),
            "max_change": max(changes),
            "changed_by_2_or_more": m.share([change >= 2 for change in changes]),
            "pass_changed": m.share([(a >= PASS) != (b >= PASS) for a, b in pairs]),
        }
    return found


# The person's check


def sheet(
    judge_names: list[str],
    count: int,
    name: str,
    judge_dir: Path,
    runs_dir: Path,
    sets_dir: Path,
    manifest: Path,
    sheets_dir: Path,
) -> Path:
    # Answers the model judged, drawn with a fixed seed as evenly as possible from each judge
    # run and, where possible, half right and half wrong by the run's own scores. Chosen
    # without the judge's scores. The sheet never shows them
    rng = random.Random(SAMPLE_SEED)
    rows_out: list[dict[str, str]] = []
    for place, judge_name in enumerate(judge_names):
        folder = run_folder(judge_dir, judge_name)
        setup, _ = calibration_run(folder)
        if setup["variant"] != "plain":
            raise JudgeError(f"{judge_name} is a {setup['variant']} run: use a plain run")
        source = run_folder(runs_dir, setup["eval_run"])
        if sha256_of(source / "answers.jsonl") != setup["answers_sha256"]:
            raise JudgeError(f"the answers of {setup['eval_run']} changed after {judge_name}")
        items, _ = load_items(setup["dataset"], setup["split"], sets_dir, manifest)
        by_id = {item.id: item for item in items}
        source_limit = read_json(source / "run.json").get("limit")
        answers = {a.id: a for a in baseline_answers(source, items, source_limit)}
        correct = {s.id: s.scores.get("correct") for s in read_scores(source)}
        ids = sorted(judged_scores(folder))
        right = [id_ for id_ in ids if correct.get(id_) == 1.0]
        wrong = [id_ for id_ in ids if correct.get(id_) != 1.0]
        rng.shuffle(right)
        rng.shuffle(wrong)
        share = count // len(judge_names) + (place < count % len(judge_names))
        half = share // 2
        chosen = right[:half] + wrong[: share - half]
        chosen += [id_ for id_ in right + wrong if id_ not in chosen][: share - len(chosen)]
        for id_ in chosen:
            item, sources = by_id[id_], sources_of(by_id[id_])
            rows_out.append(
                {
                    "id": id_,
                    "judge_run": judge_name,
                    "question": item.question or "",
                    "references": "\n".join(reference_lines(item)),
                    "sources": "\n\n".join(f"[{n}] {text}" for n, text in enumerate(sources, 1)),
                    "answer": answers[id_].answer,
                    "correctness": "",
                    "faithfulness": "" if sources else "-",
                    "note": "",
                }
            )
    rng.shuffle(rows_out)
    sheets_dir.mkdir(parents=True, exist_ok=True)
    path = sheets_dir / f"{check_name(name)}.csv"
    if path.exists():
        raise JudgeError(f"{path} exists already, so a filled sheet is never written over")
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, SHEET_COLUMNS)
        writer.writeheader()
        for number, row in enumerate(rows_out, start=1):
            writer.writerow({"number": str(number)} | row)
    return path


def person_score(text: str, row: str, key: str) -> int | None:
    text = text.strip()
    if text == "-":
        return None
    if not text.isdigit() or not 0 <= int(text) <= 10:
        raise JudgeError(f"row {row}: {key} must be a whole number from 0 to 10, not {text!r}")
    return int(text)


def agreement(sheet_path: Path, judge_dir: Path, out_dir: Path) -> dict[str, Any]:
    with sheet_path.open(encoding="utf-8", newline="") as source:
        rows_in = list(csv.DictReader(source))
    names = sorted({row["judge_run"] for row in rows_in})
    runs = {judge_name: calibration_run(run_folder(judge_dir, judge_name)) for judge_name in names}
    judged = {judge_name: judged_scores(run_folder(judge_dir, judge_name)) for judge_name in names}
    pairs: list[dict[str, Any]] = []
    for row in rows_in:
        judgment = judged[row["judge_run"]][row["id"]]
        person = {key: person_score(row[key], row["number"], key) for key in SCORES}
        if (person["faithfulness"] is None) != (judgment.faithfulness is None):
            raise JudgeError(f"row {row['number']}: faithfulness is given by only one side")
        pairs.append(
            {
                "id": row["id"],
                "judge_run": row["judge_run"],
                "person": person,
                "judge": {key: getattr(judgment, key) for key in SCORES},
            }
        )
    # The sample is drawn only from answers the model judged. Refusals scored by the rule and
    # invalid or failed judgments are never on the sheet, so the result describes the model's
    # scores on this sample. The counts of each judge run show what the sample came from
    found: dict[str, Any] = {
        "answers": len(pairs),
        "sample": "answers judged by the model in the calibration runs below",
        "pass": PASS,
        "near": NEAR,
        "judge_runs": {
            judge_name: {
                source: sum(j.source == source for j in judgments.values())
                for source in ("model", "rule", "invalid", "failed")
            }
            for judge_name, (_, judgments) in runs.items()
        },
    }
    for key in SCORES:
        both = [
            (pair["person"][key], pair["judge"][key])
            for pair in pairs
            if pair["person"][key] is not None
        ]
        if not both:
            continue
        same_side = sum((a >= PASS) == (b >= PASS) for a, b in both)
        interval = m.wilson(same_side, len(both))
        found[key] = {
            "pairs": len(both),
            "pass_fail_agreement": same_side / len(both),
            "pass_fail_interval": [interval.low, interval.high],
            "within_near": m.share([abs(a - b) <= NEAR for a, b in both]),
            "mean_difference": mean([abs(a - b) for a, b in both]),
        }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / f"{sheet_path.stem}.json", found | {"rows": pairs})
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The judge of the evaluation")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run", help="judge the saved answers of an evaluation run")
    start.add_argument("eval_run")
    start.add_argument("--name", required=True, help="the judge run's folder name")
    start.add_argument("--variant", choices=VARIANTS, default="plain")
    start.add_argument("--limit", type=int, help="only the first answers of the run")
    start.add_argument("--purpose", choices=PURPOSES, default="calibration")
    pair = commands.add_parser("compare", help="how far the scores moved between two judge runs")
    pair.add_argument("first")
    pair.add_argument("second")
    blind = commands.add_parser("sheet", help="a blind check sheet for a person")
    blind.add_argument("judge_runs", nargs="+")
    blind.add_argument("--count", type=int, default=20)
    blind.add_argument("--name", required=True)
    agree = commands.add_parser("agreement", help="the person's scores against the judge's")
    agree.add_argument("sheet")
    args = parser.parse_args(argv)
    data_dir = get_settings().data_dir
    sets_dir, runs_dir = data_dir / "testsets", data_dir / "eval-runs"
    judge_dir = data_dir / "judge-runs"
    sheets_dir = data_dir / "annotations-local" / "judge"
    try:
        if args.command == "run":
            if args.limit is not None and args.limit < 1:
                raise JudgeError("--limit must be at least 1")
            run(
                args.eval_run,
                args.name,
                args.variant,
                args.limit,
                runs_dir,
                judge_dir,
                sets_dir,
                eval_sets.MANIFEST_FILE,
                args.purpose,
            )
        elif args.command == "compare":
            first, second = run_folder(judge_dir, args.first), run_folder(judge_dir, args.second)
            print(json.dumps(compare(first, second), indent=2))
        elif args.command == "sheet":
            if args.count < 1:
                raise JudgeError("--count must be at least 1")
            path = sheet(
                args.judge_runs,
                args.count,
                args.name,
                judge_dir,
                runs_dir,
                sets_dir,
                eval_sets.MANIFEST_FILE,
                sheets_dir,
            )
            print(f"Sheet written: {path}")
        else:
            sheet_path = sheets_dir / f"{check_name(args.sheet)}.csv"
            out_dir = data_dir / "annotations" / "judge"
            print(json.dumps(agreement(sheet_path, judge_dir, out_dir), indent=2))
        return 0
    except (JudgeError, LLMError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped. The same command with the same --name continues", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
