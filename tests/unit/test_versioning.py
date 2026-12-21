# Uploads, versions and duplicates (versioning.py) on a new SQLite file for each test.
# Covers the three upload outcomes, uploads that arrive at the same time, a save that fails
# after the file moved, deletes and the cleanup of files a crash left behind.

import os
import threading
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mrag import config, db, versioning
from mrag.versioning import UploadError, add_upload, delete_document, remove_orphan_files


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch) -> Path:
    # Stored files go to a temporary folder, never to the repo's data/
    folder = tmp_path / "data"
    monkeypatch.setenv("MRAG_DATA_DIR", str(folder))
    config.get_settings.cache_clear()
    yield folder
    config.get_settings.cache_clear()


def add_user(s: Session, email: str = "ada@example.org") -> int:
    user = db.User(email=email, name="Ada", password_hash="not-a-real-hash")
    s.add(user)
    s.commit()
    return user.id


def new_file(content: bytes) -> Path:
    path = versioning.temp_upload_path()
    path.write_bytes(content)
    return path


def count(s: Session, table: type[db.Base]) -> int:
    return s.scalar(select(func.count()).select_from(table)) or 0


def stored_files() -> list[str]:
    return sorted(p.name for p in versioning.uploads_dir().iterdir())


def test_a_new_file_is_stored_under_its_version_id_with_a_queued_job(session):
    user_id = add_user(session)
    source = new_file(b"first report")

    upload = add_upload(session, user_id, "Report.PDF", source)

    assert (upload.outcome, upload.number) == ("new", 1)
    assert not source.exists()
    assert stored_files() == [f"{upload.version_id}.pdf"]
    version = session.get(db.DocumentVersion, upload.version_id)
    assert version is not None
    assert versioning.stored_path(version).read_bytes() == b"first report"
    assert version.sha256 == versioning.fingerprint(versioning.stored_path(version))
    assert version.size_bytes == len(b"first report")
    job = session.get(db.Job, upload.job_id)
    assert job is not None
    assert (job.status, job.attempts, job.version_id) == ("queued", 0, upload.version_id)


def test_the_same_bytes_again_are_a_duplicate_even_under_another_name(session):
    user_id = add_user(session)
    first = add_upload(session, user_id, "a.pdf", new_file(b"same bytes"))
    source = new_file(b"same bytes")

    again = add_upload(session, user_id, "b.pdf", source)

    assert (again.outcome, again.document_id, again.version_id) == (
        "duplicate",
        first.document_id,
        first.version_id,
    )
    assert again.job_id is None
    assert not source.exists()
    assert (count(session, db.Document), count(session, db.Job)) == (1, 1)
    assert len(stored_files()) == 1


def test_the_same_name_with_new_bytes_is_a_new_version_and_old_versions_stay(session):
    user_id = add_user(session)
    first = add_upload(session, user_id, "notes.md", new_file(b"version one"))

    second = add_upload(session, user_id, "notes.md", new_file(b"version two"))

    assert (second.outcome, second.number, second.document_id) == (
        "new_version",
        2,
        first.document_id,
    )
    assert second.job_id is not None and second.job_id != first.job_id
    assert count(session, db.DocumentVersion) == 2
    assert len(stored_files()) == 2


def test_users_do_not_share_files_or_learn_about_each_other(session):
    ada = add_user(session)
    bob = add_user(session, "bob@example.org")
    add_upload(session, ada, "a.pdf", new_file(b"same bytes"))

    upload = add_upload(session, bob, "a.pdf", new_file(b"same bytes"))

    assert upload.outcome == "new"
    assert count(session, db.Document) == 2


