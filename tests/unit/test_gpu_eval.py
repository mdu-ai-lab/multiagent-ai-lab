# Unit tests for ops/gpu_eval.py. They need no GPU, no model and no real set: the model server
# and the evaluation runs are replaced, MLflow writes to a temporary database.

import hashlib
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import uuid

import mlflow
import pytest

from mrag import eval_sets, tracing
from mrag.config import PROJECT_ROOT, Settings

# ops/ is a tools folder, not a package, so the script is loaded from its file path. It
# imports gpu_smoke from the same folder
sys.path.insert(0, str(PROJECT_ROOT / "ops"))
spec = importlib.util.spec_from_file_location("gpu_eval", PROJECT_ROOT / "ops" / "gpu_eval.py")
gpu_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu_eval)

GPUS = {"gpu.count": "2", "gpu.names": "T4; T4", "gpu.driver": "580.82.07", "gpu.cuda": "13.0"}
# The machine of an earlier session, with another driver
EARLIER = GPUS | {"gpu.driver": "580.65.06", "server": "vllm", "server.version": "0.33.0"}
TEXTS = {name: f'{{"id": "{name}:1"}}\n'.encode() for name in ("mkqa", "tatdqa")}
# The regression files of the pilot
PILOT = {name: f'{{"id": "{name}:r"}}\n'.encode() for name in ("mkqa", "tatdqa")}


def write_manifest(path, texts=TEXTS):
    def digest(text):
        return {"sha256": hashlib.sha256(text).hexdigest()}

    entries = {
        name: {"test": digest(text), "regression": digest(PILOT.get(name, text))}
        for name, text in texts.items()
    }
    path.write_text(json.dumps({"sets": entries}))
    return path


def test_only_public_sets_with_a_short_answer_can_run():
    manifest = json.loads(eval_sets.MANIFEST_FILE.read_text())["sets"]
    assert set(gpu_eval.SETS) <= set(manifest)
    assert not set(gpu_eval.SETS) & set(eval_sets.LOCAL_SETS)
    assert all("test" in manifest[name] for name in gpu_eval.SETS)


def test_test_files_are_found_by_their_sha256(tmp_path):
    source = tmp_path / "input" / "any-folder"
    source.mkdir(parents=True)
    # Other names than in the project, as an upload may give them
    for number, text in enumerate(TEXTS.values()):
        (source / f"file{number}.jsonl").write_bytes(text)
    manifest = write_manifest(tmp_path / "testsets.json", TEXTS | {"qasper": b"other\n"})
    sets_dir = tmp_path / "testsets"
    gpu_eval.place_set_files(["mkqa", "tatdqa"], "test", tmp_path / "input", sets_dir, manifest)
    assert (sets_dir / "mkqa" / "test.jsonl").read_bytes() == TEXTS["mkqa"]
    assert (sets_dir / "tatdqa" / "test.jsonl").read_bytes() == TEXTS["tatdqa"]
    # A set whose file is missing or changed stops the job before the model server starts
    with pytest.raises(gpu_eval.GpuEvalError, match="SHA-256 of the qasper test set"):
        gpu_eval.place_set_files(["qasper"], "test", tmp_path / "input", sets_dir, manifest)


def test_each_set_runs_the_baseline_in_the_gpu_profile(tmp_path):
    command = gpu_eval.eval_command("musique", None)
    assert command[1:] == [
        "-m", "mrag.eval_run", "run", "musique", "test", "--route", "no_documents",
        "--name", "baseline-musique-test", "--publish",
    ]  # fmt: skip
    # A pilot asks regression questions, never test questions, has its own name and is never
    # published
    pilot = gpu_eval.eval_command("musique", 50)
    assert pilot[3:6] == ["run", "musique", "regression"]
    assert pilot[pilot.index("--name") + 1] == "pilot-musique-regression-50"
    assert pilot[-2:] == ["--limit", "50"] and "--publish" not in pilot
    env = gpu_eval.run_env(tmp_path, "http://127.0.0.1:9/v1")
    assert env["MRAG_PROFILE"] == "gpu"
    assert env["MRAG_DATA_DIR"] == str(tmp_path / "data")
    assert env["MRAG_MLFLOW_TRACKING_URI"] == f"sqlite:///{tmp_path / 'mlflow.db'}"
    assert env["MRAG_MODEL_SERVER_URL"] == "http://127.0.0.1:9/v1"


