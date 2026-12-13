# Unit tests for ops/gpu_judge.py and the way back of its bundles to the Mac. They need no GPU
# and no model: the GPU, the downloads and the server are replaced, mrag.judge runs for real
# with a fake judge model and MLflow writes to temporary databases.

import csv
import hashlib
import importlib.util
import json
import re
import shutil
import sys
from dataclasses import asdict

import mlflow
import pytest
import yaml
from mlflow.tracking import MlflowClient

from mrag import judge, prompts, tracing
from mrag.config import PROJECT_ROOT, Settings
from mrag.eval_run import Answer, Score
from mrag.eval_sets import Item, Source, line
from mrag.llm_client import ChatResult, Usage

sys.path.insert(0, str(PROJECT_ROOT / "ops"))


def load(name):
    # ops/ is a tools folder, not a package, so the scripts are loaded from their file paths
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "ops" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gpu_judge = load("gpu_judge")
import_runs = load("import_runs")

GPUS = {"gpu.count": "2", "gpu.names": "T4; T4", "gpu.driver": "580.82.07", "gpu.cuda": "13.0"}
EVAL_RUN = "baseline-qasper-regression"


class FakeJudge:
    # A fixed valid reply: with faithfulness when the request has sources
    def __init__(self):
        self.calls = 0

    def chat(self, messages, role="main", **options):
        self.calls += 1
        with_sources = "<sources>" in messages[-1]["content"]
        reply = {"reason": "r", "correctness": 8} | ({"faithfulness": 9} if with_sources else {})
        return ChatResult(json.dumps(reply), "", Usage(500, 20), "stop")


def item(number, answers=("graph networks",), evidence=("First passage.", "Second passage.")):
    return Item(
        id=f"qasper:{number}",
        dataset="qasper",
        split="dev",
        language="en",
        route="chat",
        task="document_qa",
        group=str(number),
        question=f"Question {number}?",
        source=Source(path="qasper/dev.json", locator=str(number)),
        answers=list(answers),
        evidence=list(evidence),
    )


ITEMS = [item(1), item(2, answers=["Unanswerable"], evidence=[]), item(3), item(4)]
TEXTS = {"qasper:1": "graph networks", "qasper:2": "NO ANSWER", "qasper:3": "a CNN"}


def write_inputs(folder):
    # What the private Kaggle dataset holds: the public set file under another name and the
    # Mac's finished evaluation run in a folder of its own name. Returns the manifest
    sets = folder / "sets"
    sets.mkdir(parents=True)
    set_file = sets / "qasper-regression.jsonl"
    set_file.write_text("".join(line(entry) + "\n" for entry in ITEMS), encoding="utf-8")
    digest = hashlib.sha256(set_file.read_bytes()).hexdigest()
    manifest = folder.parent / "testsets.json"
    manifest.write_text(json.dumps({"sets": {"qasper": {"regression": {"sha256": digest}}}}))
    run = folder / "runs" / EVAL_RUN
    run.mkdir(parents=True)
    setup = {
        "dataset": "qasper",
        "split": "regression",
        "version": digest[:12],
        "key": "eval-key-1",
        "limit": None,
        "mlflow_run_id": "logged-on-the-mac",
    }
    (run / "run.json").write_text(json.dumps(setup))
    answers = [
        Answer(entry.id, TEXTS.get(entry.id, ""), TEXTS.get(entry.id) == "NO ANSWER",
               None if entry.id in TEXTS else "time_limit", 1, 50, 5, 1000)
        for entry in ITEMS
    ]  # fmt: skip
    (run / "answers.jsonl").write_text("".join(json.dumps(asdict(a)) + "\n" for a in answers))
    scores = [Score(entry.id, {"correct": 1.0}, None) for entry in ITEMS]
    (run / "scores.jsonl").write_text("".join(json.dumps(asdict(s)) + "\n" for s in scores))
    (run / "metrics.json").write_text("{}")
    return manifest


