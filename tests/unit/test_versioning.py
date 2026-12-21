# Uploads, versions and duplicates (versioning.py) on a new SQLite file for each test.
# Covers the upload outcomes, the retry of a file that could not be read, the list of
# documents, uploads that arrive at the same time, a save that fails
# after the file moved, deletes and the cleanup of files a crash left behind.

import io
import os
import struct
import threading
import time
import uuid
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mrag import admin, auth, config, db, service, versioning
from mrag.versioning import UploadError, add_upload, delete_document, remove_orphan_files

pytestmark = pytest.mark.usefixtures("data_dir")
PASSWORD = "correct horse battery staple"


def add_user(s: Session, email: str = "ada@example.org") -> int:
    user = db.User(email=email, name="Ada", password_hash="not-a-real-hash")
    s.add(user)
    s.commit()
    return user.id


def office(main_part: str | None) -> bytes:
    # A compressed zip archive with the list of parts an Office file has
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if main_part:
            archive.writestr(
                "[Content_Types].xml",
                f'<Types><Override PartName="/main.xml" '
                f'ContentType="application/vnd.openxmlformats-officedocument.{main_part}"/></Types>',
            )
        archive.writestr("main.xml", "<x/>")
    return buffer.getvalue()


def broken(archive: bytes, problem: str) -> bytes:
    # The same archive with one problem Python's zip reader raises its own error for
    data = bytearray(archive)
    central = data.find(b"PK\x01\x02")
    if problem == "encrypted":
        data[6] |= 1
        data[central + 8] |= 1
    elif problem == "unknown packing":
        data[8:10] = data[central + 10 : central + 12] = struct.pack("<H", 99)
    else:
        name_length, extra_length = struct.unpack("<HH", data[26:30])
        data[30 + name_length + extra_length] = 0xFF
    return bytes(data)


WORD = office("wordprocessingml.document.main+xml")
POWERPOINT = office("presentationml.presentation.main+xml")
EXCEL = office("spreadsheetml.sheet.main+xml")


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

    upload = add_upload(session, user_id, "Report.TXT", source)

    assert (upload.outcome, upload.number) == ("new", 1)
    assert not source.exists()
    assert stored_files() == [f"{upload.version_id}.txt"]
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
    first = add_upload(session, user_id, "a.txt", new_file(b"same bytes"))
    source = new_file(b"same bytes")

    again = add_upload(session, user_id, "b.txt", source)

    assert (again.outcome, again.document_id, again.version_id, again.name) == (
        "duplicate",
        first.document_id,
        first.version_id,
        "a.txt",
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
    add_upload(session, ada, "a.txt", new_file(b"same bytes"))

    upload = add_upload(session, bob, "a.txt", new_file(b"same bytes"))

    assert upload.outcome == "new"
    assert count(session, db.Document) == 2


def test_the_file_ending_is_kept_only_when_it_looks_like_one():
    assert versioning.file_suffix("Report.PDF") == ".pdf"
    assert versioning.file_suffix("archive.tar.weird-ending!") == ""
    assert versioning.file_suffix("passwd") == ""


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("a.pdf", b"%PDF-1.7 rest"),
        ("a.docx", WORD),
        ("a.pptx", POWERPOINT),
        ("a.xlsx", EXCEL),
        ("a.png", b"\x89PNG\r\n\x1a\n rest"),
        ("a.JPG", b"\xff\xd8\xff rest"),
        ("a.jpeg", b"\xff\xd8\xff rest"),
        ("a.csv", "name;stad\nÅsa;Västerås\n".encode("cp1252")),
        ("a.html", b"<html></html>"),
        ("a.htm", b"<p>x</p>"),
        ("a.md", b"# x"),
        ("a.markdown", b"# x"),
        ("a.txt", b"x"),
        ("utf16.txt", "Västerås".encode("utf-16")),
    ],
)
def test_every_supported_file_type_is_accepted_at_upload(session, name, content):
    upload = add_upload(session, add_user(session), name, new_file(content))
    assert upload.outcome == "new"


