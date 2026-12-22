# OCR test: compares the engines that read scanned pages on the character error rate and the
# time per page. It chooses the engine for the ocr_engine setting by a rule fixed before any
# engine read the pages (choose() below).
# Each engine in Docling reads every page with the same settings as the upload worker
# (mrag.parse), so the time per page also covers the layout and table models. The recognised
# lines and the true text are put in reading order by the same rule (reading_order()), so the
# engines are compared on equal terms.
# Two page sets, always scored apart:
#   cord: the 100 CORD validation receipts. The test receipts stay unused for the extraction
#         test. Regions CORD marks as "don't care", rows of repeated symbols (such as -----)
#         and everything outside the receipt are painted white before any engine reads them,
#         because they are not in CORD's true text. Only some receipts mark their separator
#         rows, so runs of three or more equal symbols are left out of both texts when the
#         receipts are scored: reading them neither helps nor hurts an engine.
#   sv:   20 Swedish pages made from SweFAQ answers (train split), printed in Times New Roman
#         and Arial and made to look scanned (slight tilt, blur, noise and JPEG loss).
# The document vision model reads the same pages on Kaggle with benchmarks/ocr_vision.py, which
# writes its reads in the same form (reads/vision.jsonl). Its times come from other hardware,
# so they are kept apart from the Mac times and it can't be chosen.
# Every read records whether the conversion was complete, partial or failed. Such pages stay in
# the scores with the text they gave (none for a failed page). The scores count the empty,
# partial and failed pages of each set apart.
# Not part of the platform package. Run from the repo root with:
#   uv run --group ingest python benchmarks/ocr_test.py pages
#   uv run --group ingest --group ocr-test python benchmarks/ocr_test.py read --engine rapidocr
#   uv run python benchmarks/ocr_test.py score

import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import re
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mrag.config import PROJECT_ROOT

CORD_FILE = PROJECT_ROOT / "data/public/cord/validation-00000-of-00001.parquet"
SWEFAQ_FILE = (
    PROJECT_ROOT / "data/public/swefaq/SuperLim-2.0.5/SuperLim-2.0.5/swefaq/swefaq_train.jsonl"
)
FONTS = (
    Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
)
PAGES_DIR = PROJECT_ROOT / "data/ocr-test"
RESULTS_FILE = PROJECT_ROOT / "results" / "ocr_test.csv"
SETS = ("cord", "sv")
# The engines in Docling read the pages here. The vision model reads them on Kaggle
DOCLING_ENGINES = ("rapidocr", "easyocr", "ocrmac")
ENGINES = (*DOCLING_ENGINES, "vision")
# Docling's outcome of a conversion, in the words of the reads files. Anything else is "failed"
STATUS = {"success": "complete", "partial_success": "partial"}
# Counted apart for each set: a complete conversion without text, a partial and a failed one
OUTCOMES = ("empty", "partial", "failed")

# The Swedish pages: A4 at 200 dots per inch, about 11.5 point text
SWEDISH_PAGES = 20
PAGE_SIZE = (1654, 2339)
MARGIN = 150
FONT_SIZE = 32
LINE_HEIGHT = 46
SEED = 20261221

# The rule that chooses the engine, fixed on 21 December 2026 before the full run:
# 1. Only an engine that runs on the Mac can be chosen. Its median time per Swedish A4
#    page on the Mac must be at most MAX_SECONDS.
#    The first version used the median over all 120 pages with a limit of 10 seconds. A trial
#    of RapidOCR on 5 pages showed that the 100 small receipts decide that median, so a slow
#    engine on full pages would still pass. Rule 1 was changed after that trial and before
#    any other engine read a page. RapidOCR passes under both versions (about 12 seconds per
#    A4 page in the trial). The median over all pages is still reported.
# 2. Its score is the mean of its character error rates on cord and sv, so the Swedish pages
#    count as much as the receipts.
# 3. The lowest score wins. When the next engine's score is within CLOSE of it, the faster of
#    the two on the Mac wins.
MAX_SECONDS = 20.0
CLOSE = 0.005
RESAMPLES = 1000
# A separator row on a receipt, such as ------, ====== or - - - -
SEPARATOR = re.compile(r"([^\w\s])(?:[ \t]*\1){2,}")


@dataclass(frozen=True)
class Piece:
    text: str
    # left, top, right, bottom in pixels, measured from the top left corner
    box: tuple[float, float, float, float]


