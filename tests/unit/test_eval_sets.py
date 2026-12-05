# Unit tests for src/mrag/eval_sets.py with small made-up files in the formats of the real
# datasets. The real build runs on the downloaded data in data/public/.

import csv
import gzip
import hashlib
import json
import random
from collections import defaultdict

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from pydantic import ValidationError

from mrag import eval_data, eval_sets


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def qasper_answer(**fields):
    answer = {
        "unanswerable": False,
        "extractive_spans": [],
        "yes_no": None,
        "free_form_answer": "",
        "evidence": [],
    }
    return {"answer": answer | fields}


@pytest.fixture
def root(tmp_path):
    # QASPER: one paper in dev and one in test, each with its own question ids
    dev = tmp_path / "qasper/qasper-train-dev-v0.3/qasper-dev-v0.3.json"
    test = tmp_path / "qasper/qasper-test-and-evaluator-v0.3/qasper-test-v0.3.json"
    for path, paper_id in ((dev, "P1"), (test, "P2")):
        first = [
            qasper_answer(extractive_spans=["X", "Y"], evidence=["p1"]),
            qasper_answer(unanswerable=True),
        ]
        none = [qasper_answer(unanswerable=True)]
        qas = [
            {"question_id": f"{paper_id}q1", "question": "Which data?", "answers": first},
            {"question_id": f"{paper_id}q2", "question": "Is it?", "answers": none},
        ]
        paper = {"title": "T", "abstract": "A", "full_text": [], "qas": qas}
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({paper_id: paper}))
    # MuSiQue-Full: every id twice, answerable and unanswerable. As in the real data the twins
    # have different answer paragraphs. A distractor article that is never an answer is shown
    # to every question. The unanswerable twin of question 0 shares its answer article with
    # question 1, so the two questions must end in one group
    rows = []
    for number in range(40):
        twin = "T1" if number == 0 else f"U{number}"
        for answerable, article in ((True, f"T{number}"), (False, twin)):
            rows.append(
                {
                    "id": f"2hop__{number}_1",
                    "question": f"Q{number}",
                    "answer": "A",
                    "answer_aliases": ["a"],
                    "answerable": answerable,
                    "paragraphs": [
                        {"idx": 0, "title": "Distractor", "is_supporting": False},
                        {"idx": 1, "title": article, "is_supporting": True},
                    ],
                }
            )
    write_jsonl(tmp_path / "musique/musique_data_v1.0/data/musique_full_v1.0_dev.jsonl", rows)
    # 2WikiMultihopQA: questions 0 and 1 share an answer article
    wiki = []
    for number in range(10):
        title = "Shared" if number < 2 else f"Own{number}"
        wiki.append(
            {
                "_id": f"w{number}",
                "question": f"Q{number}",
                "answer": "A",
                "answer_id": "Q1" if number == 0 else "Q9",
                "type": "compositional",
                "supporting_facts": [[title, 0]],
                "context": [[title, ["text."]], ["Distractor", ["other."]]],
            }
        )
    wiki_path = tmp_path / "2wikimultihopqa/data_ids/data_ids/dev.json"
    wiki_path.parent.mkdir(parents=True)
    wiki_path.write_text(json.dumps(wiki))
    # Q1 has another name and the answer itself, Q9 has no entry
    aliases = {"Q_id": "Q1", "aliases": ["A", "Alpha"], "demonyms": ["Alphan"]}
    write_jsonl(wiki_path.parent / "id_aliases.json", [aliases])
    # ScandiQA: the same article in both official files
    for name, number in (("val.jsonl", 1), ("test.jsonl", 2)):
        write_jsonl(
            tmp_path / "scandiqa-sv" / name,
            [
                {
                    "id": number,
                    "question": "Vem?",
                    "answer": "",
                    "has_answer": False,
                    "title_en": "Same",
                }
            ],
        )
    # SweFAQ inside the SuperLim folder layout
    faq = tmp_path / "swefaq/SuperLim-2.0.5/SuperLim-2.0.5/swefaq"
    for split, category in (("dev", 1), ("test", 2)):
        write_jsonl(
            faq / f"swefaq_{split}.jsonl",
            [
                {
                    "question": "Hur?",
                    "candidate_answers": ["a", "b"],
                    "label": 1,
                    "category_id": category,
                    "meta": {"category": "c", "source": "s"},
                }
            ],
        )
    # FLEURS: tab separated, a quote mark inside the sentence
    for split, sentence in (("dev", "10"), ("test", "20")):
        audio = tmp_path / "fleurs-sv" / split / split
        audio.mkdir(parents=True)
        (audio / f"{sentence}1.wav").write_bytes(b"")
        line = f'{sentence}\t{sentence}1.wav\tHan sa "hej"\than sa hej\th a n\t16000\tMALE\n'
        (tmp_path / "fleurs-sv" / f"{split}.tsv").write_text(line)
    # CORD: Parquet with the ground truth as a JSON text
    (tmp_path / "cord").mkdir()
    for name in ("validation-00000-of-00001.parquet", "test-00000-of-00001.parquet"):
        truth = json.dumps({"gt_parse": {"total": {"total_price": "10"}}})
        pq.write_table(pa.table({"ground_truth": [truth, truth]}), tmp_path / "cord" / name)
    return tmp_path