@pytest.fixture
def job(tmp_path, monkeypatch):
    # The whole job with the GPU, the downloads and the server replaced. Each judge run is
    # mrag.judge itself with a fake judge model, in the gpu profile of the work folder
    manifest = write_inputs(tmp_path / "input")
    monkeypatch.setattr(gpu_judge.eval_sets, "MANIFEST_FILE", manifest)
    smoke = gpu_judge.gpu_smoke
    state = {"started": [], "judged": [], "manifest": manifest, "client": FakeJudge()}
    monkeypatch.setattr(smoke, "gpu_info", lambda: GPUS)
    monkeypatch.setattr(smoke, "check_disk", lambda downloads, folder: 1)
    monkeypatch.setattr(smoke, "prepare_model", lambda candidate, work: work / "model.gguf")
    monkeypatch.setattr(
        smoke, "prepare_llama_cpp", lambda servers, work: (work / "llama-server", [work / "lib"])
    )
    monkeypatch.setattr(smoke, "wait_until_ready", lambda url, server, timeout, log: 1.0)
    monkeypatch.setattr(smoke, "stop_server", lambda server: None)
    monkeypatch.setattr(gpu_judge, "gpu_memory_used", lambda: "9000 MiB; 9100 MiB")

    def start_server(command, env, log):
        state["started"].append((command, env["LD_LIBRARY_PATH"]))
        log.write_text("server ready\n")

    def run_judge(spec, limit, env, work, log):
        eval_run, variant, name = spec
        settings = Settings(profile="gpu", mlflow_tracking_uri=env["MRAG_MLFLOW_TRACKING_URI"])
        monkeypatch.setattr(judge, "get_settings", lambda: settings)
        monkeypatch.setattr(judge, "get_client", lambda: state["client"])
        prompts.load.cache_clear()
        data = work / "data"
        state["judged"].append((name, env["MRAG_MODEL_SERVER_URL"]))
        judge.run(
            eval_run, name, variant, limit, data / "eval-runs", data / "judge-runs",
            data / "testsets", manifest, gpu_judge.PURPOSE,
        )  # fmt: skip

    monkeypatch.setattr(smoke, "start_server", start_server)
    monkeypatch.setattr(gpu_judge, "run_judge", run_judge)
    monkeypatch.chdir(tmp_path)

    def main(*runs, work="work", out="out", extra=()):
        argv = ["gpu_judge.py", "--inputs", str(tmp_path / "input")]
        argv += ["--work-dir", str(tmp_path / work), "--out-dir", str(tmp_path / out)]
        for spec in runs:
            argv += ["--run", spec]
        monkeypatch.setattr(sys, "argv", argv + list(extra))
        return gpu_judge.main()

    state["main"] = main
    yield state
    prompts.load.cache_clear()
    tracing.setup(Settings(profile="ci"))


def mac_side(tmp_path):
    # The Mac's data folder with the same evaluation run and set file. Also the Mac's MLflow
    data = tmp_path / "mac" / "data"
    shutil.copytree(tmp_path / "input" / "runs" / EVAL_RUN, data / "eval-runs" / EVAL_RUN)
    target = data / "testsets" / "qasper" / "regression.jsonl"
    target.parent.mkdir(parents=True)
    shutil.copyfile(tmp_path / "input" / "sets" / "qasper-regression.jsonl", target)
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path}/mac.db")
    return data, MlflowClient()


def test_the_pilot_comes_back_to_the_mac_and_feeds_the_sheet(job, tmp_path):
    plain = f"{EVAL_RUN}:plain:kaggle-plain-a"
    again = f"{EVAL_RUN}:plain:kaggle-plain-b"
    assert job["main"](plain, again, extra=["--limit", "4"]) == 0
    # One server for both judge runs: the judge of the gpu profile with the judge's context
    ((command, libraries),) = job["started"]
    name = gpu_judge.load_models()["gpu"].models["judge"].name
    assert command[command.index("--alias") + 1] == name
    assert command[command.index("--ctx-size") + 1] == str(gpu_judge.JUDGE_CONTEXT)
    assert libraries.startswith(str(tmp_path / "work" / "lib"))
    assert [judged for judged, _ in job["judged"]] == ["kaggle-plain-a", "kaggle-plain-b"]
    bundles = sorted((tmp_path / "out" / "bundles").iterdir())
    assert len(bundles) == 2
    data = json.loads((bundles[0] / "bundle.json").read_text())
    assert data["experiment"] == "judge" and data["params"]["judge.purpose"] == "calibration"
    assert data["params"]["profile"] == "gpu"
    assert data["params"]["gpu.memory_used_after_load"] == "9000 MiB; 9100 MiB"
    assert data["params"]["server"] == "llama_cpp"
    assert sorted(path.name for path in (bundles[0] / "files").iterdir()) == [
        "judgments.jsonl",
        "run.json",
    ]

    # On the Mac: a judge run of the same answers is already in MLflow (like Mac run 1). It
    # shares the evaluation key, which must not stop the import
    mac_data, client = mac_side(tmp_path)
    with mlflow.start_run(experiment_id=client.create_experiment("judge")):
        mlflow.log_params({"eval.key": "eval-key-1", "judge.key": "a-mac-run"})
    judge_dir = mac_data / "judge-runs"
    created, skipped = import_runs.import_all(client, tmp_path / "out" / "bundles", judge_dir)
    assert (len(created), skipped) == (2, 0)
    assert sorted(path.name for path in judge_dir.iterdir()) == ["kaggle-plain-a", "kaggle-plain-b"]
    local = json.loads((judge_dir / "kaggle-plain-a" / "run.json").read_text())
    assert local["mlflow_run_id"] in created and local["profile"] == "gpu"

    # The compare and sheet commands read the imported runs as they read the Mac's own
    found = judge.compare(judge_dir / "kaggle-plain-a", judge_dir / "kaggle-plain-b")
    assert found["answers"] == 4 and found["compared"] == 2
    assert found["correctness"]["identical"] == 1.0
    sheet = judge.sheet(
        ["kaggle-plain-a"], 2, "check", judge_dir, mac_data / "eval-runs", mac_data / "testsets",
        job["manifest"], tmp_path / "sheets",
    )  # fmt: skip
    with sheet.open(encoding="utf-8", newline="") as source:
        assert {row["id"] for row in csv.DictReader(source)} == {"qasper:1", "qasper:3"}

    # A second import adds nothing and keeps the folders
    created, skipped = import_runs.import_all(client, tmp_path / "out" / "bundles", judge_dir)
    assert (created, skipped) == ([], 2)


