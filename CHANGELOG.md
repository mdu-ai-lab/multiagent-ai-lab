# Changelog

All notable changes to this project are listed here, newest first.
Versions are tagged at the end of each phase (WORK_PLAN.md rule G).

## [Unreleased]

### Security

- Pillow 13.0.0 has advisory CVE-2026-137940 with no fixed release yet. It is in the platform, MLflow server and vLLM server locks. The project never calls ImageMath, where the hole is. transformers 5.20.2 in the vLLM server lock has advisory CVE-2026-145808, fixed in 5.25.0. vLLM 0.33.0 allows only transformers below 5.21.0. The hole is in the transformers serve command, which is never run. The owner accepted both. CI accepts the Pillow advisory on all three audits and the transformers advisory on the vLLM audit only. A test fails as soon as a lock holds a fixed version, so the exception must then be removed.

### Added

- File upload for logged-in users: POST /v1/documents stores a file (up to 50 MB, MRAG_MAX_UPLOAD_MB) with a queued job, GET /v1/documents lists the own documents with the state of their newest version, GET /v1/jobs/{job_id} shows the state of one job and DELETE /v1/documents/{document_id} removes a document with all its versions and files. Nobody sees or deletes the documents of another user.
- Versions and duplicates: the same bytes from the same user are stored once, the same name with other bytes is a new version and the same bytes after reading failed start that job again. Files are stored under the version's ID.
- The upload worker (worker.py) with its job queue in the app database (jobs.py): one job at a time, a heartbeat while it works, jobs of a stopped worker back in the queue, at most 3 attempts and the results of processing saved together with "done". A test kills a worker in the middle of a job and a new worker finishes it.
- The chat page uploads files from the paperclip and by drag and drop and shows each file as waiting, being read, ready or failed with the reason. Deleting a file asks first. A note says that files are not used in answers yet.
- Deleting an account, by its owner or by an admin, also removes its uploaded files.
- Reading uploaded files with Docling 2.159.0 (parse.py): PDF, Word, PowerPoint, Excel, CSV, HTML, Markdown, text, PNG and JPG become one common format with titles, headings, text, list items, tables, figures, captions and the page numbers of formats with pages. Scanned pages and images are read with OCR. The result is saved with the version. Docling and its models are a separate package group (uv sync --group ingest), so CI stays small.
- The upload checks the file type by its content and refuses other types with a clear message. A PDF with more than 1,000 pages (MRAG_MAX_PAGES) is refused before reading. A file that can be read only in part fails with its own reason.
- make worker starts the upload worker. It refuses to start when HF_HOME is not set, when its folder is missing or when another Hugging Face cache setting points outside it, so Docling's models always go to the configured cache. Failure reasons are codes with texts in English and Swedish. A test kills a worker while Docling reads a 40-page PDF and a new worker reads it to the end.
- OCR test (benchmarks/ocr_test.py): RapidOCR 3.10.1, EasyOCR 1.7.2 and the text recognition built into macOS (ocrmac 1.0.1) read 100 CORD receipts and 20 Swedish pages made to look scanned in Docling on the Mac. Qwen3.5-9B read the same pages as a document vision model on Kaggle (benchmarks/ocr_vision.py). The engine is chosen by a rule fixed before the run: the lowest mean character error rate of the receipts and the Swedish pages among the engines that run on the Mac within 20 seconds per Swedish page. Empty, partial and failed reads are counted apart. Results in results/ocr_test.csv.
- The setting MRAG_OCR_ENGINE picks the OCR engine of the upload worker. The mac profile reads with the text recognition built into macOS, which had the lowest error rate (0.0843 on the receipts and 0.0003 on the Swedish pages against 0.1001 and 0.0043 for RapidOCR). It exists only on a Mac, so the other profiles read with RapidOCR. macOS keeps its compiled models in HF_HOME.

### Changed

- Package updates after version 0.2.0, each release at least 7 days old: setup-uv 10.4.2 in the workflows, Qdrant v1.20.2 in compose.yaml and six Python packages (among them fastapi 0.165.2, openai 3.65.0, pydantic-settings 2.16.4, sqlalchemy 2.1.10 and uvicorn 0.55.0).
- Docs: the milestones of Phase 1 and Phase 2 are done. FR-API-001, FR-EVAL-001, FR-EVAL-002 and NFR-REPRO-002 are implemented. The testing status shows the test results of 13 December 2026.

## [0.2.0] - 2026-12-13

### Security

- orjson 3.13.0 has four advisories with no fixed release yet (PYSEC-2026-4403, PYSEC-2026-4404, PYSEC-2026-4405 and PYSEC-2026-4406). orjson comes only through gradio for the demo and through vLLM for the vLLM server. The owner accepted the risk for the public demo until a fix is released. CI accepts these four on the platform and vLLM audits only. A test fails as soon as a lock holds an orjson newer than 3.13.0, so the exception is then removed.

### Added

