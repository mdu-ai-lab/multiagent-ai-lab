# Runs the baseline without documents of the gpu profile on public test sets on Kaggle.
# Starts the gpu profile's model server once (vLLM with the settings of its candidate in
# configs/gpu_candidates.yaml), asks every question of each set through mrag.eval_run and
# writes one result bundle per finished set, which ops/import_runs.py adds to the Mac's MLflow.
# The set files come from a private Kaggle dataset. Each file is found by its SHA-256 in
# configs/eval/testsets.json, so a changed or wrong file is never used.
# The work folder holds the model, the set files and the MLflow database. The output folder
# holds the saved answers of each run (no set files), the bundles and the logs. Started again
# with the same output folder or with --restore and the output of an earlier session, a set
# continues where it stopped and a finished set is not asked again. A saved run that does not
# match the current set file, code and settings stops the job.
# Each run folder notes the machine of every session that asked its questions, so a bundle
# written later names the machine that answered, not the one that wrote the bundle.
# The job stops when the model server does not answer (it stopped or sent nothing within
# the time limit). Started again, it starts the server again and continues.
# --limit runs a pilot on the first questions of each regression set (a fixed sample of dev).
# A pilot is never published and never uses test questions, which are kept for final scores.
# Run: uv run python ops/gpu_eval.py --sets musique qasper --set-files <folder>
#      --work-dir <folder> --out-dir <folder> --vllm <program> [--limit 50] [--restore <folder>]

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# ops/ is a tools folder, not a package: the smoke test's helpers and the bundle check of the
# importer come from the same folder
import gpu_smoke
import import_runs
import mlflow
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

from mrag import eval_sets, tracing
from mrag.llm_client import load_models

ROUTE = "no_documents"
# The public test sets with a short text answer. The fresh set never leaves the Mac
SETS = ("mkqa", "2wikimultihopqa", "musique", "qasper", "scandiqa-sv", "longdocurl", "tatdqa")
# One progress line per this many answers, so a long run does not fill the notebook
PROGRESS_EVERY = 500
# A run that only scores and logs saved answers asks no question, so it needs no server
NO_SERVER = "http://127.0.0.1:1/v1"
# The result files of an evaluation run in its bundle
RUN_FILES = ("run.json", "answers.jsonl", "scores.jsonl")
# In each run folder: the machine of every session that asked its questions
MACHINES = "machines.jsonl"
# A folder of an earlier session while it is being copied
RESTORING = ".restoring"


class GpuEvalError(Exception):
    pass


def split_of(limit: int | None) -> str:
    return "test" if limit is None else "regression"


def run_name(dataset: str, limit: int | None) -> str:
    return f"baseline-{dataset}-test" if limit is None else f"pilot-{dataset}-regression-{limit}"


def place_set_files(
    sets: list[str], split: str, source: Path, sets_dir: Path, manifest: Path
) -> None:
    # Copies each set's file of the split from the Kaggle dataset folder. The file is found by
    # its SHA-256 in the manifest, whatever its name or folder there
    entries = json.loads(manifest.read_text())["sets"]
    found = {gpu_smoke.sha256_of(path): path for path in sorted(source.rglob("*.jsonl"))}
    for dataset in sets:
        digest = entries[dataset][split]["sha256"]
        if digest not in found:
            raise GpuEvalError(f"no file in {source} has the SHA-256 of the {dataset} {split} set")
        target = sets_dir / dataset / f"{split}.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(found[digest], target)


def link_runs(work: Path, out: Path, part: str = "eval-runs") -> None:
    # mrag.eval_run keeps its runs in <data folder>/eval-runs (mrag.judge in judge-runs). That
    # folder is a link to the output folder, so the saved runs outlive the session and the
    # set files do not
    runs = out / part
    runs.mkdir(parents=True, exist_ok=True)
    link = work / "data" / part
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() and link.resolve() == runs.resolve():
        return
    if link.exists() or link.is_symlink():
        raise GpuEvalError(f"{link} exists and is not a link to {runs}: use a new work folder")
    link.symlink_to(runs, target_is_directory=True)


