# The job queue of the upload worker (jobs.py) on a new SQLite file for each test: taking
# jobs in order and never twice, status changes only by the worker holding the current claim
# and the restart of jobs whose worker stopped.

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from mrag import db, jobs


def add_job(s: Session, user_id: int | None = None) -> int:
    if user_id is None:
        user = db.User(email=f"{uuid.uuid4().hex}@example.org", name="Ada", password_hash="h")
        s.add(user)
        s.flush()
        user_id = user.id
    document = db.Document(id=uuid.uuid4(), user_id=user_id, name=f"{uuid.uuid4().hex}.pdf")
    version = db.DocumentVersion(
        id=uuid.uuid4(),
        document_id=document.id,
        user_id=user_id,
        number=1,
        sha256=uuid.uuid4().hex * 2,
        size_bytes=10,
        suffix=".pdf",
    )
    job = db.Job(version_id=version.id)
    s.add_all([document, version, job])
    s.commit()
    return job.id


def get_job(s: Session, job_id: int) -> db.Job:
    s.expire_all()
    job = s.get(db.Job, job_id)
    assert job is not None
    return job


def claim(s: Session) -> jobs.Claim:
    taken = jobs.claim_next_job(s)
    assert taken is not None
    return taken


def make_stale(s: Session) -> None:
    jobs.requeue_stale(s, now=db.utcnow() + jobs.STALE_AFTER + timedelta(seconds=1))


def test_jobs_are_taken_oldest_first_and_marked_as_parsing(session):
    first, second = add_job(session), add_job(session)

    taken = claim(session)
    job = get_job(session, first)
    assert (taken.job_id, taken.version_id, taken.attempt) == (first, job.version_id, 1)
    assert (job.status, job.attempts, job.claim_token) == ("parsing", 1, taken.token)
    assert job.started_at is not None and job.heartbeat_at == job.started_at

    assert claim(session).job_id == second
    assert jobs.claim_next_job(session) is None


def test_two_workers_never_take_the_same_job(database, monkeypatch):
    # Worker b read the queue before worker a took the job. Its update must change nothing
    with db.get_sessionmaker()() as s:
        job_id = add_job(s)
    with db.get_sessionmaker()() as a, db.get_sessionmaker()() as b:
        assert claim(a).job_id == job_id
        real_scalar = b.scalar
        reads = []

        def stale_first_read(statement, *args, **kwargs):
            reads.append(1)
            return job_id if len(reads) == 1 else real_scalar(statement, *args, **kwargs)

        monkeypatch.setattr(b, "scalar", stale_first_read)
        assert jobs.claim_next_job(b) is None
        assert get_job(a, job_id).attempts == 1


def test_a_claim_is_read_in_the_same_statement_that_takes_the_job(database, monkeypatch):
    # Right after worker a commits its claim, the job is taken again by worker b. The claim
    # worker a got must still be its own (attempt 1), not worker b's
    with db.get_sessionmaker()() as s:
        job_id = add_job(s)
    with db.get_sessionmaker()() as a, db.get_sessionmaker()() as b:
        real_commit = a.commit
        taken_by_b = []

        def commit_then_b_takes_the_job():
            real_commit()
            if not taken_by_b:
                make_stale(b)
                taken_by_b.append(claim(b))

        monkeypatch.setattr(a, "commit", commit_then_b_takes_the_job)
        mine = claim(a)
        monkeypatch.undo()

        theirs = taken_by_b[0]
        assert (mine.attempt, theirs.attempt) == (1, 2)
        assert mine.token != theirs.token
        assert not jobs.finish(a, mine)
        assert jobs.finish(b, theirs)
        assert get_job(a, job_id).status == "done"


def test_a_job_moves_through_its_statuses_only_while_it_runs(session):
    add_job(session)
    taken = claim(session)
    assert jobs.heartbeat(session, taken)
    assert jobs.start_indexing(session, taken)
    assert get_job(session, taken.job_id).status == "indexing"
    assert jobs.finish(session, taken)
    assert get_job(session, taken.job_id).status == "done"

    # Finished jobs stay finished
    assert not jobs.fail(session, taken, "late")
    assert not jobs.heartbeat(session, taken)
    assert get_job(session, taken.job_id).status == "done"


def test_a_failed_job_keeps_its_reason(session):
    add_job(session)
    taken = claim(session)

    assert jobs.fail(session, taken, "This file type is not supported.")

    job = get_job(session, taken.job_id)
    assert (job.status, job.error) == ("failed", "This file type is not supported.")
    assert job.finished_at is not None


def test_a_deleted_job_tells_the_worker_to_stop(session):
    add_job(session)
    taken = claim(session)
    session.delete(session.get(db.DocumentVersion, taken.version_id))
    session.commit()

    assert not jobs.heartbeat(session, taken)
    assert not jobs.finish(session, taken)


def test_a_worker_cannot_change_a_new_job_that_got_the_id_of_its_deleted_job(session):
    # SQLite gives the highest deleted row ID to the next new row. The old worker's claim must
    # not match the new job, even while another worker runs it with the same attempt number
    add_job(session)
    old = claim(session)
    session.delete(session.get(db.DocumentVersion, old.version_id))
    session.commit()
    new_job_id = add_job(session)
    assert new_job_id == old.job_id
    new = claim(session)
    assert (new.job_id, new.attempt) == (old.job_id, old.attempt)

    assert not jobs.heartbeat(session, old)
    assert not jobs.start_indexing(session, old)
    assert not jobs.finish(session, old)
    assert not jobs.fail(session, old, "old worker")
    assert get_job(session, new_job_id).status == "parsing"


def test_an_old_worker_cannot_change_a_job_another_worker_took_again(session):
    # The first worker stalled, its job went back to the queue and a second worker took it
    job_id = add_job(session)
    first = claim(session)
    make_stale(session)
    second = claim(session)
    assert second.attempt == 2

    assert not jobs.heartbeat(session, first)
    assert not jobs.start_indexing(session, first)
    assert not jobs.finish(session, first)
    assert not jobs.fail(session, first, "old worker")
    assert get_job(session, job_id).status == "parsing"

    assert jobs.finish(session, second)
    assert get_job(session, job_id).status == "done"


def test_a_job_whose_worker_stopped_goes_back_to_the_queue(session):
    stale, fresh = add_job(session), add_job(session)
    claim(session)
    claim(session)
    later = db.utcnow() + jobs.STALE_AFTER + timedelta(seconds=1)
    # Only the second worker is still alive
    get_job(session, fresh).heartbeat_at = later
    session.commit()

    assert jobs.requeue_stale(session, now=later) == 1

    job = get_job(session, stale)
    assert (job.status, job.claim_token) == ("queued", None)
    assert get_job(session, fresh).status == "parsing"
    again = claim(session)
    assert (again.job_id, again.attempt) == (stale, 2)


def test_a_job_that_stops_the_worker_too_often_fails_with_a_reason(session):
    job_id = add_job(session)
    for _ in range(jobs.MAX_ATTEMPTS):
        claim(session)
        make_stale(session)

    job = get_job(session, job_id)
    assert (job.status, job.attempts, job.claim_token) == ("failed", jobs.MAX_ATTEMPTS, None)
    assert job.error == f"The worker stopped {jobs.MAX_ATTEMPTS} times while reading this file."
    assert jobs.claim_next_job(session) is None
