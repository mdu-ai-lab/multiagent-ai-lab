# Work Plan: Local Multi-Agent RAG Platform

Plan version 1.10, 5 November 2026. Owner: MDU (GitHub: Hossain007Bhuiyan).

This file is the single source of truth for the project. It is stored in the repo as docs/WORK_PLAN.md and is updated after every step.

## 1. Current state (update after every step)

| Item | Value |
|---|---|
| Plan status | Phase 2 done (tag v0.2.0) |
| Last completed step | Step 2.5 done. All steps of Phase 2 are done. Details in docs/HANDOVER.md |
| Current phase | Phase 2 done (branch phase-2). Next: Phase 3, when the owner says start Phase 3 |
| Repo | github.com/mdu-ai-lab/multiagent-ai-lab (public, owned by the GitHub organization mdu-ai-lab). Created 31 October 2026 |
| Live dashboard URL | https://mdu-ai-lab.github.io/multiagent-ai-lab/ |
| Live demo URL | https://huggingface.co/spaces/hossain007bhuiyan/multiagent-ai-lab-demo (ZeroGPU, created 20 November 2026) |
| Latest version tag | v0.2.0 |
| Open issues | See section 4.2 (open questions) |

## 2. Project summary

| Item | Detail |
|---|---|
| Goal | A chat and document question-answering assistant that runs locally. Specialised agents and RAG work together so one platform can chat, answer questions over any supported file with page citations, search the web on request, summarise, extract JSON, calculate and plot from tables and later transcribe audio |
| Users | The MDU university group first. Designed so companies that avoid cloud AI (for example Volvo) could run it inside their own network later |
| Why | The 4 MDU research works showed useful ideas but none released a usable public pipeline, API or frontend |
| Sources | Billah thesis (DVA504), Billah et al. journal article (Array), Chakravorty thesis (SAF-RAG), Wahab thesis (DVA429). Ideas are reused only where useful and cited as [Paper, Sec, page] |
| v1 scope | Chat, document Q&A, compare documents, web search (opt-in), summaries (long documents and reviews), extraction, calculations and plots, knowledge graph with ontology and GraphRAG, notebooks (workspaces on one topic) and study tools, audio (late phase), API, web UI, MCP, live dashboard, live demo |
| Non-goals in v1 | Fine-tuning, image generation, text-to-speech (including audio overviews (spoken summaries of sources), see Q10), video overviews, multi-machine scaling, SSO, paid hosting |
| Honesty rule | Never claim production-ready, real-time, automated or accurate unless implemented and verified. No system can promise zero hallucination. We reduce and measure it |

## 3. Requirements checklist (all instructions collected from the planning chat)

| # | Requirement | Where it is covered | Status |
|---|---|---|---|
| R1 | Advanced, professional chat prototype (not basic): multi-turn chat with memory, streaming answers, file upload and a chat list | Whole plan, phases 3 to 14 | Planned |
| R2 | Agents, RAG, LLMs and every needed model and tool | Sections 8 and 9, phases 3 to 14 | Planned |
| R3 | Any supported file type: PDF (digital and scanned), images, Word, PowerPoint, Excel, CSV, HTML, Markdown, text. Audio later | 3.2, 14.x | Planned |
| R4 | Questions over files with page citations and as little hallucination as possible | Phase 6 | Planned |
| R5 | Online information (web search) | Phase 8 | Planned |
| R6 | Summaries, reviews, extraction, calculations and plots, compare documents | Phases 7, 9, 10, 11 | Planned |
| R7 | Zero cost for development, hosting, deployment and API. No paid tiers. No trials treated as free | Sections 5 and 7, rule Z | Planned |
| R8 | Free open-weight Hugging Face models | Section 9 | Planned |
| R9 | Private documents never leave the Mac | Sections 5 and 6, steps 8.4, 12.x | Planned |
| R10 | Real public datasets. No synthetic data unless you agree | 2.1, 9.3 | Partly done (real public datasets downloaded and pinned in 2.1. The owner agreed on 5 December 2026 to use the drafted fresh questions after two separate reviews against their source pages, only the rows marked correct, D50) |
| R11 | Every technology has a real purpose | Section 9 (why column) | Planned |
| R12 | Project on the external 2 TB SSD | Section 6.3 | Done |
| R13 | Full backup of the project on the SSD to Google Drive, restorable to another laptop or SSD | Section 6.4, step 0.6 | Done |
| R14 | Use both MacBook Air M2 (16 GB) and the free cloud GPUs (Kaggle main, Google Colab backup), chosen per task | Section 6.2 | Partly done (Mac profile in Phase 0, Kaggle and Colab GPU profiles in 1.5) |
| R15 | Do not limit the design because of the MacBook. Use free cloud GPU when needed | Sections 6.1 and 6.2 | Planned |
| R16 | Push to GitHub after every step | Rule G | Planned |
| R17 | Live website that updates automatically after every push, before and after the API exists | Section 11, steps 1.7, 1.8 | Done (live dashboard in 1.7, live demo in 1.8) |
| R18 | API at the best stage, without rework | Step 1.6 (API-first), Phase 13 hardening | Partly done (API-first skeleton in 1.6, hardening in Phase 13) |
| R19 | CI/CD and MLOps where they have a purpose | Phase 1 | Done (MLflow in 1.2 and 1.3, CI in 1.4. CD for the dashboard and the demo in 1.7 and 1.8) |
| R20 | MLflow for experiments, traces and versioning | 1.2, 1.3 | Done |
| R21 | Testing, monitoring, documentation, version control, data management, security | 1.4, 1.9, 13.4, 16.2, section 6, Phase 12 | Partly done (version control in 1.1, CI tests and security checks in 1.4, health checks of the live sites in 1.9) |
| R22 | Future company use (on-prem, audit trail, versioned releases) | Phase 15 | Planned |
| R23 | A self-contained handover | Sections 1 and 15 | Planned |
| R24 | Easy English, step by step, why for each step | Rule C1 | Planned |
| R25 | Coding rules (flat modules, file changes only after approval, hashes, full commands, Git one per line, expected output, human style, no comma before and/or/but) | Section 5.2 | Planned |
| R26 | One phase at a time with checks and permission. Done/not-done table after each phase. What to do next after each step | Rule P | Planned |
| R27 | Copy-pasteable plan | This file | Done |
| R28 | Repo owned by a GitHub organization from the start | Step 0.1, step 1.1 | Done (organization repo, protected main branch and pull request workflow) |
| R29 | GraphRAG: answers that follow relationships between entities across documents | Phase 9A | Planned |
| R30 | Ontology: a defined, versioned set of entity and relation types | Step 9A.1 | Planned |
| R31 | Knowledge base: collections, knowledge graph and saved notes together (interpretation, see Q11) | Phases 9A, 9B | Planned |
| R32 | Notebooks (workspaces on one topic): sources, chat, notes, study guide, FAQ, briefing, flashcards, quiz, mind map | Phase 9B | Planned |
| R33 | Verification loop: code, commands and expected output with a 12-character verification number per Python code file, checked locally with uv | Rules C12, C13, step 0.1 | Done (in use since step 0.1) |
| R34 | Own chat web page with accounts, login and an admin panel from Phase 1, rebuilt from the chat page preview | Step 1.10, D37 | Done |
| R35 | One agent harness: context building, retrieval, memory, tool access, the agent loop, limits, safety rules, answer checks and traces brought together in one place | D43, steps 1.6, 5.3, 6.1, 7.2, 7.4, 7.6, 7.7, 12.1 | Planned |

## 4. Decision log and open questions

### 4.1 Decisions

