# The upload worker: a separate process that runs the jobs of jobs.py one at a time, so a large
# file never blocks the chat. Each job gives the stored file of one version to a processing
# function (file reading and later indexing). A job is marked done only when that function
# returned without an error. Start it with: make worker
# While a job runs, a background thread sends heartbeats. At start and every
# STALE_CHECK_EVERY seconds the worker puts the jobs of a stopped worker back in the queue, so a
# job left by a crash also finishes when the worker is started again at once.

import logging
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from mrag import db, jobs, parse, versioning
from mrag.db import DocumentVersion, ParsedVersion, get_sessionmaker

log = logging.getLogger(__name__)

HEARTBEAT_EVERY = 20.0
STALE_CHECK_EVERY = 30.0
IDLE_WAIT = 2.0

# Gets a session, the version and the path of its stored file. Raises ProcessingError with a
# reason code when the file cannot be processed. It must not commit: the worker saves
# its changes together with "done" while the job is still this worker's. Otherwise they are lost
Processor = Callable[[Session, DocumentVersion, Path], None]


class ProcessingError(Exception):
    # The message is a reason code. The chat page shows its text (err_<code> in translations.py)
    pass


def read_file(s: Session, version: DocumentVersion, path: Path) -> None:
    # The processing of the worker: Docling reads the file. The result is saved with "done"
    try:
        parsed = parse.parse_file(path)
    except parse.ParseError as error:
        raise ProcessingError(str(error)) from None
    s.add(
        ParsedVersion(
            version_id=version.id,
            pages=parsed.pages,
            parser=f"docling {_docling_version()}",
            document=parsed.document,
        )
    )


def _docling_version() -> str:
    from importlib.metadata import version

    return version("docling")


@contextmanager
def _heartbeats(claim: jobs.Claim, every: float) -> Iterator[threading.Event]:
    # Sends heartbeats from its own session until the job ends. The event is set when the job
    # is no longer this worker's (deleted with its document or taken by another worker)
    stop = threading.Event()
    lost = threading.Event()

    def beat() -> None:
        with get_sessionmaker()() as s:
            while not stop.wait(every):
                try:
                    if not jobs.heartbeat(s, claim):
                        lost.set()
                        return
                except Exception:
                    # A busy database must not end the job. The next heartbeat tries again
                    log.exception("heartbeat of job %s failed", claim.job_id)
                    s.rollback()

    thread = threading.Thread(target=beat, name=f"heartbeat-{claim.job_id}", daemon=True)
    thread.start()
    try:
        yield lost
    finally:
        stop.set()
        thread.join()


class Worker:
    def __init__(
        self,
        process: Processor,
        *,
        heartbeat_every: float = HEARTBEAT_EVERY,
        stale_check_every: float = STALE_CHECK_EVERY,
        stale_after: timedelta = jobs.STALE_AFTER,
        idle_wait: float = IDLE_WAIT,
    ) -> None:
        self.process = process
        self.heartbeat_every = heartbeat_every
        self.stale_check_every = stale_check_every
        self.stale_after = stale_after
        self.idle_wait = idle_wait

    def run_once(self, s: Session) -> bool:
        # Runs the next queued job. False when the queue was empty
        claim = jobs.claim_next_job(s)
        if claim is None:
            return False
        version = s.get(DocumentVersion, claim.version_id)
        if version is None:
            # Deleted with its document right after it was taken. Its job is gone too
            return True
        path = versioning.stored_path(version)
        if not path.is_file():
            jobs.fail(s, claim, "file_missing")
            return True

        with _heartbeats(claim, self.heartbeat_every) as lost:
            try:
                self.process(s, version, path)
            except ProcessingError as error:
                s.rollback()
                changed = jobs.fail(s, claim, str(error))
            except Exception:
                s.rollback()
                # The details go to the log only. The user sees a short reason
                log.exception("job %s failed", claim.job_id)
                changed = jobs.fail(s, claim, "processing_failed")
            else:
                changed = jobs.finish(s, claim)
        if not changed:
            # Nothing was saved: the job is no longer this worker's
            log.info("job %s ended elsewhere (lost: %s)", claim.job_id, lost.is_set())
        return True

    def run(self, stop: threading.Event | None = None) -> None:
        # Runs jobs until stop is set
        stop = stop or threading.Event()
        with get_sessionmaker()() as s:
            removed = versioning.remove_orphan_files(s)
            if removed:
                log.info("removed %d files without a version", removed)
            next_check = 0.0
            while not stop.is_set():
                try:
                    if time.monotonic() >= next_check:
                        requeued = jobs.requeue_stale(s, stale_after=self.stale_after)
                        if requeued:
                            log.info("%d jobs of a stopped worker changed", requeued)
                        next_check = time.monotonic() + self.stale_check_every
                    if self.run_once(s):
                        continue
                except Exception:
                    # For example a locked or lost database. The worker keeps running and a
                    # job it could not end comes back through the stale check
                    log.exception("worker loop failed")
                    s.rollback()
                stop.wait(self.idle_wait)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    if not db.schema_is_current():
        print("The app database is not up to date. Run: uv run alembic upgrade head")
        return 1
    try:
        parse.use_model_cache()
    except RuntimeError as error:
        print(f"{error}. Set HF_HOME in .env to the model cache folder and no other cache folder")
        return 1
    stop = threading.Event()
    # Ctrl+C or a stop from the system ends the worker after its current job
    for stop_signal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(stop_signal, lambda *_: stop.set())
    log.info("upload worker started")
    Worker(read_file).run(stop)
    log.info("upload worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