def remove_unfinished_copies(out: Path, parts: tuple[str, ...] = ("eval-runs", "bundles")) -> None:
    # Left over from a stop during a restore
    for part in parts:
        for folder in sorted((out / part).glob(f"*{RESTORING}")):
            shutil.rmtree(folder)
            print(f"Removed an unfinished copy: {part}/{folder.name}", flush=True)


def copy_folder(source: Path, target: Path) -> None:
    # Copied under another name, then renamed in one move, so a stop leaves no half folder
    # under the real name. bundle.json comes last and is moved in place in one go too: a
    # bundle.json is only there when all files of the bundle are, so the importer never reads
    # a half bundle
    copy = target.with_name(target.name + RESTORING)
    if copy.exists():
        shutil.rmtree(copy)
    shutil.copytree(source, copy, ignore=shutil.ignore_patterns("bundle.json"))
    if (source / "bundle.json").is_file():
        shutil.copyfile(source / "bundle.json", copy / "bundle.json.part")
        os.replace(copy / "bundle.json.part", copy / "bundle.json")
    os.replace(copy, target)


def restore(source: Path, out: Path, parts: tuple[str, ...] = ("eval-runs", "bundles")) -> None:
    # Copies the saved runs and bundles of an earlier session. A run or bundle that is already
    # in the output folder is kept as it is. The first part holds the runs and must exist
    if not (source / parts[0]).is_dir():
        raise GpuEvalError(f"{source} has no {parts[0]} folder to restore")
    for part in parts:
        if not (source / part).is_dir():
            continue
        for folder in sorted((source / part).iterdir()):
            target = out / part / folder.name
            if folder.is_dir() and not folder.name.endswith(RESTORING) and not target.exists():
                copy_folder(folder, target)
                print(f"Restored {part}/{folder.name}", flush=True)


def expected_setup(dataset: str, limit: int | None, manifest: Path) -> dict[str, Any]:
    # What run.json of this set must say: the same set file, code, settings and size
    split = split_of(limit)
    entries = json.loads(manifest.read_text())["sets"]
    return {
        "dataset": dataset,
        "split": split,
        "route": ROUTE,
        "limit": limit,
        "profile": "gpu",
        "version": entries[dataset][split]["sha256"][:12],
        "pipeline_version": tracing.pipeline_version(tracing.pipeline_parts("gpu")),
    }


def saved_run(work: Path, name: str, expected: dict[str, Any]) -> dict[str, Any] | None:
    # The run.json of a started or finished run, after checking it belongs to this setup
    path = work / "data" / "eval-runs" / name / "run.json"
    if not path.is_file():
        return None
    saved: dict[str, Any] = json.loads(path.read_text())
    changed = sorted(key for key, value in expected.items() if saved.get(key) != value)
    if changed:
        raise GpuEvalError(
            f"the saved run {name} was made with another {', '.join(changed)}. Use the same "
            "commit and set files or a new output folder"
        )
    return saved


