# Testing status

| Field | Value |
|---|---|
| Purpose | What has actually been tested |
| Status | Proposed |
| Last updated | 2026-12-22 |
| Source of truth | [WORK_PLAN.md](../WORK_PLAN.md) v1.10 |
| Related documents | [Test plan](../09-testing/test-plan.md) |

> Implementation status: see docs/WORK_PLAN.md, section 1 (current state). Test results are in docs/HANDOVER.md.

| Category | Count |
|---|---|
| Tests that exist | 878 |
| Tests inspected (latest recorded) | 878 |
| Tests executed (latest recorded run of each suite) | 874 |
| Tests passed (latest recorded run of each suite) | 874 |
| Tests failed | 0 |
| Tests missing | All other planned tests (see test plan) |

On 22 December 2026 on phase-3 after step 3.3 (before the commit): 878 tests exist. 844 passed in this round on the Mac: 826 unit tests (new ones for the character error rate, the OCR test scores and outcome counts, the vision model script on Kaggle, the OCR engine of each profile and the end of the two accepted advisories for Pillow and transformers) and the 18 Docling tests with uv run --group ingest pytest -m docling (new ones check that the setting MRAG_OCR_ENGINE gives each of the three engines its settings and cache folder and that a changed or missing EasyOCR model file is never loaded). The 28 Mac tests were not run again (last passed 21 December 2026). They do not read files. The table counts the latest run of each suite, so it also holds the 28 Mac tests and the 2 CI model tests (last passed 21 December 2026 in CI). The 4 transformers tests were not run again (last passed 5 December 2026).

On 21 December 2026 on phase-3 after step 3.2 (before the commit): 853 tests exist. 847 passed in this round on the Mac: 805 unit tests, the 14 Docling tests with uv run --group ingest pytest -m docling and Docling's models (a sample file of each type, the type and page checks and the kill-and-restart test with real reading) and the 28 Mac tests with the model server and MLflow. The 28 Mac tests ran before the last fixes in parse.py and worker.py, which they do not use. The table counts the latest run of each suite, so it also holds the 2 CI model tests (last passed 21 December 2026 in CI). The 4 transformers tests were not run again (last passed 5 December 2026).

On 21 December 2026 at f418bb1 (phase-3 after step 3.1): 797 tests exist. 763 unit tests passed on the Mac and in CI. The 28 Mac tests passed on the Mac with the model server and MLflow. The 2 CI model tests passed in CI. The file with the 4 transformers tests is skipped without the demo packages. They were not run again (last passed 5 December 2026).

On 13 December 2026 at 0271ae9 (main after version 0.2.0 and the package updates): 741 tests exist. 707 unit tests passed on the Mac and in CI. The 28 Mac tests passed on the Mac with the model server and MLflow. The 2 CI model tests passed in CI. The file with the 4 transformers tests is skipped without the demo packages. They were not run again (last passed 5 December 2026).

On 8 December 2026: 649 tests: 616 unit tests (81 for the evaluation metrics, 68 for the evaluation runner, 44 for login, passwords and sessions, 41 for the test sets, 34 for the chat page, 27 for the model client, 25 for the page server, its security headers and the login and sign-up pages, 23 for the saved chats, 23 for the backup, 22 for the evaluation gate, 20 for the GPU smoke test, 19 for the GPU evaluation job, 19 for the evaluation datasets, 14 for the health check, 14 for the app database, 14 for the admin panel, 12 for tracing, 12 for the API, 11 for the dashboard, 11 for the harness settings and context, 11 for the result check, 10 for the GPU notebooks, 9 for harness.run(), 8 for the result import, 8 for the admin commands, 7 for starting the MLflow server, 7 for the GPU candidates, 6 for the demo, 5 for prompts, 4 for the files of the demo Space, 4 for the result export, 3 for the imports between the layers), 2 CI model tests with llama.cpp and Qwen3.5-0.8B, 27 Mac tests (8 with the model server, 2 also with the MLflow server, 6 for the model files, 3 for the API and the harness, 8 for the official scorers) and 4 with the transformers backend. On 8 December 2026 the 616 unit tests and the 8 official scorer tests passed on the Mac on phase-2. The unit tests and the 2 CI model tests passed in CI on phase-2 at 07c66d8. The unit tests and the 2 CI model tests passed in CI on main for version 0.1.1. The 19 Mac tests passed on the Mac on 4 December 2026 with MLflow 3.18.0. The 4 transformers tests passed on the Mac on 5 December 2026 with transformers 5.22.2 and torch 2.13.0. Mac tests run only with uv run pytest -m mac. CI model tests run only with uv run pytest -m ci_model. The transformers tests run only with uv run --group demo pytest -m transformers. A deliberately failing test on a test branch turned CI red (step 1.4). The GPU smoke test ran on Kaggle and Colab (step 1.5). A real answer streamed through the API on the Mac (step 1.6). The dashboard went live on GitHub Pages (step 1.7). The demo chat page ran on the Mac with make demo and answered on its ZeroGPU Space (step 1.8). The health check opened an issue for a wrong address (step 1.9). A streamed answer from the main model appeared in the chat page in the browser and a member could not open another user's chat or the admin panel (step 1.10). All files of the 15 evaluation datasets were downloaded and verified on the Mac (steps 2.1 and 2.2). Steps 0.1 to 0.6, 1.2 to 1.10 and 2.1 were also checked with the verification loop (rules C12, C13), see docs/HANDOVER.md. The evaluation runner ran 100 MKQA dev questions twice through the chat route on the Mac and scored the saved answers again with identical numbers (step 2.3). The baselines without documents ran on the Mac and in the gpu profile on Kaggle with 2 T4 GPUs and every Mac run scored again with identical numbers (step 2.4). Update this file at the end of every step.
