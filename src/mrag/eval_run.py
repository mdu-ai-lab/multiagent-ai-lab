# Runs a route on a test set, saves every answer and scores the saved answers.
# run: asks each question through harness.run() and saves each answer as soon as it is done,
#   so the same command with the same --name continues a stopped run. Then it scores the
#   answers and logs the scores, the cost, the time and the memory to MLflow.
# rescore: scores the saved answers again and checks that every number is the same.
# compare: two runs on the same questions. It gives the difference of their mean scores with
#   a paired bootstrap and the number of answers that changed.
# The route gets only the question, never the reference answers. Each run has its own folder
# in data/eval-runs/ (not in Git).
# The route no_documents is the baseline: the main model without documents or search.
# Run: uv run python -m mrag.eval_run run mkqa dev --route chat --limit 100
#      uv run python -m mrag.eval_run run mkqa regression --route no_documents
#      uv run python -m mrag.eval_run rescore <name>
#      uv run python -m mrag.eval_run compare <name> <other name>

import argparse
import json
import os
import platform
import re
import string
import subprocess
import sys
import threading
import uuid
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import mlflow

from mrag import eval_metrics as m
from mrag import eval_sets, harness, service, tracing
from mrag.config import get_settings
from mrag.eval_data import sha256_of
from mrag.eval_sets import Item
from mrag.harness.loop import Events

# Tasks scored from a short text answer. The other tasks need choices, an image, audio or
# key points as input, which the routes cannot take yet
ANSWER_TASKS = ("closed_book", "qa", "multi_hop", "table_qa", "document_qa")
# What a refusal is scored as where the dataset has its own reference for "no answer"
NO_ANSWER = {"mkqa": "", "qasper": "Unanswerable", "longdocurl": "Not answerable"}
# The exact text the baseline route answers when it does not know
REFUSAL = "NO ANSWER"
# The scores whose means are logged and compared. correct is 1 for a right answer
SCORE_KEYS = ("correct", "exact_match", "f1", "score")
# A plain number: digits with at most one decimal point. Python's float() reads more, such as
# 984_000, 984e3 or digits of other scripts
PLAIN_NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)", re.ASCII)
# A run name is used as a folder name
RUN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# A number with a scale word or % at its end, for the separate scale of a TAT-DQA answer
TAT_WRITTEN_SCALE = re.compile(
    r"^(.*?)\s*(%|per ?cent|thousand|million|billion)\s*\.?$", re.IGNORECASE
)


class RunError(Exception):
    pass


def no_documents_route(handle: harness.Harness) -> Iterator[str]:
    # The baseline: the main model alone, without documents or search, told to give only a
    # short answer or the refusal text. It runs only in evaluations, never in the chat page
    return handle.answer("no_documents_system")


# The routes of the platform and the baseline route
ROUTES: dict[str, harness.Route] = {**service.ROUTES, "no_documents": no_documents_route}
# The routes that report their refusals, each with its refusal text
REFUSAL_TEXTS = {"no_documents": REFUSAL}


@dataclass(frozen=True)
class Answer:
    id: str
    answer: str
    # True or False when the route reports its refusals (only no_documents), None while it
    # does not
    refused: bool | None
    # The kind of harness error, for example time_limit. A failed answer keeps no text
    error: str | None
    model_calls: int
    input_tokens: int
    output_tokens: int
    duration_ms: int


@dataclass(frozen=True)
class Score:
    id: str
    # Each score of the answer. correct is 1.0 for a right answer and 0.0 for a wrong one
    scores: dict[str, float]
    # The error label of a wrong answer. None for a right answer and a failed one
    label: str | None


# Test set and run folders


def load_items(dataset: str, split: str, sets_dir: Path, manifest: Path) -> tuple[list[Item], str]:
    # The items of a split and its version: the first 12 characters of its SHA-256, the same
    # value the score gate reads. A file that differs from the manifest stops the run
    entry = json.loads(manifest.read_text(encoding="utf-8"))["sets"].get(dataset, {}).get(split)
    if entry is None:
        raise RunError(f"{dataset} has no {split} split in {manifest.name}")
    path = sets_dir / dataset / f"{split}.jsonl"
    if not path.is_file() or sha256_of(path) != entry["sha256"]:
        raise RunError(f"{path} is missing or differs from {manifest.name}")
    lines = rows(path.read_text(encoding="utf-8"))
    return [Item.model_validate_json(line) for line in lines], entry["sha256"][:12]