- uv run python -m mrag.judge scores the saved answers of an evaluation run for correctness and faithfulness from 0 to 10 by the scoring guide configs/prompts/judge_system.txt. Gemma 4 12B is the judge on the Mac and Gemma 4 31B in the gpu profile. A refusal and an answer that the route reports as not a refusal to a question whose only reference is NO ANSWER EXPECTED and that has no sources are scored by the guide's rules without the model. --purpose calibration (the default) tests the judge itself and refuses test splits and the sets that stay on this computer. --purpose final judges runs for results on any split and judges a set that stays on this computer only in the mac profile with its MLflow and model server on this Mac. Each judge run is bound to the answers it judged. compare shows how far the scores of the same answers moved between two judge runs. sheet makes a blind check sheet without the judge's scores and agreement compares the scores on a filled sheet with the judge's.
- ops/gpu_judge.py with notebooks/kaggle_judge.ipynb runs the judge in the gpu profile on Kaggle with llama.cpp on calibration runs only. It starts the judge's server once, judges each run and writes one result bundle per judge run. A saved judge run counts as finished only for the same answers. The importer tells judge runs apart by their own key, refuses a name that is taken on the Mac before anything goes to MLflow and writes the judge run's folder for compare and sheet.
- Judge results: the 31B judge on the regression sets of QASPER, MuSiQue and 2WikiMultihopQA, its three reliability tests on QASPER and a check of the Mac's 12B judge on Kaggle, recorded in the plan (D53).
- Baselines without documents: the scores of the main model on the regression sets of MKQA, 2WikiMultihopQA, MuSiQue, QASPER, ScandiQA, LongDocURL and TAT-DQA on the Mac and on the test sets of MuSiQue, QASPER, LongDocURL, TAT-DQA and 2WikiMultihopQA in the gpu profile on Kaggle, shown on the dashboard with their profile and split.
- ops/gpu_eval.py with notebooks/kaggle_eval.ipynb runs the evaluation runner in the gpu profile on Kaggle. It starts the vLLM server once, asks each set's questions through eval_run and writes one result bundle per run. It finds each set file by its SHA-256, checks every saved run against its set file and code before the server starts, continues a stopped job in the same session or in a new one from the saved output of the earlier session and names the machines that answered. A pilot asks only regression questions and is never published.
- The route no_documents of the evaluation runner: the main model answers from its own knowledge with a short-answer prompt and replies NO ANSWER when it does not know. Only that exact text counts as a refusal, so the route's refusal scores are logged with the finished and failed questions without an answer.
- uv run python -m mrag.eval_run runs a route on a test set. It gives the route only the question, saves every answer at once so a stopped run continues, scores the saved answers and logs the scores, cost, time and memory to MLflow. A run with --limit or on the fresh set is never published and refusal scores are logged only for a route that reports its refusals. rescore scores the saved answers again and checks that every number is the same. compare gives the difference of two runs on the same questions with a paired bootstrap and the number of changed answers.
- The evaluation metrics for answers, search, grounding, extraction, calculations, refusal and speech with a paired bootstrap. Where a dataset has an official scorer its rules are followed. A Mac test checks the answer scores against selected functions of the pinned scorers of QASPER, MuSiQue, 2WikiMultihopQA, MKQA, TAT-DQA and LongDocURL on answers made from the dev references.
- uv run python -m mrag.eval_sets build-fresh builds the fresh test set: questions over recent public documents that stay on this computer. Only rows marked correct are used, every document must match its SHA-256 and only the counts and hash go into the manifest. A rebuild of the public sets keeps this entry.
- uv run python -m mrag.eval_sets build turns the 15 datasets into dev, test and regression sets in one format, with a manifest of their counts and SHA-256 in configs/eval/testsets.json. A rebuild gives byte-identical files.
- The official dev splits of LibriSpeech, AMI and the Swedish part of FLEURS join the evaluation list, so their test sets stay whole.
- Five Swedish datasets join the evaluation list: ScandiQA, Belebele, MKQA, SweFAQ and the Swedish part of FLEURS, each pinned by its size and SHA-256.
- Docs: a data card for each evaluation dataset with its source, licence, size, content, use and limits.
- uv run python -m mrag.eval_data downloads the public evaluation datasets listed in configs/eval/datasets.yaml into data/public/. Every file is checked against its pinned size and SHA-256, a cut download continues where it stopped and archives are unpacked only inside their own folder.

### Changed