@pytest.mark.parametrize(
    ("name", "shown", "suffix"),
    [
        ("../../etc/passwd", "passwd", ""),
        ("C:\\Users\\x\\Q3 report.DOCX", "Q3 report.DOCX", ".docx"),
        ("bad\x00na\nme.pdf", "badname.pdf", ".pdf"),
        ("archive.tar.weird-ending!", "archive.tar.weird-ending!", ""),
    ],
)
def test_the_uploaded_name_is_cleaned_and_never_used_as_a_path(session, name, shown, suffix):
    user_id = add_user(session)

    upload = add_upload(session, user_id, name, new_file(b"content"))

    document = session.get(db.Document, upload.document_id)
    version = session.get(db.DocumentVersion, upload.version_id)
    assert document is not None and version is not None
    assert (document.name, version.suffix) == (shown, suffix)
    assert stored_files() == [f"{upload.version_id}{suffix}"]


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("empty.pdf", b"", "The file is empty."),
        ("big.pdf", b"x" * (1024 * 1024 + 1), "larger than 1 MB"),
        ("../", b"content", "needs a name"),
    ],
)
def test_refused_uploads_store_nothing(session, monkeypatch, name, content, message):
    monkeypatch.setenv("MRAG_MAX_UPLOAD_MB", "1")
    config.get_settings.cache_clear()
    user_id = add_user(session)
    source = new_file(content)

    with pytest.raises(UploadError, match=message):
        add_upload(session, user_id, name, source)

    assert not source.exists()
    assert stored_files() == []
    assert count(session, db.Document) == 0


def test_an_upload_that_loses_the_race_is_retried_and_sees_the_other_upload(session, monkeypatch):
    # The other upload saved the same bytes after our check for duplicates. The database
    # refuses our rows, nothing of ours is kept and the next try reports the duplicate
    user_id = add_user(session)
    other = add_upload(session, user_id, "other.pdf", new_file(b"same bytes"))
    real_find_same = versioning._find_same
    checks = []

    def miss_the_first_check(s, *args):
        checks.append(1)
        return None if len(checks) == 1 else real_find_same(s, *args)

    monkeypatch.setattr(versioning, "_find_same", miss_the_first_check)
    upload = add_upload(session, user_id, "mine.pdf", new_file(b"same bytes"))

    assert len(checks) == 2
    assert (upload.outcome, upload.version_id) == ("duplicate", other.version_id)
    assert session.scalars(select(db.Document.name)).all() == ["other.pdf"]
    assert count(session, db.DocumentVersion) == 1
    assert stored_files() == [f"{other.version_id}.pdf"]


