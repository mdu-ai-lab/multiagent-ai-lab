# Handover

Report of the last work session. Read this after docs/WORK_PLAN.md at the start of every session.

## Session 21 and 22 December 2026: step 3.3

| Item | State |
|---|---|
| 3.3 OCR test | Done. AT-3.3 passed. The text recognition built into macOS is the OCR engine of the mac profile. The other profiles read with RapidOCR (D58) |
| Vision model on Kaggle | Done. Pilot on 2 pages, then all 120 pages |
| Demo feature for reading files (rule A) | Not done. Required at the end of Phase 3 before the merge to main, with public sample documents only (D57) |
| Docs for 3.3 | Done |

- Files: benchmarks/ocr_test.py (new: makes the pages, reads them with each engine in Docling
  and scores them), benchmarks/ocr_vision.py (new: the Kaggle script for the vision model),
  src/mrag/parse.py (pipeline_options and ocr_options for the three engines, EasyOCR's file
  check, the macOS cache folder), src/mrag/config.py (ocr_engine), src/mrag/eval_metrics.py
  (character error rate), pyproject.toml and uv.lock (ocrmac 1.0.1 for macOS in the group
  ingest, EasyOCR 1.7.2 in the new group ocr-test, imageio below 2.39 because 2.39.0 was
  released on 21 December 2026, NumPy and Pillow in the group dev for CI), results/ocr_test.csv
  (new), .github/workflows/ci.yml and tests/unit/test_gpu_candidates.py (two accepted
  advisories), tests/unit/test_ocr_test.py and tests/unit/test_ocr_vision.py (new) and the
  tests test_eval_metrics.py, test_worker.py and test_parse_docling.py.
- Pages: 100 CORD validation receipts and 20 Swedish A4 pages made from SweFAQ answers (data
  card "Swedish OCR pages"). They are in data/ocr-test (not in Git) with pages.jsonl (SHA-256
  f2c7bbdd...) and the reads of each engine in reads/.
- Rule: fixed on 21 December 2026 before the full run (D58). The time limit was changed once,
  after a RapidOCR trial on 5 pages and before any other engine read a page: from a median of
  10 seconds over all pages to a median of 20 seconds per Swedish A4 page. The receipts had
  decided the first median.
- Results on the Mac (Apple M2 with 16 GB, macOS 27.3) and on Kaggle, cord and sv scored apart:

| Engine | Set | Empty | Partial | Failed | Character error rate (95% interval) | Median s per page |
|---|---|---|---|---|---|---|
| macOS (ocrmac) | cord | 0 | 0 | 0 | 0.0843 (0.0651 to 0.1052) | 1.12 |
| macOS (ocrmac) | sv | 0 | 0 | 0 | 0.0003 (0.0001 to 0.0005) | 2.67 |
| RapidOCR | cord | 0 | 0 | 0 | 0.1001 (0.0728 to 0.1296) | 1.48 |
| RapidOCR | sv | 0 | 0 | 0 | 0.0043 (0.0009 to 0.0084) | 11.0 |
| EasyOCR | cord | 0 | 0 | 0 | 0.3868 (0.3503 to 0.4255) | 11.18 |
| EasyOCR | sv | 0 | 0 | 0 | 0.0195 (0.0118 to 0.0280) | 7.92 |
| Vision model (Kaggle) | cord | 0 | 2 | 0 | 1.166 (0.0849 to 2.8772) | 4.58 |
| Vision model (Kaggle) | sv | 0 | 0 | 0 | 0.0001 (0.0000 to 0.0002) | 39.16 |

- Choice: macOS 0.0423 (mean of cord and sv), RapidOCR 0.0522, EasyOCR 0.2032. Both pass the
  time limit. The vision model could not be chosen (other hardware). Logged in MLflow
  (experiment 6, run 2aa1884d4c794c23aa67e8f5cf86c594) with the CSV.
- Checks of the results: no engine gave an empty read. The shortest texts were looked at:
  EasyOCR drops words below its confidence limit (31 receipts above 50% error, shortest text 3
  characters). cord:90 and cord:63 carry a printed watermark (CINEMAXX, A FUNG) that CORD's true
  text leaves out. The engines read it, which counts as errors for all of them. The rule was
  not changed. The vision model repeated the watermark until its token limit on these 2
  receipts (its 2 partial reads). Without them its cord error rate is 0.0989 against 0.0750 for
  macOS, 0.0930 for RapidOCR and 0.3826 for EasyOCR (report only). macOS writes a space after
  the point or comma inside numbers (20. 000 or 100, 000) 45 times on 19 receipts: 14 times
  after a point and 31 times after a comma. In 38 of them three digits follow (a thousands
  separator). EasyOCR did this 11 times. RapidOCR never did.
- Reliability: macOS read all 120 pages a second time with an empty cache of compiled models.
  All 120 texts were identical to the first run.
- Worker install: a new environment with uv sync --frozen --no-dev --group ingest has ocrmac
  and not EasyOCR. The worker of the mac profile read sv-00.png (2,949 characters) and
  cord-000.png (98 characters) with ocrmac.
- Kaggle: private dataset mdmotaherhossain/mrag-ocr-test (the 120 pages, pages.jsonl and
  sources.json, public data only) and private script mdmotaherhossain/mrag-ocr-vision
  (benchmarks/ocr_vision.py at commit f58f931, Qwen3.5-9B revision c2022362 checked by
  SHA-256, vLLM 0.33.0 on 2 x T4). Pilot on cord:16 and sv:0: both complete. Full run: 120
  reads, 118 complete and 2 partial, download 166 s, start 690 s, reading 1,636 s. GPU quota
  used: 1.01 of 30 hours this week. The results, run.json, packages.txt and logs of the pilot
  and the full run are in data/ocr-test/kaggle (not in Git). They were checked: the input
  SHA-256 matches and the vLLM log has no error while reading (the stop at the end comes from
  the script).
- Models and caches on the SSD: EasyOCR's files (craft_mlt_25k.pth 83 MB and latin_g2.pth 15
  MB) in HF_HOME/easyocr with their SHA-256 checked before loading. macOS keeps its compiled
  models in HF_HOME/macos (CFFIXED_USER_HOME). The first macOS trial on 21 December wrote this
  cache (2.1 MB) to ~/Library/Caches/python on the internal disk. It was deleted and the cache
  was moved to HF_HOME/macos before the full runs. After that nothing from these runs went to
  the home folder.
- Test results on 22 December 2026 before the commit: 824 unit tests and the 18 Docling tests
  passed on the Mac. The 28 Mac tests were not run again. CI passed on 22 December 2026 (a828b09). A new environment
  made like CI's (uv sync --frozen) could not import Pillow in the OCR test's unit tests and
  mypy found neither Pillow nor NumPy, so both were added to the dev group (already in the
  lock, no new package). Then ruff, mypy and the 824 unit tests passed there too. With the 2
  new advisory tests below 826 unit tests pass.
- Advisories: pip-audit found two advisories published after the last green CI run on 21
  December 2026. Pillow 13.0.0 (CVE-2026-137940, no fixed release) is in all three locks: a
  crafted image can crash a program that runs an ImageMath divide or modulo on it. No project
  code and no installed package of the platform or the MLflow server calls ImageMath (the
  newest vLLM, transformers and MLflow source on GitHub does not either). transformers 5.20.2
  in the vLLM lock (CVE-2026-145808, fixed in 5.25.0) cannot be updated because vLLM 0.33.0
  allows only transformers below 5.21.0. The hole is in the transformers serve command, which
  is never run. The owner accepted both. CI ignores CVE-2026-137940 on all three audits and
  CVE-2026-145808 on the vLLM audit only. tests/unit/test_gpu_candidates.py fails as soon as a
  lock holds a Pillow newer than 13.0.0 or a transformers of 5.25.0 or newer. The three audits
  passed with the Linux x86_64 packages that CI checks.
- Known limits: macOS has the lower measured error rate on both sets. On the receipts the
  intervals of macOS and RapidOCR overlap, so the size of that lead is uncertain. On the
  Swedish pages they do not overlap. The Swedish pages are synthetic single-column text. The
  spaces the macOS text recognition writes inside numbers must be handled by the extraction
  (Phase 10).

### Exact next step

1. Step 3.4: save each part with file ID, version, page, heading path, position box, type and
   text and render page images at a fixed resolution. Heavy runs only after a warning.

## Session 21 December 2026: step 3.2

| Item | State |
|---|---|
| 3.2 Parse every file type | Done. AT-3.2 passed. AT-3.1 passed again with real parsing |
| Worker command (make worker) | Done |
| Demo feature for reading files (rule A) | Not done. Required at the end of Phase 3 before the merge to main, with public sample documents only (D57) |
| Docs for 3.2 | Done |

- Files: src/mrag/parse.py (new), src/mrag/db.py (table parsed_versions),
  migrations/versions/30a9260385f5_parsed_versions.py, src/mrag/worker.py (read_file, main),
  src/mrag/jobs.py, src/mrag/versioning.py (type check at upload), src/mrag/config.py
  (max_pages), src/mrag/ui.py, src/mrag/static/app.js, src/mrag/translations.py, Makefile
  (worker), pyproject.toml and uv.lock (package group ingest with Docling 2.159.0, the marker
  docling), tests/integration/test_parse_docling.py (new) and the tests test_db.py,
  test_jobs.py, test_versioning.py, test_worker.py, test_api.py, test_admin_panel.py,
  test_chat_page.py and test_ui.py.
- Docling and its 48 new packages are in the group ingest (uv sync --group ingest). No existing
  package changed. Every new package was released at least 7 days before. CI does not install
  the group, so the CI workflow did not change.
- Models on the SSD: the layout model (docling-layout-heron at commit 8f39ad3c, 172 MB) and
  the table model (docling-models v2.3.0, 358 MB) in HF_HOME. The RapidOCR files (PP-OCRv6 small
  for torch, about 32 MB) in .venv/lib/python3.12/site-packages/rapidocr/models. The SHA-256 of
  the 3 model files matched the values in rapidocr/default_models.yaml before they were loaded.
  The dictionary file has no published checksum. A new install of
  the rapidocr package removes them and RapidOCR downloads them again on first use.
- AT-3.2: tests/integration/test_parse_docling.py makes a sample file of each type with known
  content and reads it with Docling: Word (heading, text, list, table), PowerPoint (two slides as
  pages), Excel and CSV (table cells), HTML and Markdown (heading, text, list, table), text
  (paragraphs), PDF (text on pages 1 and 2) and PNG and JPG (OCR). Self-made samples replace
  Docling's sample files, because their content is known exactly and no licence question
  arises.
- AT-3.1 with real parsing: a worker is killed as soon as Docling's layout model gets the first
  pages of a 40-page PDF. Nothing is saved. A new worker, started at once, reads the file with
  attempt 2 and pages 1 and 40 are in the result.
- Test results on 21 December 2026 before the commit: 805 unit tests passed on the Mac. The 14
  Docling tests passed (40 seconds). The 28 Mac tests passed with llama-swap and MLflow (before
  the last fixes, which they do not use). CI not run yet. The device Docling used (by its code
  MPS on this Mac) was not measured.
- Problems found and fixed before the commit: a file read only in part would have been shown
  as ready (it now fails with its own reason), a PDF or a plain zip archive under a text or
  Office ending passed the type check (the check now reads the content and the archive's list
  of parts) and UTF-16 text was refused (now accepted). The restart test now proves that
  Docling was reading pages when the worker was killed. A worker started in a terminal without
  HF_HOME would have downloaded Docling's models into the home folder (it now takes HF_HOME from
  .env and refuses to start when HF_HOME is not set, when its folder is missing or when another
  Hugging Face cache setting such as HF_HUB_CACHE points outside it). A damaged, encrypted or unusually packed Office archive
  caused a server error at upload (it is now refused as an unsupported file).
- Known limits: parts have a page but no heading path or box yet (3.4). The OCR engine and
  language are set but not measured yet (3.3). Files without pages (Word, CSV, HTML, Markdown
  and text) are saved with 0 pages. Docling counts each Excel sheet and each slide as a page.
- The app database on the Mac is still at d566b5bd752c. Before make api or make worker: uv run
  alembic upgrade head (adds the tables of 3.1 and 3.2).

### Exact next step

1. Step 3.3: run scanned pages (CORD receipts and scanned test pages) through each OCR option,
   measure character error rate and time per page and set the best engine in config. Heavy
   runs only after a warning.

## Session 21 December 2026: step 3.1

| Item | State |
|---|---|
| 3.1 Upload and background jobs | Done. AT-3.1 passed with stand-in processing. It runs again with real parsing in 3.2 |
| Worker command (python -m mrag.worker) | Not done: it comes with parsing in 3.2 |
| Docs for 3.1 | Done |

- Commits on phase-3: 8701c2d (tables, versions, job queue), c20fc07 (worker), f418bb1 (upload
  endpoints, chat page upload, files removed with the account).
- Files: src/mrag/db.py (tables documents, document_versions, jobs),
  migrations/versions/4b9e2f7a1c3d_documents_and_jobs.py, src/mrag/config.py (max_upload_mb),
  src/mrag/versioning.py, src/mrag/jobs.py, src/mrag/worker.py, src/mrag/api.py (4 endpoints),
  src/mrag/service.py and src/mrag/admin.py (files removed with the account), src/mrag/ui.py,
  src/mrag/static/app.js, src/mrag/translations.py and the tests test_db.py, test_jobs.py,
  test_versioning.py, test_worker.py, test_api.py, test_admin_panel.py, test_chat_page.py and
  tests/conftest.py.
