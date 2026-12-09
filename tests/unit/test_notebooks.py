# Checks the GPU notebooks: the smoke test for Kaggle and Colab and the evaluation and the
# judge for Kaggle. Valid notebook files without saved outputs, every cell labelled with its
# number and type, the candidates of the right platform, the sets of ops/gpu_eval.py and the
# same uv version as CI.

import ast
import importlib.util
import json
import re
import subprocess
import sys

import pytest
import yaml

from mrag.config import PROJECT_ROOT

PLATFORMS = ["kaggle", "colab"]
NOTEBOOKS = [f"{platform}_gpu" for platform in PLATFORMS] + ["kaggle_eval", "kaggle_judge"]
LABEL = re.compile(r"(?:### |# )Cell (\d+) \((Markdown|Code)\): \S")
CANDIDATES = yaml.safe_load((PROJECT_ROOT / "configs" / "gpu_candidates.yaml").read_text())
CI = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text()


def load(name):
    if name in PLATFORMS:
        name = f"{name}_gpu"
    return json.loads((PROJECT_ROOT / "notebooks" / f"{name}.ipynb").read_text())


def settings(notebook):
    # The plain values the code cells assign, for example COMMIT = ""
    values = {}
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                try:
                    values[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return values


def helper(notebook, name):
    # One function from the settings cell, defined on its own
    source = "".join(notebook["cells"][1]["source"])
    (node,) = [
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    namespace = {"subprocess": subprocess}
    # Runs only this repository's own notebook code, which is what the test checks
    exec(compile(ast.Module(body=[node], type_ignores=[]), "cell 2", "exec"), namespace)  # noqa: S102
    return namespace[name]


@pytest.mark.parametrize("notebook", NOTEBOOKS)
def test_run_shows_the_program_output_and_stops_on_a_failure(notebook, capsys):
    # A program writes straight to the output, which Colab did not show. run() must read it
    # and print it, so it is captured here like any other print of the notebook. Each text
    # is joined by the program, so the command that run() shows does not contain it
    run = helper(load(notebook), "run")
    run([sys.executable, "-c", "import os; os.write(1, b'written ' + b'by the program\\n')"])
    assert "written by the program" in capsys.readouterr().out
    with pytest.raises(subprocess.CalledProcessError):
        run([sys.executable, "-c", "import sys; sys.exit('the reason ' + 'it failed')"])
    assert "the reason it failed" in capsys.readouterr().out


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_every_cell_is_labelled_and_no_output_is_saved(name):
    notebook = load(name)
    assert notebook["nbformat"] == 4
    assert notebook["cells"]
    for number, cell in enumerate(notebook["cells"], start=1):
        source = "".join(cell["source"])
        label = LABEL.match(source)
        assert label, f"cell {number} has no label"
        assert int(label[1]) == number
        assert label[2].lower() == cell["cell_type"]
        if cell["cell_type"] == "code":
            assert cell["outputs"] == []
            assert cell["execution_count"] is None
            # Plain Python only: a shell line starting with ! would not stop on a failure
            ast.parse(source)


@pytest.mark.parametrize("platform", PLATFORMS)
def test_settings_match_the_candidates_and_ci(platform):
    values = settings(load(platform))
    # No default commit: the person running the notebook chooses it
    assert values["COMMIT"] == ""
    names = sorted(
        key for key, value in CANDIDATES["candidates"].items() if value["platform"] == platform
    )
    assert values["CANDIDATES"] == names
    assert values["CANDIDATE"] in names
    assert set(re.findall(r'version: "(\d+\.\d+\.\d+)"', CI)) == {values["UV_VERSION"]}
    assert values["REPO_URL"] == "https://github.com/mdu-ai-lab/multiagent-ai-lab.git"


def test_evaluation_settings_match_the_job_and_ci():
    # ops/ is a tools folder, not a package, so the script is loaded from its file path
    sys.path.insert(0, str(PROJECT_ROOT / "ops"))
    path = PROJECT_ROOT / "ops" / "gpu_eval.py"
    spec = importlib.util.spec_from_file_location("gpu_eval", path)
    gpu_eval = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpu_eval)
    notebook = load("kaggle_eval")
    values = settings(notebook)
    assert values["COMMIT"] == ""
    assert values["ALL_SETS"] == list(gpu_eval.SETS)
    assert values["SETS"] and set(values["SETS"]) <= set(gpu_eval.SETS)
    # A first session runs the unpublished pilot unless the person running it changes this
    assert values["LIMIT"] == 50
    assert values["RESTORE"] is None
    # Every added dataset by default, in any account and mount layout
    assert 'SET_FILES = Path("/kaggle/input")\n' in "".join(notebook["cells"][1]["source"])
    assert set(re.findall(r'version: "(\d+\.\d+\.\d+)"', CI)) == {values["UV_VERSION"]}
    assert values["REPO_URL"] == "https://github.com/mdu-ai-lab/multiagent-ai-lab.git"
    # The same helpers as the smoke test notebook, so a fix there is not missed here
    for name in ("run", "output"):
        sources = [
            ast.unparse(node)
            for book in (notebook, load("kaggle"))
            for node in ast.parse("".join(book["cells"][1]["source"])).body
            if isinstance(node, ast.FunctionDef) and node.name == name
        ]
        assert len(sources) == 2 and sources[0] == sources[1]


def test_judge_settings_match_the_job_and_ci():
    sys.path.insert(0, str(PROJECT_ROOT / "ops"))
    path = PROJECT_ROOT / "ops" / "gpu_judge.py"
    spec = importlib.util.spec_from_file_location("gpu_judge", path)
    gpu_judge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpu_judge)
    notebook = load("kaggle_judge")
    values = settings(notebook)
    assert values["COMMIT"] == ""
    for entry in values["RUNS"]:
        assert gpu_judge.parse_run(entry)
    # A first session runs a pilot unless the person running it changes this
    assert values["LIMIT"] == 100
    assert values["RESTORE"] is None
    # Every added dataset by default, in any account and mount layout
    assert 'INPUTS = Path("/kaggle/input")\n' in "".join(notebook["cells"][1]["source"])
    assert set(re.findall(r'version: "(\d+\.\d+\.\d+)"', CI)) == {values["UV_VERSION"]}
    assert values["REPO_URL"] == "https://github.com/mdu-ai-lab/multiagent-ai-lab.git"
    # The same helpers and machine, uv and code cells as the evaluation notebook
    evaluation = load("kaggle_eval")
    for name in ("run", "output"):
        sources = [
            ast.unparse(node)
            for book in (notebook, evaluation)
            for node in ast.parse("".join(book["cells"][1]["source"])).body
            if isinstance(node, ast.FunctionDef) and node.name == name
        ]
        assert len(sources) == 2 and sources[0] == sources[1]
    for number in (2, 3, 4, 5):
        assert notebook["cells"][number]["source"] == evaluation["cells"][number]["source"]


def test_both_notebooks_share_the_same_steps():
    kaggle, colab = load("kaggle"), load("colab")
    assert len(kaggle["cells"]) == len(colab["cells"])
    for first, second in zip(kaggle["cells"], colab["cells"], strict=True):
        assert first["cell_type"] == second["cell_type"]
        assert LABEL.match("".join(first["source"]))[1] == LABEL.match("".join(second["source"]))[1]