| ID | Decision | Reason | Replaced |
|---|---|---|---|
| D01 | Platform runs locally. Private documents stay on the Mac | Privacy for the group and future companies | — |
| D02 | Main local runtime: llama.cpp + llama-swap (GGUF, Metal) | One OpenAI-style server for chat, vision, embeddings, reranking and JSON output on 16 GB | Ollama (earliest plan) |
| D03 | Orchestration: LangGraph. Code agent and web tool: smolagents | Typed state, checkpoints, interrupts. smolagents for code-as-action | — |
| D04 | Search database: Qdrant (Docker on Mac, in-process mode in the demo) | Dense, sparse, multivector, filters and RRF in one engine | ChromaDB (earliest plan) |
| D05 | App database: SQLite through SQLAlchemy. Postgres by config in Phase 15 | Light on the Mac. Ready for servers | Postgres everywhere (earlier plan) |
| D06 | MLflow (local) for experiments, prompt and pipeline versions, traces and feedback | Versioning and audit trail. Free | SQLite trace table (short-lived plan) |
| D07 | CI on GitHub Actions (public repo, standard runners). CD for dashboard, demo and images | Free and needed because you push after every step | — |
| D08 | API-first: service.py + FastAPI skeleton in Phase 1. Hardening in Phase 13 | Avoids rework. UI, demo, tests and MCP share one contract | Whole API in Phase 13 |
| D09 | Live dashboard on GitHub Pages. Live demo on a free Hugging Face ZeroGPU Space (Gradio) | Both free. Pages never sleeps. ZeroGPU gives a free GPU for the demo | Streamlit (not needed). Free CPU Space (no longer free) |
| D10 | Cloud GPU: Kaggle free (2 x T4, 32 GB) is the main cloud GPU. Google Colab free (1 x T4, 16 GB) is the backup for jobs that fit 16 GB when Kaggle's weekly quota is used up or Kaggle is unavailable. The smoke test of 1.5 confirms both | Two T4s hold Qwen3.5-9B in full 16-bit (19.31 GB) and Qwen3.8-27B in 4-bit (16.56 GB). One T4 holds neither. Kaggle's GPU is available within its weekly quota. Colab's free GPU is not guaranteed | Colab free as main and Kaggle as backup (until 11 November 2026). Colab premium (rejected: costs money) |
| D11 | GPU profile model: Qwen3.5-9B in full 16-bit (the T4 has no bf16 math: vLLM runs the weights as fp16, llama.cpp keeps them in bf16 and computes in fp32) split over Kaggle's 2 x T4. Qwen3.8-27B in 4-bit tested on Kaggle 2 x T4 and used only if it runs well. On the Colab backup (1 x T4): Qwen3.5-9B in 8-bit. The exact files are chosen and pinned in 1.5 | The full Qwen3.5-9B is 19.31 GB and does not fit one 16 GB T4. The full Qwen3.8-27B is 55.56 GB, so 2 x T4 needs 4-bit | Qwen3.5-9B at higher precision on a Colab T4 (does not fit). 27B on paid Colab |
| D12 | Code and docs live in Git (GitHub = source of truth). Google Drive holds a one-way backup of the whole project on the SSD (D35) plus a Colab inbox. No two-way folder sync | File-sync tools can break .git folders and databases and create conflicts | Backup of non-Git files only |
| D13 | Models, public datasets, venvs and indexes are backed up with the whole project (D35). They can also be re-created from pinned versions | A full copy restores faster than downloading and converting again | Not backed up |
| D14 | Helper model Qwen3.5-2B, speech-to-text (late phase), MCP and an injection classifier are included. Classifier and helper stay only if tests show they help | Speed, audio files, interoperability, safety | — |
| D15 | No fine-tuning in v1 | Needs labelled or synthetic data. Few-shot beat small-data fine-tuning [Billah, Abstract, p. i] | — |
| D16 | Repo lives in a free GitHub organization. The Hugging Face demo Space stays on the personal Hugging Face account | Shared ownership for the group. Free ZeroGPU Spaces are for personal accounts; organizations need a paid plan | Repo under the personal GitHub account |
| D17 | Knowledge graph and GraphRAG added as Phase 9A. Engine chosen by test: LightRAG (MIT, actively maintained) or an own ontology-guided graph. Microsoft GraphRAG used only as a reference | Answers about relationships and whole-corpus themes. Microsoft GraphRAG is in maintenance mode and its indexing is expensive | — |
| D18 | Ontology written in LinkML (YAML) in configs/ontology/. It generates the Pydantic models and an OWL file | One source for entity and relation types, usable by extraction, the graph and other tools. Licence checked in 9A.1 | — |
| D19 | notebooks (workspaces on one topic) and study tools added as Phase 9B, all with citations. Audio and video overviews not added | Builds on summaries and the graph. Audio overviews need text-to-speech, which is a non-goal (Q10) | — |
| D20 | Every step uses the verification loop (C12) and the verification number (C13) | Fast, checkable steps: matching output and numbers show that the local file and result are exactly what was checked before the hand-over. A working method the owner has used before | Rule C4 alone (hash check without a fixed method or loop) |
| D21 | Files are written only after the owner approves each change (C3). A local rules file (kept out of Git) and docs/HANDOVER.md carry the rules and the progress between sessions | Faster and without copy-paste mistakes: every change starts from the real files and the git history. Each new session starts with the rules and the last session's report | Files created by the owner in VS Code (old C3). Handover only by attaching the plan |
| D22 | Project folder, repo and backup folder named multiagent-ai-lab. GitHub organization named mdu-ai-lab | Owner's decision | local-multiagent-rag, <organization-name> |
| D23 | Code licence Apache-2.0 (answers Q1) | Includes a patent grant, which suits later company use. Same licence as the main models | — |
| D24 | Group members get the Admin role on the multiagent-ai-lab repo. The owner stays the only organization Owner (answers Q8) | Full control of the repo without the power to delete the organization | Organization Owner for every member |
| D25 | Database migrations with Alembic from step 0.1. Its settings live in pyproject.toml ([tool.alembic]) and migrations/ | Every schema change is versioned from the first table. Helps the PostgreSQL switch in 15.3 | Migrations added later |
| D26 | The planning helper scripts stay in scripts/ in the project folder, ignored by Git | Owner's decision. They check the planning docs and are not part of the platform | — |
| D27 | uv cache on the SSD through UV_CACHE_DIR in the owner's ~/.zshrc (only when the SSD is connected) | Project/uv.toml is ignored inside a project whose pyproject.toml has a [tool.uv...] section, which this repo needs for the package name mrag | Project/uv.toml alone |
| D28 | Short planning labels replaced by a description of the real feature, as rule C14 says (for example "chat and document question-answering assistant", "notebooks (workspaces on one topic)") | Owner's decision: the words are vague and were only planning shorthand | Short labels used in planning |
| D29 | The local rules file and tool settings stay out of Git through the local ignore file .git/info/exclude (not .gitignore). Repo files and commit messages name no development tools (rule C15). The GitHub repo was deleted and created again on 31 October 2026 with one fresh commit, so the old history is gone | Owner's decision: the repo shows the project, not the tools used to build it | Rules file in the repo |
| D30 | Qdrant keeps its data in the Docker volume multiagent-ai-lab_qdrant_data inside Docker Desktop's disk image on the SSD | Tested 31 October 2026: with a folder shared from macOS, Qdrant v1.20.0 sees a FUSE file system and logs "Filesystem check failed ... may cause data corruption". The Docker volume (ext4) gives no warning. On Linux company servers both ways work | qdrant_storage/ folder in the repo |
| D31 | Large local files of this project (model files, converted models, programs) live in /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local, next to the repo, not inside it | Owner's decision. One clearly named folder keeps the Project folder tidy. Outside the repo, git clean, editors, Docker builds and backups cannot delete or copy the large model files by accident | .hf-cache, tools and models directly in /Volumes/MacbookAPFS/Project |
| D32 | Mac model server: llama.cpp b11960 (the v0.8.0 release) and llama-swap v268 from their GitHub releases, checked by SHA-256. Qwen3.5-9B Q4_K_M and Qwen3.5-2B Q8_0 from unsloth GGUF files at pinned revisions. Qwen3-VL-Embedding-2B and Qwen3-VL-Reranker-2B converted locally from the official Qwen weights with the llama.cpp converter of the same build (Q8_0, image part F16) | No official GGUF files exist. The community reranker GGUF lacks the rank pooling and the classifier tensor, so it cannot rerank. Homebrew would install to the internal disk and change versions on upgrade | Homebrew, community GGUF files for all models |
| D33 | Mac model settings chosen by measurement (results/p0_resources.csv): main Qwen3.5-9B Q4_K_M, context 8192. Embedding Q4_K_M, image part Q8_0, context 2048, image limit 1280 tokens. Reranker Q4_K_M text only, context 4096. Main, embedding and reranker stay loaded together. The helper swaps with them | The 8-bit set ran out of GPU memory. This set peaks at 10.7 to 11.0 GB of the 12.1 GB GPU limit | One model at a time |
| D34 | Model client: the openai library for OpenAI-style servers (llama-swap on the Mac, vLLM on GPU) and transformers for the demo. Roles per profile in configs/models.yaml. Thinking is off unless a caller turns it on | Standard client with streaming, JSON schema output and retries for both servers. One file decides which model serves each role | — |
| D35 | make backup copies both project folders on the SSD (multiagent-ai-lab and multiagent-ai-lab-local) one way to Google Drive, into My Drive/Project/MDU Offline Project/: an exact copy of each folder plus multiagent-ai-lab-backup/ with every changed or deleted file in a dated history/ folder, a log of every run, a full Qdrant snapshot and clean SQLite copies of the app database and the MLflow database. Not copied: the uv cache and Docker Desktop's disk image (shared with other projects) and login token files (section 6.4 rule 9) | Answers Q2. A lost or broken SSD can be restored to another laptop or SSD | Backup of non-Git files only (D12, D13) |
| D36 | rclone from Homebrew (v1.73.1 on 2 November 2026), kept up to date. Each backup records its rclone version | Google changes the Drive interface over time and new rclone versions follow it. Works without the SSD | Pinned rclone release on the SSD |
| D37 | Local web UI: an own chat web page in HTML, CSS and JavaScript served by FastAPI with Jinja2 (ui.py, templates and static files in src/mrag/). Accounts, login and the roles member and admin from step 1.10 (auth.py). It is rebuilt in step 1.10 from the chat page preview in multiagent-ai-lab-local/chat-preview. The preview's database and uploads are not copied. The live demo stays a Gradio app (D09) | Full control over layout and behaviour with no build step and no files from the internet. Saved chats per user from the start avoid rework in 12.4 and 13.1. Free ZeroGPU Spaces run Gradio apps | Gradio 6 for the local UI in 13.2. Login first in 13.1 |
| D38 | Replaced by D43 (9 November 2026). Agent harness: harness.py is the one place for the rules around the agents: the prompt token budget per profile, the tool list with the allowed tools per route, the request limits, the basic safety rules (with security.py) and the totals in each trace. Settings in configs/harness.yaml. graph.py runs the steps and calls harness.py. No new framework. Web search is chosen from the user's question before any file or web text enters the prompt. Native tool calls only where the Mac test of 7.6 passes. Otherwise JSON schema output. Chat history lives only in the chat tables of 1.10. The LangGraph checkpointer keeps only the state of a running request, saved under its request ID | Context building, retrieval and tool access belong in one place (R35). These parts were spread over 6.1, 7.4, 7.5 and 12.1. The safety rules came after the tools of Phases 8 and 11. Chat history was planned in two stores. The harness can change results more than the model (arXiv 2605.23950, 7 May 2026), so every part is measured | Tool rules first in 12.1. Chat history in the LangGraph checkpointer (7.5) |
| D39 | GitHub workflow: the ruleset protect-main on the main branch for everyone, with no bypass: changes only through a pull request with 0 required approvals, no deletion and no force push. Pull requests are merged with merge commits only. One branch per phase (phase-1, phase-2 and so on), kept until the phase ends. The gh command-line tool from Homebrew creates the ruleset and the pull requests | Every change to main gets a pull request and, from step 1.4, a CI check. GitHub does not let pull request authors approve their own pull requests, so a required approval would block a single maintainer. Merge commits keep every step commit of a phase visible. Rulesets are free in public repositories of free organizations | — |
| D40 | MLflow 3.18.0, pinned. The server runs natively on the Mac through uv (make mlflow) with a SQLite database and artifacts in mlflow/ on the SSD. The platform uses the small mlflow-skinny client. The full mlflow package runs from its own locked environment in ops/mlflow-server, apart from the platform environment, because both packages install the same files. CI does not install it. Tracing is on in the Mac profile and off in the demo and CI profiles. In the GPU profile it is on and writes to a database file in the job's work folder. The runs reach the Mac as result bundles (D44). Usage telemetry is off. Model calls are traced inside llm_client.py with MLflow's tracing functions. MLflow's automatic OpenAI tracing is not used, because MLflow 3.18.0 lists it as tested only with openai 2.7.0 to 2.47.0 and the project uses openai 3.x. A route's experiment is created when it logs its first run. Dependabot skips minor and major MLflow updates (.github/dependabot.yml). A new minor version is taken in its own change: a safe copy of mlflow.db, mlflow db upgrade and the Mac tests | A database inside a folder shared into Docker risks the corruption warning seen in D30. make backup copies the native files as they are. 3.18.0 replaced 3.17.2 in December 2026 because of advisory CVE-2026-53995, a path traversal in MLflow's FileStore backend (this project uses SQLite). MLflow describes SQLite as fine for one user, not for high-concurrency production | MLflow server in compose.yaml |
| D41 | Versioning rules. Prompts live as text files in configs/prompts/ in Git. prompts.py registers a new MLflow prompt version whenever the text of a file changes and records the version used. A pipeline version is a short fingerprint of the git commit, the uncommitted-changes flag, the config fingerprints, the prompt versions and the model revisions. It is stored on every run and every trace, with its parts listed on the run. models.yaml lists the source, revision and file SHA-256 of every Mac model. A Mac test checks the files. Datasets are recorded with their Hugging Face revision and file SHA-256, with the hashing code in 2.1. Qdrant is pinned by image digest. Own release images get the release version as tag from 15.1 | Prompts are code and get review, CI and backup through Git. MLflow's own app versions (LoggedModel) need numpy and pandas, which the mlflow-skinny client does not install. Two Mac models were converted locally (D32), so only a file fingerprint identifies them. An image tag can be moved. A digest cannot | Prompts edited only in MLflow. MLflow LoggedModel versions |
| D42 | CI on GitHub Actions in the public repo, standard ubuntu-24.04 runners only, no paid features and no stored artifacts except the Pages deployment artifact, which GitHub deletes after 1 day (D46). ci.yml runs on every push and every pull request to main and cancels an older run of the same branch: ruff, mypy, the unit tests, pip-audit and the evaluation gate. A second job starts llama.cpp b11960 (ubuntu-x64 CPU build) with Qwen3.5-0.8B Q4_K_M (unsloth/Qwen3.5-0.8B-GGUF at revision 6ab461498e20) and sends one real question through llm_client.py. Both downloads are checked against their published SHA-256 and cached. The secret scan is GitHub's own secret scanning with push protection. The evaluation gate compares results/ with configs/eval/limits.yaml and has no limits until 2.4. Every action is pinned to a commit SHA. Dependabot proposes updates for the Python packages, the actions and the Qdrant image. The ruleset protect-main also requires the CI checks to pass and the branch to be up to date with main | GitHub Actions is free for standard runners in public repositories. An organization without a payment method cannot be billed: usage stops instead. The CI model test uses the same server and client path as the Mac. Push protection stops a secret before it reaches GitHub. A commit SHA cannot be moved like a tag. The runner image is named by version, so it changes only through a commit | A third-party secret scanner in CI. The transformers backend for the CI model test |
| D43 | Agent harness as one package (Agent = Model + Harness). src/mrag/harness/ holds every part that works around the model at question time: context building (prompt, chat history and sources within a token budget per profile), retrieval at question time (hybrid search, RRF, the access filter, reranking, small-file mode and the web, graph and note sources), memory (state of a running request, chat history from the chat tables of 1.10, follow-up rewriting, long-chat summary), tools (one registry, allowed tools per route, timeouts and result size limits), the agent loop (router, LangGraph graph, planner loop, stop conditions and the 2 points that ask the user), limits and fallbacks, guards (data wrapping, injection rules, personal data masking of traces) and answer checks (citations, claims, refusal). harness.run() opens the trace of each request and records its totals (tokens, model calls, tool calls, time and the fallback used) through tracing.py. One public entry: harness.run() streams events (answer pieces, sources, status, revision, done, error). service.py calls it from 1.6 and gives it the route table. Route agents use only the Harness handle. The harness never imports a route agent, service.py or api.py. Settings in configs/harness.yaml per profile, with an on/off switch for each optional part. Outside the package: the model (llm_client.py), prompts.py, tracing.py, config.py, db.py, indexing at upload (embed.py, index.py) and the engines (web.py, kg.py for the graph, pii.py, injection.py, the code sandbox). Model work at upload is not an agent request: figures.py (figure descriptions), sections.py (section summaries) and kg.py (graph extraction) call llm_client.py directly and injection.py runs its own small classifier, all from the upload worker, so the upload side never depends on the harness. No new framework: LangGraph only (D03). Web search is chosen from the user's question before any file or web text enters the prompt. Native tool calls only where the Mac test of 7.6 passes. Otherwise JSON schema output. Chat history lives only in the chat tables of 1.10. The LangGraph checkpointer keeps only the state of a running request, saved under its request ID | Context building, retrieval and tool access work together for the agent only when they live in one place with one entry (R35). D38 left retrieval, memory, the loop and the answer checks outside. A harness is every piece of code, configuration and execution logic that is not the model. Changing only the harness can change results a lot (LangChain, "The Anatomy of an Agent Harness", 10 March 2026). Heavier harnesses can cost more without better answers, so every optional part is measured in 7.7 and kept only if it helps. One entry from 1.6 means the API, the chat page and the demo never change their call again | D38 (harness.py with the rules only) |
| D44 | GPU profile server and results. The smoke test of 1.5 runs Qwen3.5-9B on Kaggle 2 x T4 with both vLLM 0.33.0 (locked in ops/vllm-server, built with CUDA 13, so it needs an NVIDIA driver of release 580 or newer) and llama.cpp b11960 (its Linux CUDA build, the same release as the Mac and CI, checked by SHA-256). The owner chooses by the measured results: whether it runs, whether the answers are correct, time to first token, tokens per second and GPU hours. The winner becomes the server of the gpu profile. Model files are pinned by revision and SHA-256, like the Mac and CI models. A GPU job saves a checkpoint after every item and writes a result bundle: its parameters, metrics, tags with the pipeline version, result files and a unique run ID. Colab bundles reach the Mac through the Drive inbox. Kaggle bundles are downloaded from the notebook output into data/inbox. make pull-inbox copies the Drive inbox and runs ops/import_runs.py, which adds each bundle once as a run to the Mac's MLflow. No token is needed while the repo and the models are public. Result of the smoke test (12 and 13 November 2026, five fixed public questions asked one at a time): chosen from the measured results and approved by the owner. On Kaggle 2 x T4 both servers answered 5 of 5 with Qwen3.5-9B in 16-bit. vLLM had a median time to first token of 0.116 s against 0.555 s, 39.37 against 23.39 tokens per second and 0.199 s against 0.691 s per answer. Its server needed 710 s to start against 135 s, so its session used 0.6535 GPU hours against 0.2357. vLLM is the server of the gpu profile on Kaggle. The gpu profile in configs/models.yaml names the candidate kaggle-vllm-9b-16bit of configs/gpu_candidates.yaml, which holds the server settings. On one Colab T4, vLLM with Qwen3.5-9B in 8-bit fp8 stopped twice with no memory left for its cache (-0.07 GiB), while llama.cpp with the 8-bit GGUF answered 5 of 5 at 35.75 tokens per second. Colab jobs use llama.cpp. Qwen3.8-27B in 4-bit answered 5 of 5 with both servers on Kaggle: vLLM with Red Hat's W4A16 weights at 36.27 tokens per second, llama.cpp at 17.51. It stays a tested option outside the gpu profile: its cache on 2 x T4 holds 30,037 tokens against 85,430 for the 9B, the two models do not fit the GPUs together (8.89 and 8.83 GiB per T4 of 14.56 GiB) and its answers are not yet measured against the 9B. Revisit the server when GPU jobs turn out to be short (vLLM needs about 12 minutes more to start) or when vLLM hangs on long jobs (issue 36589). Revisit the 27B when an evaluation measures its answers against the 9B | vLLM is the planned GPU server and the path for company servers (15.2). An open vLLM issue reports slowness and hangs with this hybrid attention model on the T4 (issue 36589). llama.cpp b11960 has a CUDA kernel for this attention and its Linux CUDA build covers the T4. The Mac's MLflow listens only on the Mac, so results travel as files. MLflow has no built-in way to merge two databases. Measured results, failed tries and GPU hours are in docs/HANDOVER.md | vLLM only on the free GPUs |
| D45 | API-first skeleton (1.6). api.py (FastAPI 0.162.0) serves /v1/health, /v1/version, /v1/models and /v1/chat on 127.0.0.1:8000 (make api), marked experimental, with the API documentation generated by FastAPI. /v1/chat streams Server-Sent Events, one event per harness event (delta, done, error). The endpoint builds the stream itself: it reads each event in a worker thread and closes the events when the connection closes. FastAPI's own event streaming left the answer open after a closed connection (measured on 13 November 2026: the model kept writing and the trace lasted 417 s. With the endpoint's own stream it ended after 3.9 s). harness.run() keeps every step in one context, because each step can run in another thread. The request carries the new message and the earlier turns until the chat tables of 1.10 hold them. Then a chat ID is added and the turns come from those tables. service.py holds the four functions and the route table. harness.run() builds the prompt from configs/prompts/chat_system.txt and the history within the token budget of the profile, caps the answer tokens, stops at the time limit and records the request trace. configs/harness.yaml holds the context size, the answer token cap and the time limit per profile. Tokens are counted exactly with the Qwen3.5 tokenizer (tokenizer.json of Qwen/Qwen3.5-9B at revision c202236, pinned by SHA-256) through the tokenizers library, including the chat format tokens of every turn. The oldest turns are left out first. fastapi, uvicorn and tokenizers are direct dependencies | The same tokenizer.json (same SHA-256) belongs to Qwen3.5-9B, 2B and 0.8B, so one pinned file counts exactly in every profile. A count by characters can be too low for some languages and overflow the context. Server-Sent Events are the usual format for streamed model answers. FastAPI 0.162.0 supports them without another package. FastAPI and uvicorn were installed only through mlflow-skinny. A chat ID later is an added field, so no client has to change | Counting tokens by characters. Streaming plain text without event types |
| D46 | Live dashboard (1.7). src/mrag/site_build.py builds a static site with Jinja2 (automatic HTML escaping) from docs/WORK_PLAN.md (progress per phase and step, the architecture diagram), CHANGELOG.md and the result summaries in results/ (the latest score per route, profile and dataset with a trend line as inline SVG). The site uses no JavaScript and no files from other sites. CI builds it on every push. .github/workflows/pages.yml publishes it to GitHub Pages after CI passes on main, from exactly the tested commit, with upload-pages-artifact v5.0.0 and deploy-pages v5.0.1 pinned to commit IDs. configure-pages is not used: it configures static site generators and the page is plain HTML. The workflow publishes only after a passed CI run of a push to main in this repository, because a pull request from a fork can come from a branch that is also named main. The Pages artifact is the only stored artifact: GitHub needs it for the deployment and deletes it after 1 day. To publish and test the dashboard inside Phase 1, phase-1 is merged to main once before the phase ends, tagged v0.0.2 | Checked on 15 November 2026 on docs.github.com: sites up to 1 GB, a soft limit of 100 GB of bandwidth per month, a deployment times out after 10 minutes and the soft limit of 10 builds per hour does not apply to custom Actions workflows. Jinja2 is also the template engine of the chat page (D37). Pages publishes from main only (rule L) and GitHub starts the publish workflow from its file on main. Testing the publishing early is safer than testing the dashboard, the demo and the health checks together at the phase end | Publishing only at the phase end. Publishing from phase-1 (breaks rule L) |
| D47 | Live demo (1.8). A Gradio app (demo/app.py, Gradio 6.32.0 and the spaces package 0.52.0 in the demo group) on a ZeroGPU Space of the personal Hugging Face account hossain007bhuiyan (D16), named multiagent-ai-lab-demo. Every message goes to service.chat(), so the demo runs the same harness.run() as the API with the demo profile: Qwen3.5-9B through Transformers (models.yaml), a context of 8192 tokens, an answer cap of 1024 tokens and a time limit of 60 s, the default GPU time of a ZeroGPU call. These numbers are measured on the Space. harness.prepare() loads the model when the service starts, only for the Transformers backend, because ZeroGPU wants models loaded at start. The demo group pins torch 2.13.0, the newest version on the ZeroGPU list. The app shows the daily GPU quota. make demo runs the same app on the Mac with llama-swap. .github/workflows/demo.yml uploads a fixed list of files after CI passed on a push to main: the app, the Space card, requirements.txt exported from uv.lock, src/mrag/ and the configs the code reads (models.yaml, harness.yaml, prompts/). A fine-grained Hugging Face token for this Space alone is the GitHub secret HF_TOKEN. Public sample documents come with the questions over files (Phases 3 to 6). Dependabot skips minor and major torch and torchvision updates (.github/dependabot.yml), because the ZeroGPU list ends at 2.13.0 and torchvision must match torch. Found on the Space on 20 November 2026: a ZeroGPU Space installs its own spaces version and gradio[mcp,oauth] at the version of the Space card, so requirements.txt leaves spaces out and the demo group asks for gradio[mcp,oauth]. Its mcp part needs pydantic 2.12.5 or older, which the whole project now uses. The Space gets the code as files, so the package version reads unknown there. Measured on the Space: a one-sentence answer came in 6 streamed parts within 6.6 s | Checked on 15 November 2026 on huggingface.co/docs/hub/spaces-zerogpu: free accounts older than 30 days with a verified email can host 2 ZeroGPU Spaces with Gradio only. Visitors get 2 minutes of GPU time a day without an account and 5 with a free account. The spaces decorator has no effect outside ZeroGPU. The listed PyTorch versions end at 2.13.0. Gradio Spaces on CPU hardware need a paid plan (rule Z). The code also reads configs/, so the upload needs them besides demo/ and src/mrag/. Qwen3.5-9B in 16-bit does not fit the memory of the Mac through Transformers | Torch 2.15.0 (not on the ZeroGPU list). A Gradio Space on CPU hardware (paid) |
| D48 | Health checks (1.9). ops/health_check.py checks the live sites with the Python standard library only: the dashboard answers with HTTP 200 and shows its page, every link on it answers below HTTP 400 and, once the repository variable DEMO_SPACE is set, the demo Space is not in an error state. The state comes from the Hugging Face API, which does not wake a sleeping Space. A server error or a network problem is tried 3 times, 30 s apart, because a GitHub page can answer HTTP 503 for a short time. .github/workflows/health.yml runs it every Monday at 06:00 UTC and on demand with one extra address. A failure opens one issue titled "Live site health check failed" with the report. While that issue is open, a new failure adds a comment to it instead | A free Space sleeps when unused, which is not an error, so its state is checked instead of its page. The error states are those in huggingface_hub's SpaceStage list. Checked on 15 November 2026: a missing or private Space answers HTTP 401. GitHub runs scheduled and on-demand workflows only from the default branch, so the check is tested after a merge to main | Opening the demo page (wakes the Space and uses GPU time). A third-party link checker |
| D49 | Chat web page details (1.10). Passwords: Argon2id through argon2-cffi with at least the OWASP minimum of 19 MiB of memory, 2 passes and 1 thread. A stored hash is renewed at login when these settings change. A password has 15 to 128 characters with no rules on character types and is refused when it is on a list of common passwords kept in the repo. Sessions: every browser gets a session on the server with a random 256-bit token in an HttpOnly cookie with SameSite=Strict. Only the SHA-256 of the token is stored. A login always starts a new session. Logout, a password change, blocking and a role change end the sessions of that account. A session ends after 30 minutes without use or 12 hours in total, with "Keep me logged in" after 30 days (settings). Forged requests from other sites: a secret token per session in every form and in the header X-CSRF-Token, checked on every POST, PATCH and DELETE, plus a check of the Origin and Sec-Fetch-Site headers. Pages: a strict Content Security Policy without inline scripts. Answers in Markdown are rendered on the server with markdown-it-py with raw HTML off. While an answer streams it is shown as plain text. The tables live in db.py with one Alembic migration. /v1/chat takes a chat ID and reads the history from the database. The demo keeps calling service.chat() without a database. Also kept from the preview: guest mode and sign-up (both on until an admin turns them off, as in the preview), a guest message limit (default 5), feedback, chat export, deleting one's own account, help, keyboard shortcuts, hiding the sidebar and the admin activity log. Guest chats belong to the guest's session and are deleted with it. Admins see how many chats a user has, never their text. The first admin is made in Terminal (uv run python -m mrag.admin). The page runs on 127.0.0.1 only. HTTPS comes before it runs on any network | Checked on 15 November 2026 in the OWASP cheat sheets on password storage, forged requests, sessions and authentication. Argon2id is the first choice. A token per session suits apps with sessions on the server and SameSite alone is not enough. Session tokens need at least 128 bits and a new token after a login. Without a second login factor passwords shorter than 15 characters are weak and the maximum should be at least 64. The preview's scrypt settings (N=2^14, r=8, p=1) are below the OWASP list, which asks for p=5 with that N. Rendering on the server keeps one tested renderer and no copied JavaScript library. Owner's choice: the chat page works as in the preview. Guest mode and sign-up start on, so visitors can try 5 messages and create a member account themselves. Login throttling and rate limits come in 13.1 | scrypt as in the preview. Guest mode and sign-up off by default (until 16 November 2026). A limit of 7 days without use for "Keep me logged in". Markdown rendered in the browser with a copied JavaScript library |
| D50 | Test sets (2.2), 5 December 2026. The owner agreed that the drafted fresh questions are used, only the rows marked correct (R10). The owner decided that the rows are checked in two separate reviews against their source pages instead of by the owner: every quote on its page, every calculation recomputed, every figure looked at and every question without an answer searched in the whole text of the document and on every page with a picture. No person checked the rows. The reviews corrected one page citation and marked 219 rows correct: 186 with an answer and 33 without. One question without an answer was marked fix and is left out, because a figure gives part of its answer. The group has no own documents for the test set yet, so that set is built when documents are available (Q13). AT-2.2 requires the public sets and the fresh set. Each dataset is held out on its own: Belebele and FLEURS share sentences from FLORES and the Wikipedia sets share articles, so examples shown to a model come only from the dev set of the same dataset | The drafted questions need a person's check before use. A test set without documents cannot be built and must not be claimed | — |
| D51 | Evaluation script (2.3), 6 December 2026. eval_metrics.py follows the rules of the official scorer where a dataset has one (for TAT-DQA the Doc2SoarGraph scorer its README points to). A Mac test runs selected answer-score functions of the pinned scorers of QASPER, MuSiQue, 2WikiMultihopQA, MKQA, TAT-DQA and LongDocURL in their own environment. They gave the same scores as ours on answers made from the dev references with fixed changes, not on model answers. The same test checks the 2WikiMultihopQA and QASPER reference answers against the official scripts. The LongDocURL score leaves out the official first step that shortens the answer with a model. eval_run.py gives a route only the question. It scores only tasks with a short text answer for now: tasks that need choices, an image, audio or key points have no scorer in the runner yet. A MKQA question that needs a long answer counts as one without an answer, as in mkqa_eval.py. Rules of the runner: the routes do not search yet, so a wrong answer to a question with an answer gets the label wrong answer without search. A refusal counts only when the route reports it. No route reports refusals yet, so refusal scores are not logged, a wrong answer to a question without an answer gets no error label and a question that only a refusal can answer is counted as not judged. A failed answer scores 0 and is left out of time and cost per answer. Memory is the wired memory and swap peak of the whole Mac, other programs included. A run with --limit or on a set that stays on this computer is never published. Each run has its own random key logged with its MLflow run, so a stopped run is continued and a finished run is never logged twice. In TAT-DQA a scale word or % at the end of a number becomes the answer's scale and a number the official rules would read only in part (984e3 or 984_000) scores 0. AT-2.3 on the Mac (5 and 6 December 2026): scoring the saved answers again gave identical numbers and the same 100 MKQA dev questions asked twice through the chat route gave 100 identical answers (temperature 0, one question at a time) | The plan needs scores that follow the official scorers and runs that can be repeated and compared. Without a refusal signal a refusal cannot be told from a wrong answer, so these numbers are left out instead of guessed | — |
| D52 | Baselines (2.4), 6 to 8 December 2026. The route no_documents of eval_run.py gives the main model only the question and the prompt configs/prompts/no_documents_system.txt: only the answer in the language of the question, yes or no in English, the unit or scale of a number kept and exactly NO ANSWER when it does not know or the question needs a document. Thinking is off and the temperature is 0, as in chat. Only that text counts as a refusal (case, spaces and a final full stop are ignored), so the route reports its refusals and its refusal scores are logged. The chat page, the API and the demo cannot reach the route. An answer other than a refusal to a question without an answer gets the label answer instead of refusal. Made-up claim is kept for a claim that no source supports. A QASPER question with an answer can also have Unanswerable among its references: a refusal there scores right as in the official scorer and is counted as refusal_scored_right_on_answerable. MKQA counts a question that needs a long answer as one without an answer, as in mkqa_eval.py (68 of the 136 regression and 1,200 of the 2,575 test questions without an answer). The prompt does not say this. In the Mac regression run the model answered 99 of these 136 questions instead of refusing (1 failed): 54 are marked long answer only, 8 long answer and unanswerable and 37 unanswerable only. How much another prompt would change the refusal recall is not measured. The prompt asks for yes or no in English as in the MKQA references. One ScandiQA test reference is Ja and one fresh reference is Nej, so a right answer in English scores 0 on these 2 questions. On 20 MKQA dev questions the model broke the prompt 7 times: 5 full sentences, 1 list of 305 tokens and 1 Ja to a yes-or-no question. The prompt is kept as it is, so every set gets the same prompt. The Mac runs the 7 regression sets and the fresh set. ops/gpu_eval.py with notebooks/kaggle_eval.ipynb runs the test sets in the gpu profile on Kaggle: it starts the vLLM server once, runs eval_run for each set and writes one result bundle per run. It finds each set file by its SHA-256, checks every saved run against its set version, code, route, split, limit and profile before the server starts and continues a stopped job in the same session. A new session continues only when the saved output of the earlier session is added as input (--restore). The job ran to completion on Kaggle and its bundles were imported into MLflow on the Mac. A stop and restore was tested only with a stand-in server on the Mac and whether Kaggle keeps the output of a stopped session is not checked. A pilot (--limit) asks only regression questions and is never published. Only the test files of the 5 sets without a share-alike licence are uploaded, as a private Kaggle dataset. The fresh set never leaves the Mac. The importer skips a bundle of an evaluation it already has with the same answers and refuses a bundle of the same evaluation with other answers or a second evaluation with the same name and code. Belebele, SweFAQ, CORD, the speech sets, GovReport and PeerSum are left out: the runner has no scorer yet for choices, answer selection, receipts or speech and a summary needs its document | A baseline needs answers in the format of the references and real refusal numbers. The chat route answers in full sentences (MKQA exact match 0.0 in 2.3). Test sets are reserved for final scores. To keep the runs on the Mac manageable, the Mac runs the public regression sets and the free GPU on Kaggle runs the 5 selected public test sets. A share-alike test set that stays on the Mac raises no question about sharing a changed copy | Plan row 2.4: the receipt and speech sets with their image or audio |
| D53 | Judge (2.5), 9 to 13 December 2026. judge.py scores correctness and faithfulness from 0 to 10 by configs/prompts/judge_system.txt (SHA-256 5438fbfcc112, prompt version 1, the same text in every judge run below). Temperature 0, at most 300 tokens, thinking off and a context of 8192 tokens. A score of 7 or more passes. The judge is Gemma 4, from another family than the main model: Gemma 4 12B (Google's 4-bit QAT file) on the Mac through llama-swap and Gemma 4 31B (Google's 4-bit QAT file) on llama.cpp b11960 on Kaggle T4 x2 in the gpu profile. The 31B fits: 10,775 and 11,133 MiB of GPU memory after loading in the pilot, so it stays the judge of the gpu profile. A refusal and an answer that the route reports as not a refusal to a question whose only reference is NO ANSWER EXPECTED and that has no sources are scored by the guide's rules without the model. --purpose calibration tests the judge itself on dev and regression splits only. --purpose final judges runs for results on any split. A set that stays on this computer is judged only in the mac profile with its MLflow and model server on this Mac. Every judge run below used --purpose calibration on regression splits and the Kaggle job runs calibration only. 31B results (commit b32da74, the regression runs of the baselines, 816 model judgments, 0 invalid, 0 failed, 1 hour 34 minutes on Kaggle): QASPER 85 answers judged by the model and 315 by rule, agreement with the run's own correct score 0.918. MuSiQue 155 and 227, 0.948. 2WikiMultihopQA 370 and 30, 0.973. 4.7 to 9.1 s per judgment. Reliability tests on QASPER with the 31B, compared only on answers the model scored in both runs: the same answers judged twice gave identical scores on 85 of 85 correctness and 80 of 80 faithfulness scores. With the sources in reverse order (the 36 answers whose source list changes when reversed) correctness was identical on 35 of 36: one score moved by 10 points across the pass mark. Faithfulness was identical on 36 of 36. A longer answer with the same content (85 answers) kept correctness on 77 of 85: 2 crossed the pass mark and the largest change was 10 points. Faithfulness stayed on 74 of 80: 4 changed by 2 or more points, 1 crossed the pass mark and the largest change was 10 points. Each test ran once on one set. Check of the Mac's judge on Kaggle: the same 12B file, guide and call settings on the same QASPER answers (branch judge-12b-check, commit 74aece4, never merged). On the 85 answers both runs scored with the model, correctness was identical on 82 of 85 with 1 across the pass mark and faithfulness on 78 of 80 with 1 across the pass mark. The Mac run was made before the rule for answers to questions without an answer, so its 9 other model judgments are not compared. The difference describes the two recorded setups (Metal on the Mac and CUDA on Kaggle with their own llama.cpp builds). Its cause is not isolated. The 12B and the 31B on Kaggle gave the same correctness on 68 of 85 answers (3 across the pass mark) and the same faithfulness on 65 of 80 (15 changed by 2 or more points, 6 across the pass mark). A separate automated review, not a person, filled the first blind sheet of 20 answers (judge-check-31b). It agreed with the 31B on pass or fail for 20 of 20 correctness scores (Wilson 95% interval 0.84 to 1.00) and 5 of 7 faithfulness scores (0.36 to 0.92). Agreement with a person on 20 other answers (judge-check-31b-human, none from the first sheet, scored independently, before the person looked at the comparison scores): pass or fail agreed on 20 of 20 correctness scores (Wilson 95% interval 0.84 to 1.00, mean difference 0.05 points, all within 1 point) and 7 of 7 faithfulness scores (0.65 to 1.00, mean difference 0, all within 1 point). The sample has only 7 answers with sources, so the faithfulness interval is wide | The plan asks for an agreement number with a person and three reliability tests. The judge repeats itself on identical input. The order of the sources and the wording of an answer can still change a decision on a few answers. Step 7.3 allows a faithfulness drop of at most 2 points, so a difference of that size between two setups is read with these results in mind. The 12B check shows how far quick Mac checks and Kaggle results can be read together | — |
| D54 | End of Phase 2, 13 December 2026. orjson 3.13.0 has four advisories with no fixed release (PYSEC-2026-4403, PYSEC-2026-4404, PYSEC-2026-4405 and PYSEC-2026-4406). orjson comes only through gradio for the demo and through vLLM for the vLLM server. The owner accepted the risk and keeps the public demo online until a fix is released. CI accepts these four on the platform and vLLM audits only. tests/unit/test_gpu_candidates.py fails as soon as a lock holds an orjson newer than 3.13.0. Then orjson is updated in uv.lock and ops/vllm-server/uv.lock, the exception is removed and the demo is checked with the fixed version |

