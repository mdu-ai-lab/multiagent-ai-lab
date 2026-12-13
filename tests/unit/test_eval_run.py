# Unit tests for eval_run.py with a fake model client and a temporary MLflow database: no
# model server and no MLflow server

import json
from dataclasses import asdict

import mlflow
import pytest

from mrag import eval_run, prompts, service, tracing
from mrag.config import PROJECT_ROOT, Settings
from mrag.eval_data import sha256_of
from mrag.eval_run import Answer, RunError, Score
from mrag.eval_sets import Item, Source, line
from mrag.harness import loop
from mrag.llm_client import ModelServerError, ModelUnavailableError


class FakeClient:
    # Answers each question with a fixed text and records every prompt it gets. Questions in
    # fail end with a model error
    def __init__(self, answers=None, down_after=None, fail=()):
        self.answers, self.down_after, self.fail = answers or {}, down_after, fail
        self.calls = []

    def chat_stream(self, messages, role="main", *, max_tokens=1024, timeout=None, **options):
        self.calls.append(messages)
        if self.down_after is not None and len(self.calls) > self.down_after:
            raise ModelUnavailableError("model server down")
        if messages[-1]["content"] in self.fail:
            raise ModelServerError("out of memory")
        with tracing.model_call(role, "fake", {"messages": messages}) as call:
            text = self.answers.get(messages[-1]["content"], "Stockholm")
            yield text
            call.output, call.input_tokens, call.output_tokens = text, 20, 3


def item(number, answers=("Stockholm",), answerable=True, **fields):
    values = {
        "id": f"mkqa:{number}",
        "dataset": "mkqa",
        "split": "dev",
        "language": "sv",
        "route": "chat",
        "task": "closed_book",
        "group": str(number),
        "question": f"Fråga {number}?",
        "source": Source(path="mkqa/mkqa.jsonl.gz", locator=str(number)),
        "answers": list(answers),
        "answerable": answerable,
    }
    return Item(**(values | fields))


ITEMS = [
    item(1, answers=["Hemlig referens ett"]),
    item(2, answers=["Stockholm", "Sthlm"]),
    item(3, answers=[""], answerable=False),
    item(4, answers=["Göteborg"]),
]


def write_set(folder, items, dataset="mkqa"):
    # The set file and the manifest that pins it
    path = folder / "testsets" / dataset / "dev.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line(entry) + "\n" for entry in items), encoding="utf-8")
    manifest = folder / "testsets.json"
    entry = {"items": len(items), "sha256": sha256_of(path), "unanswerable": 0}
    manifest.write_text(json.dumps({"sets": {dataset: {"dev": entry}}}), encoding="utf-8")
    return manifest


@pytest.fixture
def lab(tmp_path, monkeypatch):
    # A test set, a mac profile with its MLflow in a temporary database and a fake model
    settings = Settings(profile="mac", mlflow_tracking_uri=f"sqlite:///{tmp_path}/mlflow.db")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(eval_run, "get_settings", lambda: settings)
    monkeypatch.setattr(loop, "get_settings", lambda: settings)
    monkeypatch.setattr(eval_run, "memory_gb", lambda: {"wired_memory_peak_gb": 5.0})
    prompts.load.cache_clear()
    client = FakeClient({"Fråga 2?": "Sthlm", "Fråga 3?": "Uppsala"})
    monkeypatch.setattr(loop, "get_client", lambda: client)
    manifest = write_set(tmp_path, ITEMS)
    yield tmp_path, manifest, client
    prompts.load.cache_clear()
    tracing.setup(Settings(profile="ci"))


def start(lab, name="first", limit=None, publish=False, dataset="mkqa", route=None):
    folder, manifest, _ = lab
    return eval_run.run(
        dataset,
        "dev",
        route,
        limit,
        name,
        publish,
        folder / "testsets",
        manifest,
        folder / "eval-runs",
    )


def saved(folder, name):
    return [json.loads(row) for row in (folder / name).read_text().splitlines()]


