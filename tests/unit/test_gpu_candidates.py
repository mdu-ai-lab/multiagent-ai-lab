# Checks configs/gpu_candidates.yaml: every candidate names a known platform and server and
# every download is pinned, so the GPU notebooks never fetch an unchecked file. Also checks
# that CI accepts a known advisory only while a lock holds a version it affects.

import re
import tomllib

import yaml

from mrag.config import PROJECT_ROOT

CANDIDATES = yaml.safe_load((PROJECT_ROOT / "configs" / "gpu_candidates.yaml").read_text())
SHA256 = re.compile(r"[0-9a-f]{64}")
CI = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text()
# Setuptools advisories that CI accepts for the vLLM lock (reasons in ci.yml) and the
# setuptools version that fixes each one (from the advisory data on osv.dev)
ACCEPTED_SETUPTOOLS = {
    "PYSEC-2026-3447": (83, 0, 0),
    "GHSA-h35f-9h28-mq5c": (83, 0, 0),
    "GHSA-xmj3-9gf7-h52w": (84, 1, 0),
}
# orjson advisories that CI accepts on the platform and vLLM lines (reasons in ci.yml). No
# release fixes them yet, so they stay open up to the last affected version 3.13.0
ACCEPTED_ORJSON = {"PYSEC-2026-4403", "PYSEC-2026-4404", "PYSEC-2026-4405", "PYSEC-2026-4406"}
ORJSON_LAST_AFFECTED = (3, 13, 0)
# Pillow advisory that CI accepts on all three lines (reasons in ci.yml). No release fixes it
# yet, so it stays open up to the last affected version 13.0.0
ACCEPTED_PILLOW = {"CVE-2026-137940"}
PILLOW_LAST_AFFECTED = (13, 0, 0)
# transformers advisory that CI accepts on the vLLM line (reasons in ci.yml) and its fix
ACCEPTED_TRANSFORMERS = {"CVE-2026-145808": (5, 25, 0)}


def version_parts(version: str) -> tuple[int, ...]:
    parts = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    assert parts, f"unexpected version {version!r}"
    return tuple(int(part) for part in parts.groups())


def still_needed(setuptools: str | None) -> set[str]:
    # The advisories that are still open for this setuptools version. None: no setuptools
    if setuptools is None:
        return set()
    version = version_parts(setuptools)
    return {advisory for advisory, fixed in ACCEPTED_SETUPTOOLS.items() if version < fixed}


def orjson_still_needed(orjson: str | None) -> set[str]:
    # The orjson advisories that are still open for this version. None: no orjson
    if orjson is None or version_parts(orjson) > ORJSON_LAST_AFFECTED:
        return set()
    return set(ACCEPTED_ORJSON)


def pillow_still_needed(pillow: str | None) -> set[str]:
    # The Pillow advisory is still open for this version. None: no Pillow
    if pillow is None or version_parts(pillow) > PILLOW_LAST_AFFECTED:
        return set()
    return set(ACCEPTED_PILLOW)


def transformers_still_needed(transformers: str | None) -> set[str]:
    # The transformers advisories that are still open for this version. None: no transformers
    if transformers is None:
        return set()
    version = version_parts(transformers)
    return {advisory for advisory, fixed in ACCEPTED_TRANSFORMERS.items() if version < fixed}


def lock_versions(folder) -> dict[str, str]:
    lock = tomllib.loads((folder / "uv.lock").read_text())
    return {package["name"]: package["version"] for package in lock["package"]}


def ignored_by_audit() -> dict[str, set[str]]:
    # The advisories that each pip-audit line of CI ignores, by the file it checks
    ignored = {}
    for line in CI.splitlines():
        if "pip-audit" in line and not line.strip().startswith(("#", "-")):
            target = re.search(r"\$RUNNER_TEMP/(\S+?\.txt)", line)
            assert target, line
            ignored[target.group(1)] = set(re.findall(r"--ignore-vuln (\S+)", line))
    return ignored


def test_llama_cpp_build_is_pinned():
    llama_cpp = CANDIDATES["servers"]["llama_cpp"]
    assert re.fullmatch(r"b\d+", llama_cpp["release"])
    assert llama_cpp["files"]
    for name, digest in llama_cpp["files"].items():
        assert llama_cpp["release"] in name, name
        assert SHA256.fullmatch(digest), name