def test_a_run_shows_some_progress_and_stops_on_a_failure(tmp_path, monkeypatch, capsys):
    script = (
        "import sys\n"
        "for n in range(1, 1201):\n"
        "    print(f'{n}/1200 q{n}: 0.1 s')\n"
        "print('scores')\n"
        "sys.exit(int(sys.argv[1]))\n"
    )
    log = tmp_path / "logs" / "run.log"
    for code in ("0", "3"):
        command = [sys.executable, "-c", script, code]
        monkeypatch.setattr(gpu_eval, "eval_command", lambda dataset, limit, c=command: c)
        if code == "3":
            with pytest.raises(gpu_eval.GpuEvalError, match="exit code 3.*Start the job again"):
                gpu_eval.run_set("mkqa", None, {}, tmp_path, log)
        else:
            gpu_eval.run_set("mkqa", None, {}, tmp_path, log)
        shown = capsys.readouterr().out.splitlines()
        # Every 500th answer and the other lines are shown. The log keeps every line
        assert shown == ["500/1200 q500: 0.1 s", "1000/1200 q1000: 0.1 s", "scores"]
    assert len(log.read_text().splitlines()) == 2 * 1201


def test_the_saved_answers_go_to_the_output_and_the_test_files_do_not(tmp_path):
    work, out = tmp_path / "work", tmp_path / "out"
    gpu_eval.link_runs(work, out)
    gpu_eval.link_runs(work, out)
    (work / "data" / "eval-runs" / "run-a").mkdir()
    assert (out / "eval-runs" / "run-a").is_dir()
    # A real folder in place of the link is refused, so answers never stay behind
    other = tmp_path / "other"
    (other / "data" / "eval-runs").mkdir(parents=True)
    with pytest.raises(gpu_eval.GpuEvalError, match="not a link"):
        gpu_eval.link_runs(other, out)


def test_a_saved_run_must_match_the_test_file_code_and_settings(tmp_path):
    manifest = write_manifest(tmp_path / "testsets.json")
    expected = gpu_eval.expected_setup("mkqa", None, manifest)
    assert expected["version"] == hashlib.sha256(TEXTS["mkqa"]).hexdigest()[:12]
    # The same value mrag.eval_run writes into run.json in the gpu profile
    current = tracing.pipeline_version(tracing.pipeline_parts("gpu"))
    assert expected["pipeline_version"] == current
    work = tmp_path / "work"
    folder = work / "data" / "eval-runs" / "baseline-mkqa-test"
    folder.mkdir(parents=True)
    assert gpu_eval.saved_run(work, "baseline-mkqa-test", expected) is None
    (folder / "run.json").write_text(json.dumps(expected | {"mlflow_run_id": "abc"}))
    assert gpu_eval.saved_run(work, "baseline-mkqa-test", expected)["mlflow_run_id"] == "abc"
    for key, value in [("version", "000000000000"), ("pipeline_version", "p-old"), ("limit", 50)]:
        (folder / "run.json").write_text(json.dumps(expected | {key: value}))
        with pytest.raises(gpu_eval.GpuEvalError, match=f"another {key}"):
            gpu_eval.saved_run(work, "baseline-mkqa-test", expected)


def finish(work, dataset, manifest, limit=None, answers=1):
    # Stands in for an evaluation run: saves answers, logs a run with its result files to
    # MLflow and writes its run.json. Like mrag.eval_run, a continued run keeps its key
    tracing.setup(Settings(profile="gpu", mlflow_tracking_uri=f"sqlite:///{work / 'mlflow.db'}"))
    name = gpu_eval.run_name(dataset, limit)
    folder = work / "data" / "eval-runs" / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "run.json"
    key = json.loads(path.read_text())["key"] if path.is_file() else uuid.uuid4().hex
    with (folder / "answers.jsonl").open("a") as file:
        file.write('{"answer": "NO ANSWER"}\n' * answers)
    (folder / "scores.jsonl").write_text('{"correct": 0.5}\n')
    setup = gpu_eval.expected_setup(dataset, limit, manifest) | {"key": key}
    path.write_text(json.dumps(setup))
    with tracing.run("no_documents", run_name=name, publish=limit is None) as run_id:
        mlflow.log_params(
            {"eval.split": gpu_eval.split_of(limit), "eval.key": key, "eval.name": name}
        )
        files = [path, folder / "answers.jsonl", folder / "scores.jsonl"]
        tracing.log_results({"correct": 0.5}, files)
    path.write_text(json.dumps(setup | {"mlflow_run_id": run_id}))