def test_the_route_gets_only_the_question_never_the_answers(lab):
    folder = start(lab)
    client = lab[2]
    assert [call[-1] for call in client.calls] == [
        {"role": "user", "content": f"Fråga {number}?"} for number in (1, 2, 3, 4)
    ]
    prompts_text = json.dumps(client.calls, ensure_ascii=False)
    assert "Hemlig referens" not in prompts_text and "Göteborg" not in prompts_text
    assert [row["answer"] for row in saved(folder, "answers.jsonl")] == [
        "Stockholm",
        "Sthlm",
        "Uppsala",
        "Stockholm",
    ]


def test_the_baseline_route_gets_its_prompt_and_reports_its_refusals(lab, monkeypatch):
    client = FakeClient({"Fråga 2?": "Sthlm", "Fråga 3?": "NO ANSWER"})
    monkeypatch.setattr(loop, "get_client", lambda: client)
    folder = start(lab, route="no_documents")
    system = (PROJECT_ROOT / "configs" / "prompts" / "no_documents_system.txt").read_text()
    assert [call[0] for call in client.calls] == [{"role": "system", "content": system}] * 4
    assert [call[1:] for call in client.calls] == [
        [{"role": "user", "content": f"Fråga {number}?"}] for number in (1, 2, 3, 4)
    ]
    assert [row["refused"] for row in saved(folder, "answers.jsonl")] == [False, False, True, False]
    scores = saved(folder, "scores.jsonl")
    assert [row["scores"]["correct"] for row in scores] == [0.0, 1.0, 1.0, 0.0]
    assert [row["label"] for row in scores] == [
        "wrong answer without search",
        None,
        None,
        "wrong answer without search",
    ]
    metrics = json.loads((folder / "metrics.json").read_text())
    assert (metrics["refusal_precision"], metrics["refusal_recall"]) == (1.0, 1.0)
    assert json.loads((folder / "run.json").read_text())["route"] == "no_documents"


def test_the_chat_page_cannot_reach_the_baseline_route():
    assert "no_documents" not in service.ROUTES
    assert eval_run.ROUTES == service.ROUTES | {"no_documents": eval_run.no_documents_route}


@pytest.mark.parametrize(
    ("text", "flag"),
    [
        ("NO ANSWER", True),
        ("No answer.", True),
        ("  no answer \n", True),
        ("No answer is known", False),
        ("NO ANSWER. Paris", False),
        ("Jag vet inte", False),
        ("", False),
    ],
)
def test_only_the_exact_refusal_text_is_a_refusal(text, flag):
    assert eval_run.refused("no_documents", text) is flag
    # A route without a refusal text reports nothing
    assert eval_run.refused("chat", text) is None


def test_a_failed_answer_is_left_out_of_the_refusal_scores():
    items = [item(1, ["Paris"]), item(2, [""], False), item(3, [""], False)]
    answers = [
        Answer(items[0].id, "Paris", False, None, 1, 10, 2, 100),
        Answer(items[1].id, "NO ANSWER", True, None, 1, 10, 2, 100),
        Answer(items[2].id, "", None, "time_limit", 0, 0, 0, 0),
    ]
    scores = [eval_run.score_answer(i, a) for i, a in zip(items, answers, strict=True)]
    metrics = eval_run.run_metrics(items, answers, scores, {}, "no_documents")
    assert (metrics["refusal_precision"], metrics["refusal_recall"]) == (1.0, 1.0)
    # The recall counted one finished question without an answer. The failed one is shown
    assert (metrics["refusal_unanswerable_completed"], metrics["refusal_unanswerable_failed"]) == (
        1,
        1,
    )
    assert metrics["failed_answers"] == 1