- Both Kaggle notebooks read their inputs from /kaggle/input by default. The jobs find the set files by SHA-256 and the evaluation runs by folder name in any added dataset.
- Plan: the baselines without documents run on the sets with a short text answer: the regression sets and the fresh set on the Mac and the test sets of 2WikiMultihopQA, MuSiQue, QASPER, LongDocURL and TAT-DQA in the gpu profile. The MKQA and ScandiQA test sets stay on the Mac. Belebele, SweFAQ, CORD, the speech sets, GovReport and PeerSum are left out.
- An answer to a question without an answer gets the label answer instead of refusal. Made-up claim is kept for a claim that no source supports.
- The dashboard shows the split of an evaluation run, so a regression score is never read as a test score.
- The result import skips a bundle of an evaluation it already has with the same answers and refuses a bundle of the same evaluation with other answers or a second evaluation with the same name and code. The GPU smoke test uses only the pinned vLLM version and writes bundle.json in one move.
- Docs: the MKQA data card says that its test sets are rebuilt on the Mac and never published, as for ScandiQA. The test status lists the current 649 tests.
- The 2WikiMultihopQA references include the other names of each answer and MKQA reads its references the way its official scorer does: a question that needs a long answer now expects no answer, so 667 dev and 2,575 test questions expect no answer (344 and 1,375 before). The builder version is 4.
- Updates: filelock 4.3.2 in the platform and vLLM server locks.
- The fresh set is built: 219 questions over 20 recent public documents, checked in two separate reviews against their source pages. One drafted question is left out because a figure gives part of its answer.
- The question groups of the multi-hop test sets are built with the same grouping function as the other sets. Every test set file is unchanged.
- Docs: the documentation index and the project overview point to the current state in the plan instead of describing Phase 0. New decisions are recorded only in the plan's decision log. Six empty marker files in folders that hold files are removed.
- Plan: the drafted fresh questions are used only when marked correct (R10, D50). The set of own documents is built when the group's documents are available (Q13) and AT-2.2 requires the public sets and the fresh set. The evaluation gives a model only the question and its document, image or audio. The baselines without documents leave out the receipt and speech sets, which need their image or audio.
- The MKQA, TAT-DQA and PeerSum test sets no longer share questions, reports or papers with their dev sets: a MKQA question also in ScandiQA takes the side of its ScandiQA article and questions with the same text stay together, TAT-DQA leaves out dev pages from reports in the official test set and PeerSum leaves out a val paper with the title of a test paper, also when its abstract was revised. The builder version is 3.
- Docs: the rules, decisions and handover describe the working method without naming development tools. The test status lists the current 462 tests.
- The 2WikiMultihopQA and MuSiQue test sets are split by groups of questions that share a supporting Wikipedia article, so no article that answers a test question is seen in dev. MuSiQue evidence names the paragraph number. The fresh set builder stops when no row is marked correct.
- Plan: the test sets keep the official splits where dev and test share no document and are otherwise split by document with a fixed hash. A regression set of up to 400 dev questions per dataset serves the checks after each change.
- Plan and docs: Swedish is evaluated in v1 (Q6). The MKQA data licence is CC BY-SA 3.0 as its authors state.
- Plan and docs: PeerSum (Apache 2.0) replaces SPACE as the review summary dataset, because SPACE states no licence for its data.
- Plan: the evaluation saves the answer and score of every question with an error label, compares two setups on the same questions and checks its metrics against the official scorers of the datasets.
- Plan: the judge gets three reliability tests. Two more test sets are planned: fresh questions over recent public documents and questions over the group's own documents.
- Plan and docs: the licences of the evaluation datasets are recorded as read at their sources on 20 November 2026. MuSiQue is CC BY 4.0. SPACE states no licence for its data.
- Plan: the latest version tag now reads v0.1.1, also on the dashboard.
- Updates: fastapi 0.165.0, markdown-it-py 4.3.0, openai 3.60.0, pydantic-settings 2.16.3, PyYAML 6.0.4, ruff 0.17.6, spaces 0.53.0, SQLAlchemy 2.1.9 and transformers 5.24.1. vLLM stays at 0.33.0 until a new version is smoke-tested on the Kaggle GPU. Dependabot no longer proposes vLLM minor versions.

### Fixed

- The numeric match ignores source markers and reads exponents. JSON keys with dots stay apart from nested keys. When refusal flags are given and the set has questions without an answer, a model that never refuses gets refusal recall 0 and F1 0.
- A score limit names its split (dev, regression or test) and only a result on that split counts, so a score on the easier dev set can never keep a test limit green.
- The fresh set refuses a row marked correct that is not complete. Every question needs its text and an answerable one also needs its answer, page and quote. An unknown question type or a page that is not a number also stops the build.
- PeerSum leaves out 6 more val papers that are test papers sent again under a new title. A val paper is left out when the shared five-word runs of its abstract and a test abstract reach a tenth of the smaller run count or when it is on a list of copies found by reading.
- The fresh set refuses an answerable row marked correct without a real page number.
- The MLflow import of a result bundle that was cut off midway is done again instead of being skipped.
- The evaluation gate counts a score only when it was made on the current version of the test set, so an old score cannot keep a limit green.
- The package version reads 0.1.1 like the newest release. A test checks that the package version, the newest changelog version and the plan's latest tag agree. The plan and the dashboard show v0.1.1.

## [0.1.1] - 2026-12-05

### Security

- MLflow 3.18.0 replaces 3.17.2 for the platform client and the local server, because 3.17.2 has advisory CVE-2026-53995. The MLflow database was upgraded with mlflow db upgrade. The upgrade kept all 4 experiments and 16 runs.

### Fixed