def check_items(items: list[Item]) -> None:
    for item in items:
        if item.task not in ANSWER_TASKS or item.question is None:
            raise RunError(f"{item.dataset} has task {item.task}, which has no scorer yet")


def rows(text: str) -> list[str]:
    # The lines of a JSONL file. Only the line end splits them: an answer may hold other line
    # breaks such as U+2028, which splitlines() would split
    return [row for row in text.split("\n") if row]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_atomic(path: Path, text: str) -> None:
    # Written to a new file first and then moved in place in one go, so a stop never leaves a
    # half-written file
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def write_json(path: Path, data: Any) -> None:
    write_atomic(path, json.dumps(data, indent=2, sort_keys=True) + "\n")


def line(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n"


def check_name(name: str) -> str:
    if not RUN_NAME.fullmatch(name):
        raise RunError(
            "a run name starts with a letter or digit and has only letters, digits, dots, "
            "dashes and underscores"
        )
    return name


def run_folder(runs_dir: Path, name: str) -> Path:
    folder = runs_dir / check_name(name)
    if not (folder / "run.json").is_file():
        raise RunError(f"there is no run named {name} in {runs_dir}")
    return folder


def read_rows(path: Path) -> list[str]:
    # The complete lines of a file written one line at a time. A line cut off by a stop (no
    # line end) is removed, so its item is done again. It is cut in bytes, because the stop
    # can also split a letter such as å
    if not path.is_file():
        return []
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        data = data[: data.rfind(b"\n") + 1]
        path.write_bytes(data)
    return rows(data.decode("utf-8"))


def read_answers(folder: Path) -> list[Answer]:
    return [Answer(**json.loads(row)) for row in read_rows(folder / "answers.jsonl")]


def read_scores(folder: Path) -> list[Score]:
    path = folder / "scores.jsonl"
    if not path.is_file() or not (folder / "metrics.json").is_file():
        raise RunError(f"{folder.name} has no scores yet: run it to the end first")
    return [Score(**json.loads(row)) for row in rows(path.read_text(encoding="utf-8"))]


# Asking the questions


def refused(route: str, text: str) -> bool | None:
    # True or False for a route that reports its refusals, None for the others. Only the exact
    # refusal text counts. Case, spaces and a full stop at the end are ignored, so "No answer."
    # is a refusal and "No answer is known" is an answer
    refusal = REFUSAL_TEXTS.get(route)
    if refusal is None:
        return None
    return text.strip().removesuffix(".").strip().casefold() == refusal.casefold()


def ask(item: Item, route: str) -> Answer:
    # Only the question goes to the route. A model server that is down stops the run, because
    # every later answer would fail the same way. Other errors are saved with the answer
    if item.question is None:
        raise RunError(f"{item.id} has no question")
    events = harness.run(harness.Request(item.question, route=route), ROUTES)
    try:
        return answer_of(item, route, events)
    finally:
        events.close()


def answer_of(item: Item, route: str, events: Events) -> Answer:
    for event in events:
        if isinstance(event, harness.Done):
            return Answer(
                item.id,
                event.answer,
                refused(route, event.answer),
                None,
                event.model_calls,
                event.input_tokens,
                event.output_tokens,
                event.duration_ms,
            )
        if isinstance(event, harness.Error):
            if event.kind == "model_unavailable":
                raise RunError(f"{event.message}. Start the model server and run again")
            return Answer(item.id, "", None, event.kind, 0, 0, 0, 0)
    raise RunError(f"{item.id}: the harness ended without an answer")


def memory_gb() -> dict[str, float]:
    # Wired memory (where llama.cpp keeps the model on a Mac) and used swap of the whole
    # computer, other programs included. Measured only on macOS
    if platform.system() != "Darwin":
        return {}
    pages = subprocess.run(["vm_stat"], capture_output=True, text=True, check=False).stdout
    page_size = re.search(r"page size of (\d+) bytes", pages)
    wired = re.search(r"Pages wired down:\s+(\d+)", pages)
    swap = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=False
    ).stdout
    swap_used = re.search(r"used = ([\d.]+)M", swap)
    if not (page_size and wired and swap_used):
        return {}
    return {
        "wired_memory_peak_gb": int(wired.group(1)) * int(page_size.group(1)) / 2**30,
        "swap_peak_gb": float(swap_used.group(1)) / 1024,
    }


