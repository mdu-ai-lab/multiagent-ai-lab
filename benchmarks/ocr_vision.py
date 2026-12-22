# OCR test on Kaggle: the document vision model reads the pages of benchmarks/ocr_test.py and
# writes reads/vision.jsonl in the same form as the engines on the Mac. benchmarks/ocr_test.py
# score then scores it on the Mac, with the same true text and the same rules.
# The model is Qwen3.5-9B on vLLM with 2 x T4. The vLLM build and the model files come from the
# project at COMMIT: vLLM from the lock in ops/vllm-server and the model of the CANDIDATE in
# configs/gpu_candidates.yaml, each weight file checked against its pinned SHA-256.
# It runs as a Kaggle script with the GPU T4 x2, the internet on and the private dataset with
# the pages as input (the PNG files, pages.jsonl and sources.json of data/ocr-test, public data
# only). Only the Python standard library, so it runs in Kaggle's own Python.
# The pages are read one at a time, after one warm-up read, as on the Mac. A page the server
# refuses or that takes too long is saved as failed and an answer cut off at MAX_TOKENS as
# partial. Both stay in the scores. When the server itself stops, the job stops.
# The reads, the server log, the package list and run.json (settings, machine and times) go to
# /kaggle/working/ocr, the output of the script, also when the job stops early.
# PAGES = None reads every page. A list of page IDs reads only those (a pilot).

import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from base64 import b64encode
from pathlib import Path
from typing import Any

# The full ID of a pushed commit with ops/vllm-server and configs/gpu_candidates.yaml
COMMIT = "f58f931fa8bf8626924ac59692485ae72c484fcc"
CANDIDATE = "kaggle-vllm-9b-16bit"
PAGES: list[str] | None = None

REPO_URL = "https://github.com/mdu-ai-lab/multiagent-ai-lab.git"
# The same uv version as CI
UV_VERSION = "0.13.7"
INPUT = Path("/kaggle/input")
# Large files (code, environment and model) that are not kept
WORK = Path("/kaggle/tmp/mrag")
OUTPUT = Path("/kaggle/working/ocr")

# The largest image the model sees, in pixels. The model's own processor scales a larger image
# down and keeps its shape. Every Swedish page (3.9 million pixels) is below it. Only large
# receipt photos (up to 10 million pixels) are made smaller. One image is then at most 4,096
# tokens, so the server's memory check and the context below stay within 2 x T4
MAX_PIXELS = 2048 * 2048
# The model processor's own smallest image, kept as it is
MIN_PIXELS = 65536
# The longest answer. A full Swedish page needs about 1,000 tokens
MAX_TOKENS = 4096
# Room for one image, the question and the longest answer
CONTEXT = 12288
READY_SECONDS = 1800
PAGE_SECONDS = 600
PNG_DATA = "data:image/png;base64,"
PROMPT = (
    "Write out all the text in this image exactly as it is printed, line by line from top to "
    "bottom and from left to right within a line. Write only the text, with no comments and "
    "no formatting."
)


def run(command: list[Any], cwd: Path | None = None) -> None:
    # Shows the command and its output and stops the job when it fails
    print("$", " ".join(map(str, command)), flush=True)
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)


