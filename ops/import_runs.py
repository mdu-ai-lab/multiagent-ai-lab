# Adds result bundles from Kaggle and Colab to the Mac's MLflow, each bundle only once.
# A judge run's bundle also becomes its folder in data/judge-runs/, where the compare and
# sheet commands of mrag.judge read it.
# A bundle is the folder ops/gpu_smoke.py writes: bundle.json (the run's parameters, metrics,
# tags and times) and files/ (its result files). Colab bundles arrive through make pull-inbox,
# Kaggle bundles are downloaded from the notebook output into data/inbox.
# Run: make pull-inbox, or: uv run python ops/import_runs.py [folder] (needs make mlflow)

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import mlflow
from mlflow.entities import Metric, Param
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

from mrag import tracing
from mrag.config import PROJECT_ROOT, get_settings

INBOX = PROJECT_ROOT / "data" / "inbox"
BUNDLE_FORMAT = "mrag-run-bundle/1"
# The run ID on Kaggle or Colab. It makes a second import of the same bundle a no-op
SOURCE_TAG = "mrag.source_run_id"
# The key of one evaluation in mrag.eval_run. Its saved answers can be logged again in a later
# session with a new run ID, so a bundle with a key that is already in MLflow and the same
# answers and scores is a no-op too
KEY_PARAM = "eval.key"
RESULT_FILES = ("answers.jsonl", "scores.jsonl")
# A judge run has its own key and its judgments. It also logs the key of the evaluation it
# judged, which several judge runs share, so that key never identifies a judge run
JUDGE_KEY_PARAM = "judge.key"
JUDGE_FILES = ("judgments.jsonl",)
JUDGE_EXPERIMENT = "judge"
# A judge-run folder while it is being written
IMPORTING = ".importing"
REQUIRED = {"format", "source_run_id", "experiment", "run_name", "status", "start_time", "end_time"}


class BundleError(Exception):
    pass


def read_bundle(path: Path) -> dict[str, Any]:
    bundle: dict[str, Any] = json.loads(path.read_text())
    missing = REQUIRED - set(bundle)
    if bundle.get("format") != BUNDLE_FORMAT or missing:
        raise BundleError(f"{path} is not a result bundle (format or fields {sorted(missing)})")
    return bundle


def is_judge(bundle: dict[str, Any]) -> bool:
    return JUDGE_KEY_PARAM in bundle.get("params", {})


def key_of(bundle: dict[str, Any]) -> tuple[str, tuple[str, ...]]:
    # The parameter that identifies the bundle's run and the files that must match
    if is_judge(bundle):
        return JUDGE_KEY_PARAM, JUDGE_FILES
    return KEY_PARAM, RESULT_FILES


def same_results(
    client: MlflowClient, run_id: str, folder: Path, files: tuple[str, ...] = RESULT_FILES
) -> bool:
    # True when the run in MLflow has exactly the result files of the bundle
    with tempfile.TemporaryDirectory() as tmp:
        for name in files:
            mine = folder / "files" / name
            try:
                theirs = Path(client.download_artifacts(run_id, name, tmp))
            except (MlflowException, OSError):
                return False
            if not mine.is_file() or mine.read_bytes() != theirs.read_bytes():
                return False
    return True


def already_imported(client: MlflowClient, bundle: dict[str, Any], folder: Path) -> bool:
    # An import ends the run as its very last call, so a run still RUNNING is left over from an
    # import that was cut off. It is deleted and the bundle is imported again
    experiment = client.get_experiment_by_name(bundle["experiment"])
    if experiment is None:
        return False
    query = f"tags.`{SOURCE_TAG}` = '{bundle['source_run_id']}'"
    done = False
    for run in client.search_runs([experiment.experiment_id], filter_string=query):
        if run.info.status == "RUNNING":
            client.delete_run(run.info.run_id)
        else:
            done = True
    param, files = key_of(bundle)
    key = bundle.get("params", {}).get(param)
    if key and not done:
        # Two sessions that continued the same stopped run share its key but not its results
        query = f"params.`{param}` = '{key}'"
        for run in client.search_runs([experiment.experiment_id], filter_string=query):
            if run.info.status == "RUNNING":
                continue
            if not same_results(client, run.info.run_id, folder, files):
                raise BundleError(
                    f"{folder / 'bundle.json'} has the key of run {run.info.run_id} "
                    "but other answers, scores or judgments. Only one of the two may be imported"
                )
            done = True
    return done


def check_one_evaluation(client: MlflowClient, bundle: dict[str, Any], path: Path) -> None:
    # Two sessions that both continued from the same earlier output make two evaluations of the
    # same name, code and profile with different answers. Only one of them may be imported
    params, tags = bundle.get("params", {}), bundle.get("tags", {})
    needed = [params.get(KEY_PARAM), params.get("eval.name"), params.get("profile")]
    if not all(needed) or "mrag.pipeline_version" not in tags:
        return
    experiment = client.get_experiment_by_name(bundle["experiment"])
    if experiment is None:
        return
    query = (
        f"params.`eval.name` = '{params['eval.name']}' and params.profile = '{params['profile']}'"
        f" and tags.`mrag.pipeline_version` = '{tags['mrag.pipeline_version']}'"
        " and attributes.status = 'FINISHED'"
    )
    for run in client.search_runs([experiment.experiment_id], filter_string=query):
        if run.data.params.get(KEY_PARAM) != params[KEY_PARAM]:
            raise BundleError(
                f"{path} is a second evaluation {params['eval.name']} of the same code and "
                f"profile as run {run.info.run_id}. Only one of the two may be imported"
            )