class MemoryPeak(threading.Thread):
    # Reads the memory once per second and keeps the highest values
    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.peak = memory_gb()
        self.stopped = threading.Event()

    def run(self) -> None:
        while not self.stopped.wait(1.0):
            for key, value in memory_gb().items():
                self.peak[key] = max(self.peak.get(key, 0.0), value)

    def stop(self) -> dict[str, float]:
        self.stopped.set()
        self.join()
        return self.peak


# Scoring the saved answers


def tat_misread(text: str) -> bool:
    # True when the text holds a number that the TAT-DQA rules read only in part: they accept
    # every word that float() reads as a number but then take only its first plain digits, so
    # 984_000 or 984e3 would count as 984. Words are checked as the rules clean them
    for word in text.split():
        no_signs = "".join(char for char in word if char not in m.TAT_NOT_IN_NUMBER)
        no_punctuation = "".join(char for char in word if char not in string.punctuation)
        for kept in (no_signs, no_punctuation):
            if not any(char.isdigit() for char in kept) or PLAIN_NUMBER.fullmatch(kept):
                continue
            try:
                float(kept)
            except ValueError:
                continue
            return True
    return False


def tat_answer(text: str) -> tuple[str, str]:
    # The answer and its scale. A text answer has no scale of its own, so a scale word or %
    # at the end of a number becomes its scale: 1.05 percent and 1.05% then score the same
    found = TAT_WRITTEN_SCALE.match(text.strip())
    if found is None or not m.tat_is_number(found.group(1)):
        return text, ""
    word = found.group(2).lower()
    return found.group(1), "percent" if word in ("%", "percent", "per cent") else word