def test_vllm_version_is_pinned():
    assert re.fullmatch(r"\d+\.\d+\.\d+", CANDIDATES["servers"]["vllm"]["version"])


def test_vllm_lock_matches_the_pinned_version():
    # The notebooks install vLLM from ops/vllm-server. A new version there needs the same
    # version here, so it is smoke-tested again before it is used
    version = CANDIDATES["servers"]["vllm"]["version"]
    folder = PROJECT_ROOT / "ops" / "vllm-server"
    project = tomllib.loads((folder / "pyproject.toml").read_text())
    assert project["project"]["dependencies"] == [f"vllm=={version}"]
    lock = tomllib.loads((folder / "uv.lock").read_text())
    assert {package["name"]: package["version"] for package in lock["package"]}["vllm"] == version
    python = (PROJECT_ROOT / ".python-version").read_text()
    assert (folder / ".python-version").read_text() == python


def test_ci_accepts_advisories_only_while_they_are_open():
    # CI may ignore an advisory only on the audit line of a lock that holds a version it
    # affects: setuptools and transformers for the vLLM lock, orjson for the platform and vLLM
    # locks and Pillow for all three locks
    platform = lock_versions(PROJECT_ROOT)
    mlflow = lock_versions(PROJECT_ROOT / "ops" / "mlflow-server")
    vllm = lock_versions(PROJECT_ROOT / "ops" / "vllm-server")
    assert ignored_by_audit() == {
        "platform.txt": orjson_still_needed(platform.get("orjson"))
        | pillow_still_needed(platform.get("pillow")),
        "mlflow-server.txt": orjson_still_needed(mlflow.get("orjson"))
        | pillow_still_needed(mlflow.get("pillow")),
        "vllm-server.txt": still_needed(vllm.get("setuptools"))
        | orjson_still_needed(vllm.get("orjson"))
        | pillow_still_needed(vllm.get("pillow"))
        | transformers_still_needed(vllm.get("transformers")),
    }
    commands = [
        line
        for line in CI.splitlines()
        if "--ignore-vuln" in line and not line.strip().startswith("#")
    ]
    assert all("pip-audit" in line for line in commands)


def test_each_setuptools_exception_ends_with_its_fix():
    assert still_needed("80.10.2") == set(ACCEPTED_SETUPTOOLS)
    assert still_needed("83.0.0") == {"GHSA-xmj3-9gf7-h52w"}
    assert still_needed("84.1.0") == set()
    assert still_needed(None) == set()


def test_every_candidate_is_pinned():
    servers = {"llama_cpp", "vllm"}
    for key, candidate in CANDIDATES["candidates"].items():
        assert candidate["platform"] in {"kaggle", "colab"}, key
        assert candidate["server"] in servers, key
        assert key.startswith(f"{candidate['platform']}-"), key
        assert re.fullmatch(r"[0-9a-f]{40}", candidate["revision"]), key
        assert candidate["settings"]["gpus"] == (2 if candidate["platform"] == "kaggle" else 1), key
        assert candidate["files"], key
        for name, digest in candidate["files"].items():
            assert SHA256.fullmatch(digest), f"{key}: {name}"


def test_each_platform_compares_both_servers_on_the_9b_model():
    # The smoke test compares vLLM and llama.cpp on the same model on each platform
    sources_9b = {"Qwen/Qwen3.5-9B", "unsloth/Qwen3.5-9B-GGUF"}
    for platform in ("kaggle", "colab"):
        servers = {
            candidate["server"]
            for candidate in CANDIDATES["candidates"].values()
            if candidate["platform"] == platform and candidate["source"] in sources_9b
        }
        assert servers == {"llama_cpp", "vllm"}, platform


def test_each_orjson_exception_ends_with_its_fix():
    assert orjson_still_needed("3.13.0") == ACCEPTED_ORJSON
    assert orjson_still_needed("3.13.1") == set()
    assert orjson_still_needed(None) == set()


def test_each_pillow_exception_ends_with_its_fix():
    assert pillow_still_needed("13.0.0") == ACCEPTED_PILLOW
    assert pillow_still_needed("13.0.1") == set()
    assert pillow_still_needed(None) == set()


def test_each_transformers_exception_ends_with_its_fix():
    assert transformers_still_needed("5.20.2") == set(ACCEPTED_TRANSFORMERS)
    assert transformers_still_needed("5.25.0") == set()
    assert transformers_still_needed(None) == set()