def output(command: list[Any], cwd: Path | None = None) -> str:
    result = subprocess.run(
        [str(part) for part in command], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_pages(pages: list[str] | None) -> tuple[Path, list[dict[str, Any]]]:
    # The dataset folder (found by its pages.jsonl wherever Kaggle mounts it) and the pages
    found = sorted(INPUT.rglob("pages.jsonl"))
    if len(found) != 1:
        raise RuntimeError(f"expected one pages.jsonl under {INPUT}, found {len(found)}")
    folder = found[0].parent
    records = [json.loads(line) for line in found[0].read_text().splitlines() if line.strip()]
    if pages is not None:
        known = {record["id"] for record in records}
        if not set(pages) <= known:
            raise RuntimeError(f"unknown pages: {sorted(set(pages) - known)}")
        records = [record for record in records if record["id"] in pages]
    missing = [r["file"] for r in records if not (folder / r["file"]).is_file()]
    if missing or not (folder / "sources.json").is_file():
        raise RuntimeError(f"the dataset misses files, for example {(missing or ['sources'])[0]}")
    return folder, records


def gpus() -> list[dict[str, str]]:
    query = "--query-gpu=name,driver_version,memory.total"
    lines = output(["nvidia-smi", query, "--format=csv,noheader"]).splitlines()
    fields = [line.split(", ") for line in lines]
    return [{"name": n, "driver": d, "memory": m} for n, d, m in fields]


def install_vllm() -> tuple[str, Path, Path]:
    # The code at COMMIT and vLLM from its lock. Returns uv, the folder of the programs of
    # vLLM's environment and the code folder
    repo = WORK / "repo"
    run([sys.executable, "-m", "pip", "install", "--quiet", f"uv=={UV_VERSION}"])
    uv = output([sys.executable, "-c", "import uv; print(uv.find_uv_bin())"])
    if not repo.exists():
        run(["git", "clone", "--quiet", REPO_URL, repo])
    run(["git", "-C", repo, "fetch", "--quiet", "origin", COMMIT])
    run(["git", "-C", repo, "checkout", "--quiet", "--detach", COMMIT])
    if output(["git", "-C", repo, "rev-parse", "HEAD"]) != COMMIT:
        raise RuntimeError("the code folder is not at COMMIT")
    os.environ["UV_CACHE_DIR"] = str(WORK / "uv-cache")
    run([uv, "sync", "--frozen"], cwd=repo / "ops" / "vllm-server")
    return uv, repo / "ops" / "vllm-server" / ".venv" / "bin", repo


def load_candidate(programs: Path, repo: Path) -> tuple[dict[str, Any], str]:
    # The candidate and the pinned vLLM version, read with the YAML reader of vLLM's environment
    code = (
        "import json, sys, yaml; data = yaml.safe_load(open(sys.argv[1]));"
        "print(json.dumps([data['candidates'][sys.argv[2]], data['servers']['vllm']['version']]))"
    )
    path = repo / "configs" / "gpu_candidates.yaml"
    candidate, version = json.loads(output([programs / "python", "-c", code, path, CANDIDATE]))
    return candidate, version


def download_model(candidate: dict[str, Any], programs: Path) -> Path:
    # All files of the pinned revision, which is a commit and cannot change. Each weight file is
    # then checked against its SHA-256 in gpu_candidates.yaml
    folder = WORK / "models" / candidate["source"].replace("/", "--") / candidate["revision"]
    hf = [programs / "hf", "download", candidate["source"], "--revision", candidate["revision"]]
    run([*hf, "--local-dir", folder])
    for name, digest in candidate["files"].items():
        found = sha256(folder / name)
        if found != digest:
            raise RuntimeError(f"{name}: SHA-256 {found} differs from the pinned {digest}")
    print("All weight files match their pinned SHA-256", flush=True)
    return folder


def server_command(programs: Path, model: Path, settings: dict[str, Any], port: int) -> list[str]:
    size = {"longest_edge": MAX_PIXELS, "shortest_edge": MIN_PIXELS}
    return [
        str(programs / "vllm"), "serve", str(model), "--served-model-name", CANDIDATE,
        "--host", "127.0.0.1", "--port", str(port), "--dtype", settings["dtype"],
        "--tensor-parallel-size", str(settings["gpus"]), "--max-model-len", str(CONTEXT),
        "--max-num-seqs", str(settings["max_num_seqs"]),
        # One image per question and no video, so the memory check measures one largest image
        "--limit-mm-per-prompt", json.dumps({"image": 1, "video": 0}),
        "--mm-processor-kwargs", json.dumps({"images_kwargs": {"size": size}}),
    ]  # fmt: skip


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def wait_until_ready(port: int, server: subprocess.Popen[bytes], log: Path) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < READY_SECONDS:
        if server.poll() is not None:
            tail = "\n".join(log.read_text(errors="replace").splitlines()[-60:])
            raise RuntimeError(f"the server stopped with exit code {server.returncode}:\n{tail}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5):
                return time.perf_counter() - start
        except OSError:
            time.sleep(5)
    raise RuntimeError(f"the server was not ready after {READY_SECONDS} s")


def request_body(image: bytes) -> dict[str, Any]:
    url = PNG_DATA + b64encode(image).decode()
    return {
        "model": CANDIDATE,
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        # The answer is the text itself, without a written-out chain of thought first
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": PROMPT},
                ],
            }
        ],
    }