def test_the_refusal_counts_are_shown_when_no_question_without_an_answer_finished():
    items = [item(1, ["Paris"]), item(2, [""], False)]
    timed_out = Answer(items[1].id, "", None, "time_limit", 0, 0, 0, 0)
    cases = [
        # The only question without an answer timed out and the other one was answered: no
        # refusal and nothing for recall, so no refusal score
        ([Answer(items[0].id, "Paris", False, None, 1, 10, 2, 100), timed_out], 1, {}),
        # The other one was refused: precision is 0, recall still has nothing to count
        (
            [Answer(items[0].id, "NO ANSWER", True, None, 1, 10, 2, 100), timed_out],
            1,
            {"refusal_precision": 0.0},
        ),
        # Every answer failed: no refusal score at all
        ([Answer(items[0].id, "", None, "time_limit", 0, 0, 0, 0), timed_out], 2, {}),
    ]
    for answers, failed, refusal in cases:
        scores = [eval_run.score_answer(i, a) for i, a in zip(items, answers, strict=True)]
        metrics = eval_run.run_metrics(items, answers, scores, {}, "no_documents")
        assert metrics["failed_answers"] == failed
        assert metrics["refusal_unanswerable_completed"] == 0
        assert metrics["refusal_unanswerable_failed"] == 1
        keys = {"refusal_precision", "refusal_recall", "refusal_f1"}
        assert {key: value for key, value in metrics.items() if key in keys} == refusal


def test_a_finished_answer_of_the_baseline_route_needs_a_refusal_flag():
    items = [item(1, ["Paris"])]
    answers = [Answer(items[0].id, "Paris", None, None, 1, 10, 2, 100)]
    scores = [eval_run.score_answer(i, a) for i, a in zip(items, answers, strict=True)]
    with pytest.raises(eval_run.RunError, match="no refusal flag"):
        eval_run.run_metrics(items, answers, scores, {}, "no_documents")


def test_a_refusal_that_matches_a_qasper_reference_is_counted_both_ways():
    # An answerable QASPER question whose references also hold "Unanswerable"
    mixed = item(1, ["yes", "Unanswerable"], dataset="qasper", task="qa")
    other = item(2, ["Unanswerable"], False, dataset="qasper", task="qa")
    # A plain wrong refusal: an answerable question without "Unanswerable" in its references
    plain = item(3, ["yes"], dataset="qasper", task="qa")
    entries = [mixed, other, plain]
    answers = [Answer(i.id, "NO ANSWER", True, None, 1, 10, 2, 100) for i in entries]
    scores = [eval_run.score_answer(i, a) for i, a in zip(entries, answers, strict=True)]
    # Right as in the official scorer, so it gets no label. The plain one is a wrong refusal
    assert (scores[0].scores["correct"], scores[0].label) == (1.0, None)
    assert (scores[2].scores["correct"], scores[2].label) == (0.0, "wrong refusal")
    metrics = eval_run.run_metrics(entries, answers, scores, {}, "no_documents")
    # Refusal precision counts both answerable ones as wrong refusals: 1 of 3 refusals was on
    # a question without an answer
    assert (metrics["refusal_precision"], metrics["refusal_recall"]) == (1 / 3, 1.0)
    assert metrics["refusal_scored_right_on_answerable"] == 1


def test_every_answer_and_score_is_saved_and_logged_to_mlflow(lab):
    folder = start(lab)
    scores = saved(folder, "scores.jsonl")
    assert [row["scores"]["correct"] for row in scores] == [0.0, 1.0, 0.0, 0.0]
    # Question 3 has no answer. The chat route reports no refusals, so its wrong answer there
    # (Uppsala) gets no label: it cannot be told from an "I don't know"
    assert [row["label"] for row in scores] == [
        "wrong answer without search",
        None,
        None,
        "wrong answer without search",
    ]
    metrics = json.loads((folder / "metrics.json").read_text())
    assert metrics["questions"] == 4 and metrics["correct"] == 0.25
    assert (metrics["exact_match"], metrics["not_judged"]) == (0.25, 0)
    assert (metrics["input_tokens_per_answer"], metrics["model_calls_per_answer"]) == (20, 1)
    assert metrics["wired_memory_peak_gb"] == 5.0
    assert "label.answer_instead_of_refusal" not in metrics
    assert not any(key.startswith("refusal_") for key in metrics)
    [found] = mlflow.search_runs(search_all_experiments=True, output_format="list")
    assert json.loads((folder / "run.json").read_text())["mlflow_run_id"] == found.info.run_id
    version = sha256_of(lab[0] / "testsets" / "mkqa" / "dev.jsonl")[:12]
    assert found.data.params["dataset.mkqa"] == version
    assert found.data.params["eval.split"] == "dev"
    assert found.data.tags[tracing.PUBLISH_TAG] == "false"
    assert found.data.metrics["exact_match"] == 0.25


