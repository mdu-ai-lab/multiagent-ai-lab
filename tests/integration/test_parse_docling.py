# Real Docling reads one sample file of every supported type. The samples are made here, so
# the right content of each one is known and no outside files are needed. PDF and image files
# need Docling's layout, table and OCR models. The last test is the kill-and-restart test with
# real reading. Run with: uv run --group ingest pytest -m docling

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from mrag import db, parse, versioning

pytest.importorskip("docling")
pytestmark = [pytest.mark.docling, pytest.mark.usefixtures("data_dir")]

TEXT = "The data comes from Västerås in 2025."


def make_docx(path: Path) -> None:
    import docx

    document = docx.Document()
    document.add_heading("Methods", level=1)
    document.add_paragraph(TEXT)
    document.add_paragraph("first point", style="List Bullet")
    document.add_paragraph("second point", style="List Bullet")
    table = document.add_table(rows=2, cols=2)
    for row, values in zip(table.rows, (("city", "people"), ("Västerås", "160000")), strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    document.save(path)


def make_pptx(path: Path) -> None:
    import pptx

    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Quarterly results"
    slide.placeholders[1].text = TEXT
    deck.slides.add_slide(deck.slide_layouts[1]).shapes.title.text = "Next steps"
    deck.save(path)


def make_xlsx(path: Path) -> None:
    import openpyxl

    book = openpyxl.Workbook()
    sheet = book.active
    for row in (("city", "people"), ("Västerås", 160000), ("Umeå", 130000)):
        sheet.append(row)
    book.save(path)


def make_pdf(path: Path, pages: list[list[tuple[int, str]]]) -> None:
    # A small PDF with real text: each page is a list of (font size, line)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    font = 3 + 2 * len(pages)
    kids = []
    for lines in pages:
        y, parts = 750, []
        for size, line in lines:
            y -= size * 2
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            parts.append(f"BT /F1 {size} Tf 72 {y} Td ({escaped}) Tj ET")
        stream = "\n".join(parts).encode("latin-1")
        content = len(objects) + 2
        kids.append(len(objects) + 1)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    refs = " ".join(f"{kid} 0 R" for kid in kids)
    objects[1] = f"<< /Type /Pages /Kids [{refs}] /Count {len(kids)} >>".encode()
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    path.write_bytes(bytes(out))


def make_image(path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1400, 300), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=64)
    draw.text((40, 40), "Invoice 2026", fill="black", font=font)
    draw.text((40, 160), "Total 1250 kronor", fill="black", font=font)
    image.save(path)


TEXT_SAMPLES = {
    "csv": "city,people\nVästerås,160000\nUmeå,130000\n",
    "html": (
        "<html><body><h1>Methods</h1><p>" + TEXT + "</p><ul><li>first point</li>"
        "<li>second point</li></ul><table><tr><th>city</th><th>people</th></tr>"
        "<tr><td>Västerås</td><td>160000</td></tr></table></body></html>"
    ),
    "md": (
        "# Methods\n\n" + TEXT + "\n\n- first point\n- second point\n\n"
        "| city | people |\n|---|---|\n| Västerås | 160000 |\n"
    ),
    "txt": TEXT + "\n\nA second paragraph.\n",
}


def sample(tmp_path: Path, suffix: str) -> Path:
    path = tmp_path / f"sample.{suffix}"
    if suffix in TEXT_SAMPLES:
        path.write_text(TEXT_SAMPLES[suffix], encoding="utf-8")
    elif suffix == "pdf":
        make_pdf(path, [[(20, "Methods"), (11, TEXT)], [(11, "A second page with more text.")]])
    elif suffix in ("png", "jpg"):
        make_image(path)
    else:
        {"docx": make_docx, "pptx": make_pptx, "xlsx": make_xlsx}[suffix](path)
    # The same check as at upload
    parse.check_file(path, path.suffix)
    return path


def read(path: Path) -> tuple[parse.Parsed, list[parse.Block]]:
    parsed = parse.parse_file(path)
    return parsed, parse.blocks(parsed.document)


def kinds(blocks: list[parse.Block], kind: str) -> list[str]:
    return [block.text for block in blocks if block.kind == kind]