@pytest.mark.parametrize(
    ("name", "shown", "suffix"),
    [
        ("../../etc/passwd.txt", "passwd.txt", ".txt"),
        ("C:\\Users\\x\\Q3 report.MD", "Q3 report.MD", ".md"),
        ("bad\x00na\nme.txt", "badname.txt", ".txt"),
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


def fail_job(s: Session, job_id: int) -> None:
    job = s.get(db.Job, job_id)
    assert job is not None
    job.status, job.error, job.attempts = "failed", "The file could not be processed.", 3
    s.commit()


def test_the_same_bytes_after_a_failed_read_start_that_job_again(session):
    user_id = add_user(session)
    first = add_upload(session, user_id, "a.txt", new_file(b"same bytes"))
    assert first.job_id is not None
    fail_job(session, first.job_id)
    # The stored copy may have been the problem. The new copy replaces it
    (versioning.uploads_dir() / f"{first.version_id}.txt").unlink()
    source = new_file(b"same bytes")

    again = add_upload(session, user_id, "a.txt", source)

    assert (again.outcome, again.version_id, again.job_id) == (
        "retry",
        first.version_id,
        first.job_id,
    )
    session.expire_all()
    job = session.get(db.Job, first.job_id)
    assert job is not None
    assert (job.status, job.error, job.attempts, job.claim_token) == ("queued", "", 0, None)
    assert not source.exists()
    assert stored_files() == [f"{first.version_id}.txt"]
    assert (count(session, db.DocumentVersion), count(session, db.Job)) == (1, 1)


def test_the_same_bytes_while_the_job_is_running_or_done_stay_a_duplicate(session):
    user_id = add_user(session)
    first = add_upload(session, user_id, "a.txt", new_file(b"same bytes"))
    for status in ("parsing", "done"):
        job = session.get(db.Job, first.job_id)
        assert job is not None
        job.status = status
        session.commit()

        again = add_upload(session, user_id, "a.txt", new_file(b"same bytes"))

        assert (again.outcome, again.job_id) == ("duplicate", None)
        session.expire_all()
        assert session.get(db.Job, first.job_id).status == status


def test_documents_are_listed_newest_first_with_the_newest_version(session):
    user_id = add_user(session)
    other_id = add_user(session, "bob@example.org")
    old = add_upload(session, user_id, "old.txt", new_file(b"old"))
    add_upload(session, user_id, "notes.txt", new_file(b"notes 1"))
    newest = add_upload(session, user_id, "notes.txt", new_file(b"notes 2"))
    add_upload(session, other_id, "bob.txt", new_file(b"bob"))
    assert old.job_id is not None
    fail_job(session, old.job_id)

    documents = versioning.list_documents(session, user_id)

    assert [(d.name, d.version, d.status) for d in documents] == [
        ("notes.txt", 2, "queued"),
        ("old.txt", 1, "failed"),
    ]
    assert (documents[0].id, documents[0].job_id) == (newest.document_id, newest.job_id)
    assert documents[0].size_bytes == len(b"notes 2")
    assert documents[1].error == "The file could not be processed."
    assert versioning.list_documents(session, add_user(session, "eve@example.org")) == []


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("empty.txt", b"", "file_empty"),
        ("big.txt", b"x" * (1024 * 1024 + 1), "file_too_large"),
        ("notes", b"content", "file_type_unsupported"),
        ("archive.zip", b"PK\x03\x04", "file_type_unsupported"),
        ("old.doc", b"content", "file_type_unsupported"),
        ("fake.pdf", b"not a pdf", "file_type_unsupported"),
        ("fake.png", b"%PDF-1.7", "file_type_unsupported"),
        ("program.txt", b"MZ\x90\x00\x03", "file_type_unsupported"),
        ("renamed.txt", b"%PDF-1.7 text-like start", "file_type_unsupported"),
        ("renamed.md", b"\x89PNG\r\n\x1a\n", "file_type_unsupported"),
        ("renamed.csv", WORD, "file_type_unsupported"),
        ("plain-zip.docx", office(None), "file_type_unsupported"),
        ("plain-zip.xlsx", b"PK\x03\x04 not a real archive", "file_type_unsupported"),
        ("word.pptx", WORD, "file_type_unsupported"),
        ("slides.xlsx", POWERPOINT, "file_type_unsupported"),
        ("sheet.docx", EXCEL, "file_type_unsupported"),
        ("encrypted.docx", broken(WORD, "encrypted"), "file_type_unsupported"),
        ("unknown-packing.docx", broken(WORD, "unknown packing"), "file_type_unsupported"),
        ("damaged.docx", broken(WORD, "damaged"), "file_type_unsupported"),
        ("../", b"content", "file_name_missing"),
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
    other = add_upload(session, user_id, "other.txt", new_file(b"same bytes"))
    real_find_same = versioning._find_same
    checks = []

    def miss_the_first_check(s, *args):
        checks.append(1)
        return None if len(checks) == 1 else real_find_same(s, *args)

    monkeypatch.setattr(versioning, "_find_same", miss_the_first_check)
    upload = add_upload(session, user_id, "mine.txt", new_file(b"same bytes"))

    assert len(checks) == 2
    assert (upload.outcome, upload.version_id) == ("duplicate", other.version_id)
    assert session.scalars(select(db.Document.name)).all() == ["other.txt"]
    assert count(session, db.DocumentVersion) == 1
    assert stored_files() == [f"{other.version_id}.txt"]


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
        add_upload(session, user_id, "a.txt", source)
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
        add_upload(session, user_id, "a.txt", source)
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
    upload = add_upload(session, ada, "a.txt", new_file(b"content"))

    assert not delete_document(session, bob, upload.document_id)
    assert not delete_document(session, bob, uuid.uuid4())

    assert count(session, db.Document) == 1
    assert len(stored_files()) == 1


def test_a_failed_delete_keeps_the_rows_and_the_files(session, monkeypatch):
    user_id = add_user(session)
    upload = add_upload(session, user_id, "a.txt", new_file(b"content"))

    def broken_commit():
        raise OSError("database gone")

    monkeypatch.setattr(session, "commit", broken_commit)
    with pytest.raises(OSError, match="database gone"):
        delete_document(session, user_id, upload.document_id)
    monkeypatch.undo()
    session.rollback()

    assert count(session, db.Document) == 1
    assert len(stored_files()) == 1


def delete_account(s: Session, user_id: int) -> list[Path]:
    user = s.get(db.User, user_id)
    assert user is not None
    return service.delete_account(s, user, PASSWORD)


def delete_by_admin(s: Session, user_id: int) -> list[Path]:
    boss = s.scalars(select(db.User).where(db.User.role == "admin")).one()
    return admin.delete_user(s, boss, user_id)


@pytest.mark.parametrize("deleter", ["document", "account", "admin"])
def test_an_upload_that_ends_during_a_delete_leaves_no_file_without_a_row(session, deleter):
    # Right before the delete is saved, a second version is uploaded from another session. It
    # either goes with the delete or waits and is stored on its own, never a file without a row
    user_id = auth.create_user(session, "ada@example.org", "Ada", PASSWORD).id
    auth.create_user(session, "boss@example.org", "Boss", PASSWORD, "admin")
    session.commit()
    first = add_upload(session, user_id, "a.txt", new_file(b"version 1"))
    real_commit = session.commit
    errors: list[Exception] = []

    def upload_version_2():
        try:
            with db.get_sessionmaker()() as other:
                add_upload(other, user_id, "a.txt", new_file(b"version 2"))
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    def commit_after_an_upload():
        racer = threading.Thread(target=upload_version_2)
        racer.start()
        # Long enough for the upload to finish unless the delete holds the write lock
        racer.join(timeout=0.5)
        real_commit()
        racer.join()

    session.commit = commit_after_an_upload  # type: ignore[method-assign]
    if deleter == "document":
        assert delete_document(session, user_id, first.document_id)
    else:
        files = (delete_account if deleter == "account" else delete_by_admin)(session, user_id)
        session.commit()
        versioning.remove_files(files)
    session.commit = real_commit  # type: ignore[method-assign]

    versions = session.scalars(select(db.DocumentVersion)).all()
    assert stored_files() == sorted(f"{v.id}{v.suffix}" for v in versions)
    # Without the account the late upload has nowhere to go and is refused
    assert len(errors) == (0 if deleter == "document" else 1)


def test_the_cleanup_removes_only_old_files_without_a_row(session):
    user_id = add_user(session)
    kept = add_upload(session, user_id, "a.txt", new_file(b"content"))
    # A stored file that ends in .part like a temporary file must stay too
    kept_part = add_upload(session, user_id, "notes.txt", new_file(b"notes"))
    part_version = session.get(db.DocumentVersion, kept_part.version_id)
    assert part_version is not None
    txt_path = versioning.stored_path(part_version)
    part_version.suffix = ".part"
    session.commit()
    txt_path.rename(versioning.stored_path(part_version))
    folder = versioning.uploads_dir()
    orphan = folder / f"{uuid.uuid4()}.txt"
    old_part = new_file(b"left behind")
    recent_orphan = folder / f"{uuid.uuid4()}.txt"
    for path in (orphan, recent_orphan):
        path.write_bytes(b"left behind")
    two_hours_ago = time.time() - 2 * 3600
    kept_files = [folder / f"{kept.version_id}.txt", folder / f"{kept_part.version_id}.part"]
    for path in (orphan, old_part, *kept_files):
        os.utime(path, (two_hours_ago, two_hours_ago))

    assert remove_orphan_files(session) == 2

    assert stored_files() == sorted([*(p.name for p in kept_files), recent_orphan.name])
