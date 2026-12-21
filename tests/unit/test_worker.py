# The upload worker (worker.py) on a new SQLite file for each test, with stand-in processing
# functions. The last tests start real worker processes: one is killed in the middle of a job
# and a new one, started at once, must finish that job.

import os
import signal
import subprocess
import sys
import textwrap
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from mrag import db, jobs, versioning
from mrag.worker import ProcessingError, Worker

pytestmark = pytest.mark.usefixtures("data_dir")


def upload(s: Session, content: bytes = b"report text", name: str = "report.txt") -> int:
    user = db.User(email=f"{uuid.uuid4().hex}@example.org", name="Ada", password_hash="h")
    s.add(user)
    s.commit()
    source = versioning.temp_upload_path()
    source.write_bytes(content)
    result = versioning.add_upload(s, user.id, name, source)
    assert result.job_id is not None
    return result.job_id


def get_job(s: Session, job_id: int) -> db.Job:
    s.expire_all()
    job = s.get(db.Job, job_id)
    assert job is not None
    return job


def test_an_empty_queue_runs_nothing(session):
    calls = []
    assert not Worker(lambda *args: calls.append(args)).run_once(session)
    assert calls == []


def test_a_job_is_done_only_after_its_file_was_processed(session):
    job_id = upload(session, b"report text")
    seen = []

    def process(s, version, path):
        # Recorded, not asserted here: the worker would catch a failed assert as an error
        seen.append((version.id, path.read_bytes(), get_job(s, job_id).status))

    assert Worker(process).run_once(session)

    job = get_job(session, job_id)
    assert seen == [(job.version_id, b"report text", "parsing")]
    assert (job.status, job.error) == ("done", "")
    assert job.finished_at is not None


def test_a_processing_error_fails_the_job_with_its_message(session):
    job_id = upload(session)

    def process(s, version, path):
        raise ProcessingError("This file type is not supported.")

    Worker(process).run_once(session)

    job = get_job(session, job_id)
    assert (job.status, job.error) == ("failed", "This file type is not supported.")


def test_an_unexpected_error_fails_the_job_with_a_short_reason(session, caplog):
    job_id = upload(session)

    def process(s, version, path):
        raise RuntimeError("internal detail /secret/path")

    Worker(process).run_once(session)

    job = get_job(session, job_id)
    assert (job.status, job.error) == ("failed", "The file could not be processed.")
    # The details are in the log for the admin, not in the message for the user
    assert "internal detail" in caplog.text


def test_a_missing_stored_file_fails_the_job_without_processing(session):
    job_id = upload(session)
    version = session.get(db.DocumentVersion, get_job(session, job_id).version_id)
    versioning.stored_path(version).unlink()
    calls = []

    Worker(lambda *args: calls.append(args)).run_once(session)

    assert calls == []
    job = get_job(session, job_id)
    assert (job.status, job.error) == ("failed", "The stored file is missing.")


def test_a_document_deleted_during_processing_ends_the_job_cleanly(session):
    job_id = upload(session)
    document_id = session.get(db.DocumentVersion, get_job(session, job_id).version_id).document_id

    def process(s, version, path):
        with db.get_sessionmaker()() as other:
            assert versioning.delete_document(other, version.user_id, document_id)

    assert Worker(process).run_once(session)

    session.expire_all()
    assert session.get(db.Job, job_id) is None
    assert list(versioning.uploads_dir().iterdir()) == []


def test_heartbeats_are_sent_while_a_long_job_runs(session):
    job_id = upload(session)
    beats = []

    def process(s, version, path):
        started = get_job(s, job_id).heartbeat_at
        time.sleep(0.6)
        beats.append((started, get_job(s, job_id).heartbeat_at))

    Worker(process, heartbeat_every=0.1).run_once(session)

    started, latest = beats[0]
    assert latest > started


def test_processing_changes_are_saved_together_with_done(session):
    job_id = upload(session, b"report text")

    def process(s, version, path):
        version.size_bytes = 999

    Worker(process).run_once(session)

    job = get_job(session, job_id)
    assert job.status == "done"
    assert session.get(db.DocumentVersion, job.version_id).size_bytes == 999


def test_a_worker_whose_job_was_taken_again_saves_nothing(session):
    # The job of a stalled worker was taken by a second worker while the first was still busy.
    # The first worker's processing changes data. None of it may be saved
    job_id = upload(session, b"report text")
    second = []

    def process(s, version, path):
        version.size_bytes = 999
        with db.get_sessionmaker()() as other:
            later = db.utcnow() + jobs.STALE_AFTER + timedelta(seconds=1)
            jobs.requeue_stale(other, now=later)
            second.append(jobs.claim_next_job(other))

    Worker(process).run_once(session)

    job = get_job(session, job_id)
    assert (job.status, job.attempts, job.claim_token) == ("parsing", 2, second[0].token)
    assert session.get(db.DocumentVersion, job.version_id).size_bytes == len(b"report text")


def test_the_worker_cleans_up_at_start_and_runs_jobs_until_stopped(session):
    first, second = upload(session, b"one", "a.txt"), upload(session, b"two", "b.txt")
    orphan = versioning.uploads_dir() / f"{uuid.uuid4()}.txt"
    orphan.write_bytes(b"left behind")
    two_hours_ago = time.time() - 2 * 3600
    os.utime(orphan, (two_hours_ago, two_hours_ago))
    stop = threading.Event()
    done = []

    def process(s, version, path):
        done.append(path.read_bytes())
        if len(done) == 2:
            stop.set()

    Worker(process, idle_wait=0.05).run(stop)

    assert not orphan.exists()
    assert done == [b"one", b"two"]
    assert {get_job(session, first).status, get_job(session, second).status} == {"done"}


WORKER = textwrap.dedent(
    """
    import sys, time
    from datetime import timedelta
    from pathlib import Path
    from mrag.worker import Worker

    marker, mode = Path(sys.argv[1]), sys.argv[2]

    def process(s, version, path):
        marker.write_text(mode + " " + path.read_text())
        if mode == "hang":
            time.sleep(120)

    Worker(
        process,
        heartbeat_every=0.2,
        stale_check_every=0.2,
        stale_after=timedelta(seconds=1),
        idle_wait=0.1,
    ).run()
    """
)


def start_worker(marker: Path, mode: str) -> subprocess.Popen[bytes]:
    # The test's database and data folder reach the process through the environment
    return subprocess.Popen([sys.executable, "-c", WORKER, str(marker), mode], env=os.environ)


def wait_for(check, seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.1)


def test_a_job_of_a_killed_worker_finishes_after_an_immediate_restart(session, tmp_path):
    job_id = upload(session, b"report text")
    first_marker, second_marker = tmp_path / "first", tmp_path / "second"

    first = start_worker(first_marker, "hang")
    try:
        wait_for(first_marker.exists)
        assert get_job(session, job_id).status == "parsing"
    finally:
        first.send_signal(signal.SIGKILL)
        first.wait()

    # Started at once: the killed worker's heartbeat is still fresh, so the job is not stale
    # yet. The periodic check must still give it back to the queue
    second = start_worker(second_marker, "finish")
    try:
        wait_for(lambda: get_job(session, job_id).status == "done")
    finally:
        second.terminate()
        second.wait()

    job = get_job(session, job_id)
    assert (job.status, job.attempts) == ("done", 2)
    assert second_marker.read_text() == "finish report text"