def test_every_builder_matches_a_dataset_of_the_download_list():
    names = [dataset.name for dataset in eval_data.load_catalog().datasets]
    assert set(eval_sets.BUILDERS) == set(names)


def test_the_hash_split_is_fixed_and_near_twenty_percent():
    keys = [f"doc{number}" for number in range(10000)]
    first = [eval_sets.in_dev("x", key) for key in keys]
    assert first == [eval_sets.in_dev("x", key) for key in keys]
    assert 0.18 < sum(first) / len(keys) < 0.22


def test_qasper_references_follow_the_official_scorer(root):
    items = eval_sets.build_dataset("qasper", root)
    first = next(item for item in items["dev"] if item.id == "qasper:P1q1")
    assert first.answers == ["X, Y", "Unanswerable"]
    assert first.answerable is True
    assert first.evidence == ["p1"]
    only_none = next(item for item in items["dev"] if item.id == "qasper:P1q2")
    assert only_none.answerable is False


def test_musique_pairs_stay_in_one_split(root):
    sets = eval_sets.build_dataset("musique", root)
    for split in ("dev", "test"):
        ids = [item.source.locator.split("#")[0] for item in sets[split]]
        assert all(ids.count(question) == 2 for question in ids)
    assert len(sets["dev"]) + len(sets["test"]) == 80
    # The answer article of an unanswerable twin also joins groups
    groups = {item.source.locator.split("#")[0]: item.group for item in sets["dev"] + sets["test"]}
    assert groups["2hop__0_1"] == groups["2hop__1_1"] == "2hop__0_1"


def test_musique_evidence_names_the_paragraph_and_dev_holds_a_fifth(root):
    sets = eval_sets.build_dataset("musique", root)
    first = next(item for item in sets["test"] if item.answerable)
    assert first.evidence == ["paragraph 1"]
    assert first.meta["evidence_titles"] == "T" + first.id.split("__")[1].split("_")[0]
    # 8 of the 40 question pairs: whole groups fill dev up to 20%
    assert len(sets["dev"]) == 16


def test_2wiki_questions_sharing_an_answer_article_stay_together(root):
    sets = eval_sets.build_dataset("2wikimultihopqa", root)
    items = {item.id: item for item in sets["dev"] + sets["test"]}
    first, second = items["2wikimultihopqa:w0"], items["2wikimultihopqa:w1"]
    assert first.split == second.split and first.group == second.group == "w0"
    assert items["2wikimultihopqa:w5"].group == "w5"


def test_2wiki_answers_hold_the_aliases_the_official_scorer_accepts(root):
    sets = eval_sets.build_dataset("2wikimultihopqa", root)
    items = {item.id: item for item in sets["dev"] + sets["test"]}
    # The answer first, then its other names once each
    assert items["2wikimultihopqa:w0"].answers == ["A", "Alpha", "Alphan"]
    assert items["2wikimultihopqa:w1"].answers == ["A"]


