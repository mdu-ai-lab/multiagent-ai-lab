# Acceptance test cases

| Field | Value |
|---|---|
| Purpose | One test case per plan step |
| Status | Proposed |
| Last updated | 2026-12-21 |
| Source of truth | [WORK_PLAN.md](../WORK_PLAN.md) v1.10 |
| Related documents | [Test plan](../09-testing/test-plan.md), [Traceability](../12-project-management/requirements-traceability.md) |

> Implementation status: see docs/WORK_PLAN.md, section 1 (current state). Test results are in docs/HANDOVER.md.

Copied from the done-when column of WORK_PLAN.md section 12. The plan stays the source of truth.

| ID | Step | Pass condition | Result |
|---|---|---|---|
| AT-0.1 | Project setup | uv run python -m mrag.config prints the settings. The repo is on GitHub with no data files. The local rules file is loaded at the start of each session. The uv check command (rule C13) prints the same numbers as the expected output for every Python file of this step. | Passed |
| AT-0.2 | Search database | Health check returns OK. Data is still there after a restart. | Passed |
| AT-0.3 | Mac model server | 5 test calls succeed: text chat, chat with an image, embedding, reranking and JSON output. | Passed |
| AT-0.4 | Measure the Mac | Peak RAM < 13 GB with main + embedding + reranker loaded. Settings saved in config. | Passed |
| AT-0.5 | Model client | The same test call works through the wrapper with the Mac profile. | Passed |
| AT-0.6 | Backup and sync | Backup runs. A file restored into a temp folder matches the original. Drive usage recorded. | Passed |
| AT-0.7 | Plan in the repo | docs/WORK_PLAN.md is on GitHub and shows Phase 0 progress. | Passed |
| AT-1.1 | GitHub workflow | First pull request merged with tag v0.0.1. A direct push to main is refused. | Passed |
| AT-1.2 | MLflow | A test run shows all fields. A trace shows each model call with time and tokens and the request totals. The export creates JSON files. | Passed |
| AT-1.3 | Versioning rules | Pick one old result and trace it to its exact versions. | Passed |
| AT-1.4 | CI pipeline | CI is green. A deliberately broken commit fails CI. | Passed |
| AT-1.5 | Free GPU profile | The smoke test runs on Kaggle and on Colab. The chosen GPU server and models and the GPU hours per job are recorded. The runs appear in the Mac's MLflow. | Passed |
| AT-1.6 | API-first skeleton | The API runs locally. All endpoint tests pass in CI. A chat answer streams through harness.run(). A unit test shows that the history never goes over the budget in any profile. An import test in CI shows that service.py, api.py and the route agents never create a model client (llm_client.get_client) or import the search or a tool directly and that no harness module imports them. | Passed |
| AT-1.7 | Live dashboard (CD) | The site URL works. A pushed change appears on it within minutes. Site size stays far below 1 GB. | Passed |
| AT-1.8 | Live demo (CD) | The Space URL works. A pushed change appears after the Space rebuilds. | Passed |
| AT-1.9 | Health checks | A deliberately wrong URL creates an issue. | Passed |
| AT-1.10 | Chat web page | pytest tests for pages, sign-up, login, roles, chat and admin pass in CI. A streamed answer from the main model appears in the browser. A member cannot open another user's chat or the admin panel. | Passed |
| AT-2.1 | Datasets | All datasets on the SSD. Every data card complete. | Passed |
| AT-2.2 | Test sets | A manifest lists counts and file hashes of every public test set and the fresh set. The set of own documents gets its entry when the group's documents are available (Q13). | Passed |
| AT-2.3 | Evaluation script | Scoring the same saved answers twice gives identical numbers. How many answers change when the same questions are asked twice is measured and reported. Where a dataset has an official scorer, it gives the same numbers as ours. | Passed 5 and 6 December 2026 on the Mac: rescore IDENTICAL on 3 runs (5, 100 and 100 questions), 0 of 100 MKQA dev answers changed when asked twice through the chat route (temperature 0, one question at a time) and selected answer-score functions of the pinned scorers of 6 datasets gave the same scores as ours on answers made from the dev references (8 Mac tests) |
| AT-2.4 | Baselines | Baseline tables saved in MLflow and shown on the dashboard. | Passed 8 December 2026: the route without documents on the 7 regression sets and the fresh set on the Mac and on the test sets of 5 datasets in the gpu profile on Kaggle, saved in the Mac's MLflow. The 12 published runs are in results/no_documents/ and a dashboard built from phase-2 shows each with its profile and split. The fresh run stays on the Mac. The public dashboard shows them after the merge to main |
| AT-2.5 | Judge | Agreement number reported. The results of the three reliability tests are reported. Scoring guide frozen and versioned. | Passed 13 December 2026: a person scored 20 answers of the 31B judge's runs on Kaggle (7 QASPER, 7 MuSiQue and 6 2WikiMultihopQA regression answers) independently, before looking at the comparison scores. Pass or fail agreed on 20 of 20 correctness and 7 of 7 faithfulness scores (data/annotations/judge/judge-check-31b-human.json). The three reliability tests on QASPER are reported in D53. The scoring guide configs/prompts/judge_system.txt is prompt version 1 with SHA-256 5438fbfcc112 in every judge run |
| AT-3.1 | Upload and background jobs | Kill the worker mid-job. After restart the job finishes. | Passed 21 December 2026 with stand-in processing: tests/unit/test_worker.py kills a real worker process in the middle of a job and a new worker finishes it (attempt 2). Passed again 21 December 2026 with real parsing: tests/integration/test_parse_docling.py kills a worker while Docling reads the pages of a 40-page PDF and a new worker reads all 40 pages (attempt 2) |
| AT-3.2 | Parse every file type | A sample file of each type parses correctly. | Passed 21 December 2026: tests/integration/test_parse_docling.py reads a sample file of each type (Word, PowerPoint, Excel, CSV, HTML, Markdown, text, PDF, PNG and JPG) made by the test with known content and checks its headings, text, lists and tables and the pages of PDF and PowerPoint. Unsupported and disguised types are refused at upload (tests/unit/test_versioning.py) |
| AT-3.3 | OCR test | Best engine chosen by numbers and set in config. | Passed 22 December 2026: benchmarks/ocr_test.py scored RapidOCR, EasyOCR and the text recognition built into macOS on 100 CORD receipts and 20 Swedish pages on the Mac and the vision model Qwen3.5-9B on Kaggle. The rule fixed before the run chose the text recognition built into macOS (D58). It is the default of the mac profile in src/mrag/config.py. The other profiles read with RapidOCR |
| AT-3.4 | Rich records | Heading path on ≥ 95% of text parts. Every part has a page and a box. | Not run |
| AT-3.5 | Versions and duplicates | Tests for duplicate, new version and delete pass. | Not run |
| AT-4.1 | Describe visuals | Every figure has a description linked to its page. | Not run |
| AT-4.2 | Parser comparison | Results table done. Winner set in config. | Not run |
| AT-4.3 | Prove it helps | Evidence found ≥ 5 points more often. Otherwise we rethink. | Not run |
| AT-5.1 | Chunking | No table is split. Every chunk has a heading path and a page. | Not run |
| AT-5.2 | Indexing | All test files indexed. Re-indexing unchanged files creates 0 new vectors. | Not run |
| AT-5.3 | Hybrid search | The filter test returns only allowed chunks. | Not run |
| AT-5.4 | Reranking | Better than no reranking on dev. | Not run |
| AT-5.5 | Ablation tests | Best setup beats dense-only on nDCG@10 with CI above 0. Search p50 ≤ 2 s on the Mac. | Not run |
| AT-6.1 | Cited answers | Every test answer carries citations. A unit test shows that no prompt goes over the budget in any profile. Time to first token with and without the fixed prompt start is in MLflow. | Not run |
| AT-6.2 | Small-file mode | Size rule per profile chosen by test numbers. | Not run |
| AT-6.3 | Citation and claim check | 100% valid citations. Unsupported claims ≤ 10%. | Not run |
| AT-6.4 | Refusal | Refusal F1 ≥ 0.70 on test. | Not run |
| AT-6.5 | Highlight data | Every citation maps to a box. | Not run |
| AT-7.1 | Router | ≥ 90% correct. Helper kept only if within 2 points of the main model. | Not run |
| AT-7.2 | Agent graph | Each node answers its test questions. | Not run |
| AT-7.3 | Hard-question loop | Judge score up. Faithfulness drop ≤ 2 points. Otherwise it stays off. | Not run |
| AT-7.4 | Limits and fallbacks | 0 runaway loops in 200 runs. Every fallback tested. | Not run |
| AT-7.5 | Chat memory | Follow-up questions in test chats answered correctly. | Not run |
| AT-7.6 | Tool access and basic safety | A route cannot call a tool outside its list. A test file that says "search the web" causes 0 web calls. Tool-call test results with time per call are in MLflow. For each route, accuracy, tokens, model calls and p50 time per answer are logged with and without the agent steps. | Not run |
| AT-7.7 | Harness check | The import test passes in CI. For every part, quality, p50 time, tokens and model calls per answer with and without it are in MLflow. A part that does not help is switched off and the reason is recorded. | Not run |
| AT-8.1 | Opt-in search | Toggle off → 0 web calls. No key or payment needed. | Not run |
| AT-8.2 | Read pages | Clean text with source for the test pages. | Not run |
| AT-8.3 | Web citations | Every web citation points to a fetched URL. | Not run |
| AT-8.4 | Leak test | 0 matches. | Not run |
| AT-9.1 | Long documents | Every main section appears in the summary. | Not run |
| AT-9.2 | Reviews | 100% of numbers match pandas. | Not run |
| AT-9.3 | Test | Higher coverage (non-overlapping CI). FSCR ≥ 0.80. | Not run |
| AT-9A.1 | Ontology | Pydantic models and OWL file generate without errors. Changing the YAML and regenerating updates both. | Not run |
| AT-9A.2 | Graph extraction | Every graph fact has a source page. Extraction precision measured on a hand-checked sample of 50 facts. Time and model calls recorded. | Not run |
| AT-9A.3 | Engine choice | Comparison table on 2WikiMultihopQA dev. Winner set in config. | Not run |
| AT-9A.4 | Graph route | Router sends graph questions to this route. Every answer cites pages. Filter test passes. | Not run |
| AT-9A.5 | Test | Results table logged in MLflow. Graph route kept only where it beats hybrid RAG. | Not run |
| AT-9B.1 | Notebooks | Create a notebook, add sources, chat, save a note, reopen it with everything kept. | Not run |
| AT-9B.2 | Study outputs | All 6 output types generate. 100% valid citations. Quiz answers checked against their sources. | Not run |
| AT-9B.3 | Mind map | Mind map generates for a test notebook. Every node links to a source page. | Not run |
| AT-9B.4 | Test | Unsupported claims ≤ 10%. Hand-check result recorded. | Not run |
| AT-10.1 | Schemas | The CORD schema accepts CORD's correct answers. | Not run |
| AT-10.2 | Extractor | 100% valid JSON. | Not run |
| AT-10.3 | Verifier and Refiner | Field accuracy ≥ few-shot baseline, with Wilson CI. | Not run |
| AT-10.4 | Export and batch | Files open correctly. A batch of 100 completes. | Not run |
| AT-11.1 | Find tables | Test tables load with correct types. | Not run |
| AT-11.2 | Sandbox code | Escape tests blocked: network, file writing, endless loop and huge memory. | Not run |
| AT-11.3 | Plots | Plot appears for plot questions. | Not run |
| AT-11.4 | Math test | ≥ 10 points better. | Not run |
| AT-12.1 | Rule defences | Rule test suite passes. | Not run |
| AT-12.2 | Injection classifier | Kept only if attack success drops and false alarms ≤ 2%. | Not run |
| AT-12.3 | Personal data | 0 personal data in sampled traces. | Not run |
| AT-12.4 | Access and limits | 0 leaks in a cross-user test. All limits tested. | Not run |
| AT-13.1 | API hardening | All API tests pass, including login and limit tests. | Not run |
| AT-13.2 | Full web UI | A full chat works in the browser locally and in the demo. | Not run |
| AT-13.3 | MCP | An MCP client calls the tools successfully. | Not run |
| AT-13.4 | User feedback and monitoring | Feedback appears on the right trace. The monitoring view shows the last 7 days. | Not run |
| AT-13.5 | End-to-end test | Upload → ask → streamed cited answer with highlight. | Not run |
| AT-14.1 | Model comparison | Best model per profile chosen. | Not run |
| AT-14.2 | Audio pipeline | A question about a recording cites the right time range. | Not run |
| AT-15.1 | Docker images | Images build in CI and start correctly. | Not run |
| AT-15.2 | GPU server profile | Compose file validated in CI. vLLM path works on Kaggle. | Not run |
| AT-15.3 | Database switch | All tests pass on both databases. | Not run |
| AT-15.4 | Load test | Speed and error numbers reported. | Not run |
| AT-15.5 | Deployment and security guide | Guide covers every service and setting. | Not run |
| AT-16.1 | One-command setup | A fresh install works on the M2. | Not run |
| AT-16.2 | Guides and cards | Every feature and every model covered. | Not run |
| AT-16.3 | Final report | Real numbers for every route. | Not run |
| AT-16.4 | Group test | They succeed without your help. | Not run |