@pytest.mark.parametrize("same_name", [True, False])
def test_uploads_at_the_same_time_never_create_duplicates_or_clashing_versions(database, same_name):
    # Several threads upload at once, each with its own database session. The same bytes give
    # one stored file. The same name with different bytes gives versions 1 to N without gaps
    with db.get_sessionmaker()() as s:
        user_id = add_user(s)
    threads = versioning.SAVE_TRIES
    start = threading.Barrier(threads)
    results: list[versioning.Upload] = []
    errors: list[Exception] = []

    def upload(i: int) -> None:
        content = f"version {i}".encode() if same_name else b"same bytes"
        name = "notes.md" if same_name else f"copy-{i}.md"
        source = new_file(content)
        start.wait()
        try:
            with db.get_sessionmaker()() as s:
                results.append(add_upload(s, user_id, name, source))
        except Exception as error:  # noqa: BLE001 - reported by the assert below
            errors.append(error)

    workers = [threading.Thread(target=upload, args=(i,)) for i in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    assert errors == []
    with db.get_sessionmaker()() as s:
        numbers = sorted(s.scalars(select(db.DocumentVersion.number)))
        if same_name:
            assert count(s, db.Document) == 1
            assert numbers == list(range(1, threads + 1))
            assert sorted(r.outcome for r in results) == ["new"] + ["new_version"] * (threads - 1)
        else:
            assert (count(s, db.Document), numbers) == (1, [1])
            assert sorted(r.outcome for r in results) == ["duplicate"] * (threads - 1) + ["new"]
        assert count(s, db.Job) == len(numbers)
    assert len(stored_files()) == len(numbers)


def test_a_failed_save_after_the_file_moved_leaves_no_row_and_no_file(session, monkeypatch):
    user_id = add_user(session)
    source = new_file(b"content")

    def broken_commit():
        raise OSError("disk full")

    monkeypatch.setattr(session, "commit", broken_commit)
    with pytest.raises(OSError, match="disk full"):
        add_upload(session, user_id, "a.pdf", source)
    monkeypatch.undo()

    assert not source.exists()
    assert stored_files() == []
    assert (count(session, db.Document), count(session, db.DocumentVersion)) == (0, 0)


def test_a_failed_file_move_rolls_back_the_rows_and_frees_the_database(session, monkeypatch):
    user_id = add_user(session)
    source = new_file(b"content")

    def broken_move(source, target):
        raise OSError("no space left")

    monkeypatch.setattr(versioning.os, "replace", broken_move)
    with pytest.raises(OSError, match="no space left"):
        add_upload(session, user_id, "a.pdf", source)
    monkeypatch.undo()

    assert not session.in_transaction()
    assert not source.exists()
    assert stored_files() == []
    # Another session can write at once: the failed upload holds no lock on the database
    with db.get_sessionmaker()() as other:
        add_user(other, "bob@example.org")
    assert (count(session, db.Document), count(session, db.DocumentVersion)) == (0, 0)


def test_delete_removes_every_version_job_and_file(session):
    user_id = add_user(session)
    first = add_upload(session, user_id, "notes.md", new_file(b"one"))
    add_upload(session, user_id, "notes.md", new_file(b"two"))
    kept = add_upload(session, user_id, "other.md", new_file(b"other"))

    assert delete_document(session, user_id, first.document_id)

    assert count(session, db.Document) == 1
    assert count(session, db.DocumentVersion) == 1
    assert count(session, db.Job) == 1
    assert stored_files() == [f"{kept.version_id}.md"]


def test_nobody_can_delete_another_users_document(session):
    ada = add_user(session)
    bob = add_user(session, "bob@example.org")
    upload = add_upload(session, ada, "a.pdf", new_file(b"content"))

    assert not delete_document(session, bob, upload.document_id)
    assert not delete_document(session, bob, uuid.uuid4())

    assert count(session, db.Document) == 1
    assert len(stored_files()) == 1


def test_a_failed_delete_keeps_the_rows_and_the_files(session, monkeypatch):
    user_id = add_user(session)
    upload = add_upload(session, user_id, "a.pdf", new_file(b"content"))

    def broken_commit():
        raise OSError("database gone")

    monkeypatch.setattr(session, "commit", broken_commit)
    with pytest.raises(OSError, match="database gone"):
        delete_document(session, user_id, upload.document_id)
    monkeypatch.undo()
    session.rollback()

    assert count(session, db.Document) == 1
    assert len(stored_files()) == 1


def test_the_cleanup_removes_only_old_files_without_a_row(session):
    user_id = add_user(session)
    kept = add_upload(session, user_id, "a.pdf", new_file(b"content"))
    # An upload may itself end in .part. Its stored file must stay
    kept_part = add_upload(session, user_id, "notes.part", new_file(b"notes"))
    folder = versioning.uploads_dir()
    orphan = folder / f"{uuid.uuid4()}.pdf"
    old_part = new_file(b"left behind")
    recent_orphan = folder / f"{uuid.uuid4()}.pdf"
    for path in (orphan, recent_orphan):
        path.write_bytes(b"left behind")
    two_hours_ago = time.time() - 2 * 3600
    kept_files = [folder / f"{kept.version_id}.pdf", folder / f"{kept_part.version_id}.part"]
    for path in (orphan, old_part, *kept_files):
        os.utime(path, (two_hours_ago, two_hours_ago))

    assert remove_orphan_files(session) == 2

    assert stored_files() == sorted([*(p.name for p in kept_files), recent_orphan.name])
