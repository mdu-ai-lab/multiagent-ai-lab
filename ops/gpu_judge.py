# Judges saved answers of the Mac's evaluation runs with the judge of the gpu profile on Kaggle.
# Starts the judge's model server once (llama.cpp with the settings of its candidate in
# configs/gpu_candidates.yaml), runs mrag.judge for each chosen judge run and writes one result
# bundle per finished judge run. ops/import_runs.py adds each bundle to the Mac's MLflow and
# writes its judge-run folder on the Mac, where the compare and sheet commands read it.
# The inputs come from a private Kaggle dataset: the public set files (each found by its
# SHA-256 in configs/eval/testsets.json) and the folders of the evaluation runs to judge (each
# found by its folder name). Only calibration runs: a test split is refused before anything
# starts. mrag.judge refuses it again together with the sets that stay on the Mac.
# The work folder holds the model, the inputs and the MLflow database. The output folder holds
# the judge runs, the bundles and the logs. Started again with the same output folder or with
# --restore and the output of an earlier session, a judge run continues where it stopped and
# a finished one is not judged again.
# Run: uv run python ops/gpu_judge.py --run <eval run>:<variant>:<judge run> [--run ...]
#      --inputs <folder> --work-dir <folder> --out-dir <folder> [--limit 100]
#      [--restore <folder>]

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# ops/ is a tools folder, not a package: the helpers of the other GPU jobs come from it
import gpu_eval
import gpu_smoke

from mrag import eval_sets, judge, tracing
from mrag.eval_data import sha256_of
from mrag.eval_run import RunError, check_name
from mrag.llm_client import load_models

# The judge's server context: the same size as the Mac judge in configs/llama-swap.yaml
# (a unit test compares them). It holds the scoring guide, the question, the sources and the
# answer
JUDGE_CONTEXT = 8192
# Where judge runs keep their folders and their saved judgments
JUDGE_LINES = ("judge-runs", "judgments.jsonl")
# The result files of a judge run in its bundle
JUDGE_FILES = ("run.json", "judgments.jsonl")
# The files of an evaluation run that mrag.judge reads
EVAL_FILES = ("run.json", "answers.jsonl", "scores.jsonl", "metrics.json")
PURPOSE = "calibration"
# One progress line per this many answers
PROGRESS_EVERY = 50


class GpuJudgeError(Exception):
    pass


def parse_run(spec: str) -> tuple[str, str, str]:
    # <eval run>:<variant>:<judge run>
    parts = spec.split(":")
    if len(parts) != 3 or parts[1] not in judge.VARIANTS:
        raise GpuJudgeError(
            f"--run {spec!r} must be <eval run>:<variant>:<judge run>, the variant one of "
            f"{', '.join(judge.VARIANTS)}"
        )
    try:
        return check_name(parts[0]), parts[1], check_name(parts[2])
    except RunError as error:
        raise GpuJudgeError(str(error)) from error


def place_eval_runs(names: list[str], inputs: Path, work: Path) -> dict[str, dict[str, Any]]:
    # Copies each evaluation run's files from the inputs and returns its run.json. A run is
    # found by its folder name, wherever it is in the inputs
    found: dict[str, dict[str, Any]] = {}
    for name in names:
        folders = sorted(
            path.parent for path in inputs.rglob("run.json") if path.parent.name == name
        )
        if len(folders) != 1:
            raise GpuJudgeError(
                f"the inputs must hold exactly one folder {name}, not {len(folders)}"
            )
        missing = [file for file in EVAL_FILES if not (folders[0] / file).is_file()]
        if missing:
            raise GpuJudgeError(f"{folders[0]} has no {', '.join(missing)}")
        target = work / "data" / "eval-runs" / name
        target.mkdir(parents=True, exist_ok=True)
        for file in EVAL_FILES:
            shutil.copyfile(folders[0] / file, target / file)
        setup: dict[str, Any] = json.loads((target / "run.json").read_text())
        if "mlflow_run_id" not in setup:
            raise GpuJudgeError(f"{name} is not a finished evaluation run")
        if setup["split"] == "test":
            raise GpuJudgeError(f"{name} answered a test split, which is not used for calibration")
        found[name] = setup
    return found