def test_a_stopped_run_continues_where_it_stopped(lab, monkeypatch):
    tmp_path, _, _ = lab
    failing = FakeClient(down_after=2)
    monkeypatch.setattr(loop, "get_client", lambda: failing)
    with pytest.raises(RunError, match="Start the model server"):
        start(lab)
    folder = tmp_path / "eval-runs" / "first"
    assert len(saved(folder, "answers.jsonl")) == 2
    assert not (folder / "scores.jsonl").exists()
    client = FakeClient()
    monkeypatch.setattr(loop, "get_client", lambda: client)
    start(lab)
    # Only the two questions without an answer are asked again
    assert [call[-1]["content"] for call in client.calls] == ["Fråga 3?", "Fråga 4?"]
    assert [row["id"] for row in saved(folder, "answers.jsonl")] == [i.id for i in ITEMS]


def test_a_cut_off_last_line_is_asked_again(lab):
    folder = start(lab)
    text = (folder / "answers.jsonl").read_text()
    (folder / "answers.jsonl").write_text(text[:-10])
    assert [answer.id for answer in eval_run.read_answers(folder)] == ["mkqa:1", "mkqa:2", "mkqa:3"]


def test_a_letter_cut_in_half_is_asked_again(lab):
    folder = start(lab)
    first = (folder / "answers.jsonl").read_bytes().split(b"\n")[0]
    cut = json.dumps({"id": "mkqa:9", "answer": "Västerås"}, ensure_ascii=False).encode()
    # The last line stops inside the two bytes of ä
    (folder / "answers.jsonl").write_bytes(first + b"\n" + cut[: cut.index("ä".encode()) + 1])
    assert [answer.id for answer in eval_run.read_answers(folder)] == ["mkqa:1"]


def test_a_finished_run_is_never_logged_twice(lab):
    folder = start(lab)
    with pytest.raises(RunError, match="is finished and logged"):
        start(lab)
    # Also when a stop came after the logging but before run.json got the MLflow run ID
    setup = json.loads((folder / "run.json").read_text())
    run_id = setup.pop("mlflow_run_id")
    (folder / "run.json").write_text(json.dumps(setup))
    with pytest.raises(RunError, match="is finished and logged"):
        start(lab)
    assert json.loads((folder / "run.json").read_text())["mlflow_run_id"] == run_id
    assert len(mlflow.search_runs(search_all_experiments=True, output_format="list")) == 1


def test_an_answer_with_another_line_break_is_read_back_whole(lab):
    folder = lab[0] / "eval-runs" / "x"
    folder.mkdir(parents=True)
    saved = Answer("mkqa:1", "Stock\u2028holm", None, None, 1, 10, 2, 100)
    (folder / "answers.jsonl").write_text(eval_run.line(asdict(saved)), encoding="utf-8")
    assert eval_run.read_answers(folder) == [saved]


@pytest.mark.parametrize("name", ["..", ".", "../x", ".hidden", "a/b", ""])
def test_a_run_name_outside_the_run_folder_stops(lab, monkeypatch, capsys, name):
    with pytest.raises(RunError, match="a run name starts with a letter or digit"):
        start(lab, name=name or "-")
    settings = Settings(profile="mac", data_dir=lab[0])
    monkeypatch.setattr(eval_run, "get_settings", lambda: settings)
    assert eval_run.main(["rescore", name or "-"]) == 1
    assert eval_run.main(["compare", "first", name or "-"]) == 1
    assert "a run name starts with a letter or digit" in capsys.readouterr().err


