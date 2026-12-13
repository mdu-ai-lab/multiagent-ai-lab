# Unit tests for ops/import_runs.py. A run is recorded and exported as a bundle with
# ops/gpu_smoke.py in one temporary MLflow database and imported into a second one.

import importlib.util
import json

import mlflow
import pytest
from mlflow.tracking import MlflowClient

from mrag import tracing
from mrag.config import PROJECT_ROOT, Settings


def load(name):
    # ops/ is a tools folder, not a package, so the scripts are loaded from their file paths
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "ops" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gpu_smoke = load("gpu_smoke")
import_runs = load("import_runs")


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    # A finished run on "Kaggle", exported as a bundle with one result file
    monkeypatch.chdir(tmp_path)
    tracing.setup(Settings(profile="gpu", mlflow_tracking_uri=f"sqlite:///{tmp_path}/gpu.db"))
    answers = tmp_path / "answers.jsonl"
    answers.write_text('{"question": "q", "correct": true}\n')
    try:
        with tracing.run(gpu_smoke.ROUTE, run_name="kaggle-llamacpp-9b-16bit") as run_id:
            mlflow.log_params({"candidate": "kaggle-llamacpp-9b-16bit", "gpu.count": "2"})
            tracing.log_results({"correct": 5.0, "gpu_hours": 0.25}, files=[answers])
        folder = gpu_smoke.export_bundle(run_id, tmp_path / "inbox" / "bundles")
    finally:
        tracing.setup(Settings(profile="ci"))
    return run_id, folder


@pytest.fixture
def mac(tmp_path, monkeypatch):
    # The Mac's MLflow, a second database. MLflow keeps run files in mlruns of the working
    # folder, so it works in the test's own folder
    monkeypatch.chdir(tmp_path)
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path}/mac.db")
    return MlflowClient()


def test_a_bundle_becomes_the_same_run_on_the_mac(bundle, mac, tmp_path):
    source_id, folder = bundle
    created, skipped = import_runs.import_all(mac, tmp_path / "inbox")
    assert skipped == 0
    [run_id] = created
    run = mac.get_run(run_id)
    original = json.loads((folder / "bundle.json").read_text())
    assert run.info.run_name == "kaggle-llamacpp-9b-16bit"
    assert run.info.status == "FINISHED"
    assert run.info.start_time == original["start_time"]
    assert run.data.metrics == {"correct": 5.0, "gpu_hours": 0.25}
    assert run.data.params == original["params"]
    assert run.data.params["profile"] == "gpu"
    assert run.data.tags[import_runs.SOURCE_TAG] == source_id
    assert run.data.tags["mrag.pipeline_version"] == original["tags"]["mrag.pipeline_version"]
    assert [item.path for item in mac.list_artifacts(run_id)] == ["answers.jsonl"]


def test_a_second_import_adds_nothing(bundle, mac, tmp_path):
    import_runs.import_all(mac, tmp_path / "inbox")
    created, skipped = import_runs.import_all(mac, tmp_path / "inbox")
    assert created == []
    assert skipped == 1
    assert len(mac.search_runs([mac.get_experiment_by_name(gpu_smoke.ROUTE).experiment_id])) == 1


def test_an_import_cut_off_midway_is_done_again(bundle, mac, tmp_path, monkeypatch):
    # The first import stops after the run and its numbers exist but before its files
    def cut_off(*args, **kwargs):
        raise ConnectionError("MLflow server stopped")

    monkeypatch.setattr(mac, "log_artifacts", cut_off)
    with pytest.raises(ConnectionError):
        import_runs.import_all(mac, tmp_path / "inbox")
    monkeypatch.undo()
    created, skipped = import_runs.import_all(mac, tmp_path / "inbox")
    assert (len(created), skipped) == (1, 0)
    experiment_id = mac.get_experiment_by_name(gpu_smoke.ROUTE).experiment_id
    [run] = mac.search_runs([experiment_id])
    assert run.info.run_id == created[0]
    assert run.info.status == "FINISHED"
    assert [item.path for item in mac.list_artifacts(run.info.run_id)] == ["answers.jsonl"]


def test_a_file_that_is_not_a_bundle_is_refused(tmp_path, mac):
    folder = tmp_path / "inbox" / "other"
    folder.mkdir(parents=True)
    (folder / "bundle.json").write_text(json.dumps({"format": "something else"}))
    with pytest.raises(import_runs.BundleError, match="not a result bundle"):
        import_runs.import_all(mac, tmp_path / "inbox")


def test_both_tools_use_the_same_bundle_format():
    assert gpu_smoke.BUNDLE_FORMAT == import_runs.BUNDLE_FORMAT


def evaluation(tmp_path, key, number, pipeline=None, answer="Paris"):
    # An evaluation run on "Kaggle" with its key and result files, exported as a bundle
    files = tmp_path / f"run{number}"
    files.mkdir()
    (files / "answers.jsonl").write_text(f'{{"answer": "{answer}"}}\n')
    (files / "scores.jsonl").write_text(f'{{"correct": {answer == "Paris"}}}\n'.lower())
    tracing.setup(Settings(profile="gpu", mlflow_tracking_uri=f"sqlite:///{tmp_path}/gpu.db"))
    try:
        with tracing.run("no_documents", run_name="baseline-mkqa-test") as run_id:
            mlflow.log_params({"eval.key": key, "eval.name": "baseline-mkqa-test"})
            result_files = [files / "answers.jsonl", files / "scores.jsonl"]
            tracing.log_results({"correct": float(answer == "Paris")}, result_files)
            if pipeline:
                mlflow.set_tag("mrag.pipeline_version", pipeline)
        return gpu_smoke.export_bundle(run_id, tmp_path / "inbox" / str(number))
    finally:
        tracing.setup(Settings(profile="ci"))


def test_the_same_evaluation_logged_again_is_imported_once(tmp_path, mac, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # The saved answers were logged again in a later session: a new run ID, the same key
    evaluation(tmp_path, "key-a", 1)
    evaluation(tmp_path, "key-a", 2)
    created, skipped = import_runs.import_all(mac, tmp_path / "inbox")
    assert (len(created), skipped) == (1, 1)
    experiment_id = mac.get_experiment_by_name("no_documents").experiment_id
    assert len(mac.search_runs([experiment_id])) == 1


def test_a_second_evaluation_of_the_same_code_is_refused(tmp_path, mac, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Two sessions continued from the same earlier output: two keys, one name and code
    evaluation(tmp_path, "key-a", 1)
    evaluation(tmp_path, "key-b", 2)
    with pytest.raises(import_runs.BundleError, match="second evaluation baseline-mkqa-test"):
        import_runs.import_all(mac, tmp_path / "inbox")
    # The same name with other code is a new evaluation
    evaluation(tmp_path, "key-c", 3, pipeline="p-other")
    (tmp_path / "inbox" / "2").rename(tmp_path / "set-aside")
    created, skipped = import_runs.import_all(mac, tmp_path / "inbox")
    assert (len(created), skipped) == (1, 1)


def test_the_same_key_with_other_answers_is_refused(tmp_path, mac, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Two sessions continued the same stopped run: one key, other answers
    evaluation(tmp_path, "key-a", 1)
    evaluation(tmp_path, "key-a", 2, answer="Lyon")
    with pytest.raises(import_runs.BundleError, match="key of run .* but other answers"):
        import_runs.import_all(mac, tmp_path / "inbox")
    experiment_id = mac.get_experiment_by_name("no_documents").experiment_id
    assert len(mac.search_runs([experiment_id])) == 1