def middle(piece: Piece) -> float:
    return (piece.box[1] + piece.box[3]) / 2


def reading_order(pieces: list[Piece]) -> str:
    # Rows from top to bottom, pieces in a row from left to right. A piece joins a row when
    # its middle lies within half the usual piece height of the row's middle
    if not pieces:
        return ""
    half = statistics.median(p.box[3] - p.box[1] for p in pieces) / 2
    rows: list[list[Piece]] = []
    for piece in sorted(pieces, key=middle):
        if rows and abs(middle(piece) - statistics.mean(map(middle, rows[-1]))) <= half:
            rows[-1].append(piece)
        else:
            rows.append([piece])
    return "\n".join(" ".join(p.text for p in sorted(row, key=lambda p: p.box[0])) for row in rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_lines(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))


def read_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


# Making the pages


def corners(quad: dict[str, float]) -> list[tuple[float, float]]:
    return [(quad[f"x{i}"], quad[f"y{i}"]) for i in range(1, 5)]


def outline(quad: dict[str, float]) -> tuple[float, float, float, float]:
    xs, ys = zip(*corners(quad), strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def receipt_page(image: Any, truth: dict[str, Any]) -> tuple[Any, str]:
    from PIL import Image, ImageDraw

    page = image.convert("RGB")
    draw = ImageDraw.Draw(page)
    if truth.get("roi"):
        outside = Image.new("L", page.size, 255)
        ImageDraw.Draw(outside).polygon(corners(truth["roi"]), fill=0)
        page.paste((255, 255, 255), mask=outside)
    for group in truth.get("dontcare") or []:
        for quad in group:
            draw.polygon(corners(quad), fill="white")
    for row in truth.get("repeating_symbol") or []:
        for word in row:
            draw.polygon(corners(word["quad"]), fill="white")
    words = [
        Piece(word["text"], outline(word["quad"]))
        for line in truth["valid_line"]
        for word in line["words"]
    ]
    return page, reading_order(words)


def cord_pages(folder: Path) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq
    from PIL import Image

    pages = []
    for number, row in enumerate(pq.read_table(CORD_FILE).to_pylist()):
        image = Image.open(io.BytesIO(row["image"]["bytes"]))
        page, text = receipt_page(image, json.loads(row["ground_truth"]))
        name = f"cord-{number:03d}.png"
        page.save(folder / name)
        pages.append({"id": f"cord:{number}", "set": "cord", "file": name, "text": text})
    return pages


def swedish_texts() -> list[str]:
    # Each distinct SweFAQ answer once, in file order, as one paragraph
    seen: dict[str, None] = {}
    for record in read_lines(SWEFAQ_FILE):
        for answer in record["candidate_answers"]:
            seen.setdefault(" ".join(answer.split()), None)
    return [text for text in seen if text]


def wrap(paragraph: str, font: Any, width: int) -> list[str]:
    lines: list[str] = []
    for word in paragraph.split():
        if lines and font.getlength(f"{lines[-1]} {word}") <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def looks_scanned(page: Any, rng: random.Random) -> Any:
    import numpy as np
    from PIL import Image, ImageFilter

    page = page.rotate(rng.uniform(-1.0, 1.0), resample=Image.Resampling.BICUBIC, fillcolor=255)
    page = page.filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 1.0)))
    noise = np.random.default_rng(rng.randrange(2**32)).normal(0, 12, (page.height, page.width))
    page = Image.fromarray(np.clip(np.asarray(page, dtype=float) + noise, 0, 255).astype("uint8"))
    lossy = io.BytesIO()
    page.save(lossy, "JPEG", quality=rng.randint(40, 60))
    return Image.open(lossy).convert("L")


def swedish_pages(folder: Path) -> list[dict[str, Any]]:
    from PIL import Image, ImageDraw, ImageFont

    rng = random.Random(SEED)
    paragraphs = iter(swedish_texts())
    width = PAGE_SIZE[0] - 2 * MARGIN
    rows = (PAGE_SIZE[1] - 2 * MARGIN) // LINE_HEIGHT
    pages = []
    for number in range(SWEDISH_PAGES):
        font = ImageFont.truetype(str(FONTS[number % len(FONTS)]), FONT_SIZE)
        lines: list[str] = []
        # Whole paragraphs with an empty line between them, until the page is full
        while len(lines) < rows:
            paragraph = wrap(next(paragraphs), font, width)
            lines += ([""] if lines else []) + paragraph
        lines = lines[:rows]
        page = Image.new("L", PAGE_SIZE, 255)
        draw = ImageDraw.Draw(page)
        for row, line in enumerate(lines):
            draw.text((MARGIN, MARGIN + row * LINE_HEIGHT), line, font=font, fill=20)
        name = f"sv-{number:02d}.png"
        looks_scanned(page, rng).save(folder / name)
        text = "\n".join(line for line in lines if line)
        pages.append({"id": f"sv:{number}", "set": "sv", "file": name, "text": text})
    return pages