def score_answer(item: Item, answer: Answer) -> Score:
    # Each dataset is scored with the rules of its official scorer (eval_metrics.py). A refusal
    # is scored as the dataset's own text for "no answer". A failed answer scores 0
    text = NO_ANSWER.get(item.dataset, "") if answer.refused else answer.answer
    rule = m.ANSWER_RULES.get(item.dataset, m.SQUAD)
    scores: dict[str, float] = {}
    if item.dataset == "tatdqa":
        answer_type, scale = str(item.meta["answer_type"]), str(item.meta["scale"])
        prediction, prediction_scale = tat_answer(text)
        em, f1 = m.tat_scores(prediction, prediction_scale, item.answers[0], answer_type, scale)
        # A number the rules would misread scores 0
        scores = (
            {"exact_match": 0.0, "f1": 0.0} if tat_misread(text) else {"exact_match": em, "f1": f1}
        )
    elif item.dataset == "longdocurl":
        # The official LongDocURL scoring first shortens the answer with a model. This score
        # leaves that out
        answer_format = str(item.meta["answer_format"])
        scores = {"score": m.longdoc_score(item.answers[0], text, answer_format)}
    elif item.answers and (item.answerable or not rule.answerable_only):
        references = [str(reference) for reference in item.answers]
        scores = {
            "exact_match": m.exact_match(text, references, rule),
            "f1": m.word_f1(text, references, rule),
        }
    if answer.error:
        return Score(item.id, dict.fromkeys(scores, 0.0) | {"correct": 0.0}, None)
    main = scores.get("exact_match", scores.get("score"))
    if main is None and item.answerable:
        raise RunError(f"{item.id} has no reference answer")
    if main is None and answer.refused is None:
        # Only a refusal can be right here, so without a refusal signal it is not judged
        return Score(item.id, scores, None)
    correct = bool(answer.refused) if main is None else main == 1.0
    # Without a refusal signal an answer such as "I don't know" cannot be told from a made-up
    # one, so a wrong answer to an unanswerable question then gets no label. The routes do not
    # search yet, so every other wrong answer is an answer without search
    unknown = answer.refused is None and not item.answerable
    label = (
        None if correct or unknown else m.error_label(item.answerable, bool(answer.refused), False)
    )
    return Score(item.id, scores | {"correct": float(correct)}, label)


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def run_metrics(
    items: list[Item],
    answers: list[Answer],
    scores: list[Score],
    memory: Mapping[str, float],
    route: str,
) -> dict[str, float]:
    found: dict[str, float] = {
        "questions": len(items),
        "failed_answers": sum(answer.error is not None for answer in answers),
        # Questions without a right or wrong: see score_answer
        "not_judged": sum("correct" not in score.scores for score in scores),
    }
    for key in SCORE_KEYS:
        values = [score.scores[key] for score in scores if key in score.scores]
        if values:
            found[key] = mean(values)
    # Refusal scores only for a route that reports its refusals. A failed answer has no
    # refusal flag, so the scores count finished answers only
    if route in REFUSAL_TEXTS:
        finished_flags = [
            (answer.refused, not item.answerable)
            for item, answer in zip(items, answers, strict=True)
            if answer.error is None
        ]
        if any(flag is None for flag, _ in finished_flags):
            raise RunError(f"a finished answer of the route {route} has no refusal flag")
        # What the refusal scores counted: the questions without an answer that finished and
        # those that failed and are left out. Always shown, even when every answer failed
        found["refusal_unanswerable_completed"] = sum(
            unanswerable for _, unanswerable in finished_flags
        )
        found["refusal_unanswerable_failed"] = sum(
            not item.answerable and answer.error is not None
            for item, answer in zip(items, answers, strict=True)
        )
        # A QASPER question can have an answer and also "Unanswerable" among its
        # references. A refusal there scores right as in the official scorer but counts as
        # a wrong refusal in refusal precision. Counted, so both can be read together
        found["refusal_scored_right_on_answerable"] = sum(
            bool(answer.refused) and item.answerable and score.scores.get("correct") == 1.0
            for item, answer, score in zip(items, answers, scores, strict=True)
        )
        # A score with nothing to count is left out, for example recall when no question
        # without an answer finished
        if finished_flags:
            refusal = m.refusal_scores(
                [bool(flag) for flag, _ in finished_flags],
                [unanswerable for _, unanswerable in finished_flags],
            )
            for key, value in asdict(refusal).items():
                if value is not None:
                    found[f"refusal_{key}"] = value
    for label, count in Counter(score.label for score in scores if score.label).items():
        found[f"label.{label.replace(' ', '_').replace('-', '_')}"] = count
    # Cost and time per answer count only finished answers. A failed one has no totals
    finished = [answer for answer in answers if answer.error is None]
    if finished:
        seconds = sorted(answer.duration_ms / 1000 for answer in finished)
        found["seconds_per_answer"] = mean(seconds)
        # The nearest-rank 95th percentile
        found["seconds_p95"] = seconds[max(0, -(-95 * len(seconds) // 100) - 1)]
        found["model_calls_per_answer"] = mean([answer.model_calls for answer in finished])
        found["input_tokens_per_answer"] = mean([answer.input_tokens for answer in finished])
        found["output_tokens_per_answer"] = mean([answer.output_tokens for answer in finished])
    found.update(memory)
    return found


def score_run(folder: Path, sets_dir: Path, manifest: Path) -> tuple[list[Score], dict[str, float]]:
    # The scores of a finished run, from its saved answers only
    setup = read_json(folder / "run.json")
    items, version = load_items(setup["dataset"], setup["split"], sets_dir, manifest)
    if version != setup["version"]:
        raise RunError(f"the {setup['dataset']} {setup['split']} set changed after this run")
    items = items[: setup["limit"]] if setup["limit"] else items
    answers = {answer.id: answer for answer in read_answers(folder)}
    missing = [item.id for item in items if item.id not in answers]
    if missing or len(answers) != len(items):
        raise RunError(f"{folder.name} has {len(answers)} answers for {len(items)} questions")
    ordered = [answers[item.id] for item in items]
    scores = [score_answer(item, answer) for item, answer in zip(items, ordered, strict=True)]
    return scores, run_metrics(items, ordered, scores, setup.get("memory", {}), setup["route"])


def save_scores(folder: Path, scores: list[Score], metrics: dict[str, float]) -> None:
    write_atomic(folder / "scores.jsonl", "".join(line(asdict(score)) for score in scores))
    write_json(folder / "metrics.json", metrics)


# The three commands


def run(
    dataset: str,
    split: str,
    route: str | None,
    limit: int | None,
    name: str | None,
    publish: bool,
    sets_dir: Path,
    manifest: Path,
    runs_dir: Path,
) -> Path:
    if name is not None:
        check_name(name)
    items, version = load_items(dataset, split, sets_dir, manifest)
    items = items[:limit] if limit else items
    check_items(items)
    if route is None:
        routes = {item.route for item in items}
        if len(routes) != 1:
            raise RunError(f"{dataset} has questions for several routes: choose one with --route")
        route = routes.pop()
    if route not in ROUTES:
        raise RunError(f"route {route} does not exist yet. Routes: {', '.join(ROUTES)}")
    if publish and dataset in eval_sets.LOCAL_SETS:
        raise RunError(f"{dataset} stays on this computer, so its runs are never published")
    if publish and limit:
        # The score gate reads a published run as a score of the whole set
        raise RunError("a run with --limit covers only part of the set, so it is never published")
    settings = get_settings()
    if not tracing.setup(settings) or not tracing.server_reachable():
        raise RunError("a run needs the mac or gpu profile and its MLflow (make mlflow on the Mac)")
    started = datetime.now(UTC)
    name = check_name(name or f"{dataset}-{split}-{route}-{started:%Y%m%d-%H%M%S}")
    folder = runs_dir / name
    setup: dict[str, Any] = {
        "dataset": dataset,
        "split": split,
        "version": version,
        "route": route,
        "limit": limit,
        "profile": settings.profile,
        "pipeline_version": tracing.pipeline_version(tracing.pipeline_parts(settings.profile)),
    }
    if (folder / "run.json").is_file():
        saved = read_json(folder / "run.json")
        changed = sorted(key for key, value in setup.items() if saved.get(key) != value)
        if changed:
            raise RunError(f"{name} was started with other {', '.join(changed)}")
        setup = saved
        # A stop just after the logging can leave the MLflow run without its ID in run.json.
        # The run's own key finds it, never an older run with the same name
        if "mlflow_run_id" not in setup:
            logged = mlflow.search_runs(
                [tracing.experiment_id(route)],
                f"params.`eval.key` = '{setup['key']}' and attributes.status = 'FINISHED'",
                output_format="list",
            )
            if logged:
                setup["mlflow_run_id"] = logged[0].info.run_id
                write_json(folder / "run.json", setup)
        if "mlflow_run_id" in setup:
            raise RunError(f"{name} is finished and logged. Score it again with: rescore {name}")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        setup["started"] = started.isoformat(timespec="seconds")
        # A key of this evaluation only, logged with its MLflow run
        setup["key"] = uuid.uuid4().hex
        write_json(folder / "run.json", setup)
    done = {answer.id for answer in read_answers(folder)}
    print(f"{name}: {len(done)} of {len(items)} questions answered before", flush=True)
    memory = MemoryPeak()
    memory.start()
    try:
        with (folder / "answers.jsonl").open("a", encoding="utf-8") as out:
            for number, item in enumerate(items, start=1):
                if item.id in done:
                    continue
                answer = ask(item, route)
                # Written and flushed to the disk at once, so a stop loses at most this answer
                out.write(line(asdict(answer)))
                out.flush()
                os.fsync(out.fileno())
                status = answer.error or f"{answer.duration_ms / 1000:.1f} s"
                print(f"{number}/{len(items)} {item.id}: {status}", flush=True)
    finally:
        # The peak of a continued run is the highest of all its parts
        peak = memory.stop()
        saved_peak = setup.get("memory", {})
        setup["memory"] = {key: max(value, saved_peak.get(key, 0.0)) for key, value in peak.items()}
        write_json(folder / "run.json", setup)
    scores, metrics = score_run(folder, sets_dir, manifest)
    save_scores(folder, scores, metrics)
    with tracing.run(route, run_name=name, datasets={dataset: version}, publish=publish) as run_id:
        mlflow.log_params(
            {
                "eval.name": name,
                "eval.key": setup["key"],
                "eval.split": split,
                "eval.limit": limit or "all",
            }
        )
        tracing.log_results(
            metrics,
            [folder / "run.json", folder / "answers.jsonl", folder / "scores.jsonl"],
        )
    # Marks the run as finished, so it is never logged twice
    setup["mlflow_run_id"] = run_id
    write_json(folder / "run.json", setup)
    print(json.dumps(metrics, indent=2, sort_keys=True))
    return folder


def rescore(folder: Path, sets_dir: Path, manifest: Path) -> bool:
    # True when the saved answers give exactly the saved scores and metrics again
    saved_scores, saved_metrics = read_scores(folder), read_json(folder / "metrics.json")
    scores, metrics = score_run(folder, sets_dir, manifest)
    # Through JSON, so the comparison sees exactly what was saved
    new_metrics = json.loads(json.dumps(metrics))
    differ = [
        score.id
        for score, saved in zip(scores, saved_scores, strict=False)
        if json.loads(json.dumps(asdict(score))) != asdict(saved)
    ]
    if len(scores) != len(saved_scores):
        differ.append(f"{len(saved_scores)} saved scores, {len(scores)} now")
    keys = sorted(key for key in new_metrics.keys() | saved_metrics.keys())
    changed = [key for key in keys if new_metrics.get(key) != saved_metrics.get(key)]
    for key in changed:
        print(f"DIFFERENT metric {key}: saved {saved_metrics.get(key)}, now {new_metrics.get(key)}")
    for item_id in differ[:10]:
        print(f"DIFFERENT score {item_id}")
    if differ or changed:
        print(f"RESULT: DIFFERENT ({len(differ)} scores, {len(changed)} metrics)")
        return False
    print(f"RESULT: IDENTICAL ({len(scores)} scores, {len(keys)} metrics)")
    return True


def compare(first: Path, second: Path) -> dict[str, Any]:
    # The second run minus the first on the same questions, with a paired bootstrap
    setups = [read_json(folder / "run.json") for folder in (first, second)]
    for key in ("dataset", "split", "version"):
        if setups[0][key] != setups[1][key]:
            raise RunError(f"the runs differ in {key}: {setups[0][key]} and {setups[1][key]}")
    scores = [{score.id: score for score in read_scores(folder)} for folder in (first, second)]
    if scores[0].keys() != scores[1].keys():
        raise RunError("the runs did not answer the same questions")
    ids = sorted(scores[0])
    found: dict[str, Any] = {"questions": len(ids)}
    for key in SCORE_KEYS:
        pairs = [
            (scores[0][i].scores[key], scores[1][i].scores[key])
            for i in ids
            if key in scores[0][i].scores and key in scores[1][i].scores
        ]
        if not pairs:
            continue
        a, b = [pair[0] for pair in pairs], [pair[1] for pair in pairs]
        interval = m.paired_bootstrap(a, b)
        found[key] = {
            "first": mean(a),
            "second": mean(b),
            "difference": interval.value,
            "low": interval.low,
            "high": interval.high,
            "questions": len(pairs),
        }
    # Changed answers count only questions that both runs answered. A failed answer has no text
    answers = [{answer.id: answer for answer in read_answers(folder)} for folder in (first, second)]
    both = [i for i in ids if answers[0][i].error is None and answers[1][i].error is None]
    changed = sum(answers[0][i].answer != answers[1][i].answer for i in both)
    found["failed_pairs"] = len(ids) - len(both)
    found["changed_answers"] = changed
    found["changed_share"] = changed / len(both) if both else None
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluation runs")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run", help="ask a test set's questions, score and log them")
    start.add_argument("dataset")
    start.add_argument("split", choices=["dev", "regression", "test"])
    start.add_argument("--route", help="the route to run (default: the route of the set)")
    start.add_argument("--limit", type=int, help="only the first questions of the set")
    start.add_argument("--name", help="the run's folder name. An existing run continues")
    start.add_argument("--publish", action="store_true", help="show the scores on the dashboard")
    again = commands.add_parser("rescore", help="score a run's saved answers again and compare")
    again.add_argument("name")
    pair = commands.add_parser("compare", help="compare two runs on the same questions")
    pair.add_argument("first")
    pair.add_argument("second")
    args = parser.parse_args(argv)
    data_dir = get_settings().data_dir
    sets_dir, runs_dir = data_dir / "testsets", data_dir / "eval-runs"
    try:
        if args.command == "run":
            if args.limit is not None and args.limit < 1:
                raise RunError("--limit must be at least 1")
            run(
                args.dataset,
                args.split,
                args.route,
                args.limit,
                args.name,
                args.publish,
                sets_dir,
                eval_sets.MANIFEST_FILE,
                runs_dir,
            )
            return 0
        if args.command == "rescore":
            folder = run_folder(runs_dir, args.name)
            return 0 if rescore(folder, sets_dir, eval_sets.MANIFEST_FILE) else 1
        first, second = run_folder(runs_dir, args.first), run_folder(runs_dir, args.second)
        print(json.dumps(compare(first, second), indent=2))
        return 0
    except RunError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped. The same command with the same --name continues a run", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