def test_an_older_run_with_the_same_name_is_never_taken_for_this_one(lab, monkeypatch):
    tmp_path, _, _ = lab
    old = start(lab)
    old_id = json.loads((old / "run.json").read_text())["mlflow_run_id"]
    old.rename(tmp_path / "kept-elsewhere")
    failing = FakeClient(down_after=1)
    monkeypatch.setattr(loop, "get_client", lambda: failing)
    with pytest.raises(RunError, match="Start the model server"):
        start(lab)
    monkeypatch.setattr(loop, "get_client", lambda: FakeClient())
    folder = start(lab)
    assert json.loads((folder / "run.json").read_text())["mlflow_run_id"] != old_id
    assert len(mlflow.search_runs(search_all_experiments=True, output_format="list")) == 2


def test_a_stop_while_writing_leaves_the_saved_file_whole(tmp_path, monkeypatch):
    path = tmp_path / "run.json"
    eval_run.write_json(path, {"limit": 1})

    def stop(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(eval_run.os, "replace", stop)
    with pytest.raises(KeyboardInterrupt):
        eval_run.write_json(path, {"limit": 2})
    assert eval_run.read_json(path) == {"limit": 1}


def test_a_run_continues_only_with_the_same_setup(lab):
    start(lab, limit=2)
    with pytest.raises(RunError, match="other limit"):
        start(lab, limit=3)


def test_scoring_the_saved_answers_again_gives_identical_numbers(lab, capsys):
    tmp_path, manifest, _ = lab
    folder = start(lab)
    assert eval_run.rescore(folder, tmp_path / "testsets", manifest)
    assert "RESULT: IDENTICAL (4 scores" in capsys.readouterr().out
    metrics = json.loads((folder / "metrics.json").read_text())
    (folder / "metrics.json").write_text(json.dumps(metrics | {"f1": 0.9}))
    assert not eval_run.rescore(folder, tmp_path / "testsets", manifest)
    assert "DIFFERENT metric f1" in capsys.readouterr().out


def test_a_changed_test_set_stops_the_scoring(lab):
    tmp_path, manifest, _ = lab
    folder = start(lab)
    path = tmp_path / "testsets" / "mkqa" / "dev.jsonl"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(RunError, match="differs from testsets.json"):
        eval_run.rescore(folder, tmp_path / "testsets", manifest)


def test_a_new_version_of_the_test_set_stops_the_scoring(lab):
    # The set and its manifest both changed: the saved answers belong to the old version
    tmp_path, manifest, _ = lab
    folder = start(lab)
    write_set(tmp_path, [*ITEMS, item(5)])
    with pytest.raises(RunError, match="set changed after this run"):
        eval_run.rescore(folder, tmp_path / "testsets", manifest)


def test_compare_gives_the_paired_difference_and_the_changed_answers(lab, monkeypatch):
    first = start(lab, name="first")
    other = FakeClient({"Fråga 4?": "Göteborg"})
    monkeypatch.setattr(loop, "get_client", lambda: other)
    second = start(lab, name="second")
    found = eval_run.compare(first, second)
    # Three answers changed: question 2 stays right, 3 stays wrong and 4 becomes right
    assert (found["changed_answers"], found["changed_share"]) == (3, 0.75)
    assert found["correct"]["first"] == 0.25 and found["correct"]["second"] == 0.5
    assert found["correct"]["difference"] == 0.25
    assert found["correct"]["low"] <= 0.25 <= found["correct"]["high"]


def test_a_failed_answer_is_not_a_changed_answer(lab, monkeypatch):
    first = start(lab, name="first")
    failing = FakeClient({"Fråga 2?": "Sthlm", "Fråga 3?": "Uppsala"}, fail=("Fråga 1?",))
    monkeypatch.setattr(loop, "get_client", lambda: failing)
    second = start(lab, name="second")
    found = eval_run.compare(first, second)
    assert (found["failed_pairs"], found["changed_answers"], found["changed_share"]) == (1, 0, 0)


def test_runs_on_different_questions_are_not_compared(lab):
    first = start(lab, name="first")
    second = start(lab, name="second", limit=2)
    with pytest.raises(RunError, match="did not answer the same questions"):
        eval_run.compare(first, second)


def test_a_run_that_does_not_exist_gives_a_clear_message(lab, monkeypatch, capsys):
    tmp_path, _, _ = lab
    settings = Settings(profile="mac", data_dir=tmp_path)
    monkeypatch.setattr(eval_run, "get_settings", lambda: settings)
    assert eval_run.main(["compare", "first", "missing"]) == 1
    assert "there is no run named first" in capsys.readouterr().err


def test_a_local_set_is_never_published(lab):
    tmp_path, _, _ = lab
    fresh = [item(1, dataset="fresh", id="fresh:1", task="document_qa", route="qa")]
    manifest = write_set(tmp_path, fresh, dataset="fresh")
    with pytest.raises(RunError, match="never published"):
        eval_run.run(
            "fresh", "dev", "chat", None, "x", True, tmp_path / "testsets", manifest, tmp_path
        )


def test_a_run_of_part_of_a_set_is_never_published(lab):
    # The score gate would read it as a score of the whole set
    with pytest.raises(RunError, match="covers only part of the set"):
        start(lab, limit=1, publish=True)


def test_a_task_without_a_scorer_stops_before_any_question(lab):
    tmp_path, _, client = lab
    choice = [item(1, task="multiple_choice", answers=[], choices=["a", "b"], correct=0)]
    manifest = write_set(tmp_path, choice)
    with pytest.raises(RunError, match="multiple_choice, which has no scorer yet"):
        eval_run.run(
            "mkqa", "dev", None, None, "x", False, tmp_path / "testsets", manifest, tmp_path
        )
    assert client.calls == []


def test_a_route_that_does_not_exist_stops(lab):
    tmp_path, manifest, _ = lab
    with pytest.raises(RunError, match="route qa does not exist yet"):
        eval_run.run(
            "mkqa", "dev", "qa", None, "x", False, tmp_path / "testsets", manifest, tmp_path
        )


def answer(text="", refused=None, error=None):
    # refused None: the route reports no refusals, like every route so far
    return Answer("x", text, refused, error, 1, 10, 2, 100)


def tat(answer, answer_type, scale):
    return item(1, [answer], dataset="tatdqa", meta={"answer_type": answer_type, "scale": scale})


RIGHT, WRONG = {"exact_match": 1.0, "f1": 1.0, "correct": 1.0}, {"exact_match": 0.0, "f1": 0.0}


@pytest.mark.parametrize(
    ("entry", "given", "scores", "label"),
    [
        # MKQA: an empty answer to an unanswerable question is right, as in mkqa_eval.py
        (item(1, [""], False), answer(""), RIGHT, None),
        # Any text there scores 0 as in mkqa_eval.py. Without a refusal signal it gets no label
        (item(1, [""], False), answer("Jag vet inte"), WRONG | {"correct": 0.0}, None),
        (
            item(1, [""], False),
            answer("Paris", False),
            WRONG | {"correct": 0.0},
            "answer instead of refusal",
        ),
        # A route that reports refusals: a hedge in other words is not the refusal text, so it
        # is an answer instead of a refusal, never a made-up claim
        (
            item(1, [""], False),
            answer("Jag vet inte", False),
            WRONG | {"correct": 0.0},
            "answer instead of refusal",
        ),
        (item(1, [""], False), answer("x", True), RIGHT, None),
        (item(1, ["Paris"]), answer("x", True), WRONG | {"correct": 0.0}, "wrong refusal"),
        (
            item(1, ["Paris"]),
            answer("Rom"),
            WRONG | {"correct": 0.0},
            "wrong answer without search",
        ),
        # A failed answer scores 0 and gets no error label
        (item(1, ["Paris"]), answer("Paris", error="time_limit"), WRONG | {"correct": 0.0}, None),
        # QASPER: a refusal is scored as Unanswerable
        (item(1, ["Unanswerable"], False, dataset="qasper"), answer("x", True), RIGHT, None),
        # MuSiQue: an unanswerable question has no answer score, only a refusal is right. It is
        # not judged when the route reports no refusals
        (item(1, ["10 June"], False, dataset="musique"), answer("10 June"), {}, None),
        (
            item(1, ["10 June"], False, dataset="musique"),
            answer("10 June", False),
            {"correct": 0.0},
            "answer instead of refusal",
        ),
        (item(1, ["10 June"], False, dataset="musique"), answer("", True), {"correct": 1.0}, None),
        # ScandiQA: no reference for an unanswerable question
        (item(1, [], False, dataset="scandiqa-sv"), answer("Ja"), {}, None),
        # TAT-DQA: a written scale counts as the answer's scale
        (tat(1.5, "arithmetic", "million"), answer("1.5 million"), RIGHT, None),
        (tat(1.05, "arithmetic", "percent"), answer("1.05 percent"), RIGHT, None),
        (tat(1.05, "arithmetic", "percent"), answer("1.05 per cent."), RIGHT, None),
        (tat(1.05, "arithmetic", "percent"), answer("1.05%"), RIGHT, None),
        (tat(["433"], "span", "million"), answer("433 Million"), RIGHT, None),
        # A real dev row: 984e3, 984_000 and 984 in other digits are read by the TAT-DQA
        # rules as 984. Such a number scores 0. The plain 984,000 thousand is the same value
        *[
            (
                tat(["984"], "span", "million"),
                answer(text),
                WRONG | {"correct": 0.0},
                "wrong answer without search",
            )
            for text in ("984e3 million", "984_000 million", "(984_000) million", "９８４ million")
        ],
        (tat(["984"], "span", "million"), answer("984 million"), RIGHT, None),
        (
            tat(["433"], "span", "million"),
            answer("433 thousand"),
            WRONG | {"correct": 0.0},
            "wrong answer without search",
        ),
        (tat(["a percent"], "span", ""), answer("a percent"), RIGHT, None),
        # LongDocURL with the answer's format
        (
            item(1, [12], dataset="longdocurl", meta={"answer_format": "Integer"}),
            answer("12"),
            {"score": 1.0, "correct": 1.0},
            None,
        ),
    ],
)
def test_each_dataset_is_scored_with_its_rules(entry, given, scores, label):
    assert eval_run.score_answer(entry, given) == Score(entry.id, scores, label)


def test_refusal_scores_need_a_route_that_reports_refusals():
    items = [item(1, ["Paris"]), item(2, ["10 June"], False, dataset="musique")]
    answers = [Answer(i.id, "Paris", None, None, 1, 10, 2, 100) for i in items]
    scores = [eval_run.score_answer(i, a) for i, a in zip(items, answers, strict=True)]
    metrics = eval_run.run_metrics(items, answers, scores, {}, "chat")
    assert (metrics["correct"], metrics["not_judged"]) == (1.0, 1)
    assert not any(key.startswith("refusal_") for key in metrics)
    reported = [Answer(i.id, "Paris", False, None, 1, 10, 2, 100) for i in items]
    scores = [eval_run.score_answer(i, a) for i, a in zip(items, reported, strict=True)]
    metrics = eval_run.run_metrics(items, reported, scores, {}, "no_documents")
    assert (metrics["refusal_recall"], metrics["not_judged"]) == (0.0, 0)


def test_the_metrics_count_only_finished_answers_for_cost_and_time():
    items = [item(number) for number in range(1, 21)]
    answers = [
        Answer(i.id, "Stockholm", False, None, 1, 10, 2, 1000 * n) for n, i in enumerate(items, 1)
    ]
    answers[0] = Answer(items[0].id, "", False, "time_limit", 0, 0, 0, 0)
    scores = [eval_run.score_answer(i, a) for i, a in zip(items, answers, strict=True)]
    metrics = eval_run.run_metrics(items, answers, scores, {}, "no_documents")
    assert metrics["failed_answers"] == 1 and metrics["correct"] == 19 / 20
    # Answers 2 to 20 took 2 to 20 seconds: mean 11. The nearest-rank 95th percentile of 19
    # values is the 19th (0.95 * 19 = 18.05, rounded up), so 20
    assert metrics["seconds_per_answer"] == 11.0 and metrics["seconds_p95"] == 20.0
    # No unanswerable question and no refusal: no refusal score is defined. Only the counts
    assert not {"refusal_precision", "refusal_recall", "refusal_f1"} & metrics.keys()
    assert (metrics["refusal_unanswerable_completed"], metrics["refusal_unanswerable_failed"]) == (
        0,
        0,
    )