- AT-3.1: tests/unit/test_worker.py starts a real worker process, kills it in the middle of a job
  (kill -9) and starts a new one. The new worker finishes the job with attempt 2. The processing
  is a stand-in function. Docling comes in 3.2.
- Test results on 21 December 2026 at f418bb1: 763 unit tests passed on the Mac (1 skipped file:
  the transformers tests without the demo packages). The 28 Mac tests passed with llama-swap and
  MLflow. CI on f418bb1 passed (run 50871082400): code checks with the 763 unit tests and the
  real model test.
- Browser check on 21 December 2026 with a separate test database on the SSD: upload, the same
  file under another name (shown as the stored file), the delete question, Cancel and Delete all
  worked.
- Problems found and fixed before the commits: a worker that lost its job could still save the
  results of its processing (now rolled back), a file could stay on disk when an upload ended
  during a delete (files now come from the delete itself) and the delete question of a duplicate
  named the uploaded name instead of the stored document (it now shows the stored name).
- Known limits: a failure reason from the worker is English text on the Swedish page (codes
  planned with the worker in 3.2). A file card shows the state of the document's newest version.
- The app database on the Mac is still at d566b5bd752c. Before make api: uv run alembic upgrade
  head (adds the 3 new tables).

### Exact next step

1. Step 3.2: parse.py with Docling 2.159.0 for every file type, the worker command
   python -m mrag.worker, failure reasons as codes, AT-3.1 again with real parsing and the demo
   feature (rule A). Heavy runs only after a warning.

## Session 13 December 2026: end of Phase 2 (version 0.2.0)

- All 5 steps of Phase 2 are done and AT-2.1 to AT-2.5 passed.

| Item | State |
|---|---|
| 2.1 Datasets | Done (AT-2.1 passed) |
| 2.2 Test sets | Done (AT-2.2 passed) |
| 2.3 Evaluation script | Done (AT-2.3 passed) |
| 2.4 Baselines | Done (AT-2.4 passed) |
| 2.5 Judge | Done (AT-2.5 passed) |
| orjson advisories | Not done: no fixed release yet. Accepted for now (D54) |
| Source order and length tests on more sets | Not done: they ran once on QASPER only |
| Three Dependabot pull requests (Python packages, setup-uv, Qdrant) | Done after the tag: #21, #20 and #27 merged with CI green |
| Milestones, requirements, traceability and testing status | Done after the tag on fix-phase-2 |

- CI was red from 13 December on the orjson advisories of pip-audit, published on 10 December.
  The four advisories (PYSEC-2026-4403 to 4406) have no fixed release. Two of them are in
  orjson.dumps, which gradio uses for every reply of the demo. The owner paused the demo,
  then started it again and accepted the risk until a fix is released (D54). CI now accepts
  these four on the platform and vLLM audits only. tests/unit/test_gpu_candidates.py fails
  as soon as a lock holds an orjson newer than 3.13.0.
- Full check before the merge: ruff and mypy clean, 707 unit tests passed on the Mac, the
  three pip-audit commands of CI passed on the Mac with the exception, 0 open Dependabot and
  secret scanning alerts, 0 open issues, the ruleset protect-main active, the dashboard
  answered HTTP 200 and the demo Space was running.