def forget_logging(work: Path, name: str, part: str = "eval-runs") -> None:
    # The run is finished. Its MLflow database is gone and no complete bundle exists. The run's
    # MLflow ID is removed, so mrag.eval_run scores and logs the saved answers again. It asks no
    # question again (mrag.judge logs its saved judgments again in the same way)
    path = work / "data" / part / name / "run.json"
    saved = json.loads(path.read_text())
    saved.pop("mlflow_run_id")
    temporary = path.with_name("run.json.part")
    temporary.write_text(json.dumps(saved, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, path)


def run_env(work: Path, base_url: str) -> dict[str, str]:
    # The gpu profile for mrag.eval_run: its set files and runs in the work folder, MLflow in
    # a database file there and the started model server
    return dict(os.environ) | {
        "MRAG_PROFILE": "gpu",
        "MRAG_DATA_DIR": str(work / "data"),
        "MRAG_MLFLOW_TRACKING_URI": f"sqlite:///{work / 'mlflow.db'}",
        "MRAG_MODEL_SERVER_URL": base_url,
    }


def eval_command(dataset: str, limit: int | None) -> list[str]:
    command = [
        sys.executable, "-m", "mrag.eval_run", "run", dataset, split_of(limit),
        "--route", ROUTE, "--name", run_name(dataset, limit),
    ]  # fmt: skip
    # A pilot covers only part of a set, so mrag.eval_run never publishes it
    return command + (["--publish"] if limit is None else ["--limit", str(limit)])


def stream(
    command: list[str], env: dict[str, str], work: Path, log: Path, every: int = PROGRESS_EVERY
) -> int:
    # Runs a command and returns its exit code. The whole output goes to the log. The notebook
    # shows every every-th progress line and every other line, such as the scores at the end
    # or an error
    log.parent.mkdir(parents=True, exist_ok=True)
    with (
        log.open("a", encoding="utf-8") as file,
        subprocess.Popen(
            command,
            cwd=work,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        ) as process,
    ):
        assert process.stdout is not None
        for text in process.stdout:
            file.write(text)
            answer = re.match(r"(\d+)/\d+ ", text)
            if answer is None or int(answer[1]) % every == 0:
                print(text, end="", flush=True)
    return process.returncode


def run_set(dataset: str, limit: int | None, env: dict[str, str], work: Path, log: Path) -> None:
    code = stream(eval_command(dataset, limit), env, work, log)
    if code:
        raise GpuEvalError(
            f"the {dataset} run stopped with exit code {code}: {log}. Its answers "
            "are saved. Start the job again to continue"
        )


def is_complete(folder: Path, run_id: str, run_files: tuple[str, ...] = RUN_FILES) -> bool:
    # export_bundle writes bundle.json last. A complete bundle passes the importer's check, is
    # the finished run itself and holds the run's result files
    try:
        bundle = import_runs.read_bundle(folder / "bundle.json")
    except (OSError, ValueError, import_runs.BundleError):
        return False
    files = [folder / "files" / name for name in run_files]
    return (
        bundle["source_run_id"] == run_id
        and bundle["status"] == "FINISHED"
        and all(path.is_file() for path in files)
    )


def complete_bundle(out: Path, run_id: str, run_files: tuple[str, ...] = RUN_FILES) -> Path | None:
    # The run's complete bundle. Any other folder of the run is left over from a stop during
    # the export: it is removed
    complete = None
    for folder in sorted((out / "bundles").glob(f"*_{run_id}")):
        if complete is None and is_complete(folder, run_id, run_files):
            complete = folder
        else:
            shutil.rmtree(folder)
            print(f"Removed an unfinished bundle: {folder.name}", flush=True)
    return complete


def complete_lines(path: Path) -> list[bytes]:
    # The lines that end with a line end. A line cut off by a stop is left out. Read in bytes,
    # as the stop can split a letter
    data = path.read_bytes() if path.is_file() else b""
    return data[: data.rfind(b"\n") + 1].split(b"\n")[:-1]


# Where a kind of run keeps its folders and the file of its saved lines: the answers of an
# evaluation run or the judgments of a judge run
EVAL_LINES = ("eval-runs", "answers.jsonl")


def answer_count(work: Path, name: str, lines: tuple[str, str] = EVAL_LINES) -> int:
    # Only complete lines: mrag.eval_run removes a cut-off answer and asks its question again
    # (mrag.judge removes a cut-off judgment and judges again)
    part, file_name = lines
    return len(complete_lines(work / "data" / part / name / file_name))


def note_machine(
    work: Path, name: str, machine: dict[str, str], lines: tuple[str, str] = EVAL_LINES
) -> None:
    # Written before the session asks, so the machine is known even when the session ends
    # without a word. The lines saved before it tell which sessions really answered
    folder = work / "data" / lines[0] / name
    folder.mkdir(parents=True, exist_ok=True)
    entry = {"answers_before": answer_count(work, name, lines), **machine}
    path = folder / MACHINES
    # A record cut off by a stop is cut away first, so the new one starts on its own line. That
    # session asked nothing, as it writes its record before it asks
    data = path.read_bytes() if path.is_file() else b""
    if data and not data.endswith(b"\n"):
        os.truncate(path, data.rfind(b"\n") + 1)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, sort_keys=True) + "\n")
        file.flush()
        os.fsync(file.fileno())