@pytest.fixture
def job(tmp_path, monkeypatch):
    # The whole job with the GPU, the downloads, the server and the runs replaced
    (tmp_path / "input").mkdir()
    for name, text in TEXTS.items():
        (tmp_path / "input" / f"{name}.jsonl").write_bytes(text)
        (tmp_path / "input" / f"{name}-regression.jsonl").write_bytes(PILOT[name])
    manifest = write_manifest(tmp_path / "testsets.json")
    monkeypatch.setattr(gpu_eval.eval_sets, "MANIFEST_FILE", manifest)
    smoke = gpu_eval.gpu_smoke
    monkeypatch.setattr(smoke, "gpu_info", lambda: state["gpus"])
    monkeypatch.setattr(smoke, "check_disk", lambda downloads, folder: 1)
    monkeypatch.setattr(smoke, "find_vllm", lambda name, servers: (tmp_path / "vllm", "0.33.0"))
    monkeypatch.setattr(smoke, "prepare_model", lambda candidate, work: work / "model")
    monkeypatch.setattr(smoke, "wait_until_ready", lambda url, server, timeout, log: 1.0)
    monkeypatch.setattr(smoke, "stop_server", lambda server: None)
    state = {"started": 0, "asked": [], "logged_again": [], "manifest": manifest, "gpus": GPUS}

    def start_server(command, env, log):
        # Like the real one, it opens the server log
        state["started"] += 1
        log.write_text("server ready\n")

    def run_set(dataset, limit, env, work, log):
        # A run whose answers were all saved before only scores and logs them
        path = work / "data" / "eval-runs" / gpu_eval.run_name(dataset, limit) / "run.json"
        if path.is_file():
            # Like mrag.eval_run, a run with an MLflow ID is never logged twice
            if "mlflow_run_id" in json.loads(path.read_text()):
                raise gpu_eval.GpuEvalError(f"{dataset} is finished and logged")
            state["logged_again"].append(dataset)
            finish(work, dataset, manifest, limit, answers=0)
        else:
            state["asked"].append((dataset, limit, env["MRAG_PROFILE"]))
            finish(work, dataset, manifest, limit)

    monkeypatch.setattr(smoke, "start_server", start_server)
    monkeypatch.setattr(gpu_eval, "run_set", run_set)
    monkeypatch.chdir(tmp_path)

    def main(*extra, work="work", out="out"):
        folders = ["--work-dir", str(tmp_path / work), "--out-dir", str(tmp_path / out)]
        argv = ["gpu_eval.py", "--sets", "mkqa", "tatdqa", "--set-files", str(tmp_path / "input")]
        monkeypatch.setattr(sys, "argv", argv + folders + list(extra))
        return gpu_eval.main()

    state["main"] = main
    yield state
    tracing.setup(Settings(profile="ci"))