def test_word_has_its_heading_text_list_and_table(tmp_path):
    _, found = read(sample(tmp_path, "docx"))
    assert "Methods" in kinds(found, "heading") + kinds(found, "title")
    assert TEXT in kinds(found, "text")
    assert kinds(found, "list_item") == ["first point", "second point"]
    assert any("Västerås" in table and "160000" in table for table in kinds(found, "table"))


def test_powerpoint_has_its_slides_as_pages(tmp_path):
    parsed, found = read(sample(tmp_path, "pptx"))
    assert parsed.pages == 2
    texts = {block.text: block.page for block in found}
    assert texts["Quarterly results"] == 1 and texts["Next steps"] == 2
    assert any(TEXT in text for text in texts)


@pytest.mark.parametrize("suffix", ["xlsx", "csv"])
def test_tables_keep_their_cells(tmp_path, suffix):
    _, found = read(sample(tmp_path, suffix))
    tables = kinds(found, "table")
    assert len(tables) == 1
    assert all(word in tables[0] for word in ("city", "Västerås", "160000", "Umeå"))


@pytest.mark.parametrize("suffix", ["html", "md"])
def test_web_and_markdown_pages_have_their_structure(tmp_path, suffix):
    _, found = read(sample(tmp_path, suffix))
    assert "Methods" in kinds(found, "heading") + kinds(found, "title")
    assert TEXT in kinds(found, "text")
    assert kinds(found, "list_item") == ["first point", "second point"]
    assert any("Västerås" in table for table in kinds(found, "table"))


def test_plain_text_keeps_its_paragraphs(tmp_path):
    _, found = read(sample(tmp_path, "txt"))
    assert [block.text for block in found] == [TEXT, "A second paragraph."]


def test_a_pdf_has_its_text_on_the_right_pages(tmp_path):
    parsed, found = read(sample(tmp_path, "pdf"))
    assert parsed.pages == 2
    pages = {block.text: block.page for block in found}
    assert pages.get("Methods") == 1 and pages.get(TEXT) == 1
    assert pages.get("A second page with more text.") == 2


@pytest.mark.parametrize("suffix", ["png", "jpg"])
def test_an_image_is_read_with_ocr(tmp_path, suffix):
    parsed, found = read(sample(tmp_path, suffix))
    text = " ".join(block.text for block in found)
    assert parsed.pages == 1
    assert "Invoice 2026" in text and "1250" in text


def test_a_pdf_with_too_many_pages_is_refused_before_reading(tmp_path, monkeypatch):
    monkeypatch.setenv("MRAG_MAX_PAGES", "1")
    from mrag import config

    config.get_settings.cache_clear()
    with pytest.raises(parse.ParseError, match="file_too_many_pages"):
        parse.parse_file(sample(tmp_path, "pdf"))


def easyocr_cache(monkeypatch, tmp_path):
    # A model cache with stand-in model files and their checksums
    import hashlib

    folder = tmp_path / "easyocr"
    folder.mkdir()
    models = {}
    for name in ("detector.pth", "reader.pth"):
        (folder / name).write_bytes(name.encode())
        models[name] = hashlib.sha256(name.encode()).hexdigest()
    monkeypatch.setattr(parse, "EASYOCR_MODELS", models)
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    monkeypatch.delenv("EASYOCR_MODULE_PATH", raising=False)
    monkeypatch.delenv("CFFIXED_USER_HOME", raising=False)
    return folder


@pytest.mark.parametrize("engine", ["rapidocr", "easyocr", "ocrmac"])
def test_the_ocr_engine_setting_chooses_the_engine(monkeypatch, tmp_path, engine):
    from mrag import config

    folder = easyocr_cache(monkeypatch, tmp_path)
    monkeypatch.setenv("MRAG_OCR_ENGINE", engine)
    config.get_settings.cache_clear()
    try:
        options = parse.pipeline_options(config.get_settings().ocr_engine)
        assert options.ocr_options.kind == engine
        assert options.layout_options.model_spec.revision == parse.LAYOUT_REVISION
        if engine == "easyocr":
            # Its models and its own folder are in the model cache and it downloads nothing
            assert options.ocr_options.model_storage_directory == str(folder)
            assert options.ocr_options.download_enabled is False
            assert os.environ["EASYOCR_MODULE_PATH"] == str(folder)
        if engine == "ocrmac":
            # macOS keeps its cache of compiled models under this folder
            assert os.environ["CFFIXED_USER_HOME"] == str(tmp_path / "macos")
            assert (tmp_path / "macos").is_dir()
    finally:
        config.get_settings.cache_clear()
    with pytest.raises(ValueError, match="unknown OCR engine"):
        parse.ocr_options("tesseract")


