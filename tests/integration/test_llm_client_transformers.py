# Real chat through the transformers backend with a small model (Qwen3.5-0.8B, about 1.8 GB,
# downloaded once into HF_HOME). Needs the demo dependency group:
#   uv run --group demo pytest -m transformers

import threading
import time

import pytest

from mrag.config import get_settings
from mrag.llm_client import ModelRef, TransformersClient, image_part

pytest.importorskip("transformers", minversion="5.22.1")
pytestmark = pytest.mark.transformers

SMALL_MODEL = ModelRef(
    name="Qwen/Qwen3.5-0.8B", revision="2fc06364715b967f1860aea9cf38778875588b17"
)
QUESTION = [
    {"role": "user", "content": "What is the capital of Sweden? Answer in one short sentence."}
]


@pytest.fixture(scope="module")
def client():
    hf_home = get_settings().hf_home
    return TransformersClient({"main": SMALL_MODEL}, cache_dir=hf_home / "hub" if hf_home else None)


def test_text_chat(client):
    result = client.chat(QUESTION, max_tokens=60)
    assert "Stockholm" in result.text
    assert result.reasoning == ""


def test_chat_stream(client):
    assert "Stockholm" in "".join(client.chat_stream(QUESTION, max_tokens=60))


def generating():
    return [thread for thread in threading.enumerate() if thread.name.endswith("(generate)")]


def test_closing_the_stream_stops_the_generation(client):
    # Asked for a long text and closed after the first piece, the model must stop within
    # seconds instead of writing all 2,000 tokens in the background
    long_text = [{"role": "user", "content": "Write a long story about the sea."}]
    stream = client.chat_stream(long_text, max_tokens=2000)
    assert next(stream)
    assert generating()
    stream.close()
    deadline = time.monotonic() + 10
    while generating() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not generating()


def test_image_chat(client, red_blue_png):
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "Which two colours are in this picture? One short sentence.",
                },
                image_part(red_blue_png),
            ],
        }
    ]
    text = client.chat(messages, max_tokens=60).text.lower()
    assert "red" in text and "blue" in text