def machine_of(work: Path, name: str, lines: tuple[str, str] = EVAL_LINES) -> dict[str, str]:
    # The GPUs and the server of the sessions that saved answers of this run. A value that
    # changed between them lists each one, so the run never names only one of several machines
    path = work / "data" / lines[0] / name / MACHINES
    entries = [json.loads(text) for text in complete_lines(path)]
    ends = [entry["answers_before"] for entry in entries[1:]] + [answer_count(work, name, lines)]
    # Without any entry, zip ends at once
    answered = [
        entry for entry, end in zip(entries, ends, strict=False) if end > entry["answers_before"]
    ]
    if not answered:
        raise GpuEvalError(f"{path} names no machine that answered {name}")
    machine: dict[str, str] = {}
    for key in sorted(answered[0]):
        if key != "answers_before":
            values = list(dict.fromkeys(str(entry.get(key)) for entry in answered))
            machine[key] = " | ".join(values)
    return machine


def logged_run(work: Path, run_id: str) -> bool:
    # True when the run is in this session's MLflow database
    mlflow.set_tracking_uri(f"sqlite:///{work / 'mlflow.db'}")
    try:
        MlflowClient().get_run(run_id)
    except MlflowException:
        return False
    return True


def write_bundle(
    run_id: str, work: Path, out: Path, name: str, lines: tuple[str, str] = EVAL_LINES
) -> Path:
    # The bundle of a finished run in this session's MLflow database. The GPUs and the server
    # of the sessions that answered are added to the run first, so the run says where it ran
    mlflow.set_tracking_uri(f"sqlite:///{work / 'mlflow.db'}")
    client = MlflowClient()
    logged = client.get_run(run_id).data.params
    for key, value in machine_of(work, name, lines).items():
        if key not in logged:
            client.log_param(run_id, key, value)
    bundle = gpu_smoke.export_bundle(run_id, out / "bundles")
    print(f"Result bundle: {bundle}", flush=True)
    return bundle


def finish_set(
    dataset: str, limit: int | None, work: Path, out: Path, expected: dict[str, Any]
) -> None:
    # Writes the bundle of a set whose run just ended in this session
    name = run_name(dataset, limit)
    saved = saved_run(work, name, expected)
    if not saved or "mlflow_run_id" not in saved:
        raise GpuEvalError(f"the {dataset} run ended without being logged")
    write_bundle(saved["mlflow_run_id"], work, out, name)


