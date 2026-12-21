# The job queue of the upload worker, kept in the app database, so no separate queue service
# is needed. A job goes queued -> parsing -> indexing -> done. It can also end as failed with a
# reason the user sees. The worker sends a heartbeat while it works. A job whose heartbeat
# stopped (the worker crashed or was killed) goes back to the queue, at most MAX_ATTEMPTS
# starts in total.
# Taking a job writes a new random claim token and reads the job back in one statement. Every
# later change must match that token, so only the worker that holds the current claim can
# change a job: never a second worker, a worker whose job was taken again after it stalled or
# a worker whose deleted job ID was given to a new job.

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, Update, select, update
from sqlalchemy.orm import Session

from mrag.db import DocumentVersion, Job, utcnow

MAX_ATTEMPTS = 3
# The worker sends a heartbeat much more often than this
STALE_AFTER = timedelta(minutes=2)
RUNNING = ("parsing", "indexing")


@dataclass(frozen=True)
class Claim:
    job_id: int
    version_id: uuid.UUID
    token: uuid.UUID
    attempt: int


@dataclass(frozen=True)
class JobInfo:
    id: int
    document_id: uuid.UUID
    version: int
    status: str
    error: str


def job_info(s: Session, user_id: int, job_id: int) -> JobInfo | None:
    # The state of one job for its owner. None for a job of another user, so nobody learns
    # whether it exists
    row = s.execute(
        select(Job, DocumentVersion)
        .join(DocumentVersion, DocumentVersion.id == Job.version_id)
        .where(Job.id == job_id, DocumentVersion.user_id == user_id)
    ).first()
    if row is None:
        return None
    job, version = row
    return JobInfo(job.id, version.document_id, version.number, job.status, job.error)


def _rows(s: Session, statement: Update) -> int:
    # How many rows an update changed
    return cast(CursorResult[Any], s.execute(statement)).rowcount


def claim_next_job(s: Session) -> Claim | None:
    # The oldest queued job, marked as parsing. None when the queue is empty
    while True:
        job_id = s.scalar(select(Job.id).where(Job.status == "queued").order_by(Job.id).limit(1))
        if job_id is None:
            return None
        now = utcnow()
        token = uuid.uuid4()
        row = s.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == "queued")
            .values(
                status="parsing",
                attempts=Job.attempts + 1,
                claim_token=token,
                started_at=now,
                heartbeat_at=now,
            )
            .returning(Job.version_id, Job.attempts)
            .execution_options(synchronize_session=False)
        ).first()
        s.commit()
        if row is not None:
            return Claim(job_id, row.version_id, token, row.attempts)
        # Another worker took it first. Try the next one


# Each function below returns False when nothing changed: the job was deleted with its
# document, finished, given up or taken again by another worker


def _held(claim: Claim, statuses: tuple[str, ...] = RUNNING) -> tuple[Any, ...]:
    return (Job.id == claim.job_id, Job.claim_token == claim.token, Job.status.in_(statuses))


def _changed(s: Session, statement: Update) -> bool:
    # Commits only when the job changed. Otherwise everything pending in the session is rolled
    # back, so a worker that lost its job cannot save the results of its processing
    changed = _rows(s, statement) == 1
    if changed:
        s.commit()
    else:
        s.rollback()
    return changed


def heartbeat(s: Session, claim: Claim) -> bool:
    return _changed(s, update(Job).where(*_held(claim)).values(heartbeat_at=utcnow()))


def start_indexing(s: Session, claim: Claim) -> bool:
    return _changed(
        s,
        update(Job)
        .where(*_held(claim, ("parsing",)))
        .values(status="indexing", heartbeat_at=utcnow()),
    )


def finish(s: Session, claim: Claim) -> bool:
    return _changed(s, update(Job).where(*_held(claim)).values(status="done", finished_at=utcnow()))


def fail(s: Session, claim: Claim, reason: str) -> bool:
    return _changed(
        s,
        update(Job)
        .where(*_held(claim))
        .values(status="failed", error=reason, finished_at=utcnow()),
    )


def requeue_stale(
    s: Session, now: datetime | None = None, stale_after: timedelta = STALE_AFTER
) -> int:
    # Jobs of a worker that stopped go back to the queue. After MAX_ATTEMPTS starts they fail.
    # Either way the old claim token is removed. Returns how many jobs changed
    now = now or utcnow()
    stale = (Job.status.in_(RUNNING), Job.heartbeat_at < now - stale_after)
    given_up = _rows(
        s,
        update(Job)
        .where(*stale, Job.attempts >= MAX_ATTEMPTS)
        .values(
            status="failed",
            error=f"The worker stopped {MAX_ATTEMPTS} times while reading this file.",
            claim_token=None,
            finished_at=now,
        ),
    )
    requeued = _rows(
        s,
        update(Job)
        .where(*stale, Job.attempts < MAX_ATTEMPTS)
        .values(status="queued", claim_token=None, started_at=None, heartbeat_at=None),
    )
    s.commit()
    return given_up + requeued