def made_up_multi_hop(seed):
    # 300 questions with two answer articles each from a pool of 120 and three distractors
    # from the same pool, so groups form and distractors cross between them
    rng = random.Random(seed)
    pool = [f"A{number}" for number in range(120)]
    answers = {f"q{number:03d}": set(rng.sample(pool, 2)) for number in range(300)}
    articles = {question: found | set(rng.sample(pool, 3)) for question, found in answers.items()}
    return answers, articles


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_no_article_holding_a_test_answer_is_seen_in_dev(seed):
    answers, articles = made_up_multi_hop(seed)
    kept = eval_sets.article_split("x", answers, articles)
    dev = [question for question, (split, _) in kept.items() if split == "dev"]
    test = [question for question, (split, _) in kept.items() if split == "test"]
    test_answers = set().union(*(answers[question] for question in test))
    assert all(not (articles[question] & test_answers) for question in dev)
    # Groups are never split between dev and test
    groups = defaultdict(set)
    for split, group in kept.values():
        groups[group].add(split)
    assert all(len(found) == 1 for found in groups.values())
    # Dev never takes more than 20%, every test question is kept and the result is fixed
    assert len(dev) <= 0.2 * len(answers)
    assert len(test) + len(dev) <= len(answers)
    assert kept == eval_sets.article_split("x", answers, articles)


def test_a_dev_question_showing_a_test_answer_article_is_left_out():
    # p1 and p2 share an answer article, so they form one group of two. q0 to q9 are single
    # questions. With 12 questions dev may take at most 2.4, so whole groups decide
    answers = {"p1": {"P"}, "p2": {"P"}} | {f"q{n}": {f"Q{n}"} for n in range(10)}
    articles = {question: set(found) for question, found in answers.items()}
    kept = eval_sets.article_split("x", answers, articles)
    dev = [question for question, (split, _) in kept.items() if split == "dev"]
    assert dev
    # Show one test answer article to every question: each dev question must then be left out
    in_test = next(question for question, (split, _) in kept.items() if split == "test")
    test_article = min(answers[in_test])
    shown = {question: found | {test_article} for question, found in articles.items()}
    again = eval_sets.article_split("x", answers, shown)
    assert [question for question, (split, _) in again.items() if split == "dev"] == []
    assert len(again) == len(answers) - len(dev)


def test_scandiqa_is_split_again_by_article(root):
    sets = eval_sets.build_dataset("scandiqa-sv", root)
    splits = {item.split for item in sets["dev"] + sets["test"]}
    assert len(splits) == 1
    assert all(item.answers == [] and not item.answerable for item in sets["dev"] + sets["test"])


def mkqa_row(example_id, question):
    answers = {"sv": [{"type": "entity", "text": "a", "aliases": []}]}
    return {"example_id": example_id, "queries": {"sv": question}, "answers": answers}


def test_mkqa_takes_the_scandiqa_side_and_keeps_the_same_text_together(tmp_path):
    # The ids and the article are chosen so that the hash of each id alone gives the other side
    side = eval_sets.hashed_split
    title = next(f"A{n}" for n in range(100) if side("scandiqa-sv", f"A{n}") != side("mkqa", "1"))
    other = next(n for n in range(3, 100) if side("mkqa", str(n)) != side("mkqa", "2"))
    write_jsonl(
        tmp_path / "scandiqa-sv/val.jsonl",
        [{"id": 1, "question": "Vem?", "answer": "", "has_answer": False, "title_en": title}],
    )
    write_jsonl(tmp_path / "scandiqa-sv/test.jsonl", [])
    rows = [
        mkqa_row(1, "Vem var det?"),
        mkqa_row(2, "Var ligger X?"),
        mkqa_row(other, "var ligger x"),
    ]
    rows.append(mkqa_row(999, "VEM"))
    (tmp_path / "mkqa").mkdir()
    with gzip.open(tmp_path / "mkqa" / "mkqa.jsonl.gz", "wt", encoding="utf-8") as handle:
        handle.writelines(json.dumps(row) + "\n" for row in rows)
    sets = eval_sets.build_dataset("mkqa", tmp_path)
    split = {item.id: item.split for item in sets["dev"] + sets["test"]}
    # mkqa:1 is linked by its id only (other text), mkqa:999 by its text only (other id)
    assert split["mkqa:1"] == split["mkqa:999"] == side("scandiqa-sv", title)
    assert split["mkqa:2"] == split[f"mkqa:{other}"]