def test_a_missing_judge_run_folder_is_written_again(job, tmp_path):
    assert job["main"](f"{EVAL_RUN}:plain:kaggle-plain-a", extra=["--limit", "4"]) == 0
    mac_data, client = mac_side(tmp_path)
    judge_dir = mac_data / "judge-runs"
    import_runs.import_all(client, tmp_path / "out" / "bundles", judge_dir)
    first = json.loads((judge_dir / "kaggle-plain-a" / "run.json").read_text())
    shutil.rmtree(judge_dir / "kaggle-plain-a")
    created, skipped = import_runs.import_all(client, tmp_path / "out" / "bundles", judge_dir)
    assert (created, skipped) == ([], 1)
    again = json.loads((judge_dir / "kaggle-plain-a" / "run.json").read_text())
    assert again == first


def test_a_folder_of_another_judge_run_with_the_same_name_stops_the_import(job, tmp_path):
    assert job["main"](f"{EVAL_RUN}:plain:kaggle-plain-a", extra=["--limit", "4"]) == 0
    mac_data, client = mac_side(tmp_path)
    taken = mac_data / "judge-runs" / "kaggle-plain-a"
    taken.mkdir(parents=True)
    (taken / "run.json").write_text(json.dumps({"key": "another"}))
    with pytest.raises(import_runs.BundleError, match="another judge run with the name"):
        import_runs.import_all(client, tmp_path / "out" / "bundles", mac_data / "judge-runs")
    assert json.loads((taken / "run.json").read_text()) == {"key": "another"}
    # Refused before MLflow: no run was added
    experiment = client.get_experiment_by_name("judge")
    assert experiment is None or client.search_runs([experiment.experiment_id]) == []


def test_a_restored_judge_run_of_other_answers_is_not_taken_as_finished(job, tmp_path):
    spec = f"{EVAL_RUN}:plain:kaggle-plain-a"
    assert job["main"](spec, extra=["--limit", "4"]) == 0
    calls = job["client"].calls
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    # A new baseline with the same folder name and other answers replaces the input
    answers = tmp_path / "input" / "runs" / EVAL_RUN / "answers.jsonl"
    answers.write_text(answers.read_text().replace("a CNN", "an RNN"))
    extra = ["--limit", "4", "--restore", str(earlier)]
    with pytest.raises(gpu_judge.GpuJudgeError, match="another answers_sha256"):
        job["main"](spec, work="w2", out="o2", extra=extra)
    # Nothing judged and no server. The only bundle is the restored one of the old answers
    assert job["client"].calls == calls and len(job["started"]) == 1
    names = sorted(path.name for path in (tmp_path / "o2" / "bundles").iterdir())
    assert names == sorted(path.name for path in (earlier / "bundles").iterdir())