def import_bundle(client: MlflowClient, folder: Path) -> str | None:
    # Returns the new run ID. None means the bundle was imported before
    bundle = read_bundle(folder / "bundle.json")
    if already_imported(client, bundle, folder):
        return None
    check_one_evaluation(client, bundle, folder / "bundle.json")
    experiment = client.get_experiment_by_name(bundle["experiment"])
    experiment_id = (
        experiment.experiment_id if experiment else client.create_experiment(bundle["experiment"])
    )
    tags = bundle.get("tags", {}) | {SOURCE_TAG: bundle["source_run_id"]}
    run = client.create_run(
        experiment_id, start_time=bundle["start_time"], tags=tags, run_name=bundle["run_name"]
    )
    run_id = run.info.run_id
    client.log_batch(
        run_id,
        metrics=[
            Metric(key, float(value), bundle["end_time"], 0)
            for key, value in bundle.get("metrics", {}).items()
        ],
        params=[Param(key, str(value)) for key, value in bundle.get("params", {}).items()],
    )
    files = folder / "files"
    if files.is_dir() and any(files.iterdir()):
        client.log_artifacts(run_id, str(files))
    client.set_terminated(run_id, status=bundle["status"], end_time=bundle["end_time"])
    return run_id


def mac_run_id(client: MlflowClient, bundle: dict[str, Any]) -> str:
    # The finished run on the Mac that a bundle became
    experiment = client.get_experiment_by_name(bundle["experiment"])
    param = key_of(bundle)[0]
    query = f"params.`{param}` = '{bundle['params'][param]}' and attributes.status = 'FINISHED'"
    runs = client.search_runs([experiment.experiment_id], filter_string=query) if experiment else []
    if len(runs) != 1:
        raise BundleError(f"the judge run {bundle['run_name']} is {len(runs)} times in MLflow")
    return str(runs[0].info.run_id)


def judge_folder_needed(bundle: dict[str, Any], folder: Path, judge_dir: Path) -> bool:
    # Checked before anything goes to MLflow. Returns False when the judge run's folder is on
    # the Mac already. A folder of another judge run with the same name stops the import
    setup = json.loads((folder / "files" / "run.json").read_text())
    if setup.get("key") != bundle["params"][JUDGE_KEY_PARAM]:
        raise BundleError(f"{folder} holds the run.json of another judge run")
    name = bundle["run_name"]
    if "/" in name or name.startswith("."):
        raise BundleError(f"{folder} has a judge run name that is not a folder name: {name!r}")
    target = judge_dir / name / "run.json"
    if target.is_file():
        if json.loads(target.read_text()).get("key") != setup["key"]:
            raise BundleError(f"{target.parent} holds another judge run with the name {name}")
        return False
    return True


def write_judge_run(bundle: dict[str, Any], folder: Path, run_id: str, judge_dir: Path) -> None:
    # Writes the judge run's folder as mrag.judge would have left it on the Mac: its run.json
    # with the MLflow run ID on the Mac, its judgments and its metrics
    files = folder / "files"
    setup = json.loads((files / "run.json").read_text())
    name = bundle["run_name"]
    target = judge_dir / name
    # Written under another name and renamed in one move, so a stop never leaves a half folder
    copy = target.with_name(name + IMPORTING)
    if copy.exists():
        shutil.rmtree(copy)
    copy.mkdir(parents=True)
    shutil.copyfile(files / "judgments.jsonl", copy / "judgments.jsonl")
    metrics = json.dumps(bundle.get("metrics", {}), indent=2, sort_keys=True) + "\n"
    (copy / "metrics.json").write_text(metrics)
    local = setup | {"mlflow_run_id": run_id, "source_run_id": bundle["source_run_id"]}
    (copy / "run.json").write_text(json.dumps(local, indent=2, sort_keys=True) + "\n")
    os.replace(copy, target)


def import_all(
    client: MlflowClient, inbox: Path = INBOX, judge_dir: Path | None = None
) -> tuple[list[str], int]:
    # Returns the new run IDs and the number of bundles that were already in MLflow. A judge
    # bundle also gets its folder in judge_dir, also when it was imported before and its
    # folder is missing
    created, skipped = [], 0
    for path in sorted(inbox.rglob("bundle.json")):
        bundle = read_bundle(path)
        needed = (
            judge_dir is not None
            and is_judge(bundle)
            and judge_folder_needed(bundle, path.parent, judge_dir)
        )
        run_id = import_bundle(client, path.parent)
        if run_id is None:
            skipped += 1
        else:
            created.append(run_id)
        if needed and judge_dir is not None:
            write_judge_run(bundle, path.parent, run_id or mac_run_id(client, bundle), judge_dir)
            print(f"Judge run folder written: {judge_dir / bundle['run_name']}")
    return created, skipped


def main() -> int:
    inbox = Path(sys.argv[1]) if len(sys.argv) > 1 else INBOX
    settings = get_settings()
    # No usage statistics are sent to the MLflow developers
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    if not tracing.server_reachable(settings.mlflow_tracking_uri):
        print("Importing result bundles needs the MLflow server (make mlflow)", file=sys.stderr)
        return 1
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    if not inbox.is_dir():
        print(f"No inbox folder at {inbox}, nothing to import")
        return 0
    try:
        created, skipped = import_all(MlflowClient(), inbox, settings.data_dir / "judge-runs")
    except BundleError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{len(created)} result bundles imported, {skipped} already in MLflow")
    return 0


if __name__ == "__main__":
    sys.exit(main())