def test_mkqa_references_follow_the_official_scorer(tmp_path):
    # An answer without text stands for no answer: "" as mkqa_eval.py reads it
    rows = [
        mkqa_row(1, "Vem?") | {"answers": {"sv": [{"type": "unanswerable", "text": None}]}},
        mkqa_row(2, "Hur?") | {"answers": {"sv": [{"type": "long_answer", "text": None}]}},
        mkqa_row(3, "Var?")
        | {"answers": {"sv": [{"type": "entity", "text": "Paris", "aliases": ["Paree", "Paris"]}]}},
    ]
    (tmp_path / "mkqa").mkdir()
    with gzip.open(tmp_path / "mkqa" / "mkqa.jsonl.gz", "wt", encoding="utf-8") as handle:
        handle.writelines(json.dumps(row) + "\n" for row in rows)
    write_jsonl(tmp_path / "scandiqa-sv/val.jsonl", [])
    write_jsonl(tmp_path / "scandiqa-sv/test.jsonl", [])
    sets = eval_sets.build_dataset("mkqa", tmp_path)
    items = {item.id: item for item in sets["dev"] + sets["test"]}
    assert (items["mkqa:1"].answers, items["mkqa:1"].answerable) == ([""], False)
    assert (items["mkqa:2"].answers, items["mkqa:2"].answerable) == ([""], False)
    assert items["mkqa:2"].meta["answer_types"] == "long_answer"
    assert (items["mkqa:3"].answers, items["mkqa:3"].answerable) == (["Paris", "Paree"], True)


def test_tatdqa_leaves_out_dev_pages_of_a_report_in_test(tmp_path):
    def report(uid, source):
        question = {
            "uid": f"q{uid}",
            "question": "How much?",
            "answer": "1",
            "answer_type": "span",
            "scale": "",
            "derivation": "",
        }
        return {"doc": {"uid": uid, "page": 1, "source": source}, "questions": [question]}

    folder = tmp_path / "tatdqa"
    for split, uid in (("dev", "d1"), ("dev", "d2"), ("test", "t0"), ("test", "t1")):
        pdfs = folder / f"tatdqa_docs_{split}" / split
        pdfs.mkdir(parents=True, exist_ok=True)
        (pdfs / f"{uid}.pdf").write_bytes(b"")
    dev = [report("d1", "shared_2019.pdf"), report("d2", "own_2019.pdf")]
    (folder / "tatdqa_dataset_dev.json").write_text(json.dumps(dev))
    test = [report("t0", "first_2019.pdf"), report("t1", "shared_2019.pdf")]
    (folder / "tatdqa_dataset_test_gold.json").write_text(json.dumps(test))
    sets = eval_sets.build_dataset("tatdqa", tmp_path)
    assert [item.id for item in sets["dev"]] == ["tatdqa:qd2"]
    assert [(item.id, item.group) for item in sets["test"]] == [
        ("tatdqa:qt0", "first_2019.pdf"),
        ("tatdqa:qt1", "shared_2019.pdf"),
    ]


def test_peersum_leaves_out_a_dev_copy_of_a_test_paper(tmp_path):
    def paper(paper_id, label, title, abstract):
        return {
            "paper_id": paper_id,
            "paper_title": title,
            "paper_abstract": abstract,
            "paper_acceptance": "accept",
            "meta_review": "m",
            "label": label,
            "review_ids": ["r"],
            "review_ratings": [5],
        }

    method = "measure the uncertainty of a classifier with a nonparametric estimate of its labels"
    other = "learn graphs of molecules with attention over atoms bonds rings and their many shapes"
    write_jsonl(
        tmp_path / "peersum/peersum_huggingface.jsonl",
        [
            paper("iclr_a", "val", "Same Paper", "An abstract."),
            paper("iclr_b", "val", "Other Paper", "An abstract."),
            paper("iclr_c", "val", "Revised: paper", "The first abstract."),
            paper("nips_a", "test", "same paper", "An  abstract"),
            paper("nips_c", "test", "revised paper", "A rewritten abstract."),
            paper("iclr_d", "val", "Old name", f"We first show a fast way to {method}."),
            paper(
                "nips_d", "test", "New name", f"In this paper we propose a fast way to {method}."
            ),
            paper("iclr_e", "val", "Graph work", f"In this paper we propose to {other}."),
            paper("nips_2021_Z2LtauFNu2r", "val", "Filter bases", "A rewritten abstract."),
        ],
    )
    # iclr_a has the same title and abstract, iclr_c the same title and a revised abstract,
    # iclr_d a new title and most of the abstract. iclr_e shares only a stock phrase. The
    # nips_2021 paper is a copy found by reading
    sets = eval_sets.build_dataset("peersum", tmp_path)
    assert [item.id for item in sets["dev"]] == ["peersum:iclr_b", "peersum:iclr_e"]
    assert [item.id for item in sets["test"]] == [
        "peersum:nips_a",
        "peersum:nips_c",
        "peersum:nips_d",
    ]


