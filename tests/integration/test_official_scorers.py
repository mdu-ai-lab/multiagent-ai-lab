# Checks that eval_metrics.py gives the same answer scores as the official scorer of each
# dataset and that the test sets hold the same reference answers. The official scorers are the
# files under data/public/<dataset>/scorer/ (listed in configs/eval/datasets.yaml) and the
# QASPER scorer in its test archive. Each file is copied into an empty temporary folder and
# the copy is checked against its pinned SHA-256. The scorers run only from that folder, so
# Python cannot load an older cached .pyc file in place of the checked source. They run in
# their own temporary environment with the packages they import, so the project's packages do
# not change. They get only answers made here from the dev references with fixed changes,
# never answers of a model. Only the answer scores are compared: the
# MuSiQue answerability and support scores and the MKQA no-answer threshold are not.
# Run: uv run pytest -m mac tests/integration/test_official_scorers.py

import json
import shutil
import subprocess
import tarfile

import pytest

from mrag import eval_metrics as m
from mrag import eval_sets
from mrag.eval_data import is_verified, load_catalog, public_dir

pytestmark = pytest.mark.mac

# Versions at least seven days old on 5 December 2026
PACKAGES = [
    "numpy==2.5.5",
    "pandas==3.1.1",
    "scipy==1.18.1",
    "matplotlib==3.11.2",
    "ujson==6.1.0",
    "dateparser==1.5.1",
]

# Reads the cases from stdin, scores each with the official code and prints the scores. The
# official scripts print while scoring, so their output is caught and dropped
OFFICIAL = r"""
import contextlib, io, json, sys
code, root = sys.argv[1], sys.argv[2]
cases = json.load(sys.stdin)
out = {}
with contextlib.redirect_stdout(io.StringIO()):
    sys.path[:0] = [f"{code}/musique/scorer", f"{code}/qasper", f"{code}/mkqa/scorer",
                    f"{code}/tatdqa/scorer", f"{code}/longdocurl/scorer"]
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "wiki", f"{code}/2wikimultihopqa/scorer/2wikimultihop_evaluate_v1.1.py")
    wiki = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wiki)
    import qasper_evaluator, mkqa_eval, mkqa_eval_util, tatqa_metric, utils_score_v3
    from metrics.answer import AnswerMetric

    def musique(prediction, references):
        metric = AnswerMetric()
        metric(prediction, references)
        return list(metric.get_metric())

    def two_wiki(prediction, references):
        found = {"em": 0, "f1": 0, "prec": 0, "recall": 0}
        wiki.update_answer(found, prediction, set(references))
        return [found["em"], found["f1"]]

    def qasper(prediction, references):
        found = [qasper_evaluator.token_f1_score(prediction, ref) for ref in references]
        return [max(found)]

    def mkqa(prediction, references):
        return [mkqa_eval_util.map_em_value(prediction, references, "sv"),
                mkqa_eval_util.map_f1_value(prediction, references, "sv")]

    def tat(prediction, scale, truth):
        metric = tatqa_metric.TATEmAndF1()
        metric(ground_truth=truth, prediction=prediction, pred_scale=scale)
        return list(metric.get_overall_metric()[:2])

    scorers = {"musique": musique, "2wikimultihopqa": two_wiki, "qasper": qasper, "mkqa": mkqa}
    for name, rows in cases.items():
        if name in scorers:
            out[name] = [scorers[name](p, refs) for p, refs in rows]
        elif name == "tatdqa":
            out[name] = [tat(p, s, truth) for p, s, truth in rows]
        else:
            out[name] = [[utils_score_v3.eval_score(gt, p, kind)] for gt, p, kind in rows]
    # The 2WikiMultihopQA references as the official eval() builds them from its files
    folder = f"{root}/2wikimultihopqa/data_ids/data_ids"
    aliases = {}
    for text in open(f"{folder}/id_aliases.json"):
        entry = json.loads(text)
        aliases[entry["Q_id"]] = set(entry["aliases"] + entry["demonyms"])
    gold = {}
    for row in json.load(open(f"{folder}/dev.json")):
        answers = {row["answer"]}
        if row["answer_id"] in aliases and aliases[row["answer_id"]]:
            answers.update(aliases[row["answer_id"]])
        gold[row["_id"]] = sorted(answers)
    out["2wiki_gold"] = gold
    # The QASPER references as the official script builds them
    data = json.load(open(f"{root}/qasper/qasper-train-dev-v0.3/qasper-dev-v0.3.json"))
    found = qasper_evaluator.get_answers_and_evidence(data, False)
    out["qasper_gold"] = {key: sorted(r["answer"] for r in refs) for key, refs in found.items()}
    # MKQA in Swedish and MuSiQue, as the official scripts read them
    found = mkqa_eval.read_annotations(f"{root}/mkqa/mkqa.jsonl.gz")["sv"]
    out["mkqa_gold"] = {key: sorted(a.answers) for key, a in found.items()}
    path = f"{root}/musique/musique_data_v1.0/data/musique_full_v1.0_dev.jsonl"
    out["musique_gold"] = {}
    for text in open(path):
        row = json.loads(text)
        if row["answerable"]:
            out["musique_gold"][row["id"]] = sorted([row["answer"]] + row["answer_aliases"])
print(json.dumps(out))
"""


