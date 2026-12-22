# Unit tests for benchmarks/ocr_vision.py, the reading of the OCR test pages by the vision model
# on Kaggle: the question to the model, the outcome of an answer, the server command and the
# pages it finds. No server runs here.

import base64
import importlib.util
import json
from pathlib import Path

import pytest

from mrag.config import PROJECT_ROOT

# benchmarks/ is a tools folder, not a package, so the script is loaded from its file path
spec = importlib.util.spec_from_file_location(
    "ocr_vision", PROJECT_ROOT / "benchmarks" / "ocr_vision.py"
)
ocr_vision = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ocr_vision)


def test_the_question_sends_the_image_and_turns_thinking_off():
    body = ocr_vision.request_body(b"png bytes")
    image, question = body["messages"][0]["content"]
    assert (
        image["image_url"]["url"]
        == "data:image/png;base64," + base64.b64encode(b"png bytes").decode()
    )
    assert question["text"] == ocr_vision.PROMPT
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["temperature"] == 0


def answer(reason, content="TOTAL 10"):
    return {
        "choices": [{"finish_reason": reason, "message": {"content": content}}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 5},
    }


def test_an_answer_cut_off_at_the_token_limit_is_partial():
    assert ocr_vision.outcome(answer("stop")) == {
        "text": "TOTAL 10",
        "status": "complete",
        "errors": [],
        "tokens_in": 900,
        "tokens_out": 5,
    }
    assert ocr_vision.outcome(answer("length"))["status"] == "partial"
    failed = ocr_vision.outcome(answer("abort", content=None))
    assert (failed["status"], failed["text"], failed["errors"]) == (
        "failed",
        "",
        ["finish reason abort"],
    )


def test_the_server_reads_one_capped_image_with_the_pinned_settings():
    settings = {"dtype": "float16", "gpus": 2, "max_num_seqs": 16}
    command = ocr_vision.server_command(Path("bin"), Path("model"), settings, 8000)
    flags = dict(zip(command[3::2], command[4::2], strict=False))
    assert command[:3] == ["bin/vllm", "serve", "model"]
    assert flags["--dtype"] == "float16"
    assert flags["--tensor-parallel-size"] == "2"
    assert json.loads(flags["--limit-mm-per-prompt"]) == {"image": 1, "video": 0}
    size = json.loads(flags["--mm-processor-kwargs"])["images_kwargs"]["size"]
    assert size["longest_edge"] == 2048 * 2048
    # The largest image is about 4,096 tokens, so the image and the longest answer fit
    assert ocr_vision.MAX_PIXELS // 32**2 + ocr_vision.MAX_TOKENS < ocr_vision.CONTEXT


def test_find_pages_reads_the_dataset_and_a_pilot_list(tmp_path, monkeypatch):
    folder = tmp_path / "datasets" / "pages"
    folder.mkdir(parents=True)
    pages = [{"id": "cord:0", "file": "cord-000.png"}, {"id": "sv:0", "file": "sv-00.png"}]
    (folder / "pages.jsonl").write_text("".join(json.dumps(p) + "\n" for p in pages))
    (folder / "sources.json").write_text("{}")
    for page in pages:
        (folder / page["file"]).write_bytes(b"png")
    monkeypatch.setattr(ocr_vision, "INPUT", tmp_path)
    assert ocr_vision.find_pages(None) == (folder, pages)
    assert ocr_vision.find_pages(["sv:0"])[1] == pages[1:]
    with pytest.raises(RuntimeError, match="unknown pages"):
        ocr_vision.find_pages(["sv:9"])
    (folder / "sv-00.png").unlink()
    with pytest.raises(RuntimeError, match="misses files"):
        ocr_vision.find_pages(None)