### 4.2 Open questions (answer before or during the named phase)

| ID | Question | Needed by |
|---|---|---|
| Q1 | Code licence for the repo. Proposal: Apache-2.0. Confirm with the group | Answered 31 October 2026: Apache-2.0 (D23) |
| Q2 | Should private documents ever be backed up to Drive? Default: no. Option: encrypted with rclone crypt, only if you decide | Answered 2 November 2026: the whole project is backed up (D35) |
| Q3 | Is your Hugging Face account older than 30 days with a verified email? (needed for the free ZeroGPU Space) | Answered 15 November 2026: the email is verified and the account was created about 20 October 2026, so it is older than 30 days from about 20 November 2026 (D47) |
| Q4 | SPACE dataset licence. Checked 20 November 2026: its GitHub repo states no licence for the data. Replace if it blocks use | Answered 20 November 2026: PeerSum replaces SPACE (section 13) |
| Q5 | PeerSum key points: written by hand (default) or LLM-assisted (counts as synthetic, needs your approval) | Step 9.3 |
| Q6 | Swedish documents in v1 or later | Answered 20 November 2026: Swedish is in v1. The Swedish test sets are in section 13. Swedish long documents come from the fresh set and the set of own documents (2.2) |
| Q8 | Which role "full access" means: Owner (controls the whole organization, including deleting it) or Admin (full control of the repo only) | Answered 31 October 2026: Admin on the repo (D24) |
| Q9 | Which domain ontology to build first (for example research papers or industrial documents) | Step 9A.1 |
| Q10 | Add audio overviews (spoken summaries of sources)? This needs a text-to-speech model and changes a non-goal | Before Phase 9B |
| Q11 | Does "Knowledge" mean the knowledge base described in R31 or something else? | Before Phase 9A |
| Q12 | Which tool offers the MCP tools of 13.3 now that the local UI is not Gradio (D37): Gradio's MCP mode in a small separate app or an MCP library inside the API? | Step 13.3 |
| Q13 | Which of the group's own documents form the test set of own documents (2.2), kept in data/private/ | When the group's documents are available |

