# Unit tests for llm_client. A small local HTTP server stands in for the model server,
# so no model is needed.

import json
import queue
import sys
import threading
import time
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import mlflow
import pytest
import yaml
from pydantic import ValidationError

from mrag import llm_client, tracing
from mrag.config import PROJECT_ROOT
from mrag.llm_client import (
    InputTooLongError,
    LLMError,
    ModelRef,
    ModelServerError,
    ModelUnavailableError,
    NotSupportedError,
    OpenAIServerClient,
    TransformersClient,
)

MODELS = {
    role: ModelRef(name=f"{role}-model") for role in ("main", "helper", "embedding", "reranker")
}


class FakeServer:
    def __init__(self):
        self.requests = []  # (path, body) of every request
        self.replies = {}  # path -> (status, content type, body bytes)
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                server.requests.append((self.path, json.loads(self.rfile.read(length))))
                status, content_type, body = server.replies[self.path]
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def reply(self, path, body, status=200):
        self.replies[path] = (status, "application/json", json.dumps(body).encode())

    def reply_stream(self, path, events):
        text = "".join(f"data: {json.dumps(event)}\n\n" for event in events) + "data: [DONE]\n\n"
        self.replies[path] = (200, "text/event-stream", text.encode())


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.httpd.shutdown()


@pytest.fixture
def client(server):
    return OpenAIServerClient(server.url, MODELS, timeout=10, max_retries=0)