def test_finished_sets_are_bundled_and_the_server_starts_only_for_open_sets(job, tmp_path):
    work, out = tmp_path / "work", tmp_path / "out"
    gpu_eval.link_runs(work, out)
    # tatdqa was finished by an earlier start on another machine, so only mkqa is asked
    gpu_eval.note_machine(work, "baseline-tatdqa-test", EARLIER)
    finish(work, "tatdqa", job["manifest"])
    assert job["main"]() == 0
    assert job["asked"] == [("mkqa", None, "gpu")] and job["started"] == 1
    # Everything is finished: no server start and no new bundle
    assert job["main"]() == 0
    assert job["asked"] == [("mkqa", None, "gpu")] and job["started"] == 1
    bundles = sorted((out / "bundles").iterdir())
    assert [b.name.split("_")[1] for b in bundles] == ["baseline-mkqa-test", "baseline-tatdqa-test"]
    for bundle in bundles:
        data = json.loads((bundle / "bundle.json").read_text())
        assert data["status"] == "FINISHED"
        assert data["params"]["profile"] == "gpu"
        assert data["params"]["server.version"] == "0.33.0"
        assert data["params"]["gpu.names"] == "T4; T4"
        assert data["tags"]["mrag.publish"] == "true"
    # Each run names the machine that answered it
    drivers = [json.loads((b / "bundle.json").read_text())["params"]["gpu.driver"] for b in bundles]
    assert drivers == ["580.82.07", "580.65.06"]
    # The output keeps the saved answers, the bundles and the logs, never the set files
    assert sorted(path.name for path in out.iterdir()) == ["bundles", "eval-runs", "logs"]
    assert (work / "data" / "testsets" / "mkqa" / "test.jsonl").read_bytes() == TEXTS["mkqa"]


def test_a_new_session_restores_the_answers_and_the_bundles(job, tmp_path):
    assert job["main"]() == 0
    assert job["started"] == 1
    # A new session: an empty work and output folder, the earlier output given as --restore
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    assert job["main"]("--restore", str(earlier), work="work2", out="out2") == 0
    # Both sets were finished and bundled before: nothing asked, no server, same bundles
    assert job["started"] == 1 and len(job["asked"]) == 2
    names = sorted(path.name for path in (tmp_path / "out2" / "bundles").iterdir())
    assert names == sorted(path.name for path in (earlier / "bundles").iterdir())


def test_a_saved_run_of_another_commit_stops_the_job_before_the_server(job, tmp_path):
    out = tmp_path / "out"
    folder = out / "eval-runs" / "baseline-mkqa-test"
    folder.mkdir(parents=True)
    setup = gpu_eval.expected_setup("mkqa", None, job["manifest"])
    (folder / "run.json").write_text(json.dumps(setup | {"pipeline_version": "p-other"}))
    with pytest.raises(gpu_eval.GpuEvalError, match="another pipeline_version"):
        job["main"]()
    assert job["started"] == 0 and job["asked"] == []


def test_a_pilot_is_kept_apart_from_the_full_runs(job, tmp_path):
    assert job["main"]("--limit", "50") == 0
    assert job["asked"] == [("mkqa", 50, "gpu"), ("tatdqa", 50, "gpu")]
    for bundle in (tmp_path / "out" / "bundles").iterdir():
        data = json.loads((bundle / "bundle.json").read_text())
        assert data["run_name"].startswith("pilot-") and data["tags"]["mrag.publish"] == "false"
    assert (tmp_path / "work" / "data" / "testsets" / "mkqa" / "regression.jsonl").is_file()
    assert not (tmp_path / "work" / "data" / "testsets" / "mkqa" / "test.jsonl").exists()
    # The full runs that follow are new runs, not the pilot continued
    assert job["main"]() == 0
    assert job["asked"][2:] == [("mkqa", None, "gpu"), ("tatdqa", None, "gpu")]


def test_the_fresh_set_cannot_be_chosen(tmp_path):
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "ops" / "gpu_eval.py"), "--sets", "fresh",
         "--set-files", str(tmp_path), "--work-dir", str(tmp_path), "--out-dir", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    # The fresh set is not a choice: it never leaves the Mac
    assert result.returncode == 2
    assert "invalid choice: 'fresh'" in result.stderr


def test_a_stop_during_the_export_leaves_no_bundle_that_counts_as_finished(job, tmp_path):
    assert job["main"]() == 0
    bundle = min((tmp_path / "out" / "bundles").iterdir())
    # As after a stop while the files were copied: export_bundle writes bundle.json last
    (bundle / "bundle.json").unlink()
    # The same session: the run is in its MLflow database, so the bundle is written again
    assert job["main"]() == 0
    assert job["started"] == 1 and len(job["asked"]) == 2
    assert json.loads((bundle / "bundle.json").read_text())["status"] == "FINISHED"
    # A half-written bundle.json, one that is not a bundle, one of another run and a bundle
    # without its result files count as missing too
    original = (bundle / "bundle.json").read_text()
    for broken in ['{"format": ', "{}", original.replace(bundle.name.rsplit("_", 1)[1], "x")]:
        (bundle / "bundle.json").write_text(broken)
        assert job["main"]() == 0
        assert (bundle / "bundle.json").read_text() == original
    (bundle / "files" / "scores.jsonl").unlink()
    assert job["main"]() == 0
    assert (bundle / "files" / "scores.jsonl").is_file()
    assert job["started"] == 1 and len(job["asked"]) == 2