# Edge cases where a rule of one scorer matters, added to the cases from the dev references
ANSWER_EDGES = [
    ["the", ["a"]],  # empty after the clean-up on both sides
    ["", ["the"]],
    ["", ["."]],
    ["the", ["Paris"]],
    ["yes", ["no"]],
    ["yes it is", ["yes"]],
    ["no answer", ["noanswer"]],
    ["en ett", ["ett"]],  # Swedish articles only
    ["ett hus", ["huset"]],
    ["An apple", ["apple"]],
]
TAT_EDGES = [
    ["0.2342", "", {"answer": 23.42, "answer_type": "arithmetic", "scale": "percent"}],
    ["23.42%", "", {"answer": 23.42, "answer_type": "arithmetic", "scale": "percent"}],
    ["(134)", "", {"answer": -134, "answer_type": "arithmetic", "scale": ""}],
    ["1.5 million", "", {"answer": 1.5, "answer_type": "arithmetic", "scale": "million"}],
    ["1,500", "thousand", {"answer": 1500, "answer_type": "arithmetic", "scale": "thousand"}],
    ["4", "", {"answer": "4", "answer_type": "count", "scale": ""}],
    [["b", "a"], "", {"answer": ["a", "b"], "answer_type": "multi-span", "scale": ""}],
    [["the a b"], "", {"answer": ["a b c"], "answer_type": "span", "scale": ""}],
    ["(12%)", "", {"answer": -0.12, "answer_type": "arithmetic", "scale": ""}],
    ["0.0105", "", {"answer": "1.05%", "answer_type": "arithmetic", "scale": ""}],
    [[], "", {"answer": ["b"], "answer_type": "span", "scale": ""}],
    [[], "", {"answer": ["a"], "answer_type": "span", "scale": ""}],  # "a" is an article
    [
        ["Banana", "apple"],
        "",
        {"answer": ["apple", "banana"], "answer_type": "multi-span", "scale": ""},
    ],
    [[5, "a b"], "", {"answer": ["a b", "5"], "answer_type": "multi-span", "scale": ""}],
]
LONGDOC_EDGES = [
    ["Simile", "si", "String"],  # rstrip takes letters, not the unit as a whole
    ["10 mm", "10", "Integer"],
    ["5 kg", "5", "Integer"],
    ["Programm", "progra", "String"],
    ["page 3", "Page 3", "String"],
    ["https://example.org", "https://example.org/", "String"],
    ["2020-01-02", "2020-01-02", "String"],
    ["45%", "0.45", "Float"],
    ["1e-05", "0.00001", "Float"],
    ["3.14159", "3.14", "Float"],
    [["1", "2"], "[1, 2]", "List"],
    [["Alpha", "Beta"], "['alpha', 'beta', 'gamma']", "List"],
    ["Not answerable", "not answerable", "None"],
]


