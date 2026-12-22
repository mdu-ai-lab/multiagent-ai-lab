# Reads uploaded files with Docling into one common format. Docling's own JSON of a file (pages,
# boxes, reading order and tables) is what the upload worker saves. blocks() turns it into the
# common format every later part reads: titles, headings, text, list items, tables, figures and
# captions, each with its page.
# Docling is only in the ingest package group (uv sync --group ingest), so it is imported inside
# the functions that need it. The file type check at upload needs no Docling.

import codecs
import hashlib
import logging
import lzma
import os
import sys
import zipfile
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from mrag.config import get_settings

log = logging.getLogger(__name__)

# The file types users may upload and the bytes each one starts with. Older Office files
# (.doc, .ppt, .xls) are not on the list
ZIP_START = b"PK\x03\x04"
BINARY_START = {
    ".pdf": b"%PDF-",
    ".docx": ZIP_START,
    ".pptx": ZIP_START,
    ".xlsx": ZIP_START,
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}
# An Office file is a zip archive whose list of parts names its main part
OFFICE_MAIN_PART = {
    ".docx": "wordprocessingml.document.main+xml",
    ".pptx": "presentationml.presentation.main+xml",
    ".xlsx": "spreadsheetml.sheet.main+xml",
}
OFFICE_PART_LIST = "[Content_Types].xml"
# What Python's zip reader raises for a damaged, encrypted or unusually packed archive
ARCHIVE_ERRORS = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    KeyError,
    OSError,
    EOFError,
    RuntimeError,
    NotImplementedError,
    ValueError,
    zlib.error,
    lzma.LZMAError,
)
TEXT_TYPES = {".csv", ".html", ".htm", ".md", ".markdown", ".txt"}
SUFFIXES = set(BINARY_START) | TEXT_TYPES
# Text files in UTF-16 or UTF-32 start with a byte order mark. Docling decodes them
# (the UTF-16 little endian mark also starts the UTF-32 one)
WIDE_TEXT_MARKS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE, codecs.BOM_UTF32_BE)

# The layout model at a fixed commit, so the same file is always read the same way. The table
# model comes at the fixed tag Docling itself asks for
LAYOUT_REVISION = "8f39ad3c0b4c58e9c2d2c84a38465abf757272d8"
# OCR for scanned pages and images in Swedish and English, by the engine in the ocr_engine
# setting. A RapidOCR model reads one language: its Swedish model also reads English letters
OCR_LANGUAGE = "iso:sv"
EASYOCR_LANGUAGES = ["sv", "en"]
MAC_LANGUAGES = ["sv-SE", "en-US"]
# EasyOCR's model files for Swedish and English, fetched from its release pages, with their
# SHA-256. EasyOCR loads them with Python's pickle, which can run code, so a changed file is
# never loaded
EASYOCR_MODELS = {
    "craft_mlt_25k.pth": "4a5efbfb48b4081100544e75e1e2b57f8de3d84f213004b14b85fd4b3748db17",
    "latin_g2.pth": "aaa95be1c4a9cb3496879bed7c520886ce1164f89e026f0c54488394e74e8c55",
}

# Docling item labels and the kind each one gets in the common format. Labels not listed
# (form fields, checkboxes and similar) are kept as text
KINDS = {
    "title": "title",
    "section_header": "heading",
    "list_item": "list_item",
    "table": "table",
    "picture": "figure",
    "chart": "figure",
    "caption": "caption",
}


class ParseError(Exception):
    # The message is an error code. The chat page shows its text (err_<code> in translations.py)
    pass


@dataclass(frozen=True)
class Block:
    kind: str
    text: str
    # Empty for files without pages (Word, CSV, HTML, Markdown and text). Docling counts each
    # Excel sheet and each PowerPoint slide as a page
    page: int | None
    # The level of a heading, 0 for everything else
    level: int


@dataclass(frozen=True)
class Parsed:
    pages: int
    # Docling's JSON of the file
    document: dict[str, Any]


def check_file(path: Path, suffix: str) -> None:
    # The type check at upload: a known file ending and content that fits it. Docling checks
    # the rest when it reads the file
    if suffix not in SUFFIXES:
        raise ParseError("file_type_unsupported")
    with path.open("rb") as file:
        start = file.read(4096)
    if suffix in TEXT_TYPES:
        fits = _looks_like_text(start)
    else:
        fits = start.startswith(BINARY_START[suffix])
        if fits and suffix in OFFICE_MAIN_PART:
            fits = _office_main_part(path) == OFFICE_MAIN_PART[suffix]
    if not fits:
        raise ParseError("file_type_unsupported")


def _looks_like_text(start: bytes) -> bool:
    # Not a known binary type under a text ending. Zero bytes appear only in UTF-16 and UTF-32
    # text. The encoding itself is left to Docling
    if any(start.startswith(signature) for signature in BINARY_START.values()):
        return False
    return b"\x00" not in start or start.startswith(WIDE_TEXT_MARKS)


def _office_main_part(path: Path) -> str | None:
    # Reads only the archive's list of parts, never unpacks the rest
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo(OFFICE_PART_LIST)
            if info.file_size > 1024 * 1024:
                return None
            parts = archive.read(info).decode("utf-8", "replace")
    except ARCHIVE_ERRORS:
        return None
    return next((main for main in OFFICE_MAIN_PART.values() if main in parts), None)


