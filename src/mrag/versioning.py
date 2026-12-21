# Uploaded files and their versions. A file is known by the SHA-256 of its bytes: the same
# bytes again from the same user are a duplicate and are not stored twice. The same name with
# other bytes is a new version of that document. Older versions are kept.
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
from datetime import timedelta
from pathlib import Path
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mrag.config import get_settings
from mrag.db import Document, DocumentVersion, Job

# Ending of a partly written upload. Its random name is never a version ID
PART = ".part"
SAVE_TRIES = 5
_SUFFIX = re.compile(r"\.[a-z0-9]{1,10}")


class UploadError(ValueError):
    # The message is shown to the user
    pass


@dataclass(frozen=True)
class Upload:
    outcome: Literal["new", "new_version", "duplicate"]
    document_id: uuid.UUID
    version_id: uuid.UUID
    number: int
    # Empty for a duplicate, which needs no new work
    job_id: int | None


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
        raise UploadError("The file needs a name.")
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
            raise UploadError("The file is empty.")
        limit = get_settings().max_upload_mb
        if size > limit * 1024 * 1024:
            raise UploadError(f"The file is larger than {limit} MB.")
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
        return Upload("duplicate", same.document_id, same.id, same.number, None)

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
    return Upload(outcome, document.id, version.id, number, job.id)


def delete_document(s: Session, user_id: int, document_id: uuid.UUID) -> bool:
    # Removes the document with every version, job and file. False when the user has no such
    # document, so nobody learns whether another user's document exists
    document = s.get(Document, document_id)
    if document is None or document.user_id != user_id:
        return False
    versions = s.scalars(
        select(DocumentVersion).where(DocumentVersion.document_id == document_id)
    ).all()
    paths = [stored_path(v) for v in versions]
    # The versions and jobs go with the document (ON DELETE CASCADE)
    s.delete(document)
    s.commit()
    for path in paths:
        path.unlink(missing_ok=True)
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