def make_pages(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    pages = cord_pages(folder) + swedish_pages(folder)
    write_lines(folder / "pages.jsonl", pages)
    sources = {
        "cord": {"file": CORD_FILE.name, "sha256": sha256(CORD_FILE)},
        "swefaq": {"file": SWEFAQ_FILE.name, "sha256": sha256(SWEFAQ_FILE)},
        "fonts": [font.name for font in FONTS],
        "seed": SEED,
    }
    (folder / "sources.json").write_text(json.dumps(sources, indent=2) + "\n")
    print(f"{len(pages)} pages in {folder}")


# Reading the pages


def machine() -> str:
    # The kind of computer, never its name
    return f"{platform.system()} {platform.machine()}"


def docling_reader(engine: str) -> Any:
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter, ImageFormatOption

    from mrag import parse

    parse.use_model_cache()
    options = parse.pipeline_options(engine)
    # Keeps the recognised lines with their boxes after the page is read
    options.generate_parsed_pages = True
    converter = DocumentConverter(
        allowed_formats=[InputFormat.IMAGE],
        format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)},
    )

    def read(path: Path) -> tuple[str, str, list[str]]:
        # The text, the outcome (complete, partial or failed) and Docling's error messages
        result = converter.convert(path, raises_on_error=False)
        status = STATUS.get(result.status.value, "failed")
        errors = [error.error_message for error in result.errors]
        if not result.pages or result.pages[0].parsed_page is None:
            return "", status, errors
        page = result.pages[0]
        pieces = []
        for cell in page.parsed_page.textline_cells:
            if cell.from_ocr and cell.text.strip():
                box = cell.rect.to_bounding_box().to_top_left_origin(page.size.height)
                pieces.append(Piece(cell.text, box.as_tuple()))
        return reading_order(pieces), status, errors

    return read


def read_pages(engine: str, folder: Path) -> None:
    read = docling_reader(engine)
    pages = read_lines(folder / "pages.jsonl")
    out = folder / "reads" / f"{engine}.jsonl"
    # A stopped run continues where it stopped
    done = {r["id"] for r in read_lines(out)} if out.exists() else set()
    if len(done) < len(pages):
        # One warm-up read, so loading the models does not count as reading time
        read(folder / pages[0]["file"])
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a") as handle:
        for page in pages:
            if page["id"] in done:
                continue
            started = time.perf_counter()
            text, status, errors = read(folder / page["file"])
            seconds = time.perf_counter() - started
            record = {"id": page["id"], "text": text, "seconds": round(seconds, 3)}
            record |= {"status": status, "errors": errors, "machine": machine()}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            empty = " (no text)" if status == "complete" and not text.strip() else ""
            print(f"{page['id']} {seconds:.1f} s {status}{empty}")


# Scoring and choosing


def pooled_interval(counts: list[tuple[int, int]], seed: int = 0) -> tuple[float, float]:
    # 95% interval of the pooled rate: the pages are drawn again with replacement
    rng = random.Random(seed)
    rates = sorted(
        sum(e for e, _ in draw) / max(sum(n for _, n in draw), 1)
        for draw in (rng.choices(counts, k=len(counts)) for _ in range(RESAMPLES))
    )
    return rates[math.floor(0.025 * (RESAMPLES - 1))], rates[math.ceil(0.975 * (RESAMPLES - 1))]


def comparable(text: str, name: str) -> str:
    return SEPARATOR.sub(" ", text) if name == "cord" else text