def place_set_files(setups: dict[str, dict[str, Any]], inputs: Path, work: Path) -> None:
    # The set file of each evaluation run, checked by its SHA-256 in the manifest
    by_split: dict[str, list[str]] = {}
    for setup in setups.values():
        datasets = by_split.setdefault(setup["split"], [])
        if setup["dataset"] not in datasets:
            datasets.append(setup["dataset"])
    for split, datasets in sorted(by_split.items()):
        gpu_eval.place_set_files(
            datasets, split, inputs, work / "data" / "testsets", eval_sets.MANIFEST_FILE
        )


def expected_setup(eval_run: str, variant: str, limit: int | None, work: Path) -> dict[str, Any]:
    # What run.json of a judge run must say before it counts as finished. The SHA-256 of the
    # answers in the inputs ties it to them: a saved judge run of other answers with the same
    # run name is never taken as finished. mrag.judge checks the rest (the judge, the guide)
    # when it continues the run
    answers = work / "data" / "eval-runs" / eval_run / "answers.jsonl"
    return {
        "eval_run": eval_run,
        "answers_sha256": sha256_of(answers),
        "variant": variant,
        "limit": limit,
        "purpose": PURPOSE,
        "profile": "gpu",
        "pipeline_version": tracing.pipeline_version(tracing.pipeline_parts("gpu")),
    }


def saved_run(work: Path, name: str, expected: dict[str, Any]) -> dict[str, Any] | None:
    path = work / "data" / JUDGE_LINES[0] / name / "run.json"
    if not path.is_file():
        return None
    saved: dict[str, Any] = json.loads(path.read_text())
    changed = sorted(key for key, value in expected.items() if saved.get(key) != value)
    if changed:
        raise GpuJudgeError(
            f"the saved judge run {name} was made with another {', '.join(changed)}. Use the "
            "same commit and inputs or a new output folder"
        )
    return saved


def judge_command(eval_run: str, variant: str, name: str, limit: int | None) -> list[str]:
    command = [
        sys.executable, "-m", "mrag.judge", "run", eval_run, "--name", name,
        "--variant", variant, "--purpose", PURPOSE,
    ]  # fmt: skip
    return command + (["--limit", str(limit)] if limit is not None else [])


def run_judge(
    spec: tuple[str, str, str], limit: int | None, env: dict[str, str], work: Path, log: Path
) -> None:
    eval_run, variant, name = spec
    code = gpu_eval.stream(
        judge_command(eval_run, variant, name, limit), env, work, log, PROGRESS_EVERY
    )
    if code:
        raise GpuJudgeError(
            f"the judge run {name} stopped with exit code {code}: {log}. Its judgments are "
            "saved. Start the job again to continue"
        )


def finish_run(name: str, work: Path, out: Path, expected: dict[str, Any]) -> None:
    saved = saved_run(work, name, expected)
    if not saved or "mlflow_run_id" not in saved:
        raise GpuJudgeError(f"the judge run {name} ended without being logged")
    gpu_eval.write_bundle(saved["mlflow_run_id"], work, out, name, JUDGE_LINES)


