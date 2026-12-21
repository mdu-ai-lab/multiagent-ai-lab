# Uploaded files and their versions. A file is known by the SHA-256 of its bytes: the same
# bytes again from the same user are a duplicate and are not stored twice. The same name with
# other bytes is a new version of that document. Older versions are kept. The same bytes again
# after reading them failed start that job again.
# Files live in <data_dir>/uploads/ under the version's random ID, never under the uploaded
# name. The file is put in place before its row is saved and deleted after its row is gone,
# so a crash can leave a file without a row (remove_orphan_files cleans those up) but never
# a row without its file.

import hashlib
import os
import re
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mrag import parse
from mrag.config import get_settings
from mrag.db import Document, DocumentVersion, Job

# Ending of a partly written upload. Its random name is never a version ID
PART = ".part"
SAVE_TRIES = 5
_SUFFIX = re.compile(r"\.[a-z0-9]{1,10}")


class UploadError(ValueError):
    # The message is an error code. The chat page shows its text (err_<code> in translations.py)
    pass


@dataclass(frozen=True)
class Upload:
    outcome: Literal["new", "new_version", "duplicate", "retry"]
    document_id: uuid.UUID
    # The stored name. A duplicate has the name of the document it already belongs to
    name: str
    version_id: uuid.UUID
    number: int
    # Empty for a duplicate, which needs no new work
    job_id: int | None


@dataclass(frozen=True)
class DocumentInfo:
    id: uuid.UUID
    name: str
    # The newest version and the state of its job
    version: int
    size_bytes: int
    uploaded_at: datetime
    job_id: int
    status: str
    error: str


def max_upload_bytes() -> int:
    return get_settings().max_upload_mb * 1024 * 1024


def uploads_dir() -> Path:
    folder = get_settings().data_dir / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def stored_path(version: DocumentVersion) -> Path:
    return uploads_dir() / f"{version.id}{version.suffix}"


def temp_upload_path() -> Path:
    # Where a new upload is written first. Same folder as the stored files, so moving it into
    # place is a rename and never a copy
    handle, name = tempfile.mkstemp(dir=uploads_dir(), suffix=PART)
    os.close(handle)
    return Path(name)


def fingerprint(path: Path) -> str:
    # Read in pieces, so a large file is never held in memory at once
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while piece := file.read(1024 * 1024):
            digest.update(piece)
    return digest.hexdigest()


def clean_name(name: str) -> str:
    # Keep only the last part of a path and drop control characters. The name is only shown
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(c for c in name if c.isprintable()).strip()
    if name in {"", ".", ".."}:
        raise UploadError("file_name_missing")
    return name[:255]


def file_suffix(name: str) -> str:
    # Parsing needs the file ending. Anything unusual is dropped instead of stored
    suffix = Path(name).suffix.lower()
    return suffix if _SUFFIX.fullmatch(suffix) else ""


def add_upload(s: Session, user_id: int, name: str, source: Path) -> Upload:
    # Takes over the file at source: it is moved into place or deleted, whatever happens
    try:
        name = clean_name(name)
        size = source.stat().st_size
        if size == 0:
            raise UploadError("file_empty")
        if size > max_upload_bytes():
            raise UploadError("file_too_large")
        try:
            parse.check_file(source, file_suffix(name))
        except parse.ParseError as error:
            raise UploadError(str(error)) from None
        sha256 = fingerprint(source)
        # Another upload of the same user with the same bytes or name can save its rows first,
        # or the document can be deleted at the same moment. The database then refuses ours and
        # the next try sees the new state. Each refusal means another upload or delete of this
        # user succeeded, so SAVE_TRIES such changes at the same moment are always handled
        for attempt in range(1, SAVE_TRIES + 1):
            try:
                return _save(s, user_id, name, sha256, size, source)
            except IntegrityError:
                s.rollback()
                if attempt == SAVE_TRIES:
                    raise
        raise AssertionError("unreachable")
    finally:
        source.unlink(missing_ok=True)


def _find_same(s: Session, user_id: int, sha256: str) -> DocumentVersion | None:
    return s.scalars(
        select(DocumentVersion).where(
            DocumentVersion.user_id == user_id, DocumentVersion.sha256 == sha256
        )
    ).first()