def test_swefaq_fleurs_and_cord_read_their_formats(root):
    faq = eval_sets.build_dataset("swefaq", root)
    assert faq["test"][0].choices == ["a", "b"] and faq["test"][0].correct == 1
    fleurs = eval_sets.build_dataset("fleurs-sv", root)
    assert fleurs["dev"][0].reference == 'Han sa "hej"'
    assert fleurs["dev"][0].meta["seconds"] == 1.0
    cord = eval_sets.build_dataset("cord", root)
    assert cord["test"][1].target == {"total": {"total_price": "10"}}
    assert cord["test"][1].source.locator == "row=1"


def test_a_document_in_both_splits_stops_the_build():
    item = {
        "dataset": "d",
        "language": "en",
        "route": "qa",
        "task": "qa",
        "group": "same",
        "question": "q",
        "source": eval_sets.Source(path="a", locator="b"),
    }
    items = [
        eval_sets.Item(id="d:1", split="dev", **item),
        eval_sets.Item(id="d:2", split="test", **item),
    ]
    with pytest.raises(eval_sets.SetError, match="in both dev and test"):
        eval_sets.check_groups("d", items)


def test_unknown_fields_are_refused():
    with pytest.raises(ValidationError):
        eval_sets.Source(path="a", locator="b", extra="c")


def make(number, answerable):
    return eval_sets.Item(
        id=f"d:{number}",
        dataset="d",
        split="dev",
        language="en",
        route="qa",
        task="qa",
        group=str(number),
        question="q",
        source=eval_sets.Source(path="a", locator=str(number)),
        answerable=answerable,
    )


def test_the_regression_set_keeps_the_mix_and_is_fixed():
    items = [make(number, number % 4 != 0) for number in range(1000)]
    chosen = eval_sets.regression(items, 400)
    assert len(chosen) == 400
    assert sum(not item.answerable for item in chosen) == 100
    assert [item.id for item in eval_sets.regression(items, 400)] == [item.id for item in chosen]
    assert eval_sets.regression(items[:10], 400) == items[:10]


def test_a_rebuild_is_byte_identical_and_verify_finds_a_change(root, tmp_path, capsys):
    names = ["qasper", "musique", "swefaq"]
    first = eval_sets.build(names, root, tmp_path / "one")
    second = eval_sets.build(names, root, tmp_path / "two")
    assert first == second
    assert (
        first["sets"]["musique"]["dev"]["items"] + first["sets"]["musique"]["test"]["items"] == 80
    )
    assert eval_sets.verify(first, tmp_path / "one") is True
    (tmp_path / "one" / "swefaq" / "test.jsonl").write_text("changed\n")
    assert eval_sets.verify(first, tmp_path / "one") is False
    assert "DIFFERENT  swefaq/test.jsonl" in capsys.readouterr().out


def test_govreport_sections_give_their_text_in_order():
    sections = {
        "paragraphs": ["one"],
        "subsections": [{"paragraphs": ["two"], "subsections": [{"paragraphs": ["three"]}]}],
    }
    assert eval_sets.text_of(sections) == "one\n\ntwo\n\nthree"


def test_a_question_id_used_twice_stops_the_build():
    with pytest.raises(eval_sets.SetError, match="used twice"):
        eval_sets.check_groups("d", [make(1, True), make(1, True)])


def test_the_regression_set_fills_its_size_when_quotas_have_remainders():
    # Three strata of 333 questions: each quota is 133.33, so one more must be added
    items = [make(number, True) for number in range(333)]
    items += [make(number, False) for number in range(333, 666)]
    items += [
        make(number, True).model_copy(update={"meta": {"answer_type": "x"}})
        for number in range(666, 999)
    ]
    assert len(eval_sets.regression(items, 400)) == 400


def fresh_row(number, verdict, question_type="fact", pages="2"):
    return [
        f"en-x-{number:02d}",
        "en",
        "arXiv x",
        pages,
        f"Question {number}?",
        "",
        "Not in the document" if question_type == "unanswerable" else "42",
        "Why",
        "number",
        question_type,
        "body",
        "quote",
        verdict,
        "",
    ]


def write_fresh(folder, rows, header=None):
    pdf = folder / "docs" / "en" / "x.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.write_bytes(b"%PDF-1.4 made-up document")
    document = {
        "document": "arXiv x",
        "file": "docs/en/x.pdf",
        "pages": 3,
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
    }
    (folder / "documents.json").write_text(json.dumps([document]))
    with (folder / "questions.csv").open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows([header or eval_sets.FRESH_COLUMNS, *rows])
    return folder