def test_a_changed_or_missing_easyocr_model_is_never_loaded(monkeypatch, tmp_path):
    from mrag import config

    folder = easyocr_cache(monkeypatch, tmp_path)
    config.get_settings.cache_clear()
    try:
        (folder / "reader.pth").write_bytes(b"changed")
        with pytest.raises(RuntimeError, match="missing or changed"):
            parse.ocr_options("easyocr")
        (folder / "reader.pth").unlink()
        with pytest.raises(RuntimeError, match="missing or changed"):
            parse.ocr_options("easyocr")
    finally:
        config.get_settings.cache_clear()


def test_a_damaged_file_is_unreadable(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4\nthis is not a real pdf")
    with pytest.raises(parse.ParseError, match="file_unreadable"):
        parse.parse_file(path)


def test_a_file_read_only_in_part_is_never_kept_as_read(tmp_path, monkeypatch):
    # Docling reports some pages as failed. Stand-in converter, so no models are needed
    from docling.datamodel.base_models import ConversionStatus

    class Result:
        status = ConversionStatus.PARTIAL_SUCCESS
        errors = ("page 2 failed",)

    class Converter:
        def convert(self, *args, **kwargs):
            return Result()

    monkeypatch.setattr(parse, "_converter", Converter)
    with pytest.raises(parse.ParseError, match="file_partly_unreadable"):
        parse.parse_file(sample(tmp_path, "txt"))


# The kill-and-restart test with real reading: a worker is killed while Docling reads the pages
# of a long PDF and a new worker, started at once, reads it to the end. The worker writes a
# marker file when Docling's layout model gets its first pages, so the kill comes during real
# reading and not while packages or models still load
WORKER = """
import sys
from datetime import timedelta
from pathlib import Path
from docling.models.stages.layout.layout_object_detection_model import (
    LayoutObjectDetectionModel,
)
from mrag.worker import Worker, read_file

marker = Path(sys.argv[1])
predict_layout = LayoutObjectDetectionModel.predict_layout

def predict_layout_with_marker(self, *args, **kwargs):
    marker.touch()
    return predict_layout(self, *args, **kwargs)

LayoutObjectDetectionModel.predict_layout = predict_layout_with_marker
Worker(read_file, heartbeat_every=0.2, stale_check_every=0.2,
       stale_after=timedelta(seconds=2), idle_wait=0.1).run()
"""


def start_worker(marker: Path) -> subprocess.Popen[bytes]:
    return subprocess.Popen([sys.executable, "-c", WORKER, str(marker)], env=os.environ)


def wait_for(check, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.05)


def test_a_file_being_read_by_a_killed_worker_is_read_after_an_immediate_restart(session, tmp_path):
    pages = [[(16, f"Page {n}"), (11, TEXT)] for n in range(1, 41)]
    path = tmp_path / "long.pdf"
    make_pdf(path, pages)
    user = db.User(email="ada@example.org", name="Ada", password_hash="h")
    session.add(user)
    session.commit()
    source = versioning.temp_upload_path()
    source.write_bytes(path.read_bytes())
    upload = versioning.add_upload(session, user.id, "long.pdf", source)
    first_marker, second_marker = tmp_path / "first", tmp_path / "second"

    def job() -> db.Job:
        session.expire_all()
        found = session.get(db.Job, upload.job_id)
        assert found is not None
        return found

    first = start_worker(first_marker)
    try:
        wait_for(first_marker.exists, 600)
    finally:
        first.send_signal(signal.SIGKILL)
        first.wait()
    # Killed while Docling read the pages: nothing was saved
    assert job().status == "parsing"
    assert session.get(db.ParsedVersion, upload.version_id) is None

    second = start_worker(second_marker)
    try:
        wait_for(lambda: job().status in ("done", "failed"), 600)
    finally:
        second.terminate()
        second.wait()

    assert (job().status, job().attempts) == ("done", 2)
    assert second_marker.exists()
    parsed = session.get(db.ParsedVersion, upload.version_id)
    assert parsed is not None and parsed.pages == 40
    found = {block.text: block.page for block in parse.blocks(parsed.document)}
    assert found.get("Page 1") == 1 and found.get("Page 40") == 40
