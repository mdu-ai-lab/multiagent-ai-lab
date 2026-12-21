# Project commands. Run them from the repo folder, for example: make backup
# The backup copies the whole project on the SSD to Google Drive with rclone.
# Details: docs/10-deployment-and-operations/backup-and-recovery.md

.PHONY: backup restore-test pull-inbox mlflow api worker demo

# Copy the repo folder and multiagent-ai-lab-local to Drive, plus a Qdrant snapshot
# and clean SQLite copies of the app and MLflow databases. Changed or deleted files are kept in a dated history folder
backup:
	uv run python ops/backup.py backup

# Check the copy on Drive against the SSD and restore it into a temporary folder.
# make restore-test FULL=1 also downloads the 33 GB models folder
restore-test:
	uv run python ops/backup.py restore-test $(if $(FULL),--full)

# Copy new files from the Drive inbox (Colab results) to data/inbox. Never overwrites.
# Then add the result bundles in data/inbox to MLflow, each once (needs make mlflow)
pull-inbox:
	uv run python ops/backup.py pull-inbox
	uv run python ops/import_runs.py

# Start the local MLflow server in this terminal (address from MRAG_MLFLOW_TRACKING_URI).
# Stop it with Ctrl+C. Its data stays in the mlflow folder
mlflow:
	uv run python ops/mlflow_server.py

# Start the API on this Mac only (127.0.0.1:8000), documentation at http://127.0.0.1:8000/docs.
# Chat answers need the model server. Stop it with Ctrl+C
api:
	uv run uvicorn mrag.api:app --host 127.0.0.1 --port 8000

# Start the upload worker, which reads uploaded files with Docling one at a time. It needs the
# ingest packages. Stop it with Ctrl+C (it finishes the current file first)
worker:
	uv run --group ingest python -m mrag.worker

# Run the demo's chat page on this Mac (http://127.0.0.1:7860) with llama-swap as the model
# server. Stop it with Ctrl+C
demo:
	MRAG_PROFILE=mac uv run --group demo python demo/app.py