## 5. Working rules

### 5.1 Project rules

| ID | Rule |
|---|---|
| Z | Zero cost. Public GitHub repo, standard runners only. No new payment method or paid plan for this project on GitHub, Hugging Face, Kaggle or Google. The owner's existing 2 TB Google Drive is used as it is. No paid tiers, no trials, no Colab compute units |
| P | One phase at a time. No code until "start Phase X". After each phase: check results, fix problems, show a done/not-done table, then ask before the next phase |
| S | End every step with what to do next |
| G | Commit and push after every step. Merge to main at phase end with a version tag. Update CHANGELOG.md and this file every step |
| L | Every push to main that passes CI rebuilds the dashboard and the demo automatically |
| A | Each feature phase adds its API endpoint, its chat web page feature and its demo feature together with the feature |
| V | Private documents never go to Colab, Kaggle, GitHub, the dashboard or the demo |
| E | Evaluations run in the Mac profile and, where useful, the GPU profile. Logged in MLflow and exported to the repo |
| H | Never guess. If unsure, say so and check. When something fails, find the real cause |
| T | Every technology must have a real purpose |
| N | Never claim production-ready, real-time, automated or accurate unless implemented and verified |
| K | Keep this project's chats separate from the thesis and presentation work. Do not teach the Hugging Face course |

### 5.2 Communication and coding rules

| ID | Rule |
|---|---|
| C1 | Very easy English, step by step, with why each step is needed |
| C2 | Flat modules in src/mrag/ for platform code only, with one exception: the agent harness is the package src/mrag/harness/ (D43), because its parts must work together as one unit. Run with uv run python -m mrag.<module>. Other tools live in top-level folders such as benchmarks/ |
| C3 | Code files are written in the project folder only after the owner approves each change. Never through terminal commands such as heredoc |
| C4 | Give a short hash check for every code file plus the Mac command to compute it |
| C5 | Write every command in full. Never say "the command from step X". Group independent commands |
| C6 | Git commands one per line (git add, git commit -m "...", git push), never chained with &&. Write the expected output under them. You only send output if it differs |
| C7 | Plain human code style with useful comments. No AI-looking formatting, no emojis, no long docstrings |
| C8 | Never put a comma directly before "and", "or" or "but" |
| C9 | Notebook instructions: label every cell with a descriptive name (plus Markdown or Code) |
| C10 | Steps use numbered sub-steps (for example 0.1.1, 0.1.2), each command block followed by a short Why |
| C11 | Do not create files (README, docs, images) unless asked. Planned docs in this plan count as asked when their step starts |
| C12 | Verification loop. Every step comes with the code, the exact commands and the expected output, including the verification number of each Python code file. You run the commands with uv and compare. Everything matches: the step is done and you send nothing. Anything differs: you send only the different output. The real cause is found and the fix comes with new expected output. When an output can't be predicted exactly (for example real training results or live data), this is said in advance and you send that output before committing |
| C13 | Verification number: the first 12 characters of the SHA-256 of the file's Python syntax tree, `ast.dump(ast.parse(...))`. Comments and formatting do not change it. You run one inline command that lists the files: `uv run python -c "import ast, hashlib ..."` |
| C14 | Describe what each feature does in plain words in every file in the repo (code, docs, README, commit messages) |
| C15 | Repo files and commit messages never name the development tools or their files. The local rules file and tool settings stay out of Git (D29) |
| C16 | Code comments, config comments and commit messages never use the words "step" or "phase" and never use plan numbers. Describe the change itself. The docs keep the plan numbering |

## 6. Environments, storage and backup

### 6.1 Compute profiles

| Profile | Hardware | Main model | Used for | Data allowed | Cost |
|---|---|---|---|---|---|
| Mac | MacBook Air M2, 16 GB, project on the 2 TB SSD | Qwen3.5-9B (vision, 4-bit GGUF) | Daily building, private documents, local API, UI, MLflow, Qdrant | Private and public | Free |
| GPU (main) | Kaggle free (2 x T4 = 32 GB) | Qwen3.5-9B in full 16-bit through vLLM 0.33.0 (chosen in 1.5, D44). Qwen3.8-27B in 4-bit tested and kept outside the profile until an evaluation shows it is needed (D44) | Heavy evaluation, judge runs, parser and audio comparisons, jobs needing 32 GB, load tests | Public only | Free, weekly quota |
| GPU (backup) | Google Colab free (T4, 16 GB, not guaranteed) | Qwen3.5-9B in 8-bit through llama.cpp b11960 (vLLM did not fit one T4, D44) | Jobs that fit 16 GB when the Kaggle quota is used up or Kaggle is unavailable | Public only | Free, dynamic limits |
| Demo | Hugging Face ZeroGPU Space | Qwen3.5-9B through Transformers (tested in 1.8) | Live public demo | Public sample documents only | Free, daily visitor quota |
| CI | GitHub Actions standard runner (CPU) | Qwen3.5-0.8B for smoke tests | Tests on every push | Public test fixtures only | Free (public repo) |
| Company server | Company Linux GPU server | Qwen3.8-27B or larger | Future company use | Company data inside their network | Paid by the company |

### 6.2 Which environment for which task

| Task | Environment | Why |
|---|---|---|
| Writing code, tests, API, UI | Mac | Full stack runs locally |
| Anything with private documents | Mac only | Privacy rule V |
| Small public experiments (dev sets, single route checks) | Mac | Fast enough, no upload needed |
| Building knowledge graphs for large public corpora | Kaggle free | Graph extraction calls the model for every chunk |
| Full test-set runs in the Mac profile | Mac (overnight, resumable jobs) | Measures what the group will really use |
| GPU-profile evaluation, judge runs, large public corpora | Kaggle free | GPU speed for public data |
| Parser and speech model comparisons on many pages or hours | Kaggle free | GPU speed |
| Anything needing more than 16 GB GPU memory (27B test, load test) | Kaggle free (2 x T4) | Only free option with 32 GB |
| Kaggle quota used up or Kaggle unavailable | Colab free (jobs that fit 16 GB) | Backup |
| Live demo | ZeroGPU Space | Free GPU for visitors |
| SSD unavailable | Kaggle or Colab (code and public data only) or a temporary clone on the Mac's internal disk | See section 6.4 |

Rule of thumb: private data → Mac. Needs a GPU and the data is public → Kaggle. Kaggle quota used up → Colab, for jobs that fit 16 GB.

### 6.3 Storage layout on the SSD