def parse_file(path: Path) -> Parsed:
    from docling.datamodel.base_models import ConversionStatus

    limit = get_settings().max_pages
    if path.suffix.lower() == ".pdf" and _pdf_pages(path) > limit:
        raise ParseError("file_too_many_pages")
    result = _converter().convert(path, raises_on_error=False, max_num_pages=limit)
    if result.status != ConversionStatus.SUCCESS:
        log.warning("%s could not be read: %s %s", path.name, result.status, result.errors)
        # A file read only in part is never kept as if it were whole
        if result.status == ConversionStatus.PARTIAL_SUCCESS:
            raise ParseError("file_partly_unreadable")
        raise ParseError("file_unreadable")
    document = result.document
    return Parsed(pages=len(document.pages), document=document.export_to_dict())


def blocks(document: dict[str, Any]) -> list[Block]:
    # The common format, in reading order. Page headers and footers are left out
    from docling_core.types.doc import DoclingDocument, PictureItem, TableItem, TextItem

    doc = DoclingDocument.model_validate(document)
    found = []
    for item, _ in doc.iterate_items():
        kind = KINDS.get(str(item.label), "text")
        if isinstance(item, TableItem):
            text = item.export_to_markdown(doc)
        elif isinstance(item, PictureItem):
            text = item.caption_text(doc)
        elif isinstance(item, TextItem):
            text = item.text
        else:
            continue
        page = item.prov[0].page_no if item.prov else None
        level = getattr(item, "level", 0) if kind == "heading" else 0
        found.append(Block(kind, text, page, level))
    return found


def _pdf_pages(path: Path) -> int:
    import pypdfium2

    try:
        pdf = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError:
        raise ParseError("file_unreadable") from None
    try:
        return len(pdf)
    finally:
        pdf.close()


def use_model_cache() -> None:
    # Docling downloads its models through the Hugging Face library. They must go to the
    # configured cache (HF_HOME in .env) and nowhere else, never to the default folder in the
    # home directory. The library reads its settings once when it is first imported
    hf_home = get_settings().hf_home
    if hf_home is None:
        raise RuntimeError("HF_HOME is not set, so Docling's models have no cache folder")
    if not hf_home.is_dir():
        # Never created here: a missing disk would put the folder on another disk
        raise RuntimeError(
            f"The model cache folder {hf_home} does not exist (is its disk connected?)"
        )
    os.environ["HF_HOME"] = str(hf_home)
    from huggingface_hub import constants

    # Other settings (HF_HUB_CACHE, HF_XET_CACHE and similar) can point outside HF_HOME
    used = (
        constants.HF_HOME,
        constants.HF_HUB_CACHE,
        constants.HF_XET_CACHE,
        constants.HF_ASSETS_CACHE,
    )
    for folder in used:
        if not Path(folder).resolve().is_relative_to(hf_home.resolve()):
            raise RuntimeError(f"The Hugging Face library would use {folder}, outside HF_HOME")


def model_folder(name: str) -> Path:
    hf_home = get_settings().hf_home
    if hf_home is None:
        raise RuntimeError("HF_HOME is not set, so the OCR engine has no cache folder")
    return hf_home / name


def easyocr_folder() -> Path:
    # EasyOCR's models and the folder it always creates stay in the model cache, never in
    # the home folder (its default)
    folder = model_folder("easyocr")
    # EasyOCR reads this once, when it is first imported
    os.environ["EASYOCR_MODULE_PATH"] = str(folder)
    loaded = sys.modules.get("easyocr.config")
    if loaded is not None and Path(loaded.MODULE_PATH).resolve() != folder.resolve():
        raise RuntimeError(f"EasyOCR was imported earlier with the folder {loaded.MODULE_PATH}")
    for name, digest in EASYOCR_MODELS.items():
        path = folder / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"EasyOCR's model file {path} is missing or changed")
    return folder


def ocr_options(engine: str) -> Any:
    from docling.datamodel.pipeline_options import EasyOcrOptions, OcrMacOptions, RapidOcrOptions

    if engine == "rapidocr":
        return RapidOcrOptions(backend="torch", lang=[OCR_LANGUAGE])
    if engine == "easyocr":
        folder = easyocr_folder()
        return EasyOcrOptions(
            lang=EASYOCR_LANGUAGES, model_storage_directory=str(folder), download_enabled=False
        )
    if engine == "ocrmac":
        # The text recognition built into macOS. It needs no model files. macOS keeps a
        # cache of its compiled models under the program's home folder. This moves that home
        # folder, for macOS's own parts only, into the model cache. It works when it is set
        # before the text recognition first runs
        home = model_folder("macos")
        home.mkdir(exist_ok=True)
        os.environ["CFFIXED_USER_HOME"] = str(home)
        return OcrMacOptions(lang=MAC_LANGUAGES)
    raise ValueError(f"unknown OCR engine {engine}")


def pipeline_options(engine: str) -> Any:
    # The settings for PDFs and images, shared by the upload worker and the OCR test
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    options = PdfPipelineOptions(
        do_ocr=True, ocr_options=ocr_options(engine), do_table_structure=True
    )
    spec = options.layout_options.model_spec
    options.layout_options.model_spec = spec.model_copy(update={"revision": LAYOUT_REVISION})
    return options


@lru_cache
def _converter() -> Any:
    # Built once per worker. The models load when the first PDF or image is read
    use_model_cache()
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption

    options = pipeline_options(get_settings().ocr_engine)
    return DocumentConverter(
        allowed_formats=[
            InputFormat.PDF,
            InputFormat.IMAGE,
            InputFormat.DOCX,
            InputFormat.PPTX,
            InputFormat.XLSX,
            InputFormat.CSV,
            InputFormat.HTML,
            InputFormat.MD,
        ],
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=options),
            InputFormat.IMAGE: ImageFormatOption(pipeline_options=options),
        },
    )