- Version 0.2.0 in pyproject.toml, uv.lock and CHANGELOG.md. The tag v0.2.0 is on the merge
  commit a810f49 on main (pull request #26).
- After the tag: the Dependabot pull requests #21 (setup-uv 10.4.2), #20 (Qdrant v1.20.2) and
  #27 (six Python packages) were merged with CI green. The branches fix-phase-1 and
  update-main were already gone from GitHub. judge-12b-check stays (D53).
- Docs brought in line on fix-phase-2: milestones M-1 and M-2 done, FR-API-001, FR-EVAL-001,
  FR-EVAL-002 and NFR-REPRO-002 implemented, the testing status updated.
- Tests on main at 0271ae9: 707 unit tests passed on the Mac and in CI. The 28 Mac tests
  passed on the Mac with llama-swap and MLflow. The 4 transformers tests were not run again.
- No reminder is scheduled for an orjson release. The test only fails when a lock changes.

### Exact next step

1. When an orjson release fixes the four advisories: update orjson in uv.lock and
   ops/vllm-server/uv.lock, remove the exception in CI and in the test, check that CI passes
   and that the demo runs the fixed version with one normal chat.
2. Phase 3, only when the owner says "start Phase 3".

## Session 9 to 13 December 2026: judge (step 2.5)

- Judge (7bad8f4): judge.py with the scoring guide configs/prompts/judge_system.txt, Gemma 4
  12B on the Mac through llama-swap, the commands run, compare, sheet and agreement (D53).
  --purpose calibration tests the judge itself and --purpose final judges runs for results.
  Every judge run of this step used calibration.
- Rule for answers to a question without an answer (735a196): an answer that the route
  reports as not a refusal to a question whose only reference is NO ANSWER EXPECTED and that
  has no sources scores 0 for correctness without asking the model, as the guide says.
- Judge job on Kaggle (2ab0125): ops/gpu_judge.py with notebooks/kaggle_judge.ipynb and
  Gemma 4 31B on llama.cpp b11960. An outside review found 2 problems in the draft: a
  restored judge run was not checked against the hash of its answers and the importer wrote
  to MLflow before it checked for a name taken on the Mac. Both are fixed and each has a test.
- Notebook inputs (b32da74): both Kaggle notebooks read /kaggle/input by default. The pilot
  first failed because Kaggle mounts a dataset under /kaggle/input/datasets/<owner>/<name>.
- Pilot (31B, QASPER, first 100 answers): 21 model judgments, 0 invalid, 0 failed, 9.4 s per
  judgment, 155 s to load, 10,775 and 11,133 MiB of GPU memory after loading.
- Kaggle batch (31B, commit b32da74, 6 judge runs, 816 model judgments, 0 invalid, 0 failed,
  1 hour 34 minutes): the results and the three reliability tests are in D53. Bundles and logs
  are on the SSD in .scratch/kaggle/batch-output and imported into MLflow on the Mac.
- Check of the Mac's 12B judge on Kaggle: branch judge-12b-check (74aece4) changes only the
  judge of the gpu profile in configs/models.yaml to the same 12B file as the Mac's. It is never
  merged and is kept so the recorded commit stays reachable. One judge run on QASPER: 85 model
  judgments, 0 invalid, 0 failed, 4.0 s per judgment. The notebook log covers 10 minutes 10
  seconds: the server was ready after 80 s (4,253 and 4,665 MiB of GPU memory) and the
  judging took 5 minutes 40 seconds. Results in D53. judge compare refuses two runs with
  another profile or judge model, so the common model-scored answers were compared with a
  separate read-only script that is not in the repo.
- CI of judge-12b-check was red only in the pip-audit step: 4 advisories for orjson 3.13.0
  (PYSEC-2026-4403 to 4406, published 10 December 2026, no fixed version yet). orjson comes
  with gradio in the demo group and with the vLLM server environment. The unit tests were
  skipped in CI. On the Mac a copy of b32da74 with the same change passed 705 tests. The one
  failure needs a .git folder, which the copy did not have. The judge notebook installs
  without the demo group and its log showed that orjson was not in the job's environment
  before the model loaded. The audit is unchanged.
- Blind sheets (in data/annotations-local/judge/, on the Mac only): judge-check-31b (20
  answers: 7 QASPER, 7 MuSiQue and 6 2WikiMultihopQA) was filled by a separate automated
  review, not a person. Its comparison is labelled as such and kept in
  data/annotations-local/judge/automated-review/. judge-check-31b-human has 20 other answers
  from the same runs with no answer of the first sheet. The owner scored it independently,
  before looking at the comparison scores.
- Agreement with a person (uv run python -m mrag.judge agreement judge-check-31b-human,
  result in data/annotations/judge/judge-check-31b-human.json): pass or fail agreed on 20 of
  20 correctness and 7 of 7 faithfulness scores. Details in D53.
- Tests: 706 passed on the Mac on b32da74. CI was green on b32da74.

Open:
- orjson 3.13.0 keeps pip-audit red on every push until a fixed version is out.
- The source order and length tests ran once on QASPER only.

### Exact next step

1. End of Phase 2: the done and not-done table of the phase, the merge of phase-2 into main
   and the version tag. Then the owner decides when Phase 3 starts.

## Session 6 to 8 December 2026: baselines (step 2.4)

- Route without documents (83d6842): the route no_documents in eval_run.py with the prompt
  configs/prompts/no_documents_system.txt and the refusal text NO ANSWER (D52). The label
  answer instead of refusal replaces made-up claim for an answer to a question without an
  answer. The dashboard shows the split of a run. An outside review found 5 problems in the
  draft: MKQA keeps yes and no in English (7 of 400 regression and 109 of 8,032 test
  questions), TAT-DQA needs the scale of a number (95 of 216 and 827 of 1,663), Jag vet inte
  was labelled made-up claim, a QASPER refusal could score right and count as a wrong refusal
  (28 of 400 and 164 of 1,451) and refusal recall was shown without its count. All are fixed
  and each has a test.
- Timing on the Mac (20 MKQA dev questions, not published): 2.91 s per answer, 95% within
  14.5 s, wired memory peak 8.48 GiB, swap peak 1.89 GiB. The model broke the prompt 7 times:
  5 full Swedish sentences, 1 list of 305 tokens and 1 Ja. 10 of the 11 questions without an
  answer need a long answer, which MKQA counts as no answer. The owner kept the prompt.
- Mac baselines (6 and 7 December 2026, Qwen3.5-9B through llama-swap, commit 83d6842,
  43 minutes for 2,604 questions, published in 700b42c except fresh):
  | Set (regression) | Questions | Correct | F1 or score | Refusal precision / recall | Failed | s per answer (95%) |
  |---|---|---|---|---|---|---|
  | MKQA | 400 | 0.195 | 0.226 | 0.679 / 0.267 | 1 | 1.80 (2.53) |
  | 2WikiMultihopQA | 400 | 0.230 | 0.288 | no question without an answer | 0 | 0.64 (1.01) |
  | MuSiQue | 382 | 0.120 | 0.115 | 0.50 / 0.188 | 0 | 0.52 (0.87) |
  | QASPER | 400 | 0.107 | 0.126 | 0.049 / 0.625 | 0 | 0.89 (1.40) |
  | ScandiQA | 193 | 0.197 | 0.200 | 0.692 / 0.24 | 0 | 0.81 (1.89) |
  | LongDocURL | 394 | 0.102 | 0.110 | 0.003 / 0.5 | 0 | 0.81 (1.62) |
  | TAT-DQA | 216 | 0.014 | 0.028 | no question without an answer | 0 | 0.71 (1.04) |
  | fresh (test, local only) | 219 | 0.114 | 0.088 | 0.173 / 0.667 | 0 | 1.27 (2.11) |
  The failed MKQA answer hit the time limit. Wired memory peaked at 8.4 to 9.2 GiB and swap at
  5.97 GiB (during fresh). Every run scored again with identical numbers. MKQA: the model
  answered 99 of the 136 questions without an answer instead of refusing (54 long answer only,
  8 long answer and unanswerable, 37 unanswerable only).
- GPU evaluation job (3627129): ops/gpu_eval.py, notebooks/kaggle_eval.ipynb and changes to
  ops/import_runs.py and ops/gpu_smoke.py (D52). Outside reviews found 13 problems in the
  drafts: a stopped job could not continue in a new session, a saved run was reused without a
  version check, the timeout was described wrongly, the pilot used test questions, a job
  stopped during the bundle export left a half bundle, the upload files were described as
  without document text (QASPER holds paper paragraphs), a recovered run could be imported
  twice or name the wrong GPU, an empty bundle counted as complete, a cut answer stopped the
  count, a bundle with the same key and other answers was skipped, a cut machine record broke
  the bundle and a restore could leave a half bundle.json. Four more were found while fixing:
  a second evaluation of the same code was possible, two copies were not done in one move and
  a unit test wrote an mlruns folder into the repo. All are fixed and each has a test.
- Kaggle pilot (7 December 2026, 2 x T4, driver 580.178.04, vLLM 0.33.0, 2WikiMultihopQA
  regression 50, not published): server ready after 695 s, 0.54 s per answer (95% within
  0.874 s), correct 0.16, F1 0.221, 6 wrong refusals, 0 failed, 0.55 GPU hours by the job's
  count (time x 2 GPUs).
- GPU baselines (7 and 8 December 2026, one Kaggle session, 2 x T4, driver 580.178.04,
  vLLM 0.33.0, commit 3627129, published in 07c66d8). The 5 test files were uploaded as a
  private Kaggle dataset:
  | Set (test) | Questions | Correct | F1 or score | Refusal precision / recall | Failed | s per answer (95%) |
  |---|---|---|---|---|---|---|
  | MuSiQue | 3,868 | 0.187 | 0.105 | 0.50 / 0.335 | 0 | 0.40 (0.60) |
  | QASPER | 1,451 | 0.181 | 0.201 | 0.056 / 0.734 | 0 | 0.45 (1.47) |
  | LongDocURL | 1,931 | 0.081 | 0.087 | 0.004 / 1.0 | 0 | 0.36 (0.51) |
  | TAT-DQA | 1,663 | 0.002 | 0.021 | no question without an answer | 0 | 0.44 (0.80) |
  | 2WikiMultihopQA | 10,061 | 0.282 | 0.326 | no question without an answer | 0 | 0.40 (0.76) |
  The answers took 2 hours 8 minutes (the sum of the answer times). The last run finished at
  00:50 on 8 December (Stockholm time). The length of the whole session and its GPU hours were
  not recorded. A stop and restore on Kaggle was not tested. make pull-inbox imported the
  5 bundles and skipped the 7 it already had.
- Tests: 616 unit tests and the 8 official scorer tests passed on the Mac on phase-2 on
  8 December. CI was green on 07c66d8 (unit tests and the 2 CI model tests). The other 19 Mac
  tests and the 4 transformers tests were not run again in this step.
- An untracked mlruns/ folder in the repo was written by the unit test of the import before
  3627129. It was no longer in the repo folder on 13 December 2026.

Open:
- The MKQA and ScandiQA test sets have no baseline: their files stay on the Mac (data cards)
  and the Mac runs the regression sets.
- The prompt asks for yes or no in English. One ScandiQA test reference is Ja and one fresh
  reference is Nej.
- The dashboard shows each metric of a run as its own row, which is hard to read as a
  baseline table.
- The set of the group's own documents is built when the documents are available (Q13).

### Exact next step

1. Step 2.5 (judge).

## Session 5 to 6 December 2026: evaluation script (step 2.3)

- Metrics (27650b3, d788ff7): eval_metrics.py holds the metrics for answers, search, grounding,
  extraction, calculations, refusal and speech with a paired bootstrap. filelock 4.3.2 (375d969).
- Official scorers (e9c280f): where a dataset has an official scorer its rules are followed.
  Selected answer-score functions of the pinned scorers of 6 datasets gave the same scores as
  ours on answers made from the dev references with fixed changes, not on model answers. The
  2WikiMultihopQA and QASPER reference answers equal those of the official scripts. 8 Mac tests,
  one of them stops the check when a scorer file differs from its pinned SHA-256. Builder
  version 4: 2WikiMultihopQA references include the other names of each answer and MKQA
  references follow mkqa_eval.py: MKQA dev questions without an answer went from 344 to 667,
  test from 1,375 to 2,575.
- Evaluation runner (285d233): eval_run.py with run, rescore and compare. Three outside reviews
  found 11 problems (among them a partial run that could be published, "I don't know" labelled
  as a made-up claim, 984e3 and 984_000 million scored right in TAT-DQA, a run logged twice and
  the run names "." and ".."). All are fixed and each has a test. 28 deliberate bugs were all
  caught by the tests. 329,634 scores over all questions of 8 datasets (3 answers and 3 refusal
  flags each) checked two rules: no label on a question without an answer while refusals are
  unknown and a refusal of such a question always right. Neither rule was broken.
- AT-2.3 on the Mac (5 and 6 December 2026, Qwen3.5-9B through llama-swap, MLflow running):
  | Run | Questions | Seconds per answer | 95% within | Rescore |
  |---|---|---|---|---|
  | timing-5 | 5 | 13.0 | 33.1 s | IDENTICAL |
  | ask-twice-a | 100 | 15.7 | 39.0 s | IDENTICAL |
  | ask-twice-b | 100 | 16.2 | 39.2 s | IDENTICAL |
  timing-5 includes loading the model (first answer 33.1 s).
  compare ask-twice-a ask-twice-b: 0 of 100 answers changed, every score difference 0.0. This is
  chat repeatability on that sample at temperature 0, one question at a time, on this Mac. Other
  hardware, several questions at once or a temperature above 0 were not tested. Exact match 0.0
  and F1 0.041: the chat route answers in full sentences while MKQA references are short. Some
  answers are also wrong in fact, for example 112 episodes of Gossip Girl where the reference
  is 121.
- Memory of the whole Mac, other programs included (GiB): before the runs swap was 2.25.
  | Run | Wired memory peak | Swap peak |
  |---|---|---|
  | timing-5 | 8.47 | 2.25 |
  | ask-twice-a | 9.00 | 10.07 |
  | ask-twice-b | 9.08 | 11.13 |
  A reading after the runs showed 10.21 GiB of swap in use. The Mac stayed stable and no answer
  failed. Which programs were moved to swap was not checked.
- Tests: 573 unit tests and the 8 official scorer tests passed on the Mac on phase-2 on
  5 December. CI was green on 285d233 (unit tests and the 2 CI model tests). The other 19 Mac
  tests and the 4 transformers tests were not run again in this step.
- Runs are kept in data/eval-runs/ (not in Git). The 3 MLflow runs are not published.

Open:
- The set of the group's own documents is built when the documents are available (Q13).
- No route reports refusals yet, so refusal scores and the labels of questions without an
  answer wait for a route that does.

### Exact next step

1. Step 2.4 (baselines).

## Session 24 November to 5 December 2026: fresh set, multi-hop split and version 0.1.1

- Fresh set (2.2.5): 220 questions over 20 documents published March to September 2026 (10 arXiv
  papers under CC BY 4.0, 10 SOU reports from Riksdagen open data), 11 per document, 34 without
  an answer in the document. Kept only on the Mac in data/annotations-local/fresh/ with the PDFs
  and their SHA-256. Every quote was checked on its page, every calculation recomputed and every
  question without an answer searched again with all word forms. Two outside reviews found 16
  rows to correct (3 wrong answers, the rest wording). All are corrected.
- Fresh set verdicts (D50): the owner decided that two separate reviews replace the owner's
  check. Review one: every quote found on its page, 32 calculations recomputed, 18 figures
  looked at, every question without an answer searched in the whole text and on all 76 pages
  with a large picture. Review two (separate): 185 of 186 answerable rows passed, one page
  citation was added (en-2605.28245-03 now cites pages 15 and 16). It did not finish the
  pictures for the 34 rows without an answer; review one did them and found Figure 3 of arXiv
  2603.08385 with a dose scale of 0 to 64 Gy, so en-2603.08385-10 is marked fix and left out.
  A random sample of 20 rows was checked by review two (19 OK, the one WRONG is the page
  citation above). No person checked the rows. build-fresh: 219 test questions, 33 without an
  answer (manifest sha256 bdd9e67d5d36).
- uv run python -m mrag.eval_sets build-fresh (cd5526b) builds the fresh set from the rows
  marked correct only and refuses to run while a row has no verdict.
- Multi-hop split (db20d7c): 2WikiMultihopQA and MuSiQue shared the passages that answer test
  questions with dev (2,613 and 2,077 test questions). Questions that share a supporting article
  now form groups, dev is filled to at most 20% in a fixed hash order and a dev question that
  shows a test answer article is left out. 0 test answer articles are left in dev. Distractor
  passages are still shared (data cards).
- Version 0.1.1 (pull request #23, tag v0.1.1 on 6a5055e): MLflow 3.18.0 for advisory
  CVE-2026-53995 with mlflow db upgrade (all 4 experiments and 16 runs kept), the chat page
  keeps the open chat while an answer streams, the demo backend no longer waits forever and
  stops its generation, a failed backup snapshot is never uploaded, a second message to a busy
  chat is refused. CI, the demo deployment and the dashboard were green on main.
- main merged into phase-2 (25ad10d). Only CHANGELOG.md conflicted.
- Test sets, builder version 3: an outside review found questions, reports and papers shared between dev and test. Measured before: 168 ScandiQA test questions in MKQA dev, 163 MKQA test questions in ScandiQA dev, 16 MKQA questions with the same text on both sides, 98 TAT-DQA reports on both sides and 2 PeerSum papers on both sides. After: 0 for each. 346 MKQA questions changed side and ScandiQA is unchanged. TAT-DQA dev has 216 questions from 22 reports. 12 of the 15 sets are byte-identical to before. Two builds gave identical files and every regression set is part of its dev set.
- A second review: one more PeerSum paper (AriEL, ICLR 2021 and ICLR 2022 with a revised abstract) was in val and test, so PeerSum now leaves out a val paper with the title of a test paper (3 papers, all checked to be the same work). The score gate names the split of a limit. The fresh set refuses an incomplete row marked correct. Shared sources between datasets (Belebele and FLEURS, the Wikipedia sets) are recorded in the data cards: each dataset is held out on its own. The owner agreed to R10 for the fresh set (D50). There are no own documents yet (Q13).
- The MLflow import does a cut-off import again. The evaluation gate counts a score only on
  the current version of the test set (the first 12 characters of its SHA-256 in
  configs/eval/testsets.json). The rules and decisions no longer name development tools.
- Problems and fixes: pip-audit turned red for mlflow 3.17.2 (fixed by 0.1.1). The package
  version stayed 0.1.0 at the v0.1.1 tag. The tag is not moved; the fix comes with a test that
  the package version, the newest changelog version and the latest tag agree. A real-model
  test of the old Transformers code filled the Mac's memory, so such tests of old code are not
  run again.
- A third review: PeerSum had 6 more val papers that are test papers sent again under a new
  title (NUQ, RainNet, LOCo, SDGM, a universal attack paper and a shared filter bases paper).
  Detection rule: a val paper is also left out when the shared distinct five-word runs of its
  abstract and a test abstract reach a tenth of the smaller run count. The filter bases pair
  reaches only 2.7% (rewritten abstract), so it is on a list of copies found by reading. All 9
  left-out pairs were read and are the same work. Different papers reach at most 6%. PeerSum
  dev has 1,487 papers, test is unchanged. A fresh row marked correct with an answer and no
  real page (for example only a comma) is refused. In the multi-hop sets an article may be in
  dev and in test only as a distractor of the test questions; it may support a dev question.
  No article that supports a test question appears anywhere in dev. A split with no shared
  article would leave 2WikiMultihopQA dev with 159 of 2,051 questions and MuSiQue dev with 0
  of 382 (measured), so the plan names this as the one exception.
- Structure review before 2.3: the folders match the plan (8.2) and no Python file needs to be merged. The multi-hop grouping now reuses linked_groups(); a rebuild gave a byte-identical manifest. docs/README.md and the project overview still described Phase 0 and are corrected. The decision records cover D01 to D22; later decisions stay only in the plan's decision log. Six empty .gitkeep files in folders with files are removed.
- Tests: 437 unit tests passed on the Mac on phase-2. All 46 sets verify OK. The 2 tests of the
  model client against a running model server fail on the Mac without that server, the same on
  the commit before (CI starts the server). The 19 Mac tests and the 4 transformers tests passed
  on the fixed code.

Open:
- The set of the group's own documents is built when the documents are available (Q13).

### Exact next step

1. Step 2.3.

## Session 20 November 2026: start of Phase 2 and the evaluation datasets (step 2.1)

- Branch phase-2 made from main (c6eac11) and pushed.
- Plan (e1c9005): the evaluation saves every question's answer and score with an error label,
  compares two setups with a paired bootstrap, checks its metrics against the official scorers
  of the datasets, tests the judge for changing scores, input order and answer length and adds
  two more test sets (fresh questions over recent public documents and questions over the
  group's own documents). AT-2.3 now says: scoring the same saved answers twice gives identical
  numbers and changed answers on a repeated run are measured and reported. The latest version
  tag row reads v0.1.0 again.
- Licences read at their sources on 20 November 2026 and recorded in section 13. MuSiQue is
  CC BY 4.0 (ASM-011 confirmed). SPACE states no licence for its data, so PeerSum (Apache 2.0)
  replaces it (66626d7, Q4 answered).
- Dataset downloads (96e6300): configs/eval/datasets.yaml pins 24 files of 10 datasets by
  address, size and SHA-256. 14 hashes come from Hugging Face. 10 were measured by streaming,
  because AllenAI, Google Drive and Dropbox publish none. src/mrag/eval_data.py lists,
  downloads, resumes, checks and unpacks them with the Python standard library only.
- Found while testing: a dropped connection can end Python's read without an error, so the
  first draft would have deleted a nearly finished download as a wrong hash. A short file now
  counts as a cut connection and the next try continues it. 8 deliberate breaks of the
  protections were each caught by a test.
- Real checks: a QASPER download from AllenAI and a resumed TAT-DQA file from Google Drive
  (HTTP 206) in a scratch copy. Then the owner downloaded all 24 files on the Mac and every
  verify line read OK: 6.56 GB, 11 GB with the unpacked archives.
- Data cards (docs/09-testing/data-cards.md, commit 2e8b9b6): counts read from the files.
  Found: the 2WikiMultihopQA and MuSiQue test files have no answers, so their dev sets are the
  pools. PeerSum's comments carry no dates. OpenReview releases every review and rating under
  CC BY 4.0. The LongDocURL PDFs come from Common Crawl and keep their owners' copyright.
- Tests: 367 unit tests and the 2 CI model tests passed in CI (run 44758575470). Verification
  numbers: eval_data 9f14237998a2, test_eval_data ec7e52a35410.

Notes for later steps:
- The Mac's own python3 (3.14) has no certificate store. Always run the module through uv.
- The "trend over time" statistic of 9.2 cannot be tested on PeerSum (no dates).
- Google Drive and Dropbox addresses can change. The pinned SHA-256 shows any change.

### Exact next step

1. Step 2.2 test sets: measure the time per answer on the Mac first, then propose the sizes.
   Decide Q6 (Swedish) and who writes the fresh questions.

## Session 20 November 2026: end of Phase 1 (version 0.1.0)

- All 10 steps of Phase 1 are done and AT-1.1 to AT-1.10 passed.
- Full check before the merge: no uncommitted changes, the last 8 CI runs on main and phase-1
  green, ruff and mypy clean, 348 unit tests passed, node --check passed for the page scripts,
  pip-audit found no known vulnerabilities in the platform and the MLflow server packages, 0 open
  Dependabot and secret scanning alerts, 0 open pull requests and issues, the ruleset
  protect-main active, the dashboard answered HTTP 200 and the demo Space was running on ZeroGPU.
  Code scanning is not set up (not part of the plan).
- Found and fixed: the package version was still 0.0.1 while the tags were at v0.0.2. It is now
  0.1.0 in pyproject.toml, uv.lock and the version test.
- CHANGELOG.md records version 0.1.0. The tag v0.1.0 goes on the merge commit on main.
- README.md now describes the state of version 0.1.0.

### Exact next step

1. Phase 2 (evaluation base), only when the owner says "start Phase 2".

## Session 20 November 2026: live demo on its Space (step 1.8)

- Checked again on huggingface.co/docs/hub/spaces-zerogpu: accounts older than 30 days with a
  verified email can host 2 ZeroGPU Spaces for free.
- Owner: created the Space hossain007bhuiyan/multiagent-ai-lab-demo (Gradio, ZeroGPU, public),
  a fine-grained Hugging Face token with write access to this Space only, the GitHub secret
  HF_TOKEN and the repository variable DEMO_SPACE.
- The 7-day rule for argon2-cffi-bindings was removed from pyproject.toml (cea4c98). The lock
  keeps 26.1.0.
- First build, problem 1: a ZeroGPU Space installs its own spaces version (0.52.1) next to
  Gradio, so the fixed spaces==0.52.0 in requirements.txt could not be installed. Fix (941b8e2):
  ops/space_files.py leaves spaces out of requirements.txt.
- Second build, problem 2: the Space installs gradio[mcp,oauth]. Its mcp part needs pydantic 2.12.5
  or older, while the lock had 2.14.2. Fix (93d2520): the demo group asks for
  gradio[mcp,oauth], so the lock has pydantic 2.12.5, mcp 1.30.0 and authlib 1.9.5 for the whole
  project. authlib 1.9.9 was only 3 days old, so 1.9.5 (5 November 2026) was locked. Before the
  push the Space's install command was run on the Mac for Linux x86_64: it failed with the old
  lock and worked with the new one.
- Start, problem 3: the Space gets the code as files and does not install the package, so
  service.version() found no package version and the start stopped. Fix (27c8e97): the version
  reads unknown there, like the Git commit without Git. Before the push the Space's app.py was
  started on the Mac with the Space's packages and without .env: the page answered HTTP 200.
- Result: the Space runs on ZeroGPU (zero-a10g). The page shows the note about the daily GPU
  time. The question "What is the capital of Sweden? Answer in one sentence." got "The capital of
  Sweden is Stockholm." from Qwen3.5-9B in 6 streamed parts within 6.6 s, through the Space's
  chat API. torch 2.13.0 runs there.
- Done-when: the Space URL works and each of the 4 merges to main rebuilt the Space with the new
  code (Space commits 79ca0df, 1c68dd4, 016019d and 96f4c7e).
- Also merged: pull request #10 (the status text of README.md). Dependabot's old branch was
  deleted after pull request #6.
- Tests: 348 unit tests and the 2 CI model tests passed in CI (run 44653215637 on main). With
  pydantic 2.12.5 the Mac tests passed in a copy of the repo (16 passed, the 3 that need the
  MLflow server were skipped because it was not running).

Notes for later steps:
- The Space installs its own spaces and gradio[mcp,oauth]. When Gradio changes in the lock,
  check the pydantic range of its mcp part before the push.
- The version on the Space reads unknown and so does its Git commit.
- Visitors get 2 minutes of GPU time a day without a Hugging Face account and 5 with one.

### Exact next step

1. The end of Phase 1: a full check, the done and not-done table, version 0.1.0 in CHANGELOG.md,
   a pull request to main and the tag v0.1.0.
2. Then Phase 2 only when the owner says "start Phase 2".

## Session 15 to 17 November 2026: chat web page (step 1.10)

- Plan D49 (3d34b70): Argon2id passwords, sessions on the server, a token against forged
  requests, a strict Content Security Policy and Markdown made safe on the server. Owner's
  choice: the chat page works as in the preview (multiagent-ai-lab-local/chat-preview). Its
  pages, styles, scripts and texts were copied and only connected to the platform.
- App database (a198756): the tables users, sessions (also for guests), chats, messages,
  feedback, app_settings, audit_log and guest_daily in src/mrag/db.py with their first Alembic
  migration (d566b5bd752c). SQLite runs with WAL and foreign keys on.
- Login code (854949a): src/mrag/auth.py hashes passwords with Argon2id (argon2-cffi 25.1.0 with
  64 MiB of memory, 3 passes and 4 lanes, about 30 ms per check on the Mac). A password has 15 to
  128 characters after NFKC normalization and is refused when it is on the common password list
  (Django's list under its BSD licence, the 48 entries with 15 or more characters). A session
  token has 256 bits and only its SHA-256 is stored. The cookie is HttpOnly and SameSite=Strict,
  Secure over HTTPS. Every change needs the header X-CSRF-Token and passes an Origin and
  Sec-Fetch-Site check.
- Saved chats (b8a137e): every question is saved before its answer and every answer when its
  stream ends. harness/memory.py reads the history from the chat tables. Endpoints list, open,
  rename and delete chats. A chat of someone else answers 404 like a missing chat.
- Login and sign-up pages (b5bef2c): src/mrag/ui.py with the security headers in a plain ASGI
  class, because FastAPI's own middleware type can hold back a streamed answer. The page
  settings travel in a JSON block, so the policy allows no inline script. Files in /static get a
  fingerprint in their link and pages are sent with Cache-Control no-store.
- Admin commands (9da7e45, 3f579c5): uv run python -m mrag.admin create-admin, make-admin and
  list-users. The owner made the first admin account with create-admin.
- Owner's choices (6e17f4e, 4f54890): sign-up and guest mode start on as in the preview, with 5
  guest messages. The login and sign-up pages use the preview's texts again. Only the numbers
  follow D49: passwords of 15 to 128 characters, names of up to 60 and 30 days for "Keep me
  logged in".
- Chat page (10463fb): the preview's index.html, app.js and account.js with all 305 texts in
  English and Swedish. Answers stream from the main model and are then shown as Markdown made
  safe on the server (markdown-it-py 4.2.0 with raw HTML and pictures off, links open in a new
  tab with noopener). New endpoints change the name, the settings and the password, export the
  own chats, delete the own account and send feedback.
- Admin panel (3f579c5): the preview's admin.html, admin.js and error.html with 10 endpoints
  under /v1/admin. Blocking, a role change and a password reset end the logins of that account.
  An admin cannot change the own account there and the last active admin always stays. Admins
  see how many chats a user has, never the chat text. New next to the preview: the switch to
  allow guests.
- Kept different from the preview on purpose: Argon2id instead of scrypt, the password and name
  lengths above, the upload button shows a notice until files are read (3.1), answers are
  rendered as Markdown, the page settings come from the JSON block and the texts say what the
  page really does (the note under the input, the "Local" label, help and About).
- Dependencies: argon2-cffi 25.1.0 and markdown-it-py 4.2.0. New package releases are used once
  they are 7 days old. argon2-cffi-bindings 26.2.0 came out on 13 November 2026, so
  pyproject.toml keeps 26.1.0 with an exclude-newer-package rule.
- Update settings (ea4e412, 281935f): two comments in .github/dependabot.yml named decision IDs
  of the plan. They now describe the reason only.
- Real checks: on 17 November 2026 a server on a test database answered a member with 403 for
  /admin and the admin API and with 404 for the admin's chat, the same answer as for a chat that
  does not exist. The admin opened both. The owner checked the done-when in the browser on the
  Mac: a streamed answer from Qwen3.5-9B appeared and was then shown as Markdown. Its trace is in
  MLflow.
- Tests: 347 unit tests and the 2 CI model tests passed in CI (run 43975925163). The 19 Mac
  tests passed on the Mac. Verification numbers checked for every Python file the verification
  command lists.

Problems and fixes:
- The markdown-it render rule for links got its arguments in the wrong order. Fixed to
  (renderer, tokens, index, options, env) and tested.
- ruff B008 refused Depends() as a default value. The endpoints use Annotated types instead.
- Some page tests looked for words that the JSON settings block always holds. They now look for
  the links and elements themselves.
- argon2-cffi was added once before the 7-day rule was written and brought bindings 26.2.0. The
  rule was added and uv lock went back to 26.1.0.
- Breaking the code on purpose found 2 test gaps (the help text was checked on the guest page
  only and a broken export was not caught). Both tests were fixed.
- The licences of two other password lists could not be checked, so Django's list was taken.

Notes for later steps:
- Login throttling and rate limits come in 13.1. HTTPS comes before the page runs on any
  network (D49).
- The guest limit counts per browser session. Clearing the cookies starts a new count (SF-18).
- Remove the exclude-newer-package rule for argon2-cffi-bindings from 20 November 2026.
- Tracing is switched on when the API starts and only when MLflow answers then. Start MLflow
  (make mlflow) before the API to record the chat traces.
- Dependabot's runs on main stay red until phase-1 reaches main: torch cannot move to 2.15.0
  alone while torchvision 0.28.0 needs torch 2.13. The ignore rule is on phase-1.
- Pull request #6 is still open. Run the Mac tests before merging it.

### Exact next step

1. Step 1.8 on the Space from about 20 November 2026.
2. Then the end of Phase 1: merge origin/main into phase-1, a pull request to main and the
   version tag.

## Session 15 November 2026: live demo code and health checks (steps 1.8 and 1.9)

- Plan D47 for the live demo (e7b8fa9). Q3 answered: the Hugging Face email is verified and the
  account was created about 20 October 2026. Hugging Face's ZeroGPU page (checked 15 November
  2026) allows free accounts older than 30 days with a verified email, so the Space can be
  created from about 20 November 2026.
- Demo app (d82a882): demo/app.py (Gradio 6.32.0, spaces 0.52.0) and demo/chat.py send every
  message to service.chat(), the same agent harness as the API. harness.prepare() loads the model
  at start for the Transformers backend only. Demo profile in configs/harness.yaml: 8192 context
  tokens, 1024 answer tokens and 60 s. The demo group pins torch 2.13.0 and torchvision 0.28.0.
  make demo runs the page on the Mac with llama-swap. The git state reads as unknown where Git is
  missing.
- Checked in the code of the packages before writing: Gradio 6.32.0 hands each earlier turn as a
  list of content blocks, so demo/chat.py reads their text. The spaces decorator returns the
  function unchanged outside ZeroGPU and supports generator functions, so the answer streams.
- uv add --group demo also installed the demo packages here. mypy then read the real types of
  transformers and failed on code that had passed before, so the torch and transformers rule in
  pyproject.toml now has follow_imports = "skip": the result no longer depends on what is
  installed.
- Space files and upload (dc14814): ops/space_files.py builds the 24 files of the Space from a
  fixed list (the app, its card demo/README.md, src/mrag/, the configs the code reads and
  requirements.txt exported from uv.lock). .github/workflows/demo.yml uploads them after CI passed
  on a push to main, only once the repository variable DEMO_SPACE is set. Until then the run is
  skipped.
- Health check (896a400): ops/health_check.py checks the dashboard, every link on it and, once
  DEMO_SPACE is set, the state of the demo Space through the Hugging Face API, with 3 tries for
  network problems. A missing or private Space answers HTTP 401.
- Weekly workflow (190e205): .github/workflows/health.yml runs every Monday at 06:00 UTC and on
  demand. A failure opens one issue or adds a comment while it is open.
- Merge: origin/main merged into phase-1 (3d4d2ca). Pull request #7 merged as 1bc1685. No tag.
- Real checks: make demo on the Mac answered "The capital of Sweden is Stockholm." and the
  follow-up "And of Norway?" with "The capital of Norway is Oslo.", so the history reaches the
  model. Done-when of 1.9: a run with a wrong address opened issue #8 with the report (HTTP 404),
  a second one added one comment to it and a normal run passed without an issue. Issue #8 was
  then closed.
- Dependabot: after the merge its run on main was red. It tried to raise torch to 2.15.0, which
  the pin of torchvision 0.28.0 does not allow. Its pull request #6 kept torch at 2.13.0. Torch
  and torchvision are now skipped for minor and major updates, like MLflow.
- Tests: 199 unit tests passed on the Mac and in CI (run 43752764057 on main). Verification
  numbers checked for the 54 Python files the verification command lists and for the 2 in
  demo/, which that command does not list yet.

Notes for later steps:
- Step 1.8 ends on the Space, from about 20 November 2026: the owner creates the Space
  hossain007bhuiyan/multiagent-ai-lab-demo with the Gradio SDK and ZeroGPU hardware, a
  fine-grained Hugging Face token that can write only to that Space, the GitHub secret HF_TOKEN
  and the repository variable DEMO_SPACE. Then a merge to main uploads it.
- Checked only on the Space: whether torch 2.13.0 and the streamed answer run on ZeroGPU,
  whether Gradio in requirements.txt as well as in sdk_version matters and whether --delete "*"
  also removes the Space's .gitattributes.
- Pull request #6 (fastapi, openai, sqlalchemy, transformers, ruff, CI green) is open. Run the
  Mac tests before merging it, mainly for openai 3.46.0.
- make demo installs the demo group into the project environment and a plain uv run does not
  remove it. The transformers tests download Qwen3.5-0.8B, so they run only with
  uv run --group demo pytest -m transformers. They last ran on 1 November 2026 with torch 2.15.0.
- The torch ignore rule takes effect once .github/dependabot.yml reaches main.
- Before the next pull request to main, merge origin/main into phase-1.

### Exact next step

1. Step 1.10 (chat web page), shown to the owner for approval first.
2. Step 1.8 on the Space from about 20 November 2026.

## Session 15 November 2026: live dashboard (step 1.7)

- Review of the whole project before the step: ruff, mypy, 165 unit tests, pip-audit (0 known
  holes), 0 open Dependabot and secret scanning alerts and the active ruleset. It found 100
  documents whose status note still said that only Phase 0 was done. The note now points to
  the current state in WORK_PLAN.md section 1 (fd8415a). The root README.md stays as it is
  until the end of the project.
- Plan D46 (fd8415a). The GitHub Pages limits were checked again on docs.github.com.
- Generator (9dc0aa7): src/mrag/site_build.py builds one static page with Jinja2 from the
  plan (progress per phase and step, the architecture diagram), the changelog and results/
  (newest result per route, profile and dataset with an SVG trend line). Every value is
  HTML-escaped and the page loads nothing from other sites. CI builds it on every push.
- Pages workflow (d3ceb22): .github/workflows/pages.yml runs after CI passed on a push to main
  in this repository and builds exactly the tested commit. configure-pages is not used (it
  configures static site generators). The check of the event and the repository stops a pull
  request from a fork with a branch named main.
- Version record 0.0.2 (ecccb57) and a fix (92174b3): the dashboard test expected changes in
  Unreleased, which is empty right after a version is recorded, so CI failed. The tests had
  not been run after the changelog change. The test was fixed and the page shows a note for a
  version without changes.
- Merge: origin/main merged into phase-1 without file changes (21c2457). Pull request #3 merged
  as 0e1301e. Tag v0.0.2 on 0e1301e.
- GitHub settings (owner): Pages source GitHub Actions. GitHub created the environment
  github-pages, from which only main may deploy (checked through the API).
- Done-when: https://mdu-ai-lab.github.io/multiagent-ai-lab/ answers with HTTP 200, 38 kB, built
  from 0e1301e about 7 minutes after the merge (Pages run 43735516730).
- Tests: 174 unit tests passed on the Mac and in CI (run 43735340703 on main). Verification
  numbers of all 49 Python files checked.

Notes for later steps:
- Dependabot started once its settings reached main. Pull request #4 (7 Python packages, CI
  green) was closed without merging: it raised mlflow and mlflow-skinny from 3.17.2 to 3.18.0,
  whose release notes ask for mlflow db upgrade on the database. Dependabot now skips minor and
  major MLflow updates. The upgrade comes as its own planned change: make backup, mlflow db
  upgrade, the Mac tests and D40. The other 5 updates come back in the next weekly group pull
  request. Dependabot's comment on #4 says that closing a group pull request does not ignore its
  versions, so 3.18.0 can come again until the ignore rule is on main.
- Dependabot opens its pull requests against main. After merging one, run git merge
  origin/main on phase-1. Security updates always go to the default branch (GitHub's Dependabot
  options reference). An ignore entry also stops security pull requests for that package, so
  MLflow is ignored only for minor and major versions. The ignore rule takes effect once
  .github/dependabot.yml reaches main.
- The dashboard changes only with a merge to main (rule L).
- Before the next pull request to main, merge origin/main into phase-1.

### Exact next step

1. Step 1.8 (live demo), shown to the owner for approval first. Open question Q3 comes first:
   is the Hugging Face account older than 30 days with a verified email?

## Session 13 to 14 November 2026: API-first skeleton (step 1.6)

- Plan D45 (c602718).
- Harness settings and context building (8577855): configs/harness.yaml per profile (context
  tokens mac 8192, gpu 4096, ci 4096, a unit test compares them with the model servers. 1024
  answer tokens. 120 s). Tokens are counted exactly with the pinned Qwen3.5 tokenizer: one
  tokenizer.json (SHA-256 5f9e4d49...) for Qwen3.5-9B, 2B and 0.8B, chat format included. The
  newest earlier turns are kept within the budget. fastapi, uvicorn and tokenizers are direct
  dependencies. CI downloads the tokenizer and checks it.
- harness.run() (e72a2e8): events delta, done and error, the answer cap, the time limit and the
  request trace. Found before it caused harm: FastAPI runs each step of a streamed answer in a
  worker thread with a fresh copy of the context. A test showed the request totals were lost
  and closing the trace crashed ("was created in a different Context"). run() keeps every step
  in one context.
- API (2f83650): service.py and api.py with /v1/health, /v1/version, /v1/models and /v1/chat,
  make api on 127.0.0.1:8000. Tracing turns off with a warning when the MLflow server does not
  answer at start, because the MLflow client retries for minutes. The import test keeps the
  layers apart and was checked against two deliberately wrong imports.
- Disconnect fix (4ede663): with FastAPI's own event streaming a closed connection never reached
  our code. After Ctrl+C the model kept writing (to 117 of 200) and the trace lasted 417 s. The
  endpoint now builds its own stream and closes the answer when the connection closes: the trace
  lasted 3.9 s with mrag.stopped_early true. Checked first on a separate test server (closed
  0.04 s after the disconnect), then through the real API on the Mac.
- Real checks on the Mac: llama.cpp counted 71 prompt tokens for a chat request and our count
  was 71. A Mac test with Swedish, an emoji, extra spaces and earlier turns gives the same count
  as llama.cpp. The early-stop check records its trace in the integration-test experiment.
- Tests: 165 unit tests passed on the Mac and in CI (run 43534236718), 2 CI model tests passed
  in CI, 19 Mac tests passed (uv run pytest -m mac: 19 passed, 1 skipped). Verification numbers
  of all 47 Python files checked.

Notes for later steps:
- Not measured yet: the answer cap of 1024 tokens (the model client's default) and the time
  limit of 120 s (docs/06-api/error-handling.md). Steps 6.1 and 7.4 measure them.
- No input size limit beyond the token budget (12.4). No login until 1.10: the API listens on
  127.0.0.1 only.
- The stream sends no keep-alive comments. That matters only behind a proxy.
- Several chats at the same time are not tested (15.4). What happens when MLflow stops while the
  API runs is not checked.
- A new computer downloads the tokenizer once: uv run python -m mrag.harness.context.
- Before the next pull request to main, merge origin/main into phase-1.

### Exact next step

1. Step 1.7 (live dashboard), shown to the owner for approval first.

## Session 11 to 13 November 2026: free GPU profile (step 1.5)

- Plan: Kaggle is the main free GPU and Colab the backup (D10, D11, 2e167e3). vLLM 0.33.0 and
  llama.cpp b11960 are compared and GPU results travel as result bundles (D44, 44a4fa4).
- configs/gpu_candidates.yaml pins the server builds and the model files of every candidate by
  version, revision and SHA-256, with a unit test (3e9cf08).
- ops/gpu_smoke.py checks the GPUs, the driver and the disk, downloads one candidate with SHA-256
  checks, starts its server, asks five fixed public questions, saves each answer at once and
  writes one result bundle. ops/import_runs.py adds each bundle once to the Mac's MLflow
  (make pull-inbox) (e16339e).
- notebooks/kaggle_gpu.ipynb and notebooks/colab_gpu.ipynb run the smoke test at a chosen commit.
  vLLM 0.33.0 has its own locked Linux environment in ops/vllm-server (019e02c). CI's pip-audit
  accepts three setuptools advisories for that lock only, with a test that forces each exception
  out once its fix is in the lock (b612ea8).
- Fixes found by the real runs:
  - vLLM's default of 256 requests at once needed more Mamba cache blocks than 2 x T4 leave
    (217). The cap is 16. A server that does not start shows the end of its log (7c024a4).
  - On Colab another program already listens on port 8080 (llama-server: "couldn't bind HTTP
    server socket"). Colab also did not show what a child program writes. The server now gets a
    free port. The notebooks print the output of every program they run (bd17610).
  - The 27B vLLM candidate uses RedHatAI/Qwen3.8-27B-INT4 (revision e45c27e8). The model asks for
    an fp8 cache, which vLLM 0.33.0 allows only from compute capability 8.9, so the cache stays
    16-bit on the T4 (b70c32a).
  - vLLM 0.33.0 needs every file named in the weight index, so model_mtp.safetensors is pinned
    too. With 2 GPUs the worker error came long before the last 100 log lines, so an error now
    starts with the first error lines of the log (f2a15b5).
  - The gpu profile names kaggle-vllm-9b-16bit. Smoke test runs record only the model of their
    candidate. ops/check_result.py checks them against configs/gpu_candidates.yaml. Before, every
    smoke test run failed that check with "profile gpu not in configs/models.yaml". Now all 6
    imported runs pass every check (c989d94).
- Results (5 fixed public questions, medians, one question at a time):

| Run | Commit | GPUs | Correct | First token (s) | Tokens per s | Answer (s) | Server start (s) | Session (s) | GPU hours |
|---|---|---|---|---|---|---|---|---|---|
| kaggle-llamacpp-9b-16bit | b612ea8 | 2 x T4 | 5/5 | 0.555 | 23.39 | 0.691 | 135.0 | 424.2 | 0.2357 |
| kaggle-vllm-9b-16bit | 7c024a4 | 2 x T4 | 5/5 | 0.116 | 39.37 | 0.199 | 710.1 | 1176.4 | 0.6535 |
| kaggle-llamacpp-27b-4bit (2 runs, the second imported) | 7c024a4 | 2 x T4 | 5/5 | 0.678 | 17.51 | 0.849 | 135.0 | 502.0 | 0.2789 (first run 0.2598) |
| kaggle-vllm-27b-4bit | f2a15b5 | 2 x T4 | 5/5 | 0.197 | 36.27 | 0.289 | 725.1 | 831.1 | 0.4617 |
| colab-llamacpp-9b-8bit | bd17610 | 1 x T4 | 5/5 | 0.202 | 35.75 | 0.321 | 105.1 | 208.2 | 0.0578 |
| colab-vllm-9b-8bit | bd17610 | 1 x T4 | Stopped twice: no memory left for the cache (-0.07 GiB) | | | | | | Not measured |

- GPU hours are the smoke test time multiplied by the number of GPUs. Install time, idle time
  and failed tries are not included. Measured: 1.8896 on Kaggle (both 27B llama.cpp runs counted)
  and 0.0578 on Colab. Not measured: the first Kaggle vLLM 9B try (b612ea8), the first Kaggle
  vLLM 27B try (b70c32a), two Colab llama.cpp tries that failed on port 8080 and two Colab vLLM
  tries of about 20 minutes each. Kaggle's own quota display after the last run on 13 November
  2026: 03:32 of 30 hours used. It is Kaggle's count and is higher than the smoke test time
  above. What it includes and which days its week covers were not checked.
- Not comparable: the Colab llama.cpp run and the Kaggle vLLM 27B run reused model files already
  on disk from a failed try, so their download time and GPU hours are too low.
- Memory per T4 on Kaggle: vLLM 9B 8.83 GiB for the model and 85,430 tokens of cache (20.9 full
  requests of 4,096 tokens at once). vLLM 27B 8.89 GiB and 30,037 tokens (7.3 requests). vLLM's
  profiling run took 397 s of the 27B start.
- Tests: 133 unit tests passed on the Mac and in CI (run 43518202012), 2 CI model tests passed in
  CI, 16 Mac tests passed (uv run pytest -m mac: 16 passed, 1 skipped, 135 deselected).
  Verification numbers of all 34 Python files checked.

Notes for later steps:
- make pull-inbox is now tested with real bundles from the Drive inbox and from Kaggle. Finder
  adds .DS_Store files to data/inbox. The import uploads every file inside a bundle's files/
  folder, so delete them first: find data/inbox -name .DS_Store -print -delete.
- Run each measured candidate in a fresh Kaggle or Colab session. A reused session skips
  downloads and lowers the measured time.
- vLLM logs "Cannot use FA version 2" as an error on the T4. It is harmless: vLLM uses another
  attention method.
- The vLLM lock in ops/vllm-server can be audited only on Linux or with its platform markers
  removed.
- Dependabot may show the three accepted setuptools advisories once the vLLM lock is on main.
- rclone prints that its shared Google Drive client_id is retired during 2026. make backup and
  make pull-inbox need an own client_id before then.
- Push protection is still not tested with a real secret.
- Before the next pull request to main, merge origin/main into phase-1.

### Exact next step

1. Step 1.6 (API-first skeleton), shown to the owner for approval first.

## Session 7 to 9 November 2026: CI pipeline (step 1.4)

- Plan D42 (c6f1765). Code checks pinned in the dev group (b102773): ruff 0.17.3 with its default
  rules and a line length of 100, ruff format, mypy 2.4.1 (the strict checks for mrag, normal
  checks for ops/ and benchmarks/) and pip-audit 2.10.1. ruff format changed only the layout of 14
  Python files (verification numbers unchanged). Fixes the checks found: tracing records a stop
  such as Ctrl+C as text, check_result.py catches only MLflow errors, 9 points in measure_mac.py.
- .github/workflows/ci.yml (c392f99): job "Code checks and unit tests" on ubuntu-24.04 with ruff,
  formatting, mypy, pip-audit on both lock files, the unit tests and the evaluation gate. Read-only
  token, actions pinned to commit SHAs (checkout v7.0.1, setup-uv v10.3.3, cache v6.1.0), no
  stored artifacts. Python pinned to 3.12.16 for the platform and the MLflow server (1845968). The
  uv_build range and an unused mypy setting fixed (974a559).
- Job "Real model test" (6f4bb3d): llama.cpp b11960 ubuntu-x64 serves Qwen3.5-0.8B Q4_K_M from the
  new ci profile of configs/models.yaml. Both downloads are checked against their SHA-256 on every
  run and cached (517 MiB). 2 tests: a plain and a streamed answer.
- Evaluation gate ops/eval_gate.py with configs/eval/limits.yaml, no limits yet (79b8dfe).
  Dependabot (eb8c6f7): weekly, a 7-day wait for new releases, minor and patch updates grouped.
- GitHub settings (owner): secret scanning with push protection, Dependabot security updates and
  protect-main requiring both CI checks and a branch up to date with main. First secret scan: 0
  alerts.
- Done-when: CI green on phase-1 (run 42652265120, commit 8ee3d16). A deliberately failing test on
  the branch ci-must-fail turned CI red (run 42656989310, only that test failed). Its pull request
  #2 to main was BLOCKED with no conflict and 0 commits behind main. Closed without merging and
  the branch deleted.
- Tests: 91 unit tests passed on the Mac and in CI, 2 CI model tests passed in CI, 16 Mac tests
  passed with both servers (uv run pytest -m mac: 16 passed, 1 skipped, 93 deselected).
  Verification numbers of all 28 Python files checked.

Notes for later steps:
- Artifact and log retention stays at 90 days. Since 1 October 2026 it also deletes checks,
  workflow runs and commit statuses.
- The setting that requires actions pinned to a full-length commit SHA: switch it on after
  Dependabot runs on main, then check its first run.
- Before the next pull request to main, merge origin/main into phase-1. The up-to-date rule
  requires it. Checked: no conflict and no file changes.
- Dependabot starts only when .github/dependabot.yml is on main.
- Push protection was not tested with a real secret.
- llama.cpp marks almost every build as pre-release. b11960 stays because the Mac uses it.
- The label ubuntu-latest moves to Ubuntu 26.04 in November 2026. CI names ubuntu-24.04.

### Exact next step

1. Step 1.5 (free GPU profile), shown to the owner for approval first.

## Session 7 to 9 November 2026: agent harness package plan (during step 1.4)

- Plan D43 replaces D38: the agent harness is one package, src/mrag/harness/, with context
  building, retrieval at question time, memory, tools, the agent loop, limits, guards, answer
  checks and the request trace totals behind one entry, harness.run(), which streams answer
  events. service.py calls it from 1.6, so the API, the chat page and the demo never change
  their call. Indexing and the other model work at upload stay outside the harness.
- Rule C2 allows this one package. New step 7.7, FR-AGT-005, AT-7.7 and RISK-023. The import
  test of the harness starts in 1.6. Design note: docs/04-architecture/agent-harness.md.
- Commits 78ec8f4, e1e681b and the commit that adds this entry. No code, config or test files
  changed. uv run pytest: 91 passed, 1 skipped, 18 deselected. Verification numbers unchanged.
- Step 1.4 is in progress: 1.4.1 to 1.4.7 are done (commits c6f1765 to eb8c6f7). The step 1.4
  entry with its results follows at the end of the step.

### Exact next step

1. Sub-step 1.4.8: a deliberately broken commit on a test branch must fail CI.

## Session 6 and 7 November 2026: versioning rules (step 1.3)

- Plan D41. Prompts are text files in configs/prompts/ (the first comes in 6.1). prompts.py
  registers each changed text as a new MLflow prompt version and records every use in the
  trace and the run. Without MLflow the version is the file's fingerprint.
- configs/models.yaml pins each Mac model with source, revision and the SHA-256 of the 6 files
  llama-server loads. The 3 downloaded files match the SHA-256 names in the Hugging Face cache.
  A unit test keeps llama-swap.yaml and models.yaml in line. tests/integration/test_models_mac.py
  checks the files (about 11 GB, 15 s).
- Mac tests now run only with uv run pytest -m mac. uv run pytest runs the fast tests.
- Pipeline version: one fingerprint of the git commit, uncommitted changes, profile, config
  files and prompt files, taken at program start and stored on every run and trace.
- compose.yaml pins Qdrant by digest (sha256:9bfc89f9…4cd2, the same on Docker Hub and on this
  Mac).
- ops/check_result.py traces one run to its exact versions. AT-1.3 passed: run e3192767 (mac
  check) at commit ddd7abf, pipeline version p-74afc0dc4b62, RESULT: OK (0 warnings).
- Tests: 73 unit tests and 16 Mac tests passed. Commits 20f5319 to ddd7abf.

Notes for later steps:
- MLflow's own app versions (LoggedModel) need numpy and pandas, so they are not used.
- Runs made before step 1.3 have no pipeline version, so check_result.py reports them as failed.
- New files that Git does not track yet count by name only in the changes fingerprint.
- The running Qdrant container still uses the tag line. It changes to the digest line at the
  next docker compose up -d (same image, data stays in the volume).
- Dataset hashing comes with the datasets in step 2.1.

### Exact next step

1. Step 1.4 (CI pipeline), shown to the owner for approval first.

## Session 6 November 2026: MLflow (step 1.2)

- MLflow 3.17.2 (D40). The mlflow-skinny client is in the project environment. The full server
  has its own locked environment in ops/mlflow-server, because the two packages install the
  same files (1,326 shared files, counted in the 3.17.2 install files).
- make mlflow starts the server on 127.0.0.1:5001 with its data in mlflow/. It only accepts an
  address on this Mac and turns off usage statistics.
- tracing.py: one trace per request with its totals (tokens in and out, model calls, tool
  calls, time, fallback) and one span per model call. Runs record the git commit, config
  fingerprints, model and dataset versions, metrics and result files. Only runs marked for
  publishing are exported. On in the mac profile only. service.py calls tracing.setup() from
  step 1.6.
- llm_client.py records chat, streamed chat, embedding and rerank calls inside a request.
  Streamed answers report their token counts (stream_options include_usage, confirmed with
  llama.cpp b11960).
- export_results.py writes published runs to results/<route>/<date>_<run id>.json. Without a
  running server it stops at once with a message.
- make backup takes a clean copy of mlflow/mlflow.db. make restore-test checks its integrity
  and that MLflow opens it. Not run yet.
- Tests: 52 unit tests and 10 Mac tests with both servers passed. AT-1.2 passed. Commits
  6491fb1 to 1600e62.
- Checked on the Mac: run file links start with mlflow-artifacts:, so the mlflow folder can
  move to another computer. The server tells the MLflow page that usage data is off
  (disable_ui_telemetry true). The page still shows an information box about usage data.
  MLflow with its workers used about 125 MB (RSS).

Notes for later steps:
- MLflow 3.17.2 lists its automatic OpenAI tracing as tested only with openai 2.2.0 to 2.47.0.
  Model calls are therefore traced inside llm_client.py. Check MLflow's tested range for
  LangGraph before its tracing is turned on in 7.2.
- The tests show one warning from SQLAlchemy 2.1 about MLflow's database code (noload).
- Every run of the Mac tests adds one trace and one run to the MLflow experiment
  integration-test.
- One push failed with "fatal error in commit_refs_rules" on GitHub's side. The same push
  worked on the second try.
- Suggested: run make backup and make restore-test once, because the backup code changed in
  this step. Before that, create the own Google Drive client_id for rclone (note of 4 November).

### Exact next step

1. Step 1.3 (versioning rules), shown to the owner for approval first.

## Session 5 November 2026: GitHub workflow (step 1.1)

- gh 2.103.3 from Homebrew, logged in as Hossain007Bhuiyan.
- Repo settings: merge commits only. Branches are not deleted after a merge.
- Ruleset protect-main (id 26650257) on the default branch: pull request required with 0
  approvals, no deletion, no force push, merge method merge, no bypass. GitHub also set
  require_extra_approval_for_unattributed_changes to true by default. Its effect is not
  documented and not checked.
- Branch phase-1. Commit 46b3d12 records version 0.0.1 in CHANGELOG.md.
- AT-1.1 passed: a direct push of phase-1 to main was refused (GH013, "Changes must be made
  through a pull request"). Pull request #1 merged with merge commit 62c367c, tag v0.0.1.
- No code changed. Tests were not re-run.

### Exact next step

1. Step 1.2 (MLflow), shown to the owner for approval first.
2. These status changes reach main with the next pull request.

## Session 5 November 2026: agent harness plan

Replaced on 9 November 2026: D43 makes the harness one package (see the session of 7 to 9
November).

The agent parts of the plan were checked against current published sources on agent harnesses.

- Commit 521fd02: review and approval lines in the docs use group review wording. The
  architecture docs name the LangGraph agent graph.
- Commit 1709aba: one agent harness module in the plan (D38, R35): harness.py and
  configs/harness.yaml. Prompt token budget from 6.1, limits in 7.4, the new step 7.6 (tool
  list, allowed tools per route, basic safety rules, tool-call test on the Mac), chat history
  only in the chat tables of 1.10, request totals in traces (1.2) and cost per answer (2.3).
  Step 12.1 keeps the full rule tests. New FR-AGT-004, AT-7.6, the BFCL dataset, RISK-021
  and RISK-022. 20 docs follow the plan. Last updated date in 46 docs.
- No code, config or test files changed. Tests were not re-run.
- Check before Phase 1: plan version 1.10 in WORK_PLAN.md and 99 docs, 5 comments in 4 files,
  the current state row and R27. uv run pytest: 29 passed, 8 skipped. Verification numbers
  unchanged.

Notes for later steps:
- 7.6: tool calls of Qwen3.5-9B Q4_K_M on llama.cpp b11960 are not tested yet. The b11960
  source contains the parser that reads Qwen3.5 tool calls during thinking
  (common/parsers/qwen3-coder.cpp). The BFCL licence comes from its Hugging Face card and
  must be confirmed.
- 11.2: how the smolagents CodeAgent connects to llm_client.py is not checked yet.
- llama-server has experimental built-in tools (--tools). configs/llama-swap.yaml does not
  turn them on. Keep them off.

### Exact next step

1. Step 1.1 details in WORK_PLAN.md, docs/11-development-standards/git-workflow.md and
   CHANGELOG.md, shown to the owner for approval.
2. Phase 1, only after the owner says "start Phase 1".

## Session 4 November 2026: check and fixes

Full check of the repo, GitHub and the docs after the chat page plan.

- Mac tools upgraded for security fixes: uv 0.12.19 to 0.13.7 (advisory GHSA-hq85-5cpj-mr62)
  and rclone 1.73.1 to 1.75.2. uv sync, uv run pytest (29 passed, 8 skipped) and the
  verification numbers are unchanged.
- make backup 2026-11-04_010820: OK at commit 696d6d6. chat-preview is now on Drive. The run
  started before the rclone upgrade, so its log shows rclone v1.73.1.
- make restore-test 2026-11-04_015210: OK, all 7 checks, 4715 s.
- New backup rule (WORK_PLAN 15.1 item 5 and 6.4 rule 8): make backup and make restore-test
  at the end of the project or when the owner asks.
- Docs fixed: Q12 in the docs index, R1 to R34 in the traceability heading, first tag v0.0.0
  in the Git workflow, admin panel row in the screen specifications, database status line and
  the Last updated date of 62 docs.

Notes for later steps:
- Before the next backup: create an own Google Drive client_id for rclone. rclone says the
  shared client_id "will stop working during 2026" (rclone.org/drive, making your own client_id).
- pyproject.toml has uv_build>=0.12.19,<0.13.0. uv 0.13.7 still builds the project but warns.
- ops/backup.py: a backup stopped with Ctrl+C may still write result OK in its manifest
  (seen in the code, not tested).
- Step 1.10: admin panel features beyond user management are decided when 1.10 starts.

### Exact next step

1. Phase 1, only after the owner says "start Phase 1".

## Session 4 November 2026: chat page plan

The chat page preview (FastAPI, Jinja2, HTML, CSS and JavaScript, built outside this repo) was analysed.
Owner's decisions: rebuild it as platform code in the new step 1.10 with login (D37, R34). It was moved
from the repo folder to /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/chat-preview (outside Git,
included in make backup). WORK_PLAN.md and the docs were updated to match. New open question Q12.

Notes:
- The preview's .venv still points to its older copy on the Desktop. Run uv sync --reinstall in
  chat-preview before using it there. The Desktop copy still exists.
- Step 1.10: hash passwords as the OWASP Password Storage Cheat Sheet recommends (the preview uses scrypt
  with n=2**14, below that advice). Add a check against forged requests, delete expired sessions, fix the
  feedback not-found message (it uses the user message), remove the 700 ms wait in the page script and
  write the real tables into the data dictionary and the ER diagram.
- The preview has no saved tests. Step 1.10 adds them under tests/.

### Exact next step

1. Phase 1, only after the owner says "start Phase 1".

## Session 3 November 2026: check after Phase 0

Start-of-session checks passed (Qdrant had to be started again with docker compose up -d).
The full check of all files found 13 docs places that still showed Phase 0 in progress,
old test counts or old requirement status. They were missed at the end of Phase 0. All fixed,
see CHANGELOG.md [Unreleased].

Notes for later steps:
- Step 1.4: mypy reports transformers as missing when the demo group is not installed.
- Step 1.5: make pull-inbox has no test and was never run. Test it with the first Colab result.

### Exact next step

1. Phase 1, only after the owner says "start Phase 1".

## Session 2 to 3 November 2026: step 0.6

Step: 0.6 Backup and sync. Status: done.

### What was done

- Makefile and ops/backup.py: make backup, make restore-test (FULL=1 also downloads
  multiagent-ai-lab-local) and make pull-inbox. Target: My Drive/Project/MDU Offline Project.
- tests/unit/test_backup.py: 15 tests.
- Docs: WORK_PLAN.md D12, D13, D35, D36, Q2, sections 6.3 and 6.4. The same rules in 14 other docs.
- Verification numbers: ops/backup.py 13b6feaaa541, tests/unit/test_backup.py 0dda5947695d.
  All other files unchanged.

### Test results

| Run | Result |
|---|---|
| uv run pytest | 29 passed, 8 skipped |
| ruff 0.17.3 and mypy on ops | No issues |
| make backup | OK. 5,269 and 21,916 files, about 35.0 GB on Drive |
| make restore-test FULL=1 | All downloaded files match the SSD |
| make restore-test | OK, all 7 checks |

### Problems and fixes

- The first upload took about 17 hours (about 27,000 small files). Later runs upload only
  changed files (about 7 minutes).
- Run make restore-test right after make backup. Files created on the SSD after the backup
  count as differences.

### Deviations from the plan

None.

### Exact next step

1. Phase 1, only after the owner says "start Phase 1".

## Session 1 November 2026: step 0.5

Step: 0.5 Model client. Status: done.

### What was done

- src/mrag/llm_client.py: one client for all model calls (D34). get_client() reads the profile
  from .env and the roles from configs/models.yaml. Two backends:
  - openai_server (llama-swap on the Mac, vLLM on GPU later): chat, chat_stream, embed, rerank.
  - transformers (demo): chat and chat_stream. embed, rerank and JSON schema output give a
    NotSupportedError for now.
- Error types: ModelUnavailableError (server not reachable or timeout), InputTooLongError,
  ModelServerError (for example out of memory), NotSupportedError, all based on LLMError.
- Thinking is off unless a caller sets thinking=True. Reasoning text is returned separately.
- Typed results: ChatResult (text, reasoning, usage, finish_reason) and RerankResult.
- configs/models.yaml: profiles mac (llama-swap model IDs) and demo (Qwen/Qwen3.5-9B at revision
  c202236235762e1c871ad0ccb60c8ee5ba337b9a). Other profiles are added when their models are tested.
- Dependencies: openai 3.42.0 and pyyaml 6.0.3 (main), pytest 9.2.0 (dev group), transformers
  5.22.1, torch 2.15.0, torchvision 0.29.2 and pillow 13.0.0 (demo group, not installed by default).
- Test model for the transformers backend: Qwen/Qwen3.5-0.8B at revision
  2fc06364715b967f1860aea9cf38778875588b17 (Apache-2.0, about 1.8 GB in
  multiagent-ai-lab-local/hf-cache).
- Verification numbers: src/mrag/llm_client.py e7db46eb22ad, tests/unit/test_llm_client.py
  6c1d8f9a44c5, tests/integration/conftest.py 6d596db098e4, tests/integration/test_llm_client_mac.py
  91f740196030, tests/integration/test_llm_client_transformers.py 9292c4dcf0d8. Unchanged:
  src/mrag/__init__.py 3543b4693a36, src/mrag/config.py 24c7a5d4b87c, src/mrag/db.py 511eeaebbdbd,
  migrations/env.py c95357b4cf62, benchmarks/measure_mac.py 7c010b9ebef2. The SHA-256 of
  configs/models.yaml starts with 7fee9c963b19.

### How to run the tests

In Terminal, in /Volumes/MacbookAPFS/Project/multiagent-ai-lab, first load .env:

```
set -a
source .env
set +a
```

- All tests (the real-model tests skip themselves when their server or packages are missing):
  `uv run pytest`
- Mac model server tests: start llama-swap as described in the step 0.3 section, then
  `uv run pytest -m mac`
- Transformers backend tests: `uv run --group demo pytest -m transformers`

### Test results

| Run | Result |
|---|---|
| uv run pytest | 14 passed, 8 skipped |
| uv run pytest -m mac (llama-swap running) | 7 passed: text, stream, thinking switch, image, JSON schema, embedding, rerank |
| uv run python -m mrag.llm_client | "mac profile answered: ready" |
| uv run --group demo pytest -m transformers | 3 passed: text, stream, image |
| Thinking mode in the transformers backend (checked by hand) | Answer "5", reasoning returned separately |
| mypy on src/mrag | No issues |
| ruff 0.17.3 (default rules) on src and tests | All checks passed |

### Problems and fixes

- The Qwen image processor in transformers needs Pillow and torchvision. transformers does not
  install them, so both are in the demo group.
- mypy and ruff found three small points (an unused variable in a test, the type of the rerank
  answer, transformers type hints for model.to). All fixed.
- macOS Finder writes .DS_Store files into .venv. When uv removes the demo packages, folders with
  only these files stay behind and Python sees an empty transformers package. Fix: the
  transformers test skips unless transformers 5.22.1 or newer is really installed (minversion).

### Deviations from the plan

- The transformers backend does chat only. Embedding and reranking for it come with the retrieval
  work of the demo (steps 1.8 and 5.x). JSON schema output is not available in it.
- embed() takes text only. Image embeddings are designed in step 5.2.

### Notes for later steps

- Step 1.4: ruff 0.17.3 reports 9 style points in benchmarks/measure_mac.py (subprocess.run without
  check, one open() without a with block, two newer spellings). Fix them with the project's ruff
  rules.
- Step 1.2: confirm that MLflow tracing works with openai 3.x.
- Step 1.8: on the demo GPU, the fast kernels for Qwen3.5 (causal_conv1d, flash-linear-attention)
  can replace the slower PyTorch fallback that the Mac uses.
- End of Phase 0: update the status banner in the 99 docs and docs/README.md (it still says only
  the step 0.1 setup exists as code).

### Exact next step

Next session (connect the SSD first, then start Docker Desktop):
1. Step 0.6 Backup and sync: rclone with Google Drive, multiagent-ai-lab-backup with backup/ and
   inbox/, make backup, make pull-inbox and make restore-test, the rules of section 6.4 in the
   docs, decide Q2. Ask the owner before writing any file (rule C3).

## Session 31 October to 1 November 2026: step 0.4

Step: 0.4 Measure the Mac. Status: done.

### What was done

- Smaller model variants made from the official weights already on the SSD (no download):
  Q4_K_M of the embedding and reranker models (through an F16 file and llama-quantize) and
  Q8_0 image parts. All in multiagent-ai-lab-local/models. The Q4_K_M reranker keeps
  pooling_type 4 (rank), the classifier labels and cls.output.weight.
- benchmarks/measure_mac.py: starts llama-server for each scenario, runs a fixed workload
  (streamed chat without thinking, one image question, 16 text pieces and one image for the
  embedding model, one question against 20 documents and one image for the reranker), samples
  wired memory twice per second, reads each server's total memory with footprint and writes
  results/p0_resources.csv.
- src/mrag/config.py: new settings llama_server and models_dir (from MRAG_LLAMA_SERVER and
  MRAG_MODELS_DIR in .env).
- configs/llama-swap.yaml: measured settings (D33). Main, embedding and reranker in the group
  "rag" (loaded together). The helper in its own group swaps with them.
- Verification numbers: src/mrag/__init__.py 3543b4693a36, src/mrag/config.py 24c7a5d4b87c,
  src/mrag/db.py 511eeaebbdbd, migrations/env.py c95357b4cf62, benchmarks/measure_mac.py
  7c010b9ebef2. The verification command now also lists the benchmarks folder. The SHA-256 of
  configs/llama-swap.yaml starts with 8e64339f8d6e.

Commands for the variants (from multiagent-ai-lab-local/tools/llama.cpp-src-b11960, shown for
the reranker, the embedding model is the same with its own snapshot folder and names):

```
HF_HUB_OFFLINE=1 ../llama-convert-venv/bin/python convert_hf_to_gguf.py <snapshot folder> --outtype f16 --outfile ../../models/Qwen3-VL-Reranker-2B-F16.gguf
../llama.cpp-b11960/llama-quantize ../../models/Qwen3-VL-Reranker-2B-F16.gguf ../../models/Qwen3-VL-Reranker-2B-Q4_K_M.gguf Q4_K_M
HF_HUB_OFFLINE=1 ../llama-convert-venv/bin/python convert_hf_to_gguf.py <snapshot folder> --mmproj --outtype q8_0 --outfile ../../models/mmproj-Qwen3-VL-Reranker-2B-Q8_0.gguf
```

### How to run the measurement

Close browsers and other large apps. In Terminal, in /Volumes/MacbookAPFS/Project/multiagent-ai-lab:

```
set -a
source .env
set +a
uv run python benchmarks/measure_mac.py
```

It takes about 15 minutes and overwrites results/p0_resources.csv.

### Test results (run on 31 October 2026, commit d3c54be, llama.cpp b11960, GPU limit 12124 MB)

| Scenario | Status | Peak wired increase | Speed |
|---|---|---|---|
| Main alone, ctx 8192 | ok | 6983 MB | First token 0.42 s, 14.6 tokens/s, image answer 3.4 s |
| Main alone, ctx 32768 | ok | 7757 MB | First token 0.41 s, 14.1 tokens/s |
| Helper alone, ctx 4096 | ok | 2242 MB | First token 0.11 s, 40.2 tokens/s |
| Embedding alone, Q8_0, image F16, ctx 4096 | ok | 3996 MB | 7.4 s |
| Reranker alone, Q8_0, image F16, ctx 8192 | ok | 4158 MB | 11.3 s |
| Main + embedding Q8_0 + reranker Q8_0, images Q8_0 | out of memory | 12055 MB | - |
| Main + embedding Q4_K_M + reranker Q4_K_M, images Q8_0 | ok | 11839 MB | Embedding 8.3 s, reranking 12.8 s |
| Main + embedding Q4_K_M + reranker Q4_K_M text only | ok | 10968 MB | Chat 14.7 tokens/s, embedding 8.3 s, reranking 12.2 s |

Extra test through llama-swap with the chosen settings and a full page image (1240 x 1754):
the embedding model and the main model both handled the page, peak wired increase 10738 MB,
no out-of-memory error. The 5 test calls of step 0.3 pass with the new settings. Embedding
similar 0.891 and unrelated 0.26. Reranking keeps the correct document first (0.686).

### Problems and fixes

- llama-server picks a new image placeholder at every start. Its README still shows the old
  fixed one. The script reads the current placeholder from /props (media_marker).
- A full page image needs about 2150 tokens, more than the embedding context of 2048. Fix:
  --image-max-tokens 1280, the image limit in the model's own preprocessor_config.json.
- Swap use grew from 1.5 GB to 3.9 GB during the out-of-memory scenario. macOS released it
  slowly afterwards.

### Deviations from the plan

- The reranker runs text only next to the other two models. Step 5.4 planned image reranking.
  To be revisited in 5.4 (for example a separate image reranker that swaps in when needed).
- The quality of the Q4_K_M embedding and reranker models is not measured yet. Step 5.5.
- The helper cannot stay loaded with the other three models (all four do not fit). Phase 7
  decides whether the helper is kept.
- The scenario "current settings together" was not repeated. Step 0.3 already showed it runs
  out of memory.
- New top-level folder benchmarks/ for tools that are not platform code (rule C2, section 8.2).
- Step 0.7 marked done in the same session: docs/WORK_PLAN.md is on GitHub and shows Phase 0 progress.

### Notes for later steps

- Reranking costs about 0.6 s per document on the Mac. Phase 5 sets how many candidates are
  reranked.
- A larger main context is cheap: ctx 32768 costs about 0.8 GB more than ctx 8192 (step 6.2).
- The margin to the GPU limit is about 1.3 GB. Other large GPU apps can still cause an
  out-of-memory error.
- The F16 files of the embedding and reranker models stay in multiagent-ai-lab-local/models for
  other quantisations later.

### Exact next step

Next session (connect the SSD first):
1. Step 0.5 Model client: llm_client.py, one wrapper for all model calls (OpenAI-style server
   on the Mac and on GPU, Transformers for the demo), chosen by profile. Ask the owner before
   writing any file (rule C3).

## Session 31 October 2026: step 0.3

Step: 0.3 Mac model server. Status: done.

### What was done

- llama.cpp build b11960 (the code of release v0.8.0, 28 October 2026) and llama-swap v268 from
  their GitHub releases. The SHA-256 of both downloads matched the published values. Metal works:
  Apple M2 with about 12 GB usable GPU memory (MTL0 12124 MiB).
- Models (all Apache-2.0, pinned revisions, SHA-256 of every large file checked):

| Model | Source | Files |
|---|---|---|
| Qwen3.5-9B (main) | unsloth/Qwen3.5-9B-GGUF at 3885219b6810 | Qwen3.5-9B-Q4_K_M.gguf, mmproj-F16.gguf |
| Qwen3.5-2B (helper) | unsloth/Qwen3.5-2B-GGUF at f6d5376be1ed | Qwen3.5-2B-Q8_0.gguf (text only) |
| Qwen3-VL-Embedding-2B | Qwen/Qwen3-VL-Embedding-2B at 9f2f7e710d6d, converted locally | Qwen3-VL-Embedding-2B-Q8_0.gguf, mmproj-Qwen3-VL-Embedding-2B-F16.gguf |
| Qwen3-VL-Reranker-2B | Qwen/Qwen3-VL-Reranker-2B at 4bd860ac4f15, converted locally | Qwen3-VL-Reranker-2B-Q8_0.gguf, mmproj-Qwen3-VL-Reranker-2B-F16.gguf |

- configs/llama-swap.yaml: one llama-server per model, paths from environment variables,
  127.0.0.1 only, --offline, unload after 600 s without requests.
- .env.example: HF_HOME now points to multiagent-ai-lab-local/hf-cache. New MRAG_LLAMA_SERVER and
  MRAG_MODELS_DIR.
- File check: the SHA-256 of configs/llama-swap.yaml starts with a8dc4b57d2c8. No Python file
  changed, so the verification numbers are unchanged.

### How to repeat the conversion

The Python environment comes from requirements/requirements-convert_hf_to_gguf.txt of the same
build (torch 2.11.0, transformers 4.57.6, numpy 2.2.6). Commands for the reranker (the embedding
model is the same with its own snapshot folder and file names):

```
cd /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/tools/llama.cpp-src-b11960
HF_HUB_OFFLINE=1 ../llama-convert-venv/bin/python convert_hf_to_gguf.py /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/hf-cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818 --outtype q8_0 --outfile /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/models/Qwen3-VL-Reranker-2B-Q8_0.gguf
HF_HUB_OFFLINE=1 ../llama-convert-venv/bin/python convert_hf_to_gguf.py /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/hf-cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818 --mmproj --outtype f16 --outfile /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/models/mmproj-Qwen3-VL-Reranker-2B-F16.gguf
```

Embedding snapshot folder: models--Qwen--Qwen3-VL-Embedding-2B/snapshots/9f2f7e710d6d81056aa5c0a4f04764fec6bb7bda

### How to start the model server

In Terminal, in /Volumes/MacbookAPFS/Project/multiagent-ai-lab:

```
set -a
source .env
set +a
/Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/tools/llama-swap-v268/llama-swap --config configs/llama-swap.yaml --listen 127.0.0.1:8080
```

### Test results (through llama-swap from configs/llama-swap.yaml)

| Test | Result |
|---|---|
| Text chat (Qwen3.5-9B) | "The capital of Sweden is Stockholm." About 14 tokens per second |
| Chat with an image (red and blue halves) | Described the red left half and the blue right half correctly |
| Embedding | 2048 dimensions. Similar sentences 0.888, unrelated 0.238 |
| Reranking | Correct document first (0.751), related wrong document 0.446, unrelated 0.249 |
| JSON output with a schema | {"city": "Stockholm", "country": "Sweden"} |
| Helper (Qwen3.5-2B) | Answers |

### Problems and fixes

- The community reranker GGUF (mradermacher) has no rank pooling and no cls.output tensor, so it
  cannot rerank. Fix (D32): converted locally. Its header now has pooling_type 4 (rank) and the
  classifier labels yes and no. The cls.output.weight tensor is present.
- GPU out of memory with the main, embedding and reranker models loaded together
  ("Insufficient Memory", kIOGPUCommandBufferCallbackErrorOutOfMemory) with context sizes
  8192, 4096 and 8192. The failed llama-server stays broken until it is restarted. Fix for now:
  only one model runs at a time (llama-swap default).
- VS Code copies .env into each terminal when the terminal opens. These values override .env. After changing .env, open a new terminal. The start command above loads .env itself.
- The folders .hf-cache, tools and models were first created directly in Project/ and then moved
  into Project/multiagent-ai-lab-local (owner's decision, D31). The converter environment was
  created again after the move. All tests passed again afterwards.

### Deviations from the plan

- One model at a time instead of all models together, until step 0.4 measures what fits.
- Downloads are in multiagent-ai-lab-local/hf-cache instead of Project/.hf-cache (D31).
- llama-server uses the rerank template written by the converter. It adds empty think tags that
  Qwen's own reranker template does not have, so scores can differ slightly from Qwen's
  reference. To be measured in steps 5.4 and 5.5.
- Qwen3.5-9B thinks before it answers by default. When to switch thinking off is decided in
  later phases.
- The step 0.1 point "HF_HOME from .env is not exported" is solved for the model server by the
  start command.

### Notes for later steps

- Step 0.4: context sizes and quantisation in configs/llama-swap.yaml are first values. The GPU
  limit is about 12 GB.
- The internal model name of the converted files is the revision hash (cosmetic only).
- ggml-org/Qwen3.5-0.8B-GGUF (published by the llama.cpp team) exists for the CI tests in step 1.4.

### Exact next step

Next session (connect the SSD first):
1. Step 0.4 Measure the Mac: a script loads the models alone and together, records peak RAM,
   words per second and time to first word in results/p0_resources.csv, then context size and
   quantisation are chosen. Ask the owner before writing any file (rule C3).

## Session 31 October 2026: step 0.2

Step: 0.2 Search database. Status: done.

### Start-of-session checks

- Mac and GitHub in sync, all files from the last handover present, uv sync and
  mrag.config work, verification numbers unchanged, the rules file is only in
  .git/info/exclude and no tool names are on GitHub.
- Step 0.1 marked done (all its done-when checks passed).

### What was done

- compose.yaml: Qdrant v1.20.0 (latest stable release, 22 October 2026, arm64 image),
  REST port 6333 on 127.0.0.1 only, data in the Docker volume
  multiagent-ai-lab_qdrant_data, usage statistics off (QDRANT__TELEMETRY_DISABLED).
- File check: the SHA-256 of compose.yaml starts with 91e40b0d630d. No Python file
  changed, so the verification numbers are unchanged.

### Test results (with the owner)

| Test | Result |
|---|---|
| docker compose up -d | Network, volume and container created |
| Health check /healthz | healthz check passed |
| Qdrant log | No filesystem warning. "Telemetry reporting disabled". Version 1.20.0 |
| Storage file system inside the container | ext2/ext3 (ext4 family) |
| Collection restart_test after docker compose restart | Still there |
| Collection after docker compose down and up (container created again) | Still there |
| Test collection deleted | Collections list empty |

### Problems and fixes

- A folder shared from macOS shows up as FUSE inside the container. Qdrant v1.20.0 then
  logs "Filesystem check failed ... FUSE filesystems may cause data corruption due to
  caching issues" (tested with a temporary folder on the SSD, deleted afterwards).
  Fix (owner approved, D30): a Docker volume inside Docker Desktop's disk image, which
  is on the SSD (/Volumes/MacbookAPFS/Project/docker-data/DockerDesktop).

### Deviations from the plan

- Section 6.3 named qdrant_storage/ in the repo. Qdrant now uses the Docker volume (D30).
  qdrant_storage/ stays in .gitignore (unused, harmless).
- Only port 6333 is published. The gRPC port 6334 is added when a module needs it.

### Notes for later steps

- docker compose down -v, docker volume prune --all and a Docker Desktop reset delete the
  Qdrant data. It can be rebuilt from the documents.
- The volume name comes from the folder name multiagent-ai-lab.
- The Python Qdrant client added later must match server v1.20.0.
- Company guide (15.5): on Linux a volume or a folder on a dedicated disk both work.
  On Mac and Windows use a volume.

### Exact next step

Next session (connect the SSD first, then start Docker Desktop):
1. Step 0.3 Mac model server: llama.cpp with Metal, llama-swap and the 4 models
   downloaded to /Volumes/MacbookAPFS/Project/.hf-cache. HF_HOME must reach the
   download tools (see the step 0.1 deviations below). Ask the owner before writing
   any file (rule C3).

## Session 30 to 31 October 2026: step 0.1

Step: 0.1 Project setup. Status: done.
Sub-steps 0.1.1 and 0.1.2 written and tested, then verified by the owner (output
and verification numbers matched). 0.1.3 organization and public repo created by the owner.
0.1.4 first commits pushed, then the repo was deleted and created again with one fresh commit
(decision D29). The earlier commits no longer exist on GitHub.
0.1.6 this update.

### Done-when test of step 0.1

| Check | Result |
|---|---|
| uv run python -m mrag.config prints the settings | Passed (owner) |
| Repo on GitHub with no data files | Passed. Checked through the GitHub API after the repo was created again: 124 files, no .env, no database, nothing from data/private, data/public, scripts/ or .vscode/ |
| The local rules file is loaded | Passed. Checked at the start of the next session on 31 October 2026 |
| Verification numbers match (rule C13) | Passed (owner) |

### Owner decisions in this session

| Item | Decision |
|---|---|
| Q1 licence | Apache-2.0 |
| Q8 "full access" | Admin role on the multiagent-ai-lab repo. The owner stays the only organization Owner |
| Migration tool | Alembic from the start |
| scripts/ (planning helper scripts) | Stay in the project folder, ignored by Git |

### Files created

pyproject.toml, uv.lock, .python-version, .gitignore, .env.example, LICENSE (official
Apache-2.0 text from apache.org), README.md, CHANGELOG.md, a local rules file (not in Git), docs/HANDOVER.md,
src/mrag/__init__.py, src/mrag/config.py, src/mrag/db.py, migrations/env.py,
migrations/script.py.mako and the planned empty folders (configs, data/annotations, results,
tests/unit, tests/integration, tests/e2e, tests/fixtures, notebooks, demo, migrations/versions).
data/private and data/public exist only locally.

### Test results (run on the Mac)

| Test | Result |
|---|---|
| uv sync | Python 3.12.14, 12 packages: alembic 1.20.1, pydantic-settings 2.16.2, sqlalchemy 2.1.6 and their dependencies |
| uv run python -m mrag.config (without and with .env) | Prints all 7 settings |
| Environment variable overrides .env | Works (MRAG_PROFILE=ci) |
| Wrong profile value | Clear error listing the allowed values |
| uv run alembic upgrade head, alembic current | Work. SQLite file created at data/app.db |
| SQLite settings | foreign_keys = 1, journal_mode = wal |
| Alembic revision template | A generated revision parses. Test revision deleted afterwards |

Verification numbers (rule C13): src/mrag/__init__.py 3543b4693a36, src/mrag/config.py
4239cc4118f7, src/mrag/db.py 511eeaebbdbd, migrations/env.py c95357b4cf62.

### Problems and fixes

- uv cache not on the SSD inside this project. Cause: uv stops looking for config files at the
  first pyproject.toml that has a [tool.uv...] section. Ours has [tool.uv.build-backend]
  (needed for the package name mrag), so /Volumes/MacbookAPFS/Project/uv.toml is ignored and
  uv uses ~/.cache/uv on the internal disk. Fix (owner approved): ~/.zshrc now sets
  UV_CACHE_DIR=/Volumes/MacbookAPFS/Project/.uv-cache when the SSD is connected. Checked in a
  new shell: uv cache dir prints the SSD path. Nothing machine-specific is in the repo.

### Deviations from the plan

- New folder migrations/ (Alembic). Not in WORK_PLAN.md section 8.2 yet.
- No alembic.ini: Alembic settings are in pyproject.toml under [tool.alembic].
- SQLite file at data/app.db. Its backup layer is not in section 6.3 or 6.4 yet. To decide in step 0.6.
- MLflow default port 5001 instead of 5000 (macOS AirPlay Receiver uses 5000).
- Model server port 8080 in .env.example is a placeholder until step 0.3.
- HF_HOME from .env is read by config.py but not exported to the environment. Step 0.3 must make
  sure the model download tools use /Volumes/MacbookAPFS/Project/.hf-cache.
- docs/07-security/secrets-management.md says .env.example lists names without values.
  WORK_PLAN.md step 0.1 asks for paths, ports and HF_HOME in it, so it has safe default values
  and no secrets.

### Docs updated (WORK_PLAN.md v1.8)

- WORK_PLAN.md: Current State, decisions D23 to D27, Q1 and Q8 answered,
  uv cache row in 6.3, migrations/ in 8.2, step 0.1 status.
- All 99 other docs: status banner, link to WORK_PLAN.md v1.8 and Last updated date. Rows copied
  word for word from WORK_PLAN.md (Q1, Q8, uv cache, 8.2) updated to match.
- README.md, database-design.md, environment-configuration.md, testing-status.md, roadmap.md,
  milestones.md: status and decided items. ADR-005 title fixed (it said Phase 1, the decision says Phase 15).
- .gitignore also ignores .vscode/ (personal editor settings).

### Repo created again: no tool names

- Owner's decision D29 and new rule C15: the local rules file and tool settings stay
  local (.git/info/exclude, never pushed). Repo files and commit messages name no development
  tools.
- The GitHub repo was deleted and created again with one fresh commit, so the old
  history is gone. Checked: the GitHub API no longer finds the old commits.
- Owner's rule C16: no "step", "phase" or plan numbers in code comments, config comments or commit
  messages. Comments in db.py, config.py and .env.example reworded (verification numbers unchanged,
  only comments changed). The message of the first commit was corrected the same way.
- Owner's feedback: fix only exactly what needs fixing. Never delete and re-push everything when
  a targeted fix is possible.

### Earlier: vague wording removed (WORK_PLAN.md v1.9)

- First commit pushed to github.com/mdu-ai-lab/multiagent-ai-lab (organization and public repo
  created by the owner).
- Owner's decision D28 and new rule C14: no product comparisons in the repo. All 31 places in
  README.md and docs/ (13 files) now describe the real feature instead. The banned words appear
  only inside rule C14 and decision D28, which name them in order to ban them.
- The local rules file has rule C14. docs/11-development-standards/coding-standards.md has the C14 row
  (word-for-word copy of section 5.2). All doc links point to WORK_PLAN.md v1.9.
- Owner's decision: the README description is only "Work in Progress" for now. A description
  is written later, when features exist.

### Exact next step

Next session (connect the SSD first):
1. Step 0.2 (Qdrant in compose.yaml with a fixed version and its data folder on the SSD).
   Start Docker only after the SSD is connected. Ask the owner before writing any file (rule C3).

Not done yet by plan design (later steps): CI (1.4), make backup (0.6). The end-of-session
checklist items for CI and backup can't run until those steps exist.