def test_a_new_session_logs_a_finished_run_again_when_its_bundle_is_missing(job, tmp_path):
    assert job["main"]() == 0
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    lost = min((earlier / "bundles").iterdir())
    lost_id = lost.name.rsplit("_", 1)[1]
    (lost / "bundle.json").unlink()
    # A new session has no MLflow database of the earlier one. It runs on another machine
    job["gpus"] = GPUS | {"gpu.driver": "590.00.01"}
    assert job["main"]("--restore", str(earlier), work="work2", out="out2") == 0
    # The saved answers are scored and logged again: no question asked, no server started
    assert job["started"] == 1 and len(job["asked"]) == 2
    assert job["logged_again"] == ["mkqa"]
    bundles = sorted((tmp_path / "out2" / "bundles").iterdir())
    assert len(bundles) == 2 and not any(b.name.endswith(lost_id) for b in bundles)
    for bundle in bundles:
        data = json.loads((bundle / "bundle.json").read_text())
        assert data["status"] == "FINISHED"
        # The machine that answered, not the one that logged the answers again
        assert data["params"]["gpu.driver"] == "580.82.07"
    # The same evaluation as before: the importer knows it by its key
    keys = [json.loads((b / "bundle.json").read_text())["params"]["eval.key"] for b in bundles]
    lost_key = json.loads((earlier / "eval-runs" / "baseline-mkqa-test" / "run.json").read_text())
    assert lost_key["key"] in keys


def test_a_run_answered_on_several_machines_names_each_one(tmp_path):
    work, name = tmp_path / "work", "baseline-mkqa-test"
    answers = work / "data" / "eval-runs" / name / "answers.jsonl"
    with pytest.raises(gpu_eval.GpuEvalError, match="names no machine"):
        gpu_eval.machine_of(work, name)
    machine = GPUS | {"server": "vllm", "server.version": "0.33.0"}
    # The first session saved 2 answers, the second none, the third 1
    gpu_eval.note_machine(work, name, EARLIER)
    answers.write_text("a\nb\n")
    gpu_eval.note_machine(work, name, machine | {"gpu.names": "P100"})
    gpu_eval.note_machine(work, name, machine)
    answers.write_text("a\nb\nc\n")
    found = gpu_eval.machine_of(work, name)
    assert found["gpu.driver"] == "580.65.06 | 580.82.07"
    assert found["gpu.names"] == "T4; T4" and found["server.version"] == "0.33.0"


def test_a_cut_off_answer_counts_for_the_session_that_completes_it(tmp_path):
    work, name = tmp_path / "work", "baseline-scandiqa-sv-test"
    answers = work / "data" / "eval-runs" / name / "answers.jsonl"
    machine = GPUS | {"server": "vllm", "server.version": "0.33.0"}
    # The first session saved one answer and stopped in the middle of the letter å of the next
    gpu_eval.note_machine(work, name, EARLIER)
    answers.write_bytes(b'{"answer": "ja"}\n{"answer": "' + "å".encode()[:1])
    assert gpu_eval.answer_count(work, name) == 1
    # The second session: mrag.eval_run removes the cut-off line and asks that question again
    gpu_eval.note_machine(work, name, machine)
    answers.write_bytes('{"answer": "ja"}\n{"answer": "på"}\n'.encode())
    assert gpu_eval.machine_of(work, name)["gpu.driver"] == "580.65.06 | 580.82.07"
    # A session that only cut off an answer is not named
    gpu_eval.note_machine(work, name, machine | {"gpu.driver": "580.95.05"})
    answers.write_bytes(answers.read_bytes() + b'{"answer": "n')
    gpu_eval.note_machine(work, name, machine)
    answers.write_bytes('{"answer": "ja"}\n{"answer": "på"}\n{"answer": "nej"}\n'.encode())
    assert gpu_eval.machine_of(work, name)["gpu.driver"] == "580.65.06 | 580.82.07"