def test_finished_judge_runs_are_not_judged_again(job, tmp_path):
    spec = f"{EVAL_RUN}:plain:kaggle-plain-a"
    assert job["main"](spec, extra=["--limit", "4"]) == 0
    calls = job["client"].calls
    assert job["main"](spec, extra=["--limit", "4"]) == 0
    assert job["client"].calls == calls and len(job["started"]) == 1
    # A new session restores the earlier output: nothing judged, no server, the same bundle
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    assert (
        job["main"](spec, work="w2", out="o2", extra=["--limit", "4", "--restore", str(earlier)])
        == 0
    )
    assert job["client"].calls == calls and len(job["started"]) == 1
    names = sorted(path.name for path in (tmp_path / "o2" / "bundles").iterdir())
    assert names == sorted(path.name for path in (earlier / "bundles").iterdir())


def test_a_saved_judge_run_with_other_settings_stops_before_the_server(job, tmp_path):
    spec = f"{EVAL_RUN}:plain:kaggle-plain-a"
    assert job["main"](spec, extra=["--limit", "4"]) == 0
    with pytest.raises(gpu_judge.GpuJudgeError, match="another limit"):
        job["main"](spec, extra=["--limit", "3"])
    assert len(job["started"]) == 1


# The inputs


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ("baseline:plain", "must be"),
        ("baseline:sideways:j", "must be"),
        ("../x:plain:j", "a run name"),
        ("baseline:plain:a b", "a run name"),
    ],
)
def test_a_run_needs_an_eval_run_a_variant_and_a_name(spec, message):
    with pytest.raises(gpu_judge.GpuJudgeError, match=message):
        gpu_judge.parse_run(spec)
    assert gpu_judge.parse_run("baseline:order:j-1") == ("baseline", "order", "j-1")


def test_an_eval_run_must_be_in_the_inputs_once_with_all_its_files(tmp_path):
    write_inputs(tmp_path / "input")
    work = tmp_path / "work"
    found = gpu_judge.place_eval_runs([EVAL_RUN], tmp_path / "input", work)
    assert found[EVAL_RUN]["dataset"] == "qasper"
    assert (work / "data" / "eval-runs" / EVAL_RUN / "answers.jsonl").is_file()
    shutil.copytree(tmp_path / "input" / "runs", tmp_path / "input" / "copy")
    with pytest.raises(gpu_judge.GpuJudgeError, match="exactly one folder"):
        gpu_judge.place_eval_runs([EVAL_RUN], tmp_path / "input", work)
    shutil.rmtree(tmp_path / "input" / "copy")
    (tmp_path / "input" / "runs" / EVAL_RUN / "scores.jsonl").unlink()
    with pytest.raises(gpu_judge.GpuJudgeError, match="has no scores.jsonl"):
        gpu_judge.place_eval_runs([EVAL_RUN], tmp_path / "input", work)


@pytest.mark.parametrize(
    ("change", "message"),
    [({"split": "test"}, "test split"), ({"mlflow_run_id": None}, "not a finished")],
)
def test_only_finished_calibration_runs_are_judged(tmp_path, change, message):
    write_inputs(tmp_path / "input")
    path = tmp_path / "input" / "runs" / EVAL_RUN / "run.json"
    setup = json.loads(path.read_text()) | change
    path.write_text(json.dumps({key: value for key, value in setup.items() if value is not None}))
    with pytest.raises(gpu_judge.GpuJudgeError, match=message):
        gpu_judge.place_eval_runs([EVAL_RUN], tmp_path / "input", tmp_path / "work")


def test_each_judge_run_runs_mrag_judge_for_calibration():
    command = gpu_judge.judge_command(EVAL_RUN, "order", "kaggle-order", 100)
    assert command[1:4] == ["-m", "mrag.judge", "run"]
    assert command[command.index("--purpose") + 1] == "calibration"
    assert command[command.index("--variant") + 1] == "order"
    assert command[-2:] == ["--limit", "100"]
    assert "--limit" not in gpu_judge.judge_command(EVAL_RUN, "plain", "kaggle-plain", None)


def test_the_judge_context_is_the_one_of_the_mac_judge():
    swap = yaml.safe_load((PROJECT_ROOT / "configs" / "llama-swap.yaml").read_text())
    mac_judge = gpu_judge.load_models()["mac"].models["judge"].name
    sizes = re.findall(r"--ctx-size (\d+)", swap["models"][mac_judge]["cmd"])
    assert sizes == [str(gpu_judge.JUDGE_CONTEXT)]


def test_the_gpu_judge_is_a_gemma_candidate_on_llama_cpp():
    name = gpu_judge.load_models()["gpu"].models["judge"].name
    candidate, _ = gpu_judge.gpu_smoke.load_candidate(name)
    assert candidate["server"] == "llama_cpp" and candidate["platform"] == "kaggle"
    assert candidate["source"].startswith("google/gemma-4-")