def outcome(answer: dict[str, Any]) -> dict[str, Any]:
    # The text and the outcome of an answer: complete when the model ended by itself, partial
    # when it was cut off at MAX_TOKENS
    choice = answer["choices"][0]
    reason = choice.get("finish_reason")
    status = {"stop": "complete", "length": "partial"}.get(reason, "failed")
    usage = answer.get("usage") or {}
    return {
        "text": str(choice["message"].get("content") or ""),
        "status": status,
        "errors": [] if status != "failed" else [f"finish reason {reason}"],
        "tokens_in": usage.get("prompt_tokens"),
        "tokens_out": usage.get("completion_tokens"),
    }


def read_page(port: int, path: Path) -> dict[str, Any]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(request_body(path.read_bytes())).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=PAGE_SECONDS) as response:
            return outcome(json.load(response))
    except urllib.error.HTTPError as error:
        # The server refused this page, for example because it is too large
        message = f"HTTP {error.code}: {error.read().decode(errors='replace')[:500]}"
        return {"text": "", "status": "failed", "errors": [message]}
    except TimeoutError:
        return {"text": "", "status": "failed", "errors": [f"no answer in {PAGE_SECONDS} s"]}


def read_pages(port: int, server: subprocess.Popen[bytes], folder: Path, pages: list[Any]) -> None:
    out = OUTPUT / "reads" / "vision.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    # One warm-up read, so the first page's time holds no start-up work
    read_page(port, folder / pages[0]["file"])
    machine = f"{platform.system()} {platform.machine()}"
    with out.open("w") as handle:
        for page in pages:
            started = time.perf_counter()
            record = read_page(port, folder / page["file"])
            seconds = time.perf_counter() - started
            if server.poll() is not None:
                raise RuntimeError(f"the server stopped with exit code {server.returncode}")
            record = {"id": page["id"], "seconds": round(seconds, 3), "machine": machine} | record
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"{page['id']} {seconds:.1f} s {record['status']}", flush=True)


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    info: dict[str, Any] = {"commit": COMMIT, "candidate": CANDIDATE, "pages": PAGES}
    info |= {"max_pixels": MAX_PIXELS, "max_tokens": MAX_TOKENS, "context": CONTEXT}
    info |= {"prompt": PROMPT, "seconds": {}}
    log = OUTPUT / "vllm.log"
    server = None
    try:
        folder, pages = find_pages(PAGES)
        info["pages_sha256"] = sha256(folder / "pages.jsonl")
        info["gpus"] = gpus()
        if len(info["gpus"]) != 2:
            raise RuntimeError(f"2 GPUs are needed, {len(info['gpus'])} found")
        free = shutil.disk_usage(WORK).free
        print(f"{len(pages)} pages, {len(info['gpus'])} GPUs, {free / 1e9:.0f} GB free", flush=True)
        uv, programs, repo = install_vllm()
        candidate, version = load_candidate(programs, repo)
        found = output([programs / "vllm", "--version"])
        if found != version:
            raise RuntimeError(f"vLLM {found} found, {version} pinned")
        info |= {"vllm": found, "revision": candidate["revision"]}
        info["settings"] = candidate["settings"]
        packages = output([uv, "pip", "list", "--python", programs / "python"])
        (OUTPUT / "packages.txt").write_text(packages + "\n")
        started = time.perf_counter()
        model = download_model(candidate, programs)
        info["seconds"]["download"] = round(time.perf_counter() - started, 1)
        port = free_port()
        command = server_command(programs, model, candidate["settings"], port)
        info["server_command"] = command[1:]
        print("$", " ".join(command), flush=True)
        environment = os.environ | {"HF_HUB_OFFLINE": "1"}
        with log.open("ab") as handle:
            server = subprocess.Popen(
                command, stdout=handle, stderr=subprocess.STDOUT, env=environment
            )
        info["seconds"]["load"] = round(wait_until_ready(port, server, log), 1)
        print(f"Server ready after {info['seconds']['load']} s", flush=True)
        started = time.perf_counter()
        read_pages(port, server, folder, pages)
        info["seconds"]["read"] = round(time.perf_counter() - started, 1)
        info["finished"] = True
    except Exception as error:
        info["error"] = f"{type(error).__name__}: {error}"[:2000]
        raise
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=60)
            except subprocess.TimeoutExpired:
                server.kill()
        (OUTPUT / "run.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