def test_a_machine_record_cut_off_by_a_stop_does_not_block_the_bundle(job, tmp_path):
    # The first session stopped while it wrote its machine record, before it asked anything
    machines = tmp_path / "out" / "eval-runs" / "baseline-mkqa-test" / "machines.jsonl"
    machines.parent.mkdir(parents=True)
    machines.write_bytes(b'{"answers_before": 0, "gpu.driver": "580.6')
    assert job["main"]() == 0
    lines = machines.read_bytes().split(b"\n")
    assert lines[-1] == b"" and all(json.loads(text) for text in lines[:-1])
    bundle = min((tmp_path / "out" / "bundles").iterdir())
    params = json.loads((bundle / "bundle.json").read_text())["params"]
    assert params["gpu.driver"] == "580.82.07" and params["gpu.names"] == "T4; T4"


def test_a_cut_off_machine_record_after_the_answers_is_left_out(job, tmp_path):
    assert job["main"]() == 0
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    bundle = min((earlier / "bundles").iterdir())
    (bundle / "bundle.json").unlink()
    # A later session stopped while it wrote its record: the answers came from the first one
    machines = earlier / "eval-runs" / "baseline-mkqa-test" / "machines.jsonl"
    machines.write_bytes(machines.read_bytes() + b'{"answers_before": 1, "gpu.dri')
    job["gpus"] = GPUS | {"gpu.driver": "580.95.05"}
    assert job["main"]("--restore", str(earlier), work="work2", out="out2") == 0
    assert job["logged_again"] == ["mkqa"]
    for bundle in (tmp_path / "out2" / "bundles").iterdir():
        assert (
            json.loads((bundle / "bundle.json").read_text())["params"]["gpu.driver"] == "580.82.07"
        )


@pytest.mark.parametrize("stop_at", ["scores.jsonl", "bundle.json.part"])
def test_a_restore_stopped_midway_leaves_nothing_that_counts_as_restored(
    job, tmp_path, monkeypatch, stop_at
):
    assert job["main"]() == 0
    earlier = tmp_path / "earlier"
    shutil.copytree(tmp_path / "out", earlier)
    out2 = tmp_path / "out2"
    (out2 / "bundles").mkdir(parents=True)
    (out2 / "eval-runs").mkdir()
    copyfile, copied = shutil.copyfile, []

    def stop(source, target, *args, **kwargs):
        # The session stops in the middle of a file of the second bundle: half of it is written
        copied.append(str(target))
        if "baseline-tatdqa-test_" in str(target) and str(target).endswith(stop_at):
            data = pathlib.Path(source).read_bytes()
            pathlib.Path(target).write_bytes(data[: len(data) // 2])
            raise KeyboardInterrupt("session stopped")
        return copyfile(source, target, *args, **kwargs)

    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(gpu_eval.shutil, "copyfile", stop)
        gpu_eval.restore(earlier, out2)
    # The finished bundle got its bundle.json last
    first = [name for name in copied if "baseline-mkqa-test" in name and "/bundles/" in name]
    assert first[-1].endswith("bundle.json.part")
    # The half copy is not under the real name and has no bundle.json. Every bundle.json the
    # importer can find is a whole bundle
    [half] = [path for path in (out2 / "bundles").iterdir() if "tatdqa" in path.name]
    assert half.name.endswith(".restoring") and not (half / "bundle.json").exists()
    found = list(out2.rglob("bundle.json"))
    assert len(found) == 1 and gpu_eval.import_runs.read_bundle(found[0])["status"] == "FINISHED"
    # The next start removes the half copy, even without --restore
    assert job["main"](work="work2", out="out2") == 0
    assert not list(out2.rglob("*.restoring"))
    # tatdqa's answers were restored, so they are logged again without asking
    assert job["logged_again"] == ["tatdqa"] and job["started"] == 1