def score_engine(
    pages: list[dict[str, Any]], reads: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    from mrag.eval_metrics import character_errors

    missing = [p["id"] for p in pages if p["id"] not in reads]
    if missing:
        raise SystemExit(f"{len(missing)} pages are not read yet, for example {missing[0]}")
    # Reported only: rule 1 of choose() uses the Swedish pages
    overall = round(statistics.median(reads[p["id"]]["seconds"] for p in pages), 2)
    rows = []
    for name in SETS:
        part = [p for p in pages if p["set"] == name]
        counts = [
            character_errors(comparable(reads[p["id"]]["text"], name), comparable(p["text"], name))
            for p in part
        ]
        low, high = pooled_interval(counts)
        found = [reads[p["id"]] for p in part]
        seconds = [r["seconds"] for r in found]
        rows.append(
            {
                "set": name,
                "pages": len(part),
                "empty": sum(r["status"] == "complete" and not r["text"].strip() for r in found),
                "partial": sum(r["status"] == "partial" for r in found),
                "failed": sum(r["status"] == "failed" for r in found),
                "characters": sum(n for _, n in counts),
                "cer": round(sum(e for e, _ in counts) / sum(n for _, n in counts), 4),
                "cer_low": round(low, 4),
                "cer_high": round(high, 4),
                "seconds_median": round(statistics.median(seconds), 2),
                "seconds_all_median": overall,
                "machine": reads[part[0]["id"]]["machine"],
            }
        )
    return rows


def choose(results: dict[str, list[dict[str, Any]]]) -> str | None:
    # The fixed rule from the top of this file. Returns None when no engine qualifies
    eligible = {}
    for engine, rows in results.items():
        on_mac = all(r["machine"].startswith("Darwin") for r in rows)
        seconds = next(r["seconds_median"] for r in rows if r["set"] == "sv")
        if engine != "vision" and on_mac and seconds <= MAX_SECONDS:
            eligible[engine] = (statistics.mean(r["cer"] for r in rows), seconds)
    ranked = sorted(eligible, key=lambda e: eligible[e])
    if not ranked:
        return None
    best = ranked[0]
    if len(ranked) > 1 and eligible[ranked[1]][0] - eligible[best][0] <= CLOSE:
        best = min(ranked[:2], key=lambda e: eligible[e][1])
    return best


def score(folder: Path, log: bool) -> None:
    pages = read_lines(folder / "pages.jsonl")
    results = {}
    for engine in ENGINES:
        path = folder / "reads" / f"{engine}.jsonl"
        if path.exists():
            results[engine] = score_engine(pages, {r["id"]: r for r in read_lines(path)})
    if not results:
        raise SystemExit("no engine has read the pages yet")
    winner = choose(results)
    columns = ["engine", "set", "pages", *OUTCOMES, "characters", "cer", "cer_low", "cer_high"]
    columns += ["seconds_median", "seconds_all_median", "machine"]
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    with RESULTS_FILE.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for engine, rows in results.items():
            writer.writerows({"engine": engine} | row for row in rows)
    print(RESULTS_FILE.read_text())
    print(f"chosen engine: {winner or 'none qualifies'}")
    if log:
        log_run(folder, results, winner)


def log_run(folder: Path, results: dict[str, list[dict[str, Any]]], winner: str | None) -> None:
    from mrag import tracing

    if not tracing.setup() or not tracing.server_reachable():
        raise SystemExit("logging needs the mac profile and its MLflow (make mlflow on the Mac)")
    sources = json.loads((folder / "sources.json").read_text())
    datasets = {"cord": sources["cord"]["sha256"][:12], "swefaq": sources["swefaq"]["sha256"][:12]}
    with tracing.run("ocr_test", datasets=datasets, profile_models=False):
        import mlflow

        mlflow.log_params({"ocr_test.engines": ", ".join(results), "ocr_test.chosen": winner})
        metrics = {
            f"{engine}.{row['set']}.{key}": float(row[key])
            for engine, rows in results.items()
            for row in rows
            for key in ("cer", "cer_low", "cer_high", "seconds_median", *OUTCOMES)
        }
        tracing.log_results(metrics, [RESULTS_FILE, folder / "sources.json"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OCR test: error rate and time per page")
    parser.add_argument("--folder", type=Path, default=PAGES_DIR)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pages", help="make the page images and their true text")
    reading = commands.add_parser("read", help="read every page with one engine in Docling")
    reading.add_argument("--engine", choices=DOCLING_ENGINES, required=True)
    scoring = commands.add_parser("score", help="score the engines and choose one")
    scoring.add_argument("--no-log", action="store_true", help="do not log the run in MLflow")
    args = parser.parse_args(argv)
    if args.command == "pages":
        make_pages(args.folder)
    elif args.command == "read":
        read_pages(args.engine, args.folder)
    else:
        score(args.folder, log=not args.no_log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