| Path | Content | In Git | Backed up to Drive |
|---|---|---|---|
| /Volumes/MacbookAPFS/Project/multiagent-ai-lab/ | The Git repo (code, configs, docs, tests, notebooks, exported results) | Yes | Yes (whole folder, D35) |
| .../multiagent-ai-lab/data/private/ | Private documents | No | Yes |
| .../multiagent-ai-lab/data/public/ | Public datasets | No | Yes |
| .../multiagent-ai-lab/data/annotations/ | Hand-made labels, golden insights, human judge checks | Yes (small text) | Yes |
| .../multiagent-ai-lab/mlflow/ | MLflow database and artifacts | No | Yes |
| Docker volume multiagent-ai-lab_qdrant_data (inside Docker Desktop's disk image on the SSD, see D30) | Search index | No | Yes (full Qdrant snapshot) |
| .../multiagent-ai-lab/results/ | Exported result summaries for the dashboard | Yes | Yes |
| /Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/hf-cache/ | Downloaded model files (HF_HOME) | No | Yes |
| .../multiagent-ai-lab-local/models/ | Embedding and reranker GGUF files converted locally (D32) | No | Yes |
| .../multiagent-ai-lab-local/tools/ | llama.cpp b11960, llama-swap v268, the llama.cpp converter source and its Python environment (D32) | No | Yes |
| .../multiagent-ai-lab-local/chat-preview/ | Chat page preview (FastAPI, Jinja2, HTML, CSS and JavaScript), the source for step 1.10. Its own database and uploads stay here | No | Yes |
| /Volumes/MacbookAPFS/Project/.uv-cache/ | uv cache (set by UV_CACHE_DIR in ~/.zshrc, see D27) | No | No |
| /Volumes/MacbookAPFS/Project/docker-data/ | Docker Desktop disk image (already on the SSD) | No | No (Qdrant goes as a snapshot) |

Docker Desktop auto-start is off. Connect the SSD before starting Docker.

### 6.4 Backup and working without the SSD (safest practical approach)

make backup copies the whole project on the SSD to Google Drive (D35). It is a backup, not a working folder: a Git repo, SQLite or Qdrant files must never run inside a synced folder, because sync tools can corrupt them or create conflict copies.

The approach has 3 layers:

| Layer | What | Where | How it is restored |
|---|---|---|---|
| 1. Git | Code, configs, docs, notebooks, tests, small annotations, exported results, this plan | GitHub (public repo) | git clone |
| 2. Drive backup | Both project folders on the SSD, a Qdrant snapshot and clean SQLite copies of the app and MLflow databases | Google Drive: My Drive/Project/MDU Offline Project/ (exact copy of each folder plus multiagent-ai-lab-backup/ with dated history/ folders) | rclone copy back to the SSD or another disk |
| 3. Re-creatable | uv cache, Docker images | Not backed up | uv sync and docker compose pull |

Rules that prevent lost files and conflicts:

| # | Rule |
|---|---|
| 1 | GitHub is the only source of truth for code and docs. Google Drive never holds a working copy of the repo |
| 2 | One active machine at a time. Before switching: commit and push. On the other machine: pull first |
| 3 | Work done in Kaggle or Colab goes to a branch named remote/YYYY-MM-DD. Merge it on the Mac through a pull request so CI checks it |
| 4 | Result files are written once with unique names (run ID + date). They are never edited in two places |
| 5 | Drive backup is one-way (rclone sync to the copy of each folder. Every changed or deleted file moves to a dated history/ folder). Nothing on Drive is deleted. No two-way sync |
| 6 | Colab results go to Drive multiagent-ai-lab-backup/inbox/. Kaggle results are downloaded from the notebook output into data/inbox. On the Mac, make pull-inbox copies new files only (never overwrites) and imports them into MLflow |
| 7 | Check Drive usage monthly. The owner's Drive has 2 TB |
| 8 | Restore test (make restore-test) right after each make backup: checksum of every file, restore into a temporary folder, Qdrant snapshot and SQLite checks. From step 1.2 also check that MLflow opens |
| 9 | Secrets (GitHub token, Hugging Face token) live in GitHub Secrets, Kaggle Secrets, Colab Secrets and your password manager. Never in Git or Drive |

When the SSD is lost or broken, restore the backup to another SSD or laptop (docs/10-deployment-and-operations/backup-and-recovery.md). What you can do when the SSD is unavailable: write and test code, run public-data experiments on Kaggle or Colab and update docs. Private-document work waits until the SSD is back.

Tools: Git (free), rclone (free, open source) on the Mac, the built-in Google Drive mount in Colab. Google Drive for Desktop is not needed.

## 7. Free-tier register (verified 28 October 2026)

| Service | What is free | Limits | Can it charge you? | Guard |
|---|---|---|---|---|
| GitHub Actions | Standard runners in public repos | None for public repos on standard runners | Private repos past quota, larger runners (even in public repos) | Public repo, standard runners only |
| GitHub Pages | Public repos on GitHub Free and GitHub Free for organizations | Site max 1 GB, soft 100 GB bandwidth per month, soft 10 builds per hour (not for custom Actions workflows) | No. Over limits the site may stop being served | Small static site, custom Actions deploy. Dashboard address: mdu-ai-lab.github.io/multiagent-ai-lab. Re-checked 15 November 2026 (D46) |
| GitHub Container Registry | Public packages | Registry storage and bandwidth described as "currently free" | Private packages past quota | Public images only |
| Hugging Face ZeroGPU Space | Up to 2 Spaces for free accounts older than 30 days with a verified email | Gradio only. Daily GPU quota per visitor (free accounts 5 min). Sleeps when unused | Not without a payment method or credits | No payment method on HF. This project uses 1 of 2 Spaces. Re-checked 15 November 2026 (D47) |
| Hugging Face CPU or Docker Space | Not free for new Spaces | Paid plan required | Yes | Not used |
| Google Colab free | T4 GPU when available | Not guaranteed. Idle timeout and session cap | Only if you buy compute units | Never buy units |
| Kaggle notebooks | GPU (P100 or 2 x T4) | About 30 GPU hours per week (quota floats, not in official docs). 12-hour sessions | No | Public data only |
| Google Drive | The owner's existing 2 TB plan | Over quota blocks uploads and email | No new cost for this project | Monthly usage check |
| Docker Desktop | Personal use, education, small businesses, non-commercial open source | Paid for large organisations | Yes in large companies | Companies use Docker Engine on Linux (Phase 15 guide) |
| MLflow, Qdrant, llama.cpp, LangGraph, smolagents, Docling, Gradio, FastAPI, rclone, models | Open source or open weights, run locally | Mac RAM and disk | No | Licences checked when added |

Sources checked: docs.github.com (Pages limits, Packages billing), resources.github.com (2026 Actions pricing), huggingface.co/docs/hub (Spaces overview, ZeroGPU), support.google.com (Drive storage), docs.docker.com (Desktop licence). Colab and Kaggle limits come from secondary sources because neither publishes a fixed quota. Re-check these in step 1.7 and step 1.8 before relying on them.

## 8. Architecture and repo structure

### 8.1 Architecture

```
Browser (chat page)  ·  Live demo (ZeroGPU Space)  ·  MCP clients
            │ HTTP /v1 (local)            │ in-process
            ▼                             ▼
        FastAPI (api.py) ───────► service.py (core functions, route table)
                                          │ harness.run(): streamed answer events
                                          ▼
   harness/ package (D43) ◄── route agents (qa.py, summary.py, extract.py, calc.py, graphrag.py ...)
     loop.py: Router → chat · document Q&A · compare · web · summary · extract · calc
              Planner–Navigator–Reviewer (max 3, gated)
     context.py (prompt, history, sources within the token budget) · memory.py (chat tables)
     retrieval.py + rerank.py (question time, access filter) · tools.py · limits.py
     guards.py (data wrapping, injection rules) · verify.py (citations, claim check, refusal)
          ┌──────────────┼──────────────────┬──────────────────┐
       Qdrant      llm_client.py     tools (web.py, calc.py sandbox)   prompts.py · tracing.py (trace totals)
          ▲              │
          │        llama.cpp + llama-swap (Mac) · vLLM (Kaggle) · llama.cpp (Colab, D44) · vLLM (company) · Transformers (demo)
   worker.py: parse.py (Docling) → figures.py → chunking.py → sections.py → pii.py → embed.py → index.py
   SQLite (users, collections, documents, versions, jobs, chat memory)
   MLflow (experiments, prompts, versions, traces, feedback) → export → results/ → dashboard
```

### 8.2 Repo structure (flat modules plus the harness package)

```
multiagent-ai-lab/
├── src/mrag/        config.py db.py llm_client.py service.py api.py auth.py ui.py
│                    jobs.py worker.py parse.py figures.py chunking.py sections.py pii.py injection.py versioning.py
│                    embed.py index.py qa.py
│                    ontology.py kg.py graphrag.py notebook.py study.py
│                    web.py summary.py extract.py calc.py prompts.py
│                    audio.py tracing.py eval_data.py eval_sets.py eval_metrics.py eval_run.py judge.py
│                    export_results.py site_build.py
│                    admin.py translations.py templates/ static/ (pages of ui.py)
│   └── harness/     __init__.py handle.py loop.py settings.py context.py limits.py memory.py
│                    retrieval.py rerank.py verify.py router.py planner.py tools.py guards.py (D43)
├── demo/            app.py and requirements for the ZeroGPU Space
├── notebooks/       colab_gpu.ipynb kaggle_gpu.ipynb (every cell labelled)
├── configs/         settings, models.yaml, harness.yaml, prompts/, schemas/, ontology/, eval/
├── migrations/      Alembic database migrations (D25)
├── data/            private/ public/ annotations/ (only annotations in Git)
├── results/         exported result summaries (in Git)
├── tests/           unit/ integration/ e2e/ fixtures/
├── benchmarks/      measuring tools, for example measure_mac.py
├── ops/             operations tools, for example backup.py (make backup) and mlflow-server/ (local MLflow server)
├── docs/            WORK_PLAN.md, HANDOVER.md, guides, data cards, system card
├── .github/workflows/  ci.yml pages.yml demo.yml health.yml release.yml
├── compose.yaml  Makefile  pyproject.toml  uv.lock  .env.example  LICENSE  README.md  CHANGELOG.md
```

## 9. Models, agents and tools register

| Type | Item | Purpose | Phase |
|---|---|---|---|
| Model | Qwen3.5-9B (Apache 2.0) | Main brain: chat, answers, vision, agents | 0 |
| Model | Qwen3.5-2B | Helper: routing and follow-up rewriting (kept only if tests support it) | 0, 7 |
| Model | Qwen3.5-0.8B | CI smoke tests on CPU | 1 |
| Model | Qwen3.8-27B (Apache 2.0) | GPU-profile tests on Kaggle and company servers | 1, 15 |
| Model | Qwen3-VL-Embedding-2B | Search vectors for text and page images (licence confirmed in 5.2) | 0, 5 |
| Model | Qwen3-VL-Reranker-2B | Reranking (licence confirmed in 5.4) | 0, 5 |
| Model | Gemma 4 12B and the largest Gemma 4 that fits the free GPU | Judge (different family from the generator) | 2 |
| Model | Docling layout and table models, OCR engine chosen by test, PaddleOCR-VL (compared) | Parsing and OCR | 3, 4 |
| Model | Presidio with its spaCy model | Personal data detection | 12 |
| Model | Small prompt-injection classifier (chosen by test) | Extra safety layer | 12 |
| Model | whisper.cpp or Granite Speech 5.0 (chosen by test) | Speech-to-text | 14 |
| Agent | Router, chat, document Q&A, compare, Planner–Navigator–Reviewer, web, summary, review analysis, Extractor–Verifier–Refiner, calculation, figure, claim checker | One per job | 4 to 11 |
| Tool | llama.cpp + llama-swap, vLLM, Transformers | Model serving per profile | 0, 1 |
| Tool | Qdrant | Hybrid search | 0, 5 |
| Tool | LangGraph, smolagents | Orchestration, code agent, web search | 7, 8, 11 |
| Tool | LightRAG or own graph (chosen in 9A.3), NetworkX | Knowledge graph and GraphRAG | 9A |
| Tool | LinkML | Ontology, generating Pydantic models and OWL | 9A |
| Tool | FastAPI with Jinja2 (API and chat web page), argon2-cffi (passwords), markdown-it-py (answers in Markdown), Gradio 6 (live demo, MCP tool choice in Q12) | API, UI, demo, MCP | 1, 13 |
| Tool | SQLite (Postgres later) through SQLAlchemy | App data, memory | 0, 15 |
| Tool | MLflow | Experiments, versions, traces, feedback | 1 |
| Tool | GitHub Actions, GitHub Pages, GHCR, Dependabot | CI/CD, dashboard, images, dependency updates | 1, 15 |
| Tool | Hugging Face ZeroGPU Space | Live demo | 1 |
| Tool | Kaggle free (main), Colab free (backup) | Free cloud GPU | 1 |
| Tool | rclone, Google Drive | Backup and Colab inbox | 0 |
| Tool | Docker (Qdrant, code sandbox), uv, pytest, ruff, mypy, pip-audit | Infra and quality | 0, 1 |

## 10. Implementation order and dependencies

### 10.1 Why this order

Foundations, delivery and measurement come first so every later feature is tested, versioned and visible from day one. Features then follow the data flow: files are parsed before they can be searched, searched before they can be answered, answered before agents can route them. Security, hardening and the company package come after all routes exist. Handover is last.

### 10.2 Phase dependencies

| Phase | Depends on | Reason |
|---|---|---|
| 0 Foundations | — | Base for everything |
| 1 MLOps, API and live delivery | 0 | Needs the repo, config and model client |
| 2 Evaluation base | 1 | Logs to MLflow, runs on Colab and Kaggle profiles |
| 3 Ingestion | 2 | Tested against the frozen test sets |
| 4 Charts and figures | 3 | Needs parsed figures and page images |
| 5 Retrieval | 3, 4 | Needs chunks and figure descriptions |
| 6 Grounded answers | 5 | Needs ranked evidence |
| 7 Agents and memory | 6 | Routes call the answer pipeline |
| 8 Web search | 7 | A route in the agent graph. Uses the claim check from 6 |
| 9 Summaries | 6, 7 | Uses section structure and the router |
| 9A Knowledge graph, ontology and GraphRAG | 3, 5, 6, 7 | Uses parsed chunks, search, grounding and the router |
| 9B Notebooks and study tools | 9, 9A | Uses summaries and the graph |
| 10 Extraction | 3, 7 | Uses parsed documents and the router |
| 11 Calculations | 3, 7 | Uses parsed tables and the router |
| 12 Security | 7 to 11, 9A, 9B | Protects all routes |
| 13 API hardening, UI, MCP | 1, 12 | Freezes the API built since Phase 1 |
| 14 Audio | 3, 5, 13 | New input type through the same pipeline and UI |
| 15 Company package | 13 | Packages the hardened system |
| 16 Handover | All | Final check |

## 11. Live website: how it works and updates

| Part | What it is | Before the full API (Phases 1 to 12) | After Phase 13 |
|---|---|---|---|
| Live dashboard | Static site on GitHub Pages: progress (done / not done per step), scores over versions, architecture, changelog, example cited answers on public documents | Built from results/ files that Mac, Colab or Kaggle runs exported and committed | Same, plus the final report |
| Live demo | Gradio app on a ZeroGPU Space with public sample documents | Calls service.py directly inside the Space. Gradio also exposes a free public API for the demo functions | Same features as the full platform, in a Gradio app |
| Full API | FastAPI on the Mac (and later on company servers) | Grows every phase under /v1 (experimental) | Login, rate limits, frozen /v1, MCP |

Update flow on every push:

```
git push → CI on GitHub Actions (lint, types, tests, score check, security scan)
             │ only if green and on main
             ├─→ pages.yml: build site from results/ → GitHub Pages (live in minutes)
             └─→ demo.yml: upload demo/ and src/mrag/ → ZeroGPU Space (rebuilds itself)
weekly: health.yml checks both URLs and opens a GitHub issue if one is down
```

## 12. Phase plan

### Phase 0: Foundations on the Mac

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 0.1 Project setup | Create multiagent-ai-lab in /Volumes/MacbookAPFS/Project on the SSD. The existing Project/uv.toml keeps the uv cache on the SSD. Set up uv with Python 3.12 and the folders src/mrag, configs, data, results, tests, notebooks, demo and docs. Add a .gitignore so private data, public datasets, models, MLflow and Qdrant files never go to GitHub. Add .env.example for paths, ports and HF_HOME (/Volumes/MacbookAPFS/Project/multiagent-ai-lab-local/hf-cache, D31). Write config.py to load all settings, including the profile (Mac, GPU, demo, CI or company server). Set up the database layer with SQLAlchemy (SQLite now). Add LICENSE (after Q1), a short README and CHANGELOG.md. Add a local rules file, kept out of Git (D29): the working rules in short form (under 200 lines) and the instruction to read docs/WORK_PLAN.md and docs/HANDOVER.md before any work. Create the free GitHub organization mdu-ai-lab. Create the public GitHub repo inside the organization and push the first commit. | A clean, repeatable base. The profile switch lets the same code run everywhere. | uv run python -m mrag.config prints the settings. The repo is on GitHub with no data files. The local rules file is loaded at the start of each session. The uv check command (rule C13) prints the same numbers as the expected output for every Python file of this step. | Done |
| 0.2 Search database | Write compose.yaml with Qdrant, a fixed version and its data folder on the SSD. Start Docker only after the SSD is connected. | Qdrant stores all search data and must survive restarts. | Health check returns OK. Data is still there after a restart. | Done |
| 0.3 Mac model server | Install llama.cpp with Metal support and llama-swap. Download from Hugging Face, with fixed versions, to the SSD: Qwen3.5-9B (main), Qwen3.5-2B (helper), Qwen3-VL-Embedding-2B and Qwen3-VL-Reranker-2B. Write the llama-swap config: how each model starts and when it unloads after idle time. | One local address serves all models. Only models in use take RAM. | 5 test calls succeed: text chat, chat with an image, embedding, reranking and JSON output. | Done |
| 0.4 Measure the Mac | A script loads the models alone and together. It records peak RAM, words per second and time to first word. It saves them to results/p0_resources.csv. Then we choose context size and quantisation. | 16 GB RAM is the Mac limit. We decide with numbers. | Peak RAM < 13 GB with main + embedding + reranker loaded. Settings saved in config. | Done |
| 0.5 Model client | Write llm_client.py, one wrapper for all model calls. It supports an OpenAI-style server (llama.cpp on the Mac, vLLM on GPU) and a Transformers backend for the demo. The profile decides which one is used. | Moving between Mac, Colab, Kaggle, demo and company server needs no code change. | The same test call works through the wrapper with the Mac profile. | Done |
| 0.6 Backup and sync | Install rclone and connect it to Google Drive. Use My Drive/Project/MDU Offline Project/ with multiagent-ai-lab-backup/ (history/, logs/, snapshots/ and inbox/). Add make backup (whole project on the SSD to Drive: exact copy of each folder, changed and deleted files kept in dated history/ folders, nothing deleted), make pull-inbox (copies only new files from inbox to the SSD) and make restore-test. Write the rules of section 6.4 into docs. Decide Q2. | Protects work that is not in Git. Allows work to continue from Colab without conflicts. | Backup runs. A file restored into a temp folder matches the original. Drive usage recorded. | Done |
| 0.7 Plan in the repo | Put this file into docs/WORK_PLAN.md. Update its Current State and step status at the end of every step. | Every new chat and every group member reads the same, current plan. | docs/WORK_PLAN.md is on GitHub and shows Phase 0 progress. | Done |

### Phase 1: MLOps, API and live delivery base

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 1.1 GitHub workflow | Install the gh command-line tool with Homebrew. Protect the main branch with the ruleset protect-main (D39): pull request required with 0 approvals, no bypass, no deletion and no force push. Merge commits only. Use one branch per phase, named phase-1, phase-2 and so on (plus remote/YYYY-MM-DD branches for Colab work). Commit and push to the phase branch after every step. The first pull request is tagged v0.0.1. The phase branch stays and is merged to main again at phase end with its tag (v0.1.0, v0.2.0 and so on). Keep CHANGELOG.md updated every step. Members work through pull requests on branches. The ruleset applies to everyone. | The group can follow every change. Any version can be restored. | First pull request merged with tag v0.0.1. A direct push to main is refused. | Done |
| 1.2 MLflow | Run the MLflow server natively on the Mac through uv (D40), started with make mlflow on 127.0.0.1:5001, with its data in mlflow/ on the SSD. Each route gets its own experiment when it logs its first run. Every run logs the git commit, config, model versions, dataset versions, metrics and result files. llm_client.py records every model call as a trace with its time and tokens. LangGraph steps are traced from 7.2. Each request trace also records its totals: tokens in and out, model calls, tool calls, time and the fallback used. export_results.py writes result summaries as JSON into results/ for the dashboard. | One place for all experiments and agent traces, at no cost. | A test run shows all fields. A trace shows each model call with time and tokens and the request totals. The export creates JSON files. | Done |
| 1.3 Versioning rules | Prompts live as text files in configs/prompts/ and go in the MLflow prompt registry through prompts.py (D41). Each full pipeline setup is logged as a version: a pipeline version ID on every run and trace. Datasets are pinned by Hugging Face revision and file hash (code in 2.1). Models are pinned in models.yaml with their source, revision and file SHA-256, checked by a Mac test. Qdrant is pinned by image digest. Own Docker images are tagged with the release version (15.1). | Any result can be traced to the exact code, prompt, model and data. Companies need this audit trail. | Pick one old result and trace it to its exact versions. | Done |
| 1.4 CI pipeline | GitHub Actions on every push and pull request, using standard runners only: ruff (style), mypy (types), pytest unit tests, an integration test with a tiny model (Qwen3.5-0.8B on CPU through llama.cpp), pip-audit (package security), GitHub's secret scanning with push protection and an evaluation gate that fails if committed scores drop below their limits. Dependabot proposes security updates. No artifacts are stored. The ruleset protect-main requires the CI checks to pass and the branch to be up to date with main (D42). | Every update is checked automatically, at no cost. | CI is green. A deliberately broken commit fails CI. | Done |
| 1.5 Free GPU profile | Notebook templates for Kaggle free (main) and Colab free (backup), every cell labelled: clone the repo at a given commit, install with uv, start the model server with the GPU profile model (vLLM and llama.cpp b11960 compared on Kaggle, D44), run a job, save results with unique run IDs to Drive inbox (Colab) or the notebook output (Kaggle). The smoke test needs no token because the repo and the models are public. A token that is ever needed comes from Kaggle Secrets or Colab Secrets. make pull-inbox imports the result bundles into the Mac's MLflow (ops/import_runs.py). Jobs save checkpoints so a disconnect loses no work. Test Qwen3.5-9B in 16-bit and Qwen3.8-27B in 4-bit on Kaggle 2 x T4 and Qwen3.5-9B in 8-bit on a Colab T4. Public data only. | Heavy work gets real GPU power for free, without touching private data. | The smoke test runs on Kaggle and on Colab. The chosen GPU server and models and the GPU hours per job are recorded. The runs appear in the Mac's MLflow. | Done |
| 1.6 API-first skeleton | service.py holds the core functions. api.py (FastAPI) wraps them under /v1 with health, version, models and chat endpoints, marked experimental. API docs are generated automatically. The chat endpoint calls harness.run() (D43), which starts small: a system prompt from configs/prompts/, the chat history within a token budget per profile, a cap on answer tokens, a time limit and streamed answer events. The models endpoint reads the active profile's models from configs/models.yaml with llm_client.load_models(), which only reads the file and creates no model client. How tokens are counted for the budget is chosen and tested here. CI tests the endpoints. | Every later feature plugs into one contract. The UI, demo, tests and MCP use the same functions. The harness grows behind the same call, so the API, the chat page and the demo never change it again. | The API runs locally. All endpoint tests pass in CI. A chat answer streams through harness.run(). A unit test shows that the history never goes over the budget in any profile. An import test in CI shows that service.py, api.py and the route agents never create a model client (llm_client.get_client) or import the search or a tool directly and that no harness module imports them. | Done |
| 1.7 Live dashboard (CD) | site_build.py builds a static website from the repo and results/: progress table (done / not done per step from this file), latest scores per route with trend over versions, architecture diagram, changelog and example answers on public documents. pages.yml publishes it to GitHub Pages after CI passes on main. Re-check GitHub limits first. | Anyone in the group sees live progress for free. | The site URL works. A pushed change appears on it within minutes. Site size stays far below 1 GB. | Done |
| 1.8 Live demo (CD) | After Q3 is confirmed, create a Gradio Space on ZeroGPU with public sample documents. It starts as a simple chat with the main model through Transformers and calls service.py directly, so the demo runs the same harness.run() as the API with the demo profile of configs/harness.yaml. demo.yml uploads demo/, src/mrag/ and the configs the code reads to the Space after CI passes on main (D47). A note tells visitors about the daily GPU quota. Re-check Hugging Face limits first. | A working live demo during the whole project, at no cost. | The Space URL works. A pushed change appears after the Space rebuilds. | Done |
| 1.9 Health checks | health.yml runs weekly on GitHub Actions. It checks that the dashboard and demo URLs respond and that links work. A failure opens a GitHub issue. | You learn about a broken live site without checking by hand. | A deliberately wrong URL creates an issue. | Done |
| 1.10 Chat web page | Rebuild the chat page preview (multiagent-ai-lab-local/chat-preview) as platform code, as D37 says. ui.py serves the pages with Jinja2 from src/mrag/templates and src/mrag/static: chat list, saved chats, streamed answers from the main model through the /v1 chat endpoint of 1.6, Markdown answers shown safely, settings, English and Swedish, dark, light and system themes. auth.py adds sign-up, login, sessions and the roles member and admin, with passwords hashed as the OWASP Password Storage Cheat Sheet recommends and a check against forged requests from other sites. admin.py and an admin panel manage users. All tables are SQLAlchemy models with an Alembic migration. These chat tables are the only store of chat history (D43). harness/memory.py reads each chat's turns from them and saves the new turn. The upload button and the file drop of the preview show a short notice until 3.1, when files are read. Details, guest mode and the other features kept from the preview are in D49. | The group uses one chat page from Phase 1 on. Every later feature appears in it. Saved chats per user from the start avoid rework later. | pytest tests for pages, sign-up, login, roles, chat and admin pass in CI. A streamed answer from the main model appears in the browser. A member cannot open another user's chat or the admin panel. | Done |

### Phase 2: Evaluation base

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 2.1 Datasets | eval_data.py downloads LongDocURL, QASPER, TAT-DQA, CORD, GovReport, PeerSum, 2WikiMultihopQA, MuSiQue and a public speech set, each with a fixed version. I read each licence and write a short data card: source, licence, size and use. If a licence blocks use (Q4), I propose a replacement and ask you. | Legal use. Anyone can repeat the results. | All datasets on the SSD. Every data card complete. | Done |
| 2.2 Test sets | For each route, build a JSONL test set: question, correct answer, correct evidence (page or paragraph) and route label. Split by document so one document is never in both dev and test (20% dev, fixed seed). The multi-hop sets are the one exception: an article may be in dev and in test only when it is a distractor in test. It may support a dev question. No article that supports a test question appears anywhere in dev (rule below). Decide Q6. Two more test sets: fresh questions over public documents published after the release of the main model and questions over the group's own documents with their answers and pages, kept in data/private/, built when the documents are available (Q13). Who writes the fresh questions is decided here. Questions drafted during development count as synthetic data (R10). The official dev and test sets are kept where they share no document. The others are split by document with a hash of a fixed key: about 20% dev. The two multi-hop sets are split by groups of questions that share a supporting Wikipedia article. The groups fill dev to at most 20% in a fixed hash order. A dev question that contains, in any role, an article that answers a test question is left out, so no test answer article is ever seen in dev. A MKQA question that is also in ScandiQA takes the side of its ScandiQA article and questions with the same text stay on one side. TAT-DQA keeps its official test set and leaves out dev pages from reports that are also in test. A PeerSum val paper is left out when it has the title of a test paper, when the shared distinct five-word runs of its abstract and a test abstract reach a tenth of the smaller run count or when it is on the list of copies found by reading, because a paper sent again to a later conference gets a new id and often a new title or a revised abstract. Examples shown to a model come only from the dev set of the same dataset. The regression set, up to 400 questions per dataset, is a fixed sample of dev for checks after each change. Test is used only for final scores. The official dev splits of the three speech sets are added to the dataset list. | Dev is for tuning. Test is only for final scores, so scores stay honest. A model can know public test sets from its training. The fresh set measures performance on questions over documents published after the main model's release. The group's own documents show how the platform does on its real work. | A manifest lists counts and file hashes of every test set, including the fresh set. The set of own documents gets its entry when the documents are available (Q13). | Done |
| 2.3 Evaluation script | eval_metrics.py holds all metrics. Retrieval: Hit@5/10, MRR, nDCG@10. Answers: F1, exact match. Grounding: citation precision, FSCR, unsupported-claim rate. Summaries: coverage. Extraction: JSON validity, field accuracy with Wilson CI. Calculations: numeric match. Refusal: precision, recall, F1. Plus speed, RAM and cost per answer (tokens and model calls). eval_run.py runs a route on a test set and logs everything to MLflow. The model gets only the question and its document, image or audio, never the dataset file that holds the answers. Every question's answer and score are saved, so a change shows which questions got better or worse. Each wrong answer gets an error label: wrong search, wrong answer from correct evidence, made-up claim, answer instead of refusal or wrong refusal. Two setups are compared on the same questions with a paired bootstrap of their difference. Where a dataset has an official scorer, our metric is checked against it on the same answers. | Every later phase is judged by the same script. A paired comparison finds a real difference with fewer questions. The official scorers prove that the metrics are computed correctly. | Scoring the same saved answers twice gives identical numbers. How many answers change when the same questions are asked twice is measured and reported. Where a dataset has an official scorer, it gives the same numbers as ours. | Done |
| 2.4 Baselines | Run the main model with no documents (the route no_documents in eval_run.py: only the question and a short-answer prompt with the refusal text NO ANSWER) on the sets with a short text answer: MKQA, 2WikiMultihopQA, MuSiQue, QASPER, ScandiQA, LongDocURL, TAT-DQA and the fresh set. The Mac runs the regression sets of the 7 public datasets and the fresh test set, which stays on the Mac. The GPU profile runs the test sets of 2WikiMultihopQA, MuSiQue, QASPER, LongDocURL and TAT-DQA on Kaggle (Colab as backup). The MKQA and ScandiQA test sets have share-alike licences and stay on the Mac. Their baselines on the test sets are not run. Left out: Belebele, SweFAQ, CORD, the three speech sets, GovReport and PeerSum. The runner has no scorer yet for choices, answer selection, receipts or speech and a summary needs its document. Models: Qwen3.5-9B on the Mac and the GPU profile model on Kaggle. | Shows how much the platform adds in each profile. | Baseline tables saved in MLflow and shown on the dashboard. | Done |
| 2.5 Judge | judge.py uses a fixed scoring guide (correctness and faithfulness, 0–10). The judge is from another family than the generator: the largest Gemma 4 model that fits the free GPU for main results and Gemma 4 12B for quick Mac checks. You hand-check 20 judged answers using a sheet I prepare. Three reliability tests: the same answer judged twice, the same answer judged with its sources in another order and a longer answer with the same content. | A judge can be biased. We measure how far we can trust it. A judge can give another score to the same answer, depend on the order of its input or prefer longer answers. | Agreement number reported. The results of the three reliability tests are reported. Scoring guide frozen and versioned. | Done |

### Phase 3: Ingestion

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 3.1 Upload and background jobs | jobs.py and worker.py. An upload saves the file and creates a job (queued). The worker takes jobs one by one and updates the status: parsing, indexing, done or failed with the reason. A crashed job starts again. | Big files take minutes. The chat must never freeze. | Kill the worker mid-job. After restart the job finishes. | Not done |
| 3.2 Parse every file type | parse.py uses Docling to turn PDF, Word, PowerPoint, Excel, CSV, HTML, Markdown, text and images into one common format: text blocks, headings, tables, figures, lists and page numbers. Unsupported types get a clear message. | Every later step reads one format only. | A sample file of each type parses correctly. | Not done |
| 3.3 OCR test | Run scanned pages (CORD receipts and scanned test pages) through each OCR option, including a document vision model. Measure character error rate and time per page. | OCR mistakes flow into every answer. Tool choice changes results [Journal, Sec 4.1, p. 9]. | Best engine chosen by numbers and set in config. | Not done |
| 3.4 Rich records | Save each part with file ID, version, page, heading path (for example "3 Methods > 3.2 Data"), position box, type and text. Render page images at a fixed resolution. | Needed for page citations, highlights and structure-aware search [Chakravorty, Sec 7.3.1, p. 22]. | Heading path on ≥ 95% of text parts. Every part has a page and a box. | Not done |
| 3.5 Versions and duplicates | versioning.py makes a sha256 fingerprint of each file. Same fingerprint: skip. Same name with a new fingerprint: new version. Old chunks are hidden from search but kept. Delete removes everything from that file. | No duplicates. Search always uses the latest version. | Tests for duplicate, new version and delete pass. | Not done |

### Phase 4: Charts and figures

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 4.1 Describe visuals | figures.py sends each chart, figure and table image to the vision model (Qwen3.5-9B on the Mac, the GPU profile model on Colab or Kaggle). The model writes title, axes, values and trend (tables as Markdown). The description is saved as its own part, linked to its page and box and marked "model-generated". | Search can't read pixels. This improved results in almost every test in Chakravorty's thesis [Chakravorty, Sec 8.6, p. 45]. | Every figure has a description linked to its page. | Not done |
| 4.2 Parser comparison | Pick 20 hard pages: complex tables, two columns, scans and charts. Compare Docling standard, Docling's vision pipeline and PaddleOCR-VL on text accuracy, table structure, time and RAM. | Choose the parser by evidence. | Results table done. Winner set in config. | Not done |
| 4.3 Prove it helps | Run figure and table questions from LongDocURL dev with and without the descriptions, in both profiles. | Confirms the gain with our own models. | Evidence found ≥ 5 points more often. Otherwise we rethink. | Not done |

### Phase 5: Retrieval

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 5.1 Chunking | chunking.py splits by section, with the size chosen by test (starting near 500 tokens). Each chunk starts with its heading path. Tables and figure descriptions stay as single chunks. Each chunk knows its parent section and neighbours. | Chunks keep meaning and context [Chakravorty, Sec 7.4.3, p. 24]. | No table is split. Every chunk has a heading path and a page. | Not done |
| 5.2 Indexing | embed.py and index.py create meaning vectors for chunks and page images, BM25 word vectors and a keyword index for codes and IDs. All go into Qdrant with collection, file, version, page, type and heading. Vectors are cached by chunk fingerprint. The same code also works with Qdrant's in-process mode, which Kaggle, Colab and the demo use. On GPU we also test a larger embedding model if one is published. Embedding licence confirmed. | Different search types catch different questions. The cache avoids repeated work. | All test files indexed. Re-indexing unchanged files creates 0 new vectors. | Not done |
| 5.3 Hybrid search | harness/retrieval.py (D43) runs meaning, BM25, keyword and page-image search (20 results each) at question time and merges them with RRF. The code always adds filters: the user's allowed collections, latest version and chosen files. Indexing at upload stays in embed.py and index.py. | Hybrid search is the current standard. Filters enforce access control. | The filter test returns only allowed chunks. | Not done |
| 5.4 Reranking | harness/rerank.py re-scores the top results with Qwen3-VL-Reranker, then adds a small structure score: heading match, same section, neighbours [Chakravorty, App. A, p. 57]. Keep the best 6–8. Add neighbours if space allows. Reranker licence confirmed. | Structural reranking gave the biggest gain in Chakravorty's thesis. | Better than no reranking on dev. | Not done |
| 5.5 Ablation tests | Add one part at a time on dev: dense only → + BM25 → RRF vs interleaving → + reranker → + structure score → + page images. Neural sparse is tested as an option. Each part is switched on and off in configs/harness.yaml. Final scores on test. Every step is logged in MLflow. | Keep only what really helps. | Best setup beats dense-only on nDCG@10 with CI above 0. Search p50 ≤ 2 s on the Mac. | Not done |

### Phase 6: Grounded answers

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 6.1 Cited answers | qa.py gives the model numbered sources [S1], [S2] with file and page. Rules: answer only from the sources, cite every claim, say "not found" when missing. harness/context.py (D43) builds the prompt within a token budget per profile set in configs/harness.yaml. The fixed system prompt comes first, so the model server can reuse its prompt cache. Whether llama.cpp b11960 does this is checked here. It keeps the best-ranked sources whole and drops the lowest-ranked first, never cutting a source in the middle. Answers stream word by word. The prompt is stored in the MLflow prompt registry. | The base of trustworthy answers. | Every test answer carries citations. A unit test shows that no prompt goes over the budget in any profile. Time to first token with and without the fixed prompt start is in MLflow. | Not done |
| 6.2 Small-file mode | harness/retrieval.py decides per profile: if a whole file fits the context size, give it all to the model instead of searching. Compare both ways on the test sets. The GPU profile allows larger files. | Full-context strategies covered far more in Wahab's thesis [Wahab, Sec 8.3, p. 44]. | Size rule per profile chosen by test numbers. | Not done |
| 6.3 Citation and claim check | harness/verify.py (D43). First, every [S#] must be a real source. Second, the answer is split into sentences and the model checks each one against its cited source. Unsupported sentences are removed or marked "unverified". The answer streams first. This step decides by test whether the check result follows as a revision event or whether answers wait for the check. | The strongest guard against made-up content. | 100% valid citations. Unsupported claims ≤ 10%. | Not done |
| 6.4 Refusal | harness/verify.py: if the best search score is below a threshold or the reviewer says the evidence is not enough, the answer is "I could not find this in your files", with the closest sources shown. The threshold is tuned on QASPER dev. | Saying "not found" is better than guessing [Wahab, Ch. 7, p. 35]. | Refusal F1 ≥ 0.70 on test. | Not done |
| 6.5 Highlight data | Each citation carries its page number and box coordinates for the UI. | The user can check evidence in seconds. | Every citation maps to a box. | Not done |

### Phase 7: Agents and memory

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 7.1 Router | harness/router.py decides in 3 stages. Rules first (for example "extract" with a file goes to extraction, web toggle on goes to web). Then the helper model sorts the rest into JSON: route, files, needs web. If confidence is low, the main model decides or the system asks you (a LangGraph interrupt pauses the request until you answer). | Each request reaches the right agent. The helper keeps it fast. | ≥ 90% correct. Helper kept only if within 2 points of the main model. | Not done |
| 7.2 Agent graph | harness/loop.py builds the LangGraph graph with chat, document Q&A and compare nodes from the route table that service.py gives it. The harness never imports a route agent. Model output streams through LangGraph's custom stream mode. Compare searches each document separately, then answers side by side. All nodes share state: messages, chosen files, sources and limits. | One agent graph controls everything. New routes plug in easily. | Each node answers its test questions. | Not done |
| 7.3 Hard-question loop | harness/planner.py runs only for hard or multi-part questions. Planner lists what is missing → Navigator runs focused searches → Reviewer scores the evidence. Stop at ≥ 7/10 or after 3 rounds. | Finds missing evidence. Used only when needed, because it can lower faithfulness and double time [Chakravorty, Abstract, p. iii; Sec 8.7, p. 47]. | Judge score up. Faithfulness drop ≤ 2 points. Otherwise it stays off. | Not done |
| 7.4 Limits and fallbacks | Per request, set in configs/harness.yaml and enforced by harness/limits.py: max 8 tool calls, 3 rounds, 120 s and a token cap. Backup path: agent loop → single answer → refusal. Vision fails → text only. Calculation fails → show the table. Every fallback is logged in the trace. | The system never hangs or loops. | 0 runaway loops in 200 runs. Every fallback tested. | Not done |
| 7.5 Chat memory | harness/memory.py reads each chat from the chat tables of 1.10, the only store of chat history. The LangGraph checkpointer keeps only the state of a running request, saved under its request ID. The helper model rewrites follow-ups ("what about 2023?") into full questions. Long chats get a running summary. Each chat remembers its files. | Natural multi-turn conversation. | Follow-up questions in test chats answered correctly. | Not done |
| 7.6 Tool access and basic safety | harness/tools.py holds the tool list. Each tool is registered once with its name, a short description, its input schema, a timeout, a size limit for its result and the routes allowed to use it (configs/harness.yaml). A call to a tool outside the route's list is refused. Tools that reach outside the Mac (web search) are chosen from the user's question before any file or web text enters the prompt, so text inside files or web pages can never choose a tool. After that the model can only use read-only search in the user's own collections and the code sandbox. harness/guards.py wraps file and web text as data and the model is told never to follow instructions inside them. A failing tool returns a short error message to the agent instead of stopping the request. llm_client.py gets tool-call support. A Mac test on the Berkeley Function Calling Leaderboard set (licence checked in this step), with thinking off and on, measures valid calls, right tool and time per call. Native tool calls are used only if the lower end of the 95% Wilson interval reaches 90% valid calls and 85% right tool. Otherwise the routes keep JSON schema output. | Tools arrive in Phases 8 and 11. Their safety rules must exist before them, not only in Phase 12 (OWASP Top 10 for LLM Applications 2025: prompt injection and excessive agency). One tool list keeps the tools few, clear and checked in one place. Size limits keep tool results inside the 8192-token context. Tool calls of the 4-bit main model on llama.cpp are not tested yet. | A route cannot call a tool outside its list. A test file that says "search the web" causes 0 web calls. Tool-call test results with time per call are in MLflow. For each route, accuracy, tokens, model calls and p50 time per answer are logged with and without the agent steps. | Not done |
| 7.7 Harness check | The import test from 1.6 runs again with all route agents: they import only the harness, no harness module imports a route agent, service.py or api.py and import mrag.harness works on its own. Then each optional part of the harness (small-file mode, reranker, structure score, planner loop, follow-up rewriting, long-chat summary and claim check) is switched off one at a time in configs/harness.yaml on the dev sets of each route. | The harness can change results more than the model. Heavier harnesses can cost more without better answers. Each part must show what it adds. | The import test passes in CI. For every part, quality, p50 time, tokens and model calls per answer with and without it are in MLflow. A part that does not help is switched off and the reason is recorded. | Not done |

### Phase 8: Web search

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 8.1 Opt-in search | web.py. The web toggle is off by default. Only the rewritten question goes to the search engine, never file text. Uses smolagents WebSearchTool for the top 5 results, registered in harness/tools.py (7.6) for the web route only. We confirm it works without an API key or payment. Rate limits get a retry and a clear message. | Online information, free, while files stay private. | Toggle off → 0 web calls. No key or payment needed. | Not done |
| 8.2 Read pages | Fetch the top pages. Docling turns HTML into clean text and keeps URL, title and date. The text is searched only for that question and is not saved into your collections. It reaches the prompt as a web source of harness/retrieval.py. | Answers come from real page text, not short snippets. | Clean text with source for the test pages. | Not done |
| 8.3 Web citations | Web answers use [W1] with the URL and the same claim check in harness/verify.py. Mixed file + web answers keep the 2 source types apart. | Same trust level as file answers. | Every web citation points to a fetched URL. | Not done |
| 8.4 Leak test | During tests with private files open, log every outgoing request and scan it for file text. | Proves the privacy rule holds. | 0 matches. | Not done |

### Phase 9: Summaries

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 9.1 Long documents | At upload, sections.py summarises each section once with citations through llm_client.py and stores the summaries for reuse. At question time, summary.py reads the stored summaries and combines them into one final summary. Length options: short, medium or detailed. | Covers the whole document, unlike top-k search [Wahab, Sec 8.3, p. 44]. | Every main section appears in the summary. | Not done |
| 9.2 Reviews | pandas computes the statistics: count, average rating, rating spread, trend over time and common topics. Reviews are sampled across all ratings. The model writes the summary from the statistics block plus samples and cites review IDs. Numbers are copied from pandas, never invented. | Wahab's statistics strategy had top accuracy. LLMs count badly. | 100% of numbers match pandas. | Not done |
| 9.3 Test | Compare against a top-k RAG summary on GovReport and PeerSum: coverage, FSCR, citation precision and time, in both profiles. Key points for PeerSum are written by hand on a small set, unless you approve another method (Q5). | Proves the summary route is better. | Higher coverage (non-overlapping CI). FSCR ≥ 0.80. | Not done |

### Phase 9A: Knowledge graph, ontology and GraphRAG

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 9A.1 Ontology | ontology.py and configs/ontology/. Write the entity and relation types in LinkML (YAML): a general base (person, organization, place, date, concept, document section) plus the first domain ontology (Q9). Generate the Pydantic models and an OWL file from it. Version it in Git. LinkML licence checked. | One fixed, shared definition of what the graph may contain. The OWL file lets other tools read it. | Pydantic models and OWL file generate without errors. Changing the YAML and regenerating updates both. | Not done |
| 9A.2 Graph extraction | kg.py. A background job (per collection, optional) asks the main model to extract entities and relations from each chunk. Output is forced into the ontology's JSON schema. Every entity and relation keeps its source chunk, file and page. Same entities are merged by name and alias. Public corpora are built on Kaggle. | The graph is built from your files and every graph fact can be traced back to a page. | Every graph fact has a source page. Extraction precision measured on a hand-checked sample of 50 facts. Time and model calls recorded. | Not done |
| 9A.3 Engine choice | Compare LightRAG (MIT, actively maintained, uses our model server and embeddings) against our own ontology-guided graph (NetworkX with community detection). Graph data stays on the SSD. | Choose by evidence, not by name. | Comparison table on 2WikiMultihopQA dev. Winner set in config. | Not done |
| 9A.4 Graph route | graphrag.py. A new route in the router. Local questions use an entity's neighbourhood. Whole-corpus questions use community summaries. Answers cite the source pages behind each graph fact and go through the same claim check and refusal. The graph facts reach the prompt as a graph source of harness/retrieval.py, which reads them from kg.py with the same collection filter. | Questions about relationships and themes across many documents. | Router sends graph questions to this route. Every answer cites pages. Filter test passes. | Not done |
| 9A.5 Test | Compare hybrid RAG (Phases 5 and 6), GraphRAG and both together on 2WikiMultihopQA and MuSiQue: answer accuracy, citation precision, unsupported claims, time and model calls per document. | Proves when the graph helps and what it costs. | Results table logged in MLflow. Graph route kept only where it beats hybrid RAG. | Not done |

### Phase 9B: Notebooks and study tools

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 9B.1 Notebooks | notebook.py. A notebook is a named workspace: chosen sources, its chats and saved notes. Any answer can be saved as a note with its citations. Notebooks use the existing collection access rules. Saved notes reach the prompt as a note source of harness/retrieval.py. | Lets the group work on one topic over weeks with sources, chats and notes kept together. | Create a notebook, add sources, chat, save a note, reopen it with everything kept. | Not done |
| 9B.2 Study outputs | study.py. From a notebook's sources: briefing document, study guide with glossary, FAQ, timeline, flashcards and quiz. Built on the summary route (Phase 9) and the graph (9A). Every item cites its source. | Turns documents into learning and briefing material. | All 6 output types generate. 100% valid citations. Quiz answers checked against their sources. | Not done |
| 9B.3 Mind map | Build a mind map from the section structure and the knowledge graph. Saved as data for the UI (13.2). A simple view goes into the demo. | Shows how topics connect. | Mind map generates for a test notebook. Every node links to a source page. | Not done |
| 9B.4 Test | Run claim check and citation check on all study outputs for 5 public documents. You hand-check 20 flashcards and quiz questions. | Learning material must not contain made-up facts. | Unsupported claims ≤ 10%. Hand-check result recorded. | Not done |

### Phase 10: Extraction

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 10.1 Schemas | Each schema is a Pydantic model in configs/schemas, versioned in Git. We start with a CORD receipt (items, prices, totals). The group can add their own later. | A fixed contract for the output. | The CORD schema accepts CORD's correct answers. | Not done |
| 10.2 Extractor | extract.py sends the text (plus the page image if scanned) with the schema. The model server forces the output to match the schema. 2–3 examples from CORD dev are included. | Few-shot beat small-data fine-tuning [Billah, Abstract, p. i]. JSON templates worked in the journal [Journal, Sec 5.2, p. 21]. | 100% valid JSON. | Not done |
| 10.3 Verifier and Refiner | The Verifier checks types, required fields, that totals add up and that values appear in the source. The Refiner gets the error list and retries (max 2). Still failing → the request pauses (a LangGraph interrupt in harness/loop.py) and the UI asks you to review. | Self-correction loop [Journal, Sec 3.3, p. 7; Sec 4.2, p. 11]. | Field accuracy ≥ few-shot baseline, with Wilson CI. | Not done |
| 10.4 Export and batch | Export to JSON, CSV or Excel. Extract from many files in one batch job. | Practical use for the group. | Files open correctly. A batch of 100 completes. | Not done |

### Phase 11: Calculations

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 11.1 Find tables | calc.py finds the tables relevant to the question and loads them into pandas, cleaning numbers, percentages and currency. | Calculations need clean data. | Test tables load with correct types. | Not done |
| 11.2 Sandbox code | The smolagents CodeAgent writes pandas code. It is registered in harness/tools.py (7.6) for the calculation route only. Its model calls go through llm_client.py so the limits and traces of D43 apply. How smolagents connects to llm_client.py is checked when this step starts. It runs in a Docker container with no network, read-only data, limited CPU and RAM, a 30 s timeout and only allowed libraries. | Code gives exact math. The sandbox keeps the machine safe. | Escape tests blocked: network, file writing, endless loop and huge memory. | Not done |
| 11.3 Plots | matplotlib saves a PNG that appears in the chat, with the code and the source table cited. | Answers like "plot revenue by year". | Plot appears for plot questions. | Not done |
| 11.4 Math test | Compare against the model answering alone on TAT-DQA math questions. | Proves the code agent helps. | ≥ 10 points better. | Not done |

### Phase 12: Security

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 12.1 Rule defences | harness/guards.py from 7.6 gets a full rule test suite on every route: hidden instructions in files and web pages, tool calls outside a route's list and tool calls from document text. Gaps found are fixed. The UI shows text safely, with no HTML or scripts. | Documents and web pages can hide attack instructions. | Rule test suite passes. | Not done |
| 12.2 Injection classifier | Pick a small open classifier on Hugging Face (licence checked). Scan chunks at upload and web pages at fetch. Flagged parts are marked or excluded. The classifier is an engine outside the harness (injection.py), like pii.py: the upload worker calls it for chunks and harness/guards.py calls it for web pages. Test on a public injection set and normal documents. | An extra layer on top of the rules. | Kept only if attack success drops and false alarms ≤ 2%. | Not done |
| 12.3 Personal data | pii.py uses Presidio to find names, emails, phone numbers and ID numbers. They are masked in traces, logs, MLflow and exports. harness/guards.py calls pii.py before request data reaches a trace. Users with access still see the original answers. | Logs must not leak personal data. | 0 personal data in sampled traces. | Not done |
| 12.4 Access and limits | Collections in the database (users and login exist since 1.10). Each user sees only their collections, enforced by the filter in harness/retrieval.py. Limits: 50 MB per file, 1,000 pages, file type checked by content, question length and requests per minute. | Members' files stay separate. Abuse is blocked. | 0 leaks in a cross-user test. All limits tested. | Not done |

### Phase 13: API hardening, UI and MCP

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 13.1 API hardening | The API built since Phase 1 gets hardened login (the auth.py of 1.10 plus tokens for other apps), rate limits, clear error messages and a frozen /v1 contract (no longer experimental). | Safe for many users and for other apps to build on. | All API tests pass, including login and limit tests. | Not done |
| 13.2 Full web UI | Finish the chat web page of 1.10 (ui.py). Left: chat list. Centre: streaming chat, drag-drop files, web toggle. Right: sources with page preview and highlighted box. Also an extraction table view, export buttons, upload progress, a notebook view (9B) and a mind map and graph view (9A, 9B). The UI talks only to the API. The demo Space gets the same features in its Gradio app with public documents. | One chat interface for the group with chat list, streaming answers, files and sources. | A full chat works in the browser locally and in the demo. | Not done |
| 13.3 MCP | Offer search, ask and extract as MCP tools with the tool chosen in Q12, protected by login token. They call harness.run() through service.py like the API. | Other AI tools can use the platform. | An MCP client calls the tools successfully. | Not done |
| 13.4 User feedback and monitoring | Thumbs up and down plus an optional comment on every answer, saved to its MLflow trace. A local monitoring view shows latency, errors, fallbacks and low-rated answers from the traces. | Shows where the system fails in real use. | Feedback appears on the right trace. The monitoring view shows the last 7 days. | Not done |
| 13.5 End-to-end test | pytest runs the full flow automatically, also inside CI. | Proves all parts work together. | Upload → ask → streamed cited answer with highlight. | Not done |

### Phase 14: Audio

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 14.1 Model comparison | audio.py tests whisper.cpp and Granite Speech 5.0 (licences checked) on the public speech set and 2 lecture-style recordings: word error rate, speed and RAM, on the Mac and on the free GPU. | Choose by evidence. | Best model per profile chosen. | Not done |
| 14.2 Audio pipeline | Audio becomes a timestamped transcript and then chunks, like text. Citations show the time range. The UI plays from that moment. The model loads only for audio jobs. | Questions about lectures and meetings. | A question about a recording cites the right time range. | Not done |

### Phase 15: Company deployment package

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 15.1 Docker images | Build Docker images for API, worker and UI. release.yml publishes them as public packages to GitHub Container Registry on each version tag. | A company installs exact, versioned images. Public packages are free. | Images build in CI and start correctly. | Not done |
| 15.2 GPU server profile | A compose file for a Linux GPU server: vLLM with the big models plus all platform services. The vLLM path is tested natively on Kaggle with public data, because notebooks can't run Docker. | Same platform on company hardware. | Compose file validated in CI. vLLM path works on Kaggle. | Not done |
| 15.3 Database switch | Switch from SQLite to PostgreSQL by config, including the LangGraph Postgres checkpointer. | Many users at once need a server database. | All tests pass on both databases. | Not done |
| 15.4 Load test | 10 users at the same time on the GPU profile (Kaggle) with public data. Measure speed and errors. | Shows what the system handles beyond one person. | Speed and error numbers reported. | Not done |
| 15.5 Deployment and security guide | How to run it inside a closed company network: no outgoing traffic except opt-in web search, audit log, backups, updates, access setup and a checklist for their security team. Licensing note: Docker Desktop needs a paid plan in large companies, so servers use Docker Engine on Linux. | Companies need this before any pilot. | Guide covers every service and setting. | Not done |

### Phase 16: Handover

| Step | What we will do | Why | Done-when test | Status |
|---|---|---|---|---|
| 16.1 One-command setup | Makefile: make setup installs everything and downloads models. make up starts all services. make down stops them. make eval runs all tests. make backup and make restore-test protect data. | The group starts it without knowing the details. | A fresh install works on the M2. | Not done |
| 16.2 Guides and cards | User guide: upload, ask, extract, read citations, limits. Developer guide: architecture, how to add a route, schema or model, how CI/CD, the dashboard, the demo, MLflow and backups work. System card: models used, intended use, limits, evaluation results. Data card summary. | The group can use and extend it after you and knows its limits. | Every feature and every model covered. | Not done |
| 16.3 Final report | Results per route and profile against baselines, what helped and what didn't, known limits, RAM and speed. Also published on the live dashboard. | Honest proof of quality for the group. | Real numbers for every route. | Not done |
| 16.4 Group test | A group member installs it from the guide alone on their machine. We fix anything unclear. | The real handover test. | They succeed without your help. | Not done |

## 13. Datasets

| Dataset | Route | Licence (as checked so far) | Why |
|---|---|---|---|
| LongDocURL | Q&A, retrieval, visual | Apache 2.0 (Hugging Face card, checked 20 November 2026) | Long multimodal PDFs with evidence pages. Used by Chakravorty |
| QASPER | Q&A, refusal | CC BY 4.0 (Hugging Face card, checked 20 November 2026) | Evidence paragraphs plus unanswerable questions |
| TAT-DQA | Tables, calculations | CC BY 4.0 (README of the authors' GitHub repo, checked 20 November 2026) | Real financial report pages with arithmetic |
| CORD | Extraction, OCR | CC BY 4.0 (Hugging Face card and the authors' GitHub repo, checked 20 November 2026) | Gold JSON per receipt (Indonesian receipts) |
| GovReport | Long-document summary | CC BY 4.0 (Hugging Face card of the authors' lab, launch/gov_report, checked 20 November 2026) | Long reports with expert summaries |
| PeerSum | Review summary | Apache 2.0 (Hugging Face card of the authors, oaimli/PeerSum, checked 20 November 2026). The terms of the OpenReview reviews it is built from are checked in 2.1 | Reviews of scientific papers with a rating per review and a human-written meta-review. Replaces SPACE, whose data has no licence (Q4) |
| MMLongBench-Doc (stretch) | Q&A visual | Apache 2.0 per a 2026 paper (confirm) | Second long-document check |
| 2WikiMultihopQA | GraphRAG | Apache 2.0 (licence file of the authors' GitHub repo, checked 20 November 2026) | Multi-hop questions grounded in entity relations |
| MuSiQue | GraphRAG | CC BY 4.0 (README of the authors' GitHub repo, checked 20 November 2026) | Harder multi-hop questions |
| ScandiQA (Swedish part) | Q&A and refusal (Swedish) | CC BY-SA 4.0 (Hugging Face card, checked 20 November 2026) | Swedish questions with a Wikipedia passage. About 42% of the passages do not hold the answer. The questions and answers were translated by people, the passages by machine |
| Belebele (Swedish part) | Reading comprehension (Swedish) | CC BY-SA 4.0 (README of the authors' GitHub repo, checked 20 November 2026) | Passages and questions translated by people, with 4 choices each |
| MKQA (Swedish part) | Questions without documents, refusal (Swedish) | CC BY-SA 3.0 (README of the authors' GitHub repo, checked 20 November 2026) | 10,000 questions with Swedish answers. 1,427 are marked unanswerable |
| SweFAQ | Retrieval (Swedish) | CC BY 4.0 (Språkbanken, checked 20 November 2026) | Native Swedish questions and answers from the FAQs of Swedish authorities |
| FLEURS (Swedish part) | Audio (Swedish) | CC BY 4.0 (Hugging Face card, checked 20 November 2026) | 759 recordings of 341 read Swedish sentences with their transcripts |
| Public speech set | Audio | LibriSpeech and AMI (2.1) and FLEURS Swedish (2.2), all CC BY 4.0 (Hugging Face cards, checked 20 November 2026) | Word error rate test |
| Public injection set | Security | Chosen and checked in 12.2 | Attack tests |
| Berkeley Function Calling Leaderboard (BFCL) | Tool calls | Apache 2.0 (Hugging Face card, confirm in 7.6) | Public test of whether the model picks the right tool with valid arguments |

## 14. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| A free tier changes (GitHub, Hugging Face, Colab, Kaggle, Google Drive) | Live site, demo or GPU access stops | The full platform always runs on the Mac. Re-check limits in 1.7 and 1.8. Health checks in 1.9 |
| Kaggle's weekly GPU quota is used up when needed | Delays | Colab backup for jobs that fit 16 GB. Jobs are resumable |
| 16 GB RAM pressure on the Mac | Slow or crashes | llama-swap unloading, one large model at a time, measured in 0.4 |
| Fanless M2 throttling during long jobs | Slow ingestion | Resumable jobs, overnight runs, Kaggle for public data |
| SSD unavailable or damaged | Lost local work | Git + full Drive backup + restore test (6.4, D35). Models and datasets can also be re-created from pinned versions |
| Google Drive fills up (2 TB) | Backup and email stop | Monthly usage check |
| Sync conflicts between SSD, Drive and Colab | Lost or duplicated files | Git as source of truth, one-way backup, unique result names, remote branches (6.4) |
| 9B model weaker than large APIs | Lower accuracy | Strong retrieval, constrained output, claim check, refusal. Honest reporting |
| Agent loop hurts faithfulness or speed | Worse answers | Gated loop and ablation (7.3) |
| Local judge bias | Misleading scores | Other-family judge, human check, deterministic metrics first (2.5) |
| Dataset licence or fit | Can't use a dataset | Checked in 2.1, replaced if needed |
| Hidden instructions in documents or web pages | Data leak or misuse | Basic rules from 7.6, before the first tool. Full rule tests in Phase 12. Sandbox. No tools from document text |
| Model or package supply chain | Tampered files | Pinned revisions and hashes, uv.lock, pip-audit, Dependabot |
| Fast-moving tools | Breaking upgrades | Pin everything. Upgrade only through the CI evaluation gate |
| Scope creep | Never finish | Non-goals list, phase gates |
| Graph extraction is slow on the Mac and costs many model calls | Long ingestion | Graph is optional per collection. Large public corpora on Kaggle. Time and calls measured in 9A.5 |
| The main model extracts wrong entities or relations | Wrong graph answers | Ontology-constrained JSON output, source citation for every graph fact, claim check, test in 9A.5 |
| GraphRAG does not beat hybrid RAG | Wasted effort | Kept only where tests show it helps (D17) |
| Docker Desktop licence in companies | Unexpected cost for a company | Docker Engine on Linux servers (15.5) |
| Context lost between chats | Wrong decisions repeated | This file, decision log, end-of-chat checklist |
| Native tool calls are unreliable with the 4-bit main model | Wrong or missing tool calls | Mac test in 7.6. JSON schema output as the fallback |
| Agent steps cost more tokens and time without better answers | Slower answers | Cost per answer in 2.3 and per route in 7.6. Agent loops kept only where they help (7.3) |
| A route agent calls the model, search or a tool around the harness | No limits, checks or traces for that call | Import test in CI from 1.6 (again in 7.7). One entry, harness.run() (D43) |

## 15. Handover procedure

### 15.1 End-of-chat checklist (do this before leaving every chat)

1. Finish the current step completely or roll it back. Never leave a step half done.
2. Update this file: step status, Current State table (section 1), decision log (4.1), open questions (4.2).
2a. Update docs/HANDOVER.md: files changed, test results, problems and fixes, deviations from the plan and the exact next step.
3. Commit and push (git add, git commit -m "...", git push). Merge and tag if a phase ended.
4. Check that CI is green and the dashboard shows the new status.
5. Run make backup, then make restore-test, at the end of the project (Phase 16) or when the owner asks.
6. Download docs/WORK_PLAN.md from GitHub for the next chat.