def _save(s: Session, user_id: int, name: str, sha256: str, size: int, source: Path) -> Upload:
    same = _find_same(s, user_id, sha256)
    if same is not None:
        return _duplicate(s, same, source)

    document = s.scalars(
        select(Document).where(Document.user_id == user_id, Document.name == name)
    ).first()
    if document is None:
        document = Document(id=uuid.uuid4(), user_id=user_id, name=name)
        s.add(document)
        outcome: Literal["new", "new_version"] = "new"
        number = 1
    else:
        outcome = "new_version"
        newest = s.scalar(
            select(func.max(DocumentVersion.number)).where(
                DocumentVersion.document_id == document.id
            )
        )
        number = (newest or 0) + 1

    version = DocumentVersion(
        id=uuid.uuid4(),
        document_id=document.id,
        user_id=user_id,
        number=number,
        sha256=sha256,
        size_bytes=size,
        suffix=file_suffix(name),
    )
    job = Job(version_id=version.id)
    s.add_all([version, job])
    # The database checks its rules here, before the file moves
    s.flush()

    path = stored_path(version)
    try:
        os.replace(source, path)
        s.commit()
    except BaseException:
        s.rollback()
        path.unlink(missing_ok=True)
        raise
    return Upload(outcome, document.id, name, version.id, number, job.id)


def _duplicate(s: Session, same: DocumentVersion, source: Path) -> Upload:
    # The same bytes again. When reading them failed, the job starts again from the beginning.
    # The new copy replaces the stored file, in case that file was the problem
    name = s.scalars(select(Document.name).where(Document.id == same.document_id)).one()
    job_id = s.scalar(
        update(Job)
        .where(Job.version_id == same.id, Job.status == "failed")
        .values(
            status="queued",
            error="",
            attempts=0,
            claim_token=None,
            started_at=None,
            heartbeat_at=None,
            finished_at=None,
        )
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    if job_id is None:
        return Upload("duplicate", same.document_id, name, same.id, same.number, None)
    try:
        os.replace(source, stored_path(same))
        s.commit()
    except BaseException:
        s.rollback()
        raise
    return Upload("retry", same.document_id, name, same.id, same.number, job_id)


def list_documents(s: Session, user_id: int) -> list[DocumentInfo]:
    # The user's documents, newest upload first, each with its newest version
    newest = (
        select(DocumentVersion.document_id, func.max(DocumentVersion.number).label("number"))
        .where(DocumentVersion.user_id == user_id)
        .group_by(DocumentVersion.document_id)
        .subquery()
    )
    rows = s.execute(
        select(Document, DocumentVersion, Job)
        .join(newest, newest.c.document_id == Document.id)
        .join(
            DocumentVersion,
            (DocumentVersion.document_id == Document.id)
            & (DocumentVersion.number == newest.c.number),
        )
        .join(Job, Job.version_id == DocumentVersion.id)
        .order_by(DocumentVersion.created_at.desc(), Document.name)
    ).all()
    return [
        DocumentInfo(
            id=document.id,
            name=document.name,
            version=version.number,
            size_bytes=version.size_bytes,
            uploaded_at=version.created_at,
            job_id=job.id,
            status=job.status,
            error=job.error,
        )
        for document, version, job in rows
    ]


def delete_versions(s: Session, which: ColumnElement[bool]) -> list[Path]:
    # Deletes the versions (and their jobs) in the open transaction and returns the files to
    # remove after the commit. The delete takes the write lock before the rows are read, so an
    # upload that ends at the same time is either in this list or stored after the commit
    rows = s.execute(
        delete(DocumentVersion)
        .where(which)
        .returning(DocumentVersion.id, DocumentVersion.suffix)
        .execution_options(synchronize_session=False)
    ).all()
    return [uploads_dir() / f"{version_id}{suffix}" for version_id, suffix in rows]


def remove_files(paths: list[Path]) -> None:
    for path in paths:
        path.unlink(missing_ok=True)


def delete_document(s: Session, user_id: int, document_id: uuid.UUID) -> bool:
    # Removes the document with every version, job and file. False when the user has no such
    # document, so nobody learns whether another user's document exists
    document = s.get(Document, document_id)
    if document is None or document.user_id != user_id:
        return False
    paths = delete_versions(s, DocumentVersion.document_id == document_id)
    s.delete(document)
    s.commit()
    remove_files(paths)
    return True


def remove_orphan_files(s: Session, older_than: timedelta = timedelta(hours=1)) -> int:
    # Deletes files whose name starts with no known version ID: stored files whose row is gone
    # and partly written uploads, left by a crash or a stopped upload. The file ending is never
    # used, because an upload may itself end in .part. Recent files are left alone, because an
    # upload may still be writing or saving them
    known = {str(version_id) for version_id in s.scalars(select(DocumentVersion.id))}
    cutoff = time.time() - older_than.total_seconds()
    removed = 0
    for path in uploads_dir().iterdir():
        if not path.is_file() or path.stat().st_mtime > cutoff:
            continue
        if path.name.partition(".")[0] not in known:
            path.unlink(missing_ok=True)
            removed += 1
    return removed