def main() -> int:
    parser = argparse.ArgumentParser(description="Baseline of the gpu profile on test sets")
    parser.add_argument("--sets", nargs="+", choices=SETS, required=True)
    parser.add_argument("--set-files", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True, help="model, set files, MLflow")
    parser.add_argument("--out-dir", type=Path, required=True, help="answers, bundles, logs")
    parser.add_argument("--vllm", default="vllm", help="the vllm program")
    parser.add_argument("--limit", type=int, help="a pilot on the first regression questions")
    parser.add_argument("--restore", type=Path, help="the output folder of an earlier session")
    parser.add_argument("--ready-timeout", type=float, default=1800)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        raise GpuEvalError("--limit must be at least 1")

    session_start = time.perf_counter()
    name = load_models()["gpu"].models["main"].name
    candidate, servers = gpu_smoke.load_candidate(name)
    if candidate["server"] != "vllm":
        raise GpuEvalError(f"{name} runs on {candidate['server']}, this job starts vLLM only")
    work, out = args.work_dir.resolve(), args.out_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    (out / "bundles").mkdir(parents=True, exist_ok=True)
    # MLflow keeps run files next to the working folder, so they stay in the work folder
    os.chdir(work)
    link_runs(work, out)
    remove_unfinished_copies(out)
    if args.restore:
        restore(args.restore.resolve(), out)
    manifest, split = eval_sets.MANIFEST_FILE, split_of(args.limit)
    place_set_files(
        args.sets, split, args.set_files.resolve(), work / "data" / "testsets", manifest
    )
    print(f"Set files checked: {', '.join(args.sets)} ({split})", flush=True)

    # Every saved run is checked before the server starts, which takes about 12 minutes
    expected = {dataset: expected_setup(dataset, args.limit, manifest) for dataset in args.sets}
    to_bundle: dict[str, str] = {}
    to_log, todo = [], []
    for dataset in args.sets:
        saved = saved_run(work, run_name(dataset, args.limit), expected[dataset])
        run_id = saved.get("mlflow_run_id") if saved else None
        if run_id is None:
            todo.append(dataset)
        elif complete_bundle(out, run_id):
            print(f"{dataset}: finished and bundled before, not asked again", flush=True)
        elif logged_run(work, run_id):
            to_bundle[dataset] = run_id
        else:
            forget_logging(work, run_name(dataset, args.limit))
            to_log.append(dataset)

    gpus = gpu_smoke.gpu_info()
    needed = candidate["settings"]["gpus"]
    if int(gpus["gpu.count"]) < needed:
        raise GpuEvalError(f"{name} needs {needed} GPUs, this machine has {gpus['gpu.count']}")
    gpu_smoke.check_driver(gpus["gpu.driver"], servers["vllm"].get("min_driver"))
    program, version = gpu_smoke.find_vllm(args.vllm, servers)
    machine = gpus | {"server": "vllm", "server.version": version}

    for dataset, run_id in to_bundle.items():
        print(f"{dataset}: finished before, bundled now", flush=True)
        write_bundle(run_id, work, out, run_name(dataset, args.limit))
    for dataset in to_log:
        print(f"{dataset}: finished before, its saved answers are logged again", flush=True)
        log = out / "logs" / f"{run_name(dataset, args.limit)}.log"
        run_set(dataset, args.limit, run_env(work, NO_SERVER), work, log)
        finish_set(dataset, args.limit, work, out, expected[dataset])
    # The server starts only for sets with questions left
    if todo:
        gpu_smoke.check_disk(gpu_smoke.pinned_downloads(candidate, servers, work), work)
        print(f"Downloading and checking the files of {name}", flush=True)
        model = gpu_smoke.prepare_model(candidate, work)
        log = work / "server.log"
        port = gpu_smoke.free_port()
        command = gpu_smoke.server_command(name, candidate, model, program, port)
        print("Starting:", " ".join(command), flush=True)
        server = gpu_smoke.start_server(command, dict(os.environ), log)
        try:
            base_url = f"http://127.0.0.1:{port}/v1"
            load_s = gpu_smoke.wait_until_ready(base_url, server, args.ready_timeout, log)
            print(f"Server ready after {load_s:.0f} s", flush=True)
            env = run_env(work, base_url)
            for dataset in todo:
                name_of_run = run_name(dataset, args.limit)
                note_machine(work, name_of_run, machine)
                run_set(dataset, args.limit, env, work, out / "logs" / f"{name_of_run}.log")
                # Written at once, so a later stop does not lose this set
                finish_set(dataset, args.limit, work, out, expected[dataset])
        finally:
            gpu_smoke.stop_server(server)
            last = gpu_smoke.last_lines(log, 200)
            (out / "logs" / "server_last_lines.log").write_text(last + "\n")

    hours = (time.perf_counter() - session_start) * needed / 3600
    print(f"GPU hours of this session: {hours:.2f}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (GpuEvalError, gpu_smoke.GpuSmokeError) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        sys.exit(1)