def gpu_memory_used() -> str:
    # The memory in use on each GPU, read after the model is loaded
    query = ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"]
    try:
        rows = subprocess.run(query, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return "; ".join(line.strip() for line in rows.splitlines() if line.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="The judge of the gpu profile on saved answers")
    parser.add_argument("--run", action="append", required=True, help="eval run:variant:name")
    parser.add_argument("--inputs", type=Path, required=True, help="set files and eval runs")
    parser.add_argument("--work-dir", type=Path, required=True, help="model, inputs, MLflow")
    parser.add_argument("--out-dir", type=Path, required=True, help="judge runs, bundles, logs")
    parser.add_argument("--limit", type=int, help="a pilot on the first answers of each run")
    parser.add_argument("--restore", type=Path, help="the output folder of an earlier session")
    parser.add_argument("--ready-timeout", type=float, default=1800)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        raise GpuJudgeError("--limit must be at least 1")
    runs = [parse_run(spec) for spec in args.run]
    if len({name for _, _, name in runs}) != len(runs):
        raise GpuJudgeError("each --run needs its own judge run name")

    session_start = time.perf_counter()
    name = load_models()["gpu"].models["judge"].name
    candidate, servers = gpu_smoke.load_candidate(name)
    if candidate["server"] != "llama_cpp":
        raise GpuJudgeError(f"{name} runs on {candidate['server']}, this job starts llama.cpp")
    work, out = args.work_dir.resolve(), args.out_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    (out / "bundles").mkdir(parents=True, exist_ok=True)
    # MLflow keeps run files next to the working folder, so they stay in the work folder
    os.chdir(work)
    gpu_eval.link_runs(work, out, JUDGE_LINES[0])
    parts = (JUDGE_LINES[0], "bundles")
    gpu_eval.remove_unfinished_copies(out, parts)
    if args.restore:
        gpu_eval.restore(args.restore.resolve(), out, parts)
    inputs = args.inputs.resolve()
    setups = place_eval_runs(sorted({eval_run for eval_run, _, _ in runs}), inputs, work)
    place_set_files(setups, inputs, work)
    print(f"Inputs checked: {', '.join(sorted(setups))}", flush=True)

    # Every saved judge run is checked before the server starts
    expected = {judge_run: expected_setup(e, v, args.limit, work) for e, v, judge_run in runs}
    to_bundle: dict[str, str] = {}
    to_log, todo = [], []
    for eval_run, variant, judge_run in runs:
        saved = saved_run(work, judge_run, expected[judge_run])
        run_id = saved.get("mlflow_run_id") if saved else None
        if run_id is None:
            todo.append((eval_run, variant, judge_run))
        elif gpu_eval.complete_bundle(out, run_id, JUDGE_FILES):
            print(f"{judge_run}: finished and bundled before, not judged again", flush=True)
        elif gpu_eval.logged_run(work, run_id):
            to_bundle[judge_run] = run_id
        else:
            gpu_eval.forget_logging(work, judge_run, JUDGE_LINES[0])
            to_log.append((eval_run, variant, judge_run))

    gpus = gpu_smoke.gpu_info()
    needed = candidate["settings"]["gpus"]
    if int(gpus["gpu.count"]) < needed:
        raise GpuJudgeError(f"{name} needs {needed} GPUs, this machine has {gpus['gpu.count']}")
    machine = gpus | {"server": "llama_cpp", "server.version": servers["llama_cpp"]["release"]}

    for judge_run, run_id in to_bundle.items():
        print(f"{judge_run}: finished before, bundled now", flush=True)
        gpu_eval.write_bundle(run_id, work, out, judge_run, JUDGE_LINES)
    for eval_run, variant, judge_run in to_log:
        # All its answers are judged, so it asks the model nothing and needs no server
        print(f"{judge_run}: finished before, its saved judgments are logged again", flush=True)
        env = gpu_eval.run_env(work, gpu_eval.NO_SERVER)
        log = out / "logs" / f"{judge_run}.log"
        run_judge((eval_run, variant, judge_run), args.limit, env, work, log)
        finish_run(judge_run, work, out, expected[judge_run])
    # The server starts only for judge runs with answers left
    if todo:
        gpu_smoke.check_disk(gpu_smoke.pinned_downloads(candidate, servers, work), work)
        print(f"Downloading and checking the files of {name}", flush=True)
        model = gpu_smoke.prepare_model(candidate, work)
        program, libraries = gpu_smoke.prepare_llama_cpp(servers, work)
        server_env = dict(os.environ)
        server_env["LD_LIBRARY_PATH"] = os.pathsep.join(
            [*map(str, libraries), server_env.get("LD_LIBRARY_PATH", "")]
        )
        log = work / "server.log"
        port = gpu_smoke.free_port()
        command = gpu_smoke.server_command(name, candidate, model, program, port, JUDGE_CONTEXT)
        print("Starting:", " ".join(command), flush=True)
        server = gpu_smoke.start_server(command, server_env, log)
        try:
            base_url = f"http://127.0.0.1:{port}/v1"
            load_s = gpu_smoke.wait_until_ready(base_url, server, args.ready_timeout, log)
            memory = gpu_memory_used()
            print(f"Server ready after {load_s:.0f} s. GPU memory in use: {memory}", flush=True)
            machine = machine | {"gpu.memory_used_after_load": memory}
            env = gpu_eval.run_env(work, base_url)
            for eval_run, variant, judge_run in todo:
                gpu_eval.note_machine(work, judge_run, machine, JUDGE_LINES)
                run_log = out / "logs" / f"{judge_run}.log"
                run_judge((eval_run, variant, judge_run), args.limit, env, work, run_log)
                # Written at once, so a later stop does not lose this judge run
                finish_run(judge_run, work, out, expected[judge_run])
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
    except (GpuJudgeError, gpu_eval.GpuEvalError, gpu_smoke.GpuSmokeError) as error:
        print(f"Judging failed: {error}", file=sys.stderr)
        sys.exit(1)