- Chat page: opening another chat, starting a new one or deleting one while an answer is still streaming no longer sends the next message to the old chat. A chat deleted during an answer no longer comes back to the list.
- Demo backend (Transformers): an answer no longer waits forever when the model fails while writing. It also keeps to the request's time limit and stops generating as soon as the answer is stopped.
- Backup: a Qdrant snapshot or database copy that fails is deleted before the upload, so it never replaces the last good copy on Drive. The restore test fails when a database copy is missing on Drive although the database exists on the Mac.
- Chat API: a second message to a chat whose answer is still running is refused with the error chat_busy, so the questions and answers of a chat are always saved in turn.

### Changed

- The health check waits 30 s instead of 5 s between its 3 tries after a server error, because a GitHub commit page answered HTTP 503 for a short time after a merge.

## [0.1.0] - 2026-11-20

### Added

- Plan and docs: the live demo is done and online at https://huggingface.co/spaces/hossain007bhuiyan/multiagent-ai-lab-demo. It answered a question on ZeroGPU with a streamed answer. The three fixes of its first builds are in docs/HANDOVER.md.
- The demo Space starts although the package is not installed there: its version reads unknown, like the Git commit without Git.
- The demo group locks Gradio with its mcp and oauth parts, as a Gradio Space installs it. pydantic goes from 2.14.2 to 2.12.5 because the mcp part needs it.
- The demo Space gets no fixed spaces version, because a ZeroGPU Space installs its own. Two fixed versions stopped its first build.
- The temporary limit that kept argon2-cffi-bindings at releases before 8 November 2026 is removed from pyproject.toml, because 26.2.0 is now 7 days old. The lock file keeps 26.1.0 until a normal update.
- Plan and docs: the chat web page is done. A streamed answer from the main model appeared in the browser, a member could not open another user's chat or the admin panel and the tests pass in CI. The results and the notes for later steps are in docs/HANDOVER.md.
- Admin panel of the preview (/admin with templates/ui/admin.html and static/admin.js): the dashboard numbers, the users with search and filters, create, make admin or member, block, reset password and delete, the feedback, the settings and the activity log. Admins see how many chats a user has, never the chat text. Blocking, a role change and a password reset end the logins of that account. An admin cannot change the own account here and the last admin always stays. New: the setting to allow guests and the Terminal command make-admin.
- Chat page of the preview (templates/ui/index.html with static/app.js and static/account.js): the sidebar with the chat list grouped by date, the 3-dot menu to rename and delete, the account menu, settings with 4 tabs, Dark, Light and System, English and Swedish, keyboard shortcuts, help, feedback and About. Answers stream from the AI model and are then shown as Markdown that the server made safe (markdown-it-py with raw HTML and pictures off). New endpoints change the name, the settings and the password, export the own chats, delete the own account and send feedback. The upload button shows a notice until files can be read. Guest chats stay in the page as in the preview.
- Guest mode starts on as in the chat page preview: visitors can send 5 messages before they log in. The login and sign-up pages use the preview's texts again. Only the numbers follow the current rules: passwords of 15 to 128 characters and names of up to 60. "Keep me logged in" lasts 30 days.
- Sign-up starts on, as in the chat page preview: the login page links to it and a new account is a member. An admin can turn it off.
- Admin commands in Terminal (python -m mrag.admin): create-admin makes an admin account and asks for the password twice without showing it. list-users lists every account. A new sign-up is always a member, so the first admin is made this way. The action is saved in the admin activity log.
- Chat page foundation (src/mrag/ui.py): the login and sign-up pages rebuilt from the chat page preview with its design (static/style.css) and its texts in English and Swedish (translations.py). Every browser gets a session, so its forms send the token against forged requests. Login, sign-up and logout go through new API endpoints. Every response gets security headers with a strict Content Security Policy: no inline scripts, nothing loaded from the internet and no framing by other sites. Pages are never cached.
- Saved chats: every question is saved before its answer and every answer when its stream ends, with how it ended (done, stopped or failed). harness/memory.py reads the earlier turns of a chat from the database, so /v1/chat now takes a chat ID instead of a history. New endpoints list, open, rename and delete chats. A chat belongs to one user or one guest session. A chat of someone else answers like one that does not exist. Chats need a login or a guest session while an admin allows guest mode (5 messages per guest session). The API starts only on an up-to-date database and removes ended sessions at start.
- Login code (src/mrag/auth.py): passwords hashed with Argon2id (argon2-cffi 25.1.0 with 64 MiB of memory, 3 passes and 4 lanes, about 30 ms per check on the Mac). A new password has 15 to 128 characters and is refused when it is common (configs/common-passwords.txt: the 48 entries of 15 or more characters from Django's list of common passwords, BSD licence) or the same as the email or name. Sessions live in the database with only the SHA-256 of a 256-bit token, end after the time limits in the settings and start new at every login. Every changing request needs the token of its session and must come from the page itself. Every failed login gives the same error. require_user and require_admin guard the routes.
- App database tables (src/mrag/db.py) with their first Alembic migration: users, browser sessions (also for guests), saved chats and their messages, feedback, app settings, the admin activity log and guest messages per day. The database itself checks that every chat has exactly one owner and that roles and states have allowed values. Deleting a user deletes their sessions and chats. All times are stored in UTC. The tests build the tables on an empty database and check that the code and the migration match.
- Plan for the chat web page (D49): Argon2id passwords, sessions on the server, a token against forged requests from other sites, a strict Content Security Policy and Markdown answers rendered on the server. Guest mode and sign-up start on as in the chat page preview.
- Plan and docs: the weekly health check is done. A deliberately wrong address opened one issue, a second failure added a comment to it and a normal run passed. The demo code is ready. Its Space follows once the Hugging Face account is older than 30 days.
- Dependabot skips minor and major updates of torch and torchvision, which are pinned for ZeroGPU. The transformers tests run only when asked for, because they download a model.
- Weekly health check workflow (.github/workflows/health.yml): every Monday at 06:00 UTC and on demand with one extra address. A failure opens one issue titled "Live site health check failed" with the report. While that issue is open, a new failure adds a comment to it.
- Health check of the live sites (ops/health_check.py): the dashboard, every link on it and the demo Space's state once it exists, with retries for network problems. It prints a report and exits with 1 when a check fails.
- Demo Space upload: ops/space_files.py builds the folder for the Space (the app and its Space card, src/mrag/, the configs the code reads and requirements.txt with the exact versions of uv.lock). .github/workflows/demo.yml uploads it after CI passed on a push to main, only once the repository variable DEMO_SPACE is set.
- Live demo app (demo/app.py with Gradio, demo/chat.py): a streamed chat that sends every message to service.chat(), so it runs the same agent harness as the API, with a note about the daily GPU time on the Space. harness.prepare() loads the model at start for the Transformers backend. The demo profile has a context of 8192 tokens, an answer cap of 1024 and a time limit of 60 s. make demo runs the page on the Mac with llama-swap. The demo group pins torch 2.13.0, the newest version on the ZeroGPU list. The git state of a run reads as unknown where Git is missing.
- Plan for the live demo (D47): a Gradio app on a ZeroGPU Space that sends every message to service.chat(), so it runs the same harness.run() as the API with the demo profile. It is uploaded after CI passed on main. The Hugging Face account meets the free ZeroGPU rule from about 20 November 2026 (Q3).
- Dependabot skips minor and major updates of mlflow and mlflow-skinny, which are pinned on purpose: a new minor version can need a database upgrade of the local MLflow store, so it is updated in its own planned change. Patch versions still come.
- Plan and docs: the live dashboard is done and online at https://mdu-ai-lab.github.io/multiagent-ai-lab/ (version 0.0.2). The results and the notes for later steps are in docs/HANDOVER.md.

## [0.0.2] - 2026-11-15

### Added

- GitHub Pages workflow (.github/workflows/pages.yml): after CI passed on a push to main in this repository, it builds the dashboard from exactly the tested commit and publishes it. Only the publish job gets the Pages permissions.
- Live dashboard generator (src/mrag/site_build.py): one static page with the progress per phase and step from docs/WORK_PLAN.md, the newest published results per route, profile and dataset with their trend, the architecture diagram and the changelog. Every value is HTML-escaped and the page uses no JavaScript and no files from other sites. CI builds it on every push.
- Plan for the live dashboard (D46): a static site built from the plan, the changelog and the published results, published to GitHub Pages after CI passes on main. The status note of every document points to the current state in docs/WORK_PLAN.md instead of naming a phase.
- Plan and docs: the API-first skeleton is done. The results, the two streaming findings and the known limits are in docs/HANDOVER.md. The Mac check of the early stop records its trace in the integration-test experiment instead of chat.
- The chat endpoint builds its own event stream, so a closed connection closes the answer at once: the model stops writing and the trace records the early stop. Before, FastAPI's own event streaming left the answer open until Python cleaned it up later. Mac tests check that the token count equals the model server's count, that a real answer streams through the API and that closing a stream stops the model call.
- API under /v1 (src/mrag/api.py with FastAPI, started with make api on 127.0.0.1:8000): health, version (package, profile, git commit and pipeline version), models of the active profile from configs/models.yaml and a chat endpoint that streams the events of harness.run() as Server-Sent Events. Experimental until the API is frozen. src/mrag/service.py holds the functions and the route table. Requests are traced only while the MLflow server answers. A unit test reads the imports and fails if service.py, api.py or a route agent creates a model client or reaches the search or a tool directly or if the harness imports them.
- harness.run(): the only entry of the agent harness. It streams the answer pieces of a route and ends with the full answer and the request totals or with an error event, within the answer token cap and the time limit of the profile. Every step runs in one context, so the request trace keeps its totals when a web server reads each step in another thread.
- Agent harness settings per profile (configs/harness.yaml) and context building (src/mrag/harness/): the system prompt, the new message and as many of the newest earlier turns as fit the token budget of the profile, counted exactly with the pinned Qwen3.5 tokenizer. CI downloads the tokenizer and checks its SHA-256. fastapi, uvicorn and tokenizers are direct dependencies.
- Plan for the API-first skeleton (D45): FastAPI under /v1 with health, version, models and a chat endpoint that streams Server-Sent Events from harness.run(), the chat history within a token budget per profile counted exactly with the pinned Qwen3.5 tokenizer and settings per profile in configs/harness.yaml.
- Plan and docs: the free GPU profile is done. vLLM serves the gpu profile on Kaggle and llama.cpp runs on Colab, chosen from the measured smoke test results. Qwen3.8-27B in 4-bit is tested and kept outside the profile. The results, failed tries and GPU hours are in docs/HANDOVER.md.
- gpu profile in configs/models.yaml: Qwen3.5-9B in 16-bit served by vLLM 0.33.0 on Kaggle's 2 x T4, the candidate chosen from the GPU smoke test results. A unit test keeps it in line with configs/gpu_candidates.yaml. GPU smoke test runs now record only the model of their candidate. ops/check_result.py checks such a run against its candidate in configs/gpu_candidates.yaml instead of the profile.
- GPU smoke test: a Kaggle candidate that runs Qwen3.8-27B in 4-bit (Red Hat's W4A16 weights) with vLLM, because vLLM answered faster than llama.cpp for Qwen3.5-9B on Kaggle's 2 x T4 (median 39.4 against 23.4 tokens per second on five fixed questions). The cache of attention keys and values stays 16-bit, because vLLM 0.33.0 allows the model's 8-bit fp8 cache only on newer GPUs than the T4. The smoke test now passes this setting to vLLM. Both weight files of the model are downloaded, because vLLM 0.33.0 does not start when a file named in the model's weight index is missing. When a model server stops, the smoke test now also shows the first error lines of its log, because with 2 GPUs a vLLM worker's error can come long before the end.
- CI's pip-audit accepts three setuptools advisories for the vLLM lock only (vLLM 0.33.0 requires setuptools below 81): one hole in making source packages (listed under two IDs) and one hole on Windows only. Neither can affect the vLLM environment, which runs on Linux, is installed from ready-made wheels and makes no source packages. The reasons are in ci.yml. A unit test fails as soon as the lock has a setuptools that fixes one of them, so that exception must then be removed.
- GPU notebooks for Kaggle (notebooks/kaggle_gpu.ipynb) and Colab (notebooks/colab_gpu.ipynb), every cell labelled: they check the GPUs, driver, disk and memory, install uv 0.13.7, get the code at a chosen commit, install the platform from uv.lock and vLLM from its own lock, run the GPU smoke test and copy the result bundle to the notebook output (Kaggle) or the Drive inbox (Colab). vLLM 0.33.0 now has its own locked environment (ops/vllm-server, Linux only), checked by pip-audit in CI and watched by Dependabot. The smoke test now stops before any download when the NVIDIA driver is too old for the server or the files would not fit on the disk. A unit test checks both notebooks.
- GPU smoke test (ops/gpu_smoke.py) for Kaggle and Colab: downloads one candidate from configs/gpu_candidates.yaml with SHA-256 checks and resume, starts llama.cpp or vLLM, asks five fixed public questions and records correct answers, time to first token, tokens per second, load time and GPU hours as one MLflow run in a database file in the gpu profile. Each answer is saved at once, so a disconnected job continues where it stopped. The run is written as a result bundle, which ops/import_runs.py adds to the Mac's MLflow once (make pull-inbox). The Colab vLLM candidate now loads the official weights as 8-bit fp8 instead of bitsandbytes, which vLLM 0.33.0 no longer has built in.
- configs/gpu_candidates.yaml: the server builds and model files the GPU smoke test may use on Kaggle and Colab, each pinned by version or revision and SHA-256, with a unit test.
- GitHub settings: GitHub's secret scanning with push protection, Dependabot security updates and both CI checks required in protect-main, with the branch up to date with main. A deliberately failing test on a short-lived branch turned CI red and its pull request to main was blocked.
- Dependabot (.github/dependabot.yml): weekly pull requests for newer Python packages in both uv lock files, GitHub actions and the Qdrant image, with a 7-day wait for new releases and minor and patch updates grouped. It starts once the file is on main.
- Evaluation gate (ops/eval_gate.py), run by CI on every push: the newest published result of each route, profile and dataset in results/ must meet its minimum or maximum in configs/eval/limits.yaml. A missing or broken score fails. No limits yet, so it passes and says so.
- CI runs one real model test: llama.cpp b11960 (the same server program as on the Mac) serves Qwen3.5-0.8B on the CPU and llm_client.py asks it a question, normally and streamed. The model is pinned in the new ci profile of configs/models.yaml. Both downloads are checked against their SHA-256 on every run and cached between runs.
- CI on GitHub Actions (.github/workflows/ci.yml): ruff, formatting, mypy, pip-audit on both lock files and the unit tests on every push and pull request to main, on a free standard runner with actions pinned to commit IDs.
- Code checks: ruff (style and common mistakes, line length 100, automatic formatting), mypy (strict checks for the platform package) and pip-audit (known security holes), pinned in the dev group. One crash risk when recording a stopped model call is fixed.
- ops/check_result.py traces one MLflow run to its exact versions: git commit, config and prompt files at that commit, MLflow prompt versions, pinned model files and the pipeline version.
- Pipeline version: one fingerprint of the code version (commit and uncommitted changes), profile, config files (with the model revisions) and prompt files, stored on every run and trace and in the dashboard export.
- prompts.py loads prompts from configs/prompts/<name>.txt and registers each changed text as a new MLflow prompt version. Every use is recorded in the trace and the run. Without MLflow the version is the file's fingerprint.
- Mac models pinned in models.yaml with source, revision and the SHA-256 of every file the model server loads. Runs record them. A unit test keeps llama-swap.yaml and models.yaml in line. A Mac test checks the files.
- MLflow 3.17.2: the mlflow-skinny client for the platform and the full mlflow package in its own locked environment in ops/mlflow-server for the local server.
- make mlflow starts the local MLflow server on the address in MRAG_MLFLOW_TRACKING_URI, with its data in mlflow/ and usage statistics turned off. It only accepts an address on this Mac.
- tracing.py: one MLflow trace per request with its totals (tokens in and out, model calls, tool calls, time and the fallback used), one span per model call and experiment runs with the git commit, config fingerprints, model and dataset versions, metrics and result files. On in the mac profile only.
- llm_client.py records every chat, streamed chat, embedding and rerank call inside a request with its model, inputs, answer, time and tokens. Streamed answers now report their token counts.
- export_results.py writes a JSON summary of every published MLflow run into results/<route>/<date>_<run id>.json for the dashboard: metrics, versions and git commit only, each run once. Runs are published only when marked for public test sets.
- make backup also takes a clean copy of the MLflow database. make restore-test checks its integrity and that MLflow opens it.
- Mac test with the real model server and MLflow server: one request trace with its tokens and model calls. One run with its result file.

### Changed

- GPU smoke test: the model server now gets a free port chosen by the operating system instead of the fixed port 8080, which another program already used on Colab, so llama-server could not start there. The GPU notebooks now show the output of every program they run, which Colab did not show before, so a failure shows its reason in the notebook. Unit tests cover both.
- GPU smoke test: both vLLM candidates now allow at most 16 requests at once (max_num_seqs in configs/gpu_candidates.yaml). On Kaggle's 2 x T4, vLLM 0.33.0 refused to start Qwen3.5-9B with its default of 256, because Qwen3.5 needs one state block per running request and only 217 fit. When a server stops or is not ready in time, the error now shows the last 100 lines of its log. The progress lines now appear in the notebook at once.
- Plan: the GPU profile server and results (D44). The smoke test compares vLLM and llama.cpp b11960 on Kaggle and the measured results decide. GPU jobs save checkpoints and write result bundles, which make pull-inbox imports into the Mac's MLflow through ops/import_runs.py.
- Plan: Kaggle free (2 x T4, 32 GB) is the main cloud GPU and Google Colab free (1 x T4) the backup for jobs that fit 16 GB (D10). The GPU profile models fit the GPU memory: Qwen3.5-9B in full 16-bit and Qwen3.8-27B in 4-bit on Kaggle, Qwen3.5-9B in 8-bit on the Colab backup (D11). The docs follow the plan.
- Plan: model work at upload stays outside the agent harness (figures.py, sections.py and kg.py call the model client directly), the injection classifier becomes an engine (injection.py), sections.py makes the section summaries at upload and the import test of the harness starts with the first chat endpoint. The models endpoint reads configs/models.yaml. R35 names every harness part. The handover records the harness redesign.
- Plan: the agent harness becomes one package, src/mrag/harness/ (D43, replaces D38). It holds context building, retrieval at question time, memory, tools, the agent loop, limits, guards, answer checks and the request trace totals behind one entry, harness.run(), which streams answer events from the first chat endpoint on. Rule C2 allows this one package. New: a harness check (an import test and a part-by-part ablation), the requirement FR-AGT-005 and the risk RISK-023. The design is described in docs/04-architecture/agent-harness.md. The docs follow the plan.
- Python is pinned to 3.12.16 (the newest 3.12 security release) for the platform and the MLflow server, so the Mac, CI and every other computer use exactly the same Python.
- Plan: CI pipeline (D42). Standard runners in the public repo only, no stored artifacts, a real model test with llama.cpp and Qwen3.5-0.8B, GitHub's secret scanning with push protection, Dependabot and CI required on main.
- compose.yaml pins the Qdrant image by digest as well as by version tag.
- Plan: versioning rules (D41). Prompts as text files in Git registered in the MLflow prompt registry, a pipeline version ID on every run and trace, models pinned with source, revision and file SHA-256, datasets pinned by revision and file hash from 2.1 and Qdrant pinned by image digest.
- Plan: MLflow 3.17.2 runs natively on the Mac through uv with its data in mlflow/ (D40). Model calls are traced from now on, LangGraph steps from 7.2. Usage telemetry is off. The deployment docs follow the plan.

## [0.0.1] - 2026-11-05

### Added

- GitHub workflow: the ruleset protect-main protects main (pull request required, no deletion, no force push, no bypass). Pull requests are merged with merge commits only. Work happens on one branch per phase.

### Changed

- Plan: GitHub workflow (D39): ruleset protect-main on main, pull requests with merge commits only, one branch per phase and the gh command-line tool. The Git workflow doc and AT-1.1 follow the plan.
- WORK_PLAN.md v1.10. The docs link to it.
- Plan: one agent harness module, harness.py with configs/harness.yaml (D38, R35). Prompt token budget per profile from step 6.1, request limits in 7.4, the new step 7.6 for the tool list, the allowed tools per route and the basic safety rules, chat history only in the chat tables of 1.10, request totals in every trace from 1.2 and cost per answer in 2.3. Step 12.1 keeps the full rule tests. New FR-AGT-004, AT-7.6, the BFCL dataset, RISK-021 and RISK-022. The docs follow the plan.
- Plan: own chat web page with accounts and login in the new step 1.10 (D37, R34). Rule A, sections 6.3, 8.1, 8.2 and 9 and steps 12.4 to 13.3 match it. New open question Q12 (MCP tool). The docs follow the plan.
- WORK_PLAN.md 15.1 and 6.4: make backup and make restore-test at the end of the project or when the owner asks.

### Fixed

- Comments in .env.example, .gitignore, pyproject.toml and src/mrag/__init__.py describe the reason in plain words.
- WORK_PLAN.md: last completed step in the current state table. R27 covers the plan file only.
- Docs: review and approval lines in the decision records, the requirement documents and the docs index use group review wording. The architecture docs name the LangGraph agent graph.
- Last updated date in 46 docs.
- docs/README.md and srs.md: requirement status lines now match the requirement documents.
- Login before step 1.10 in the docs index, access policy, authentication, endpoint catalog, risk register and traceability.
- docs/README.md: status line now lists what exists as code.
- WORK_PLAN.md: download folder path in the project setup text (D31).
- Phase 0 status corrected in README.md, the docs index, project overview, roadmap, milestones, acceptance test cases, testing status and database design.
- Requirement status: FR-OPS-004, NFR-PERF-001, NFR-PORT-001, NFR-SEC-005, R12, R13, R28 and R33.
- WORK_PLAN.md and project-structure.md: ops/ folder in the repo structure.
- docs/README.md: open questions now include Q12.
- Requirement range in the traceability heading, first tag in the Git workflow, admin panel row in the screen specifications and the database status line.
- Last updated date in 62 docs.

## [0.0.0] - 2026-11-03

### Added

- Step 0.6: `Makefile` (make backup, make restore-test, make pull-inbox), `ops/backup.py` (both
  project folders on the SSD to Google Drive with rclone, dated history, Qdrant snapshot, SQLite
  copy, restore test), 15 tests in `tests/unit/test_backup.py`.
- Step 0.5: `src/mrag/llm_client.py` (one client for all model calls, backends openai_server
  and transformers), `configs/models.yaml`, 24 tests. Dependencies: openai, pyyaml, pytest (dev),
  transformers, torch, torchvision, pillow (demo group).
- Step 0.4: `benchmarks/measure_mac.py` (memory and speed of the local models),
  `results/p0_resources.csv`, settings `llama_server` and `models_dir` in `config.py`.
  `configs/llama-swap.yaml`: measured settings, main, embedding and reranker loaded together.
- Step 0.3: `configs/llama-swap.yaml` (4 models, one at a time, port 8080 on this Mac only).
  `.env.example`: new HF_HOME path, MRAG_LLAMA_SERVER and MRAG_MODELS_DIR.
- Step 0.2: `compose.yaml` with Qdrant v1.20.0 (port 6333 on this Mac only, data in a Docker volume,
  usage statistics off).
- Step 0.1: uv project with Python 3.12, package `mrag` in `src/`,
  `config.py` (settings and profiles), `db.py` (SQLAlchemy, SQLite), Alembic migrations,
  `.gitignore`, `.env.example`, Apache-2.0 licence, README and docs/HANDOVER.md.

### Changed

- Status line at the top of 99 docs: Phase 0 done.
- WORK_PLAN.md: decisions D12, D13, D35 and D36, Q2, sections 6.3 and 6.4, step 0.6 text and
  status. The same backup rules in 14 other docs.
- WORK_PLAN.md: decision D34 (model client) and step 0.5 status.
- WORK_PLAN.md: step 0.7 status (its test passes). HANDOVER.md: wording fix (rule C14).
- WORK_PLAN.md: decision D33 (Mac model settings), rule C2, repo structure and step 0.4 status.
- WORK_PLAN.md: decisions D31 (large local files in multiagent-ai-lab-local) and D32 (model server
  versions and model sources), storage table and step 0.3 status.
- WORK_PLAN.md: decision D30 (Qdrant data in a Docker volume), storage table and step 0.2 status.
- WORK_PLAN.md v1.8: decisions D23 to D27, open questions Q1 and Q8 answered, step 0.1 status.
  All docs updated to match.
- WORK_PLAN.md v1.9: product comparisons replaced by descriptions of the real features
  (decision D28, new rule C14).
- README.md description replaced by "Work in Progress" until features exist.
- WORK_PLAN.md: no development tool names in repo files (decision D29, new rule C15).
  Repo history started again with one fresh commit.