def completion(content, reasoning=None):
    message = {"role": "assistant", "content": content}
    if reasoning is not None:
        message["reasoning_content"] = reasoning
    return {
        "id": "1",
        "object": "chat.completion",
        "created": 0,
        "model": "main-model",
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


def test_models_file_is_valid():
    profiles = llm_client.load_models()
    assert profiles["mac"].backend == "openai_server"
    assert set(profiles["mac"].models) == {"main", "helper", "embedding", "reranker", "judge"}
    assert profiles["demo"].backend == "transformers"
    assert len(profiles["demo"].models["main"].revision or "") == 40


def test_invalid_models_file_is_rejected(tmp_path):
    path = tmp_path / "models.yaml"
    path.write_text("mac:\n  backend: openai_server\n  models: {main: a}\n  extra: 1\n")
    with pytest.raises(LLMError, match="not valid"):
        llm_client.load_models(path)


def test_every_mac_model_is_pinned():
    for role, ref in llm_client.load_models()["mac"].models.items():
        assert ref.source and len(ref.revision or "") == 40, role
        assert ref.files, role


def test_ci_model_is_pinned_to_one_file():
    # The CI workflow downloads exactly this one file and checks its SHA-256
    ci = llm_client.load_models()["ci"]
    assert ci.backend == "openai_server"
    assert set(ci.models) == {"main"}
    ref = ci.models["main"]
    assert ref.source and len(ref.revision or "") == 40
    assert len(ref.files) == 1


def test_gpu_profile_is_a_pinned_kaggle_candidate():
    # The gpu profile names the candidate in configs/gpu_candidates.yaml that serves it, with
    # the same model files, so a GPU job starts exactly the measured server and model
    path = PROJECT_ROOT / "configs" / "gpu_candidates.yaml"
    candidates = yaml.safe_load(path.read_text())["candidates"]
    gpu = llm_client.load_models()["gpu"]
    assert gpu.backend == "openai_server"
    assert set(gpu.models) == {"main", "judge"}
    for role, ref in gpu.models.items():
        candidate = candidates[ref.name]
        assert candidate["platform"] == "kaggle", role
        assert (ref.source, ref.revision, ref.files) == (
            candidate["source"],
            candidate["revision"],
            candidate["files"],
        ), role


def test_llama_swap_loads_exactly_the_pinned_files():
    # The two config files must name the same model files, from the pinned revision
    swap = yaml.safe_load((PROJECT_ROOT / "configs" / "llama-swap.yaml").read_text())
    for role, ref in llm_client.load_models()["mac"].models.items():
        paths = [word for word in swap["models"][ref.name]["cmd"].split() if word.endswith(".gguf")]
        assert sorted(path.rsplit("/", 1)[1] for path in paths) == sorted(ref.files), role
        for path in paths:
            if ref.converted_locally:
                assert path.startswith("${env.MRAG_MODELS_DIR}/"), path
            else:
                assert f"/snapshots/{ref.revision}/" in path, path


def test_model_file_paths(tmp_path):
    downloaded = ModelRef(name="qwen3.5-9b", source="unsloth/Qwen3.5-9B-GGUF", revision="abc")
    converted = ModelRef(name="qwen3-vl-reranker-2b", converted_locally=True)
    assert llm_client.model_file(downloaded, "m.gguf", tmp_path / "hf", tmp_path / "models") == (
        tmp_path
        / "hf"
        / "hub"
        / "models--unsloth--Qwen3.5-9B-GGUF"
        / "snapshots"
        / "abc"
        / "m.gguf"
    )
    assert llm_client.model_file(converted, "r.gguf", tmp_path / "hf", tmp_path / "models") == (
        tmp_path / "models" / "r.gguf"
    )


def test_short_file_fingerprint_is_refused():
    with pytest.raises(ValidationError, match="not a full SHA-256"):
        ModelRef(name="m", files={"m.gguf": "abc123"})


def test_profile_without_models_is_reported():
    llm_client.get_client.cache_clear()
    with pytest.raises(LLMError, match="no models"):
        llm_client.get_client("company")


def test_image_part_is_a_data_url():
    part = llm_client.image_part(b"abc")
    assert part == {"type": "image_url", "image_url": {"url": "data:image/png;base64,YWJj"}}


def test_chat_sends_thinking_switch_and_schema(server, client):
    server.reply("/v1/chat/completions", completion('{"city": "Stockholm"}', reasoning="hmm"))
    schema = {"type": "object", "properties": {"city": {"type": "string"}}}
    result = client.chat([{"role": "user", "content": "Where?"}], json_schema=schema, max_tokens=50)
    path, body = server.requests[-1]
    assert path == "/v1/chat/completions"
    assert body["model"] == "main-model"
    assert body["max_tokens"] == 50
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["response_format"]["json_schema"]["schema"] == schema
    assert result.text == '{"city": "Stockholm"}'
    assert result.reasoning == "hmm"
    assert result.usage == llm_client.Usage(12, 3)
    assert result.finish_reason == "stop"


def test_chat_uses_role_model(server, client):
    server.reply("/v1/chat/completions", completion("ok"))
    client.chat([{"role": "user", "content": "hi"}], role="helper", thinking=True)
    body = server.requests[-1][1]
    assert body["model"] == "helper-model"
    assert body["chat_template_kwargs"] == {"enable_thinking": True}
    assert "response_format" not in body


def test_chat_stream_yields_answer_pieces(server, client):
    def event(**delta):
        return {
            "id": "1",
            "object": "chat.completion.chunk",
            "created": 0,
            "model": "main-model",
            "choices": [{"index": 0, "delta": delta}],
        }

    server.reply_stream(
        "/v1/chat/completions",
        [
            event(role="assistant"),
            event(reasoning_content="thinking"),
            event(content="Hel"),
            event(content="lo"),
        ],
    )
    pieces = list(client.chat_stream([{"role": "user", "content": "hi"}]))
    assert pieces == ["Hel", "lo"]
    assert server.requests[-1][1]["stream"] is True


def test_embed_keeps_input_order(server, client):
    server.reply(
        "/v1/embeddings",
        {
            "object": "list",
            "model": "embedding-model",
            "data": [
                {"object": "embedding", "index": 1, "embedding": [0.0, 1.0]},
                {"object": "embedding", "index": 0, "embedding": [1.0, 0.0]},
            ],
            "usage": {"prompt_tokens": 4, "total_tokens": 4},
        },
    )
    assert client.embed(["a", "b"]) == [[1.0, 0.0], [0.0, 1.0]]
    assert server.requests[-1][1]["model"] == "embedding-model"


def test_rerank_returns_best_first(server, client):
    server.reply(
        "/v1/rerank",
        {"results": [{"index": 0, "relevance_score": 0.2}, {"index": 1, "relevance_score": 0.9}]},
    )
    results = client.rerank("q", ["d0", "d1"])
    assert [(r.index, r.score) for r in results] == [(1, 0.9), (0, 0.2)]
    assert server.requests[-1][1] == {
        "model": "reranker-model",
        "query": "q",
        "documents": ["d0", "d1"],
    }


def test_too_long_input_has_its_own_error(server, client):
    # Error body as llama-server sends it
    server.reply(
        "/v1/chat/completions",
        {
            "error": {
                "code": 400,
                "type": "exceed_context_size_error",
                "message": "request (2153 tokens) exceeds the available context size (2048 tokens)",
            }
        },
        status=400,
    )
    with pytest.raises(InputTooLongError):
        client.chat([{"role": "user", "content": "long"}])


def test_server_failure_is_a_server_error(server, client):
    server.reply(
        "/v1/chat/completions", {"error": {"code": 500, "message": "Compute error."}}, status=500
    )
    with pytest.raises(ModelServerError):
        client.chat([{"role": "user", "content": "hi"}])


def test_unreachable_server_is_reported():
    unreachable = OpenAIServerClient("http://127.0.0.1:9/v1", MODELS, timeout=2, max_retries=0)
    with pytest.raises(ModelUnavailableError):
        unreachable.chat([{"role": "user", "content": "hi"}])


def test_missing_role_is_reported(server):
    only_main = OpenAIServerClient(server.url, {"main": ModelRef(name="m")}, max_retries=0)
    with pytest.raises(LLMError, match="No model for role 'embedding'"):
        only_main.embed(["a"])


def test_transformers_backend_refuses_what_it_lacks():
    local = TransformersClient({"main": ModelRef(name="unused")})
    with pytest.raises(NotSupportedError):
        local.chat([{"role": "user", "content": "hi"}], json_schema={"type": "object"})
    with pytest.raises(NotSupportedError):
        local.embed(["a"])
    with pytest.raises(NotSupportedError):
        local.rerank("q", ["d"])


class FakeStreamer:
    # Works like TextIteratorStreamer of transformers 5.22: text goes through a queue, end()
    # sends the stop signal and a wait longer than the timeout raises queue.Empty
    def __init__(self, tokenizer, skip_prompt=False, timeout=None, **decode_kwargs):
        self.text_queue = queue.Queue()
        self.timeout = timeout

    def on_finalized_text(self, text, stream_end=False):
        self.text_queue.put(text, timeout=self.timeout)
        if stream_end:
            self.text_queue.put(None, timeout=self.timeout)

    def end(self):
        self.on_finalized_text("", stream_end=True)

    def __iter__(self):
        return self

    def __next__(self):
        value = self.text_queue.get(timeout=self.timeout)
        if value is None:
            raise StopIteration
        return value


class FakeModel:
    # Generates like transformers: one text piece per token, the stopping rules checked after
    # each token and end() at the finish. It can also fail at once or stay silent
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.tokens = 0
        self.finished = threading.Event()
        self.release = threading.Event()

    def generate(self, *, streamer, stopping_criteria, max_new_tokens, **kwargs):
        try:
            if self.behaviour == "fail":
                raise RuntimeError("CUDA out of memory")
            if self.behaviour == "silent":
                self.release.wait(10)
            else:
                for token in range(max_new_tokens):
                    streamer.on_finalized_text(f"t{token} ")
                    self.tokens += 1
                    time.sleep(0.001)
                    if all(stopping_criteria(FakeIds(), None)):
                        break
            streamer.end()
        finally:
            self.finished.set()


class FakeIds:
    shape = (1, 5)
    device = "cpu"


class FakeRules(list):
    # Like StoppingCriteriaList: a sequence is done when any of its rules says so
    def __call__(self, ids, scores):
        return [any(flags) for flags in zip(*(rule(ids, scores) for rule in self), strict=True)]


@pytest.fixture
def local_model(monkeypatch):
    # The Transformers client with a fake model. Fake transformers and torch modules give it
    # the streamer and the stopping rules, so the test runs without the demo group
    transformers = types.ModuleType("transformers")
    transformers.TextIteratorStreamer = FakeStreamer
    transformers.StoppingCriteria = object
    transformers.StoppingCriteriaList = FakeRules
    torch = types.ModuleType("torch")
    torch.bool = bool
    torch.full = lambda shape, value, dtype, device: [dtype(value)] * shape[0]
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setitem(sys.modules, "torch", torch)

    def make(behaviour):
        model = FakeModel(behaviour)
        client = TransformersClient({"main": ModelRef(name="m")})
        processor = types.SimpleNamespace(tokenizer=None)
        monkeypatch.setattr(client, "load", lambda role: (processor, model))
        monkeypatch.setattr(client, "inputs", lambda *args: {})
        return client, model

    return make


def within(seconds, work):
    # Runs work in a thread and fails the test instead of hanging when it does not end in time
    outcome = {}

    def run():
        try:
            outcome["value"] = work()
        except Exception as error:  # noqa: BLE001
            outcome["error"] = error

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(seconds)
    assert not thread.is_alive(), f"still running after {seconds} s"
    return outcome


QUESTION = [{"role": "user", "content": "hi"}]


def test_transformers_stream_gives_the_pieces(local_model):
    client, model = local_model("write")
    outcome = within(5, lambda: "".join(client.chat_stream(QUESTION, max_tokens=3)))
    assert outcome == {"value": "t0 t1 t2 "}
    assert model.tokens == 3


def test_transformers_stream_raises_when_the_model_fails(local_model):
    client, _ = local_model("fail")
    outcome = within(5, lambda: list(client.chat_stream(QUESTION)))
    assert isinstance(outcome["error"], LLMError)
    assert "failed while writing: CUDA out of memory" in str(outcome["error"])


def test_transformers_stream_keeps_to_the_time_limit(local_model):
    client, model = local_model("silent")
    outcome = within(5, lambda: list(client.chat_stream(QUESTION, timeout=0.2)))
    model.release.set()
    assert isinstance(outcome["error"], ModelUnavailableError)
    assert "no text within 0.2 s" in str(outcome["error"])


def test_transformers_stream_stops_generating_when_closed(local_model):
    # Without the stopping rule the model would write all 5,000 tokens after the close
    client, model = local_model("write")
    stream = client.chat_stream(QUESTION, max_tokens=5000)
    assert within(5, lambda: next(stream)) == {"value": "t0 "}
    stream.close()
    assert model.finished.wait(5)
    assert model.tokens < 100


def last_trace():
    trace_id = mlflow.get_last_active_trace_id()
    mlflow.flush_trace_async_logging()
    return mlflow.get_trace(trace_id)


def test_chat_is_traced_with_its_tokens(store, server, client):
    server.reply("/v1/chat/completions", completion("Stockholm"))
    with tracing.request("chat", {"question": "Where?"}) as totals:
        client.chat([{"role": "user", "content": "Where?"}])
    span = next(span for span in last_trace().data.spans if span.span_type == "CHAT_MODEL")
    assert (totals.model_calls, totals.input_tokens, totals.output_tokens) == (1, 12, 3)
    assert span.attributes["mrag.model"] == "main-model"
    assert span.outputs == "Stockholm"


def test_chat_stream_asks_for_and_records_token_counts(store, server, client):
    def event(**delta):
        return {
            "id": "1",
            "object": "chat.completion.chunk",
            "created": 0,
            "model": "main-model",
            "choices": [{"index": 0, "delta": delta}],
        }

    # With include_usage the server sends the counts in a last chunk without choices
    usage = {
        "id": "1",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": "main-model",
        "choices": [],
        "usage": {"prompt_tokens": 9, "completion_tokens": 2, "total_tokens": 11},
    }
    server.reply_stream("/v1/chat/completions", [event(content="Hel"), event(content="lo"), usage])
    with tracing.request("chat", {"question": "hi"}) as totals:
        assert list(client.chat_stream([{"role": "user", "content": "hi"}])) == ["Hel", "lo"]
    assert server.requests[-1][1]["stream_options"] == {"include_usage": True}
    assert (totals.input_tokens, totals.output_tokens) == (9, 2)
    assert last_trace().info.token_usage == {
        "input_tokens": 9,
        "output_tokens": 2,
        "total_tokens": 11,
    }


def test_embed_and_rerank_count_as_model_calls_without_tokens(store, server, client):
    server.reply(
        "/v1/embeddings",
        {
            "object": "list",
            "model": "embedding-model",
            "data": [{"object": "embedding", "index": 0, "embedding": [1.0, 0.0]}],
            "usage": {"prompt_tokens": 4, "total_tokens": 4},
        },
    )
    server.reply("/v1/rerank", {"results": [{"index": 0, "relevance_score": 0.9}]})
    with tracing.request("qa", {"question": "q"}) as totals:
        client.embed(["a"])
        client.rerank("q", ["d0"])
    types = [span.span_type for span in last_trace().data.spans]
    assert types == ["CHAIN", "EMBEDDING", "RERANKER"]
    assert (totals.model_calls, totals.input_tokens, totals.output_tokens) == (2, 0, 0)