def test_fresh_keeps_only_rows_marked_correct(tmp_path):
    rows = [
        fresh_row(1, "correct"),
        fresh_row(2, "wrong"),
        fresh_row(3, "fix"),
        fresh_row(4, "Correct ", "unanswerable", ""),
    ]
    entries = eval_sets.build_fresh(write_fresh(tmp_path / "f", rows), tmp_path / "out")
    assert entries["test"]["items"] == 2 and entries["test"]["unanswerable"] == 1
    items = list(eval_sets.jsonl(tmp_path / "out/fresh/test.jsonl"))
    assert [item["id"] for item in items] == ["fresh:en-x-01", "fresh:en-x-04"]
    assert items[0]["answers"] == ["42"] and items[0]["evidence"] == ["page 2"]
    assert items[1]["answers"] == [] and items[1]["answerable"] is False
    assert {item["split"] for item in items} == {"test"}


def test_fresh_with_no_row_marked_correct_stops(tmp_path):
    folder = write_fresh(tmp_path, [fresh_row(1, "wrong"), fresh_row(2, "fix")])
    with pytest.raises(eval_sets.SetError, match="no row is marked correct"):
        eval_sets.build_fresh(folder, tmp_path / "out")


def test_fresh_sends_calculations_to_the_calc_route(tmp_path):
    rows = [fresh_row(1, "correct", "calculation"), fresh_row(2, "correct", "comparison")]
    items = list(eval_sets.fresh(write_fresh(tmp_path, rows)))
    assert [item.route for item in items] == ["calc", "qa"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("no verdict", "no verdict yet"),
        ("changed pdf", "missing or changed"),
        ("page outside", "page outside the document"),
        ("wrong header", "columns of questions.csv"),
        ("same id", "used twice"),
        ("no answer", "not complete"),
        ("no page", "has no page"),
        ("no quote", "not complete"),
        ("no question", "not complete"),
        ("unknown type", "unknown question type"),
        ("page as word", "not a number"),
        ("only a comma", "has no page"),
    ],
)
def test_bad_fresh_input_stops_the_build(tmp_path, change, message):
    rows = [fresh_row(1, "correct"), fresh_row(2, "" if change == "no verdict" else "correct")]
    if change == "page outside":
        rows[1] = fresh_row(2, "correct", pages="2, 4")
    if change in ("no page", "page as word", "only a comma"):
        pages = {"no page": "", "page as word": "two", "only a comma": ","}[change]
        rows[1] = fresh_row(2, "correct", pages=pages)
    if change == "unknown type":
        rows[1] = fresh_row(2, "correct", "opinion")
    # Columns 4, 6 and 11 hold the question, the short answer and the quote
    blank = {"no question": 4, "no answer": 6, "no quote": 11}
    if change in blank:
        rows[1][blank[change]] = " "
    if change == "same id":
        rows[1] = fresh_row(1, "wrong")
    header = [*eval_sets.FRESH_COLUMNS[:-1], "notes"] if change == "wrong header" else None
    folder = write_fresh(tmp_path, rows, header)
    if change == "changed pdf":
        (folder / "docs/en/x.pdf").write_bytes(b"%PDF-1.4 another document")
    with pytest.raises(eval_sets.SetError, match=message):
        list(eval_sets.fresh(folder))


def test_a_public_rebuild_keeps_the_fresh_entry():
    fresh_entry = {"test": {"items": 2, "unanswerable": 1, "sha256": "a"}}
    old = {"sets": {"fresh": fresh_entry, "qasper": {}}}
    manifest = eval_sets.with_local_sets({"sets": {"qasper": {"dev": {}}}}, old)
    assert manifest["sets"] == {"qasper": {"dev": {}}, "fresh": fresh_entry}
    assert eval_sets.with_local_sets({"sets": {}}, None) == {"sets": {}}


def test_verify_passes_a_local_set_that_is_not_on_this_computer(tmp_path, capsys):
    manifest = {"sets": {"fresh": {"test": {"items": 2, "unanswerable": 1, "sha256": "a"}}}}
    assert eval_sets.verify(manifest, tmp_path) is True
    assert "LOCAL" in capsys.readouterr().out
    (tmp_path / "fresh").mkdir()
    (tmp_path / "fresh" / "test.jsonl").write_text("changed\n")
    assert eval_sets.verify(manifest, tmp_path) is False