def dev_items(name):
    path = eval_sets.testsets_dir() / name / "dev.jsonl"
    return [json.loads(text) for text in path.read_text(encoding="utf-8").splitlines()]


def answer_cases(items):
    # Each reference changed in fixed ways: the same text, other case and punctuation, an
    # article in front, a part, extra words, another question's answer, empty, yes and no
    cases = []
    references = [[str(a) for a in item["answers"]] for item in items if item["answers"]]
    for index, refs in enumerate(references):
        first, other = refs[0], references[(index + 1) % len(references)][0]
        words = first.split()
        for prediction in (
            first,
            first.upper() + "!",
            f"The {first}",
            f"en {first}",
            " ".join(words[: max(1, len(words) // 2)]),
            f"{first} and more words",
            other,
            "",
            "the",
            "yes",
            "no",
            "noanswer",
        ):
            cases.append([prediction, refs])
    return cases + ANSWER_EDGES


def copy_scorer_files(root, into):
    # Copies every scorer file from root into the empty folder into and checks each copy
    # against its pinned SHA-256, so the files that run are the files that were checked. The
    # QASPER scorer is taken out of its pinned archive after the archive is checked
    for dataset in load_catalog().datasets:
        for item in dataset.files:
            source = root / dataset.name / item.path
            if item.path.startswith("scorer/"):
                target = into / dataset.name / item.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
                if not is_verified(item, target):
                    raise AssertionError(f"{dataset.name}/{item.path} does not match its SHA-256")
            if item.path == "qasper-test-and-evaluator-v0.3.tgz":
                if not is_verified(item, source):
                    raise AssertionError(f"qasper/{item.path} does not match its SHA-256")
                with tarfile.open(source) as archive:
                    inside = archive.extractfile("qasper_evaluator.py")
                    if inside is None:
                        raise AssertionError("qasper_evaluator.py is missing from its archive")
                    target = into / "qasper" / "qasper_evaluator.py"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(inside.read())


def tat_cases(items):
    cases = []
    other_scale = {"": "million", "thousand": "", "million": "thousand", "percent": ""}
    for item in items:
        answer, kind, scale = item["answers"][0], item["meta"]["answer_type"], item["meta"]["scale"]
        truth = {"answer": answer, "answer_type": kind, "scale": scale}
        given = answer if isinstance(answer, list) else str(answer)
        predictions = [
            (given, scale),
            (given, ""),
            (given, other_scale.get(scale, "")),
            ("", scale),
        ]
        if isinstance(answer, list):
            predictions += [(answer[::-1], scale), (answer[:1], scale), (["wrong"], scale)]
        else:
            number = float(answer)
            predictions += [
                (f"{number:,}", scale),
                (f"({abs(number)})", scale),
                (f"{number}%", ""),
                (str(round(number / 100, 4)), ""),
                (f"{number} million", ""),
                (str(round(number, 1)), scale),
            ]
        cases += [[prediction, pred_scale, truth] for prediction, pred_scale in predictions]
    return cases + TAT_EDGES


def longdoc_cases(items):
    cases = []
    for item in items:
        answer, kind = item["answers"][0], item["meta"]["answer_format"]
        predictions = [answer, str(answer), str(answer).upper(), "wrong", ""]
        if isinstance(answer, list):
            # An extra item of the same kind: the official script needs one kind per list
            extra = {key: "extra" for key in answer[0]} if isinstance(answer[0], dict) else "extra"
            predictions += [answer[::-1], answer[:1], [*answer, extra], json.dumps(answer)]
        text = str(answer)
        predictions += [text[: max(1, len(text) // 2)], f"{text} (page 3)", f"${text}"]
        number = m.longdoc_clean(answer)
        if m.longdoc_is_float(number):
            value = float(number)
            predictions += [str(value * 1.005), str(value * 1.02), str(value / 100), f"{value}%"]
        cases += [[answer, prediction, kind] for prediction in predictions]
    return cases + LONGDOC_EDGES


def ours(name, case):
    rule = m.ANSWER_RULES.get(name, m.SQUAD)
    if name == "tatdqa":
        prediction, scale, truth = case
        found = m.tat_scores(
            prediction, scale, truth["answer"], truth["answer_type"], truth["scale"]
        )
        return list(found)
    if name == "longdocurl":
        return [m.longdoc_score(*case)]
    prediction, refs = case
    f1 = m.word_f1(prediction, refs, rule)
    return [f1] if name == "qasper" else [m.exact_match(prediction, refs, rule), f1]


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    if shutil.which("uv") is None:
        pytest.fail("uv is needed to run the official scorers")
    code = tmp_path_factory.mktemp("scorers")
    copy_scorer_files(public_dir(), code)
    items = {name: dev_items(name) for name in ("musique", "2wikimultihopqa", "qasper", "mkqa")}
    # The official MuSiQue answer scores count only answerable questions
    items["musique"] = [item for item in items["musique"] if item["answerable"]]
    cases = {name: answer_cases(rows) for name, rows in items.items()}
    cases["tatdqa"] = tat_cases(dev_items("tatdqa"))
    cases["longdocurl"] = longdoc_cases(dev_items("longdocurl"))
    command = ["uv", "run", "--isolated", "--no-project", "--python", "3.12"]
    command += [part for package in PACKAGES for part in ("--with", package)]
    # -B: no .pyc files are written next to the copies
    command += ["python", "-I", "-B", "-c", OFFICIAL, str(code), str(public_dir())]
    done = subprocess.run(
        command, input=json.dumps(cases), capture_output=True, text=True, check=False, timeout=1800
    )
    assert done.returncode == 0, done.stderr[-3000:]
    return cases, json.loads(done.stdout), items


@pytest.mark.parametrize(
    "name", ["qasper", "musique", "2wikimultihopqa", "mkqa", "tatdqa", "longdocurl"]
)
def test_our_scores_equal_the_official_scores(results, name):
    cases, official, _ = results
    found = [ours(name, case) for case in cases[name]]
    differ = [
        (case, mine, theirs)
        for case, mine, theirs in zip(cases[name], found, official[name], strict=True)
        if mine != pytest.approx(theirs, abs=1e-12)
    ]
    assert len(cases[name]) > 100
    assert not differ, f"{len(differ)} of {len(cases[name])} differ, first: {differ[:3]}"


def test_our_references_equal_the_official_references(results):
    _, official, items = results
    for item in items["2wikimultihopqa"]:
        key = item["id"].removeprefix("2wikimultihopqa:")
        assert sorted(set(item["answers"])) == official["2wiki_gold"][key], item["id"]
    for item in items["qasper"]:
        key = item["id"].removeprefix("qasper:")
        assert sorted(item["answers"]) == official["qasper_gold"][key], item["id"]
    for item in items["mkqa"]:
        key = item["id"].removeprefix("mkqa:")
        assert sorted(item["answers"]) == official["mkqa_gold"][key], item["id"]
        # mkqa_eval.py counts a question as answerable unless its only reference is ""
        assert item["answerable"] == (official["mkqa_gold"][key] != [""]), item["id"]
    for item in items["musique"]:
        key = item["id"].removeprefix("musique:").removesuffix(":answerable")
        assert sorted(item["answers"]) == official["musique_gold"][key], item["id"]


def test_a_changed_scorer_file_stops_the_check_before_it_runs(tmp_path):
    # Links to every scorer file, then one of them replaced by a copy with one byte more
    root, data = public_dir(), tmp_path / "data"
    for dataset in load_catalog().datasets:
        for item in dataset.files:
            if item.path.startswith("scorer/") or item.path.startswith("qasper-test"):
                target = data / dataset.name / item.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(root / dataset.name / item.path)
    copy_scorer_files(data, tmp_path / "first")
    # The run folder holds only the checked sources, no cached .pyc files
    assert not list((tmp_path / "first").rglob("*.pyc"))
    changed = data / "tatdqa" / "scorer" / "tatqa_utils.py"
    text = changed.read_bytes()
    changed.unlink()
    changed.write_bytes(text + b"\n")
    with pytest.raises(AssertionError, match="tatdqa/scorer/tatqa_utils.py does not match"):
        copy_scorer_files(data, tmp_path / "second")
