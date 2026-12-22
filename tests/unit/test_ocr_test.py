# Unit tests for benchmarks/ocr_test.py: the reading order, the painted receipt regions, the
# scores and the fixed rule that chooses the engine. No OCR engine runs here.

import importlib.util

import pytest
from PIL import Image

from mrag.config import PROJECT_ROOT

# benchmarks/ is a tools folder, not a package, so the script is loaded from its file path
spec = importlib.util.spec_from_file_location(
    "ocr_test", PROJECT_ROOT / "benchmarks" / "ocr_test.py"
)
ocr_test = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ocr_test)
Piece = ocr_test.Piece


def quad(left, top, right, bottom):
    return {"x1": left, "y1": top, "x2": right, "y2": top, "x3": right, "y3": bottom,
            "x4": left, "y4": bottom}  # fmt: skip


def test_reading_order_puts_rows_top_down_and_pieces_left_to_right():
    pieces = [
        Piece("16,500", (300, 12, 360, 32)),
        Piece("TOTAL", (10, 60, 80, 80)),
        # A little lower than its neighbour (a tilted line) but in the same row
        Piece("1 REAL GANACHE", (10, 16, 200, 36)),
        Piece("30,000", (300, 58, 360, 78)),
    ]
    assert ocr_test.reading_order(pieces) == "1 REAL GANACHE 16,500\nTOTAL 30,000"
    assert ocr_test.reading_order([]) == ""


def test_receipt_page_paints_regions_without_true_text_white():
    image = Image.new("RGB", (100, 100), (0, 0, 0))
    truth = {
        "roi": quad(10, 10, 90, 90),
        "dontcare": [[quad(20, 20, 30, 30)]],
        "repeating_symbol": [[{"quad": quad(40, 40, 80, 45), "text": "-"}]],
        "valid_line": [
            {"words": [{"text": "TOTAL", "quad": quad(20, 60, 50, 70)}]},
            {"words": [{"text": "1", "quad": quad(20, 50, 25, 58)}]},
            {"words": [{"text": "TEA", "quad": quad(30, 50, 45, 58)}]},
        ],
    }
    page, text = ocr_test.receipt_page(image, truth)
    white, black = (255, 255, 255), (0, 0, 0)
    assert page.getpixel((5, 5)) == white  # outside the receipt
    assert page.getpixel((25, 25)) == white  # a "don't care" region
    assert page.getpixel((60, 42)) == white  # a row of repeated symbols
    assert page.getpixel((35, 65)) == black  # true text stays
    assert text == "1 TEA\nTOTAL"


def test_a_receipt_without_a_receipt_outline_keeps_its_whole_image():
    image = Image.new("RGB", (40, 40), (0, 0, 0))
    truth = {"roi": {}, "valid_line": [{"words": [{"text": "A", "quad": quad(5, 5, 10, 10)}]}]}
    page, text = ocr_test.receipt_page(image, truth)
    assert page.getpixel((1, 1)) == (0, 0, 0)
    assert text == "A"


def pages_and_reads(texts, seconds=1.0, machine="Darwin arm64"):
    pages = [
        {"id": "cord:0", "set": "cord", "text": "TOTAL 10"},
        {"id": "sv:0", "set": "sv", "text": "Hej världen"},
    ]
    reads = {
        page["id"]: {"text": text, "seconds": seconds, "status": "complete", "machine": machine}
        for page, text in zip(pages, texts, strict=True)
    }
    return pages, reads


def test_score_engine_keeps_the_two_sets_apart():
    pages, reads = pages_and_reads(["TOTAL 10", "Hej varlden"])
    rows = ocr_test.score_engine(pages, reads)
    assert [r["set"] for r in rows] == ["cord", "sv"]
    assert rows[0]["cer"] == 0.0
    # One wrong letter in 11 characters
    assert rows[1]["cer"] == round(1 / 11, 4)
    assert rows[1]["characters"] == 11
    assert rows[1]["seconds_all_median"] == 1.0
    with pytest.raises(SystemExit, match="not read yet"):
        ocr_test.score_engine(pages, {"cord:0": reads["cord:0"]})


def test_score_engine_counts_empty_partial_and_failed_pages_apart():
    pages, reads = pages_and_reads(["", "Hej"])
    reads["sv:0"]["status"] = "partial"
    rows = ocr_test.score_engine(pages, reads)
    assert [(r["empty"], r["partial"], r["failed"]) for r in rows] == [(1, 0, 0), (0, 1, 0)]
    # They stay in the scores: an empty page misses every character
    assert rows[0]["cer"] == 1.0
    reads["cord:0"]["status"] = "failed"
    assert ocr_test.score_engine(pages, reads)[0]["failed"] == 1
    assert ocr_test.score_engine(pages, reads)[0]["empty"] == 0


def test_separator_rows_count_neither_way_on_receipts_only():
    pages, reads = pages_and_reads(["TOTAL 10\n- - - - -\n=======", "Hej världen"])
    assert ocr_test.score_engine(pages, reads)[0]["cer"] == 0.0
    assert ocr_test.comparable("Nej ... ja", "sv") == "Nej ... ja"
    assert ocr_test.comparable("A ... B", "cord").split() == ["A", "B"]


def rows(cord, sv, seconds=1.0, machine="Darwin arm64"):
    # seconds is the median time per Swedish A4 page. Receipts are always fast here
    common = {"seconds_all_median": 1.0, "machine": machine}
    return [
        common | {"set": "cord", "cer": cord, "seconds_median": 1.0},
        common | {"set": "sv", "cer": sv, "seconds_median": seconds},
    ]


def test_choose_takes_the_lowest_mean_error_rate():
    assert ocr_test.choose({"rapidocr": rows(0.10, 0.10), "easyocr": rows(0.04, 0.08)}) == (
        "easyocr"
    )


def test_choose_takes_the_faster_engine_when_two_are_close():
    # Means 0.050 and 0.054 are within half a percentage point
    results = {"easyocr": rows(0.05, 0.05, seconds=6.0), "ocrmac": rows(0.054, 0.054, 0.5)}
    assert ocr_test.choose(results) == "ocrmac"


def test_choose_never_takes_a_slow_engine_or_one_measured_elsewhere():
    results = {
        "rapidocr": rows(0.20, 0.20),
        "easyocr": rows(0.01, 0.01, seconds=21.0),
        # 20 seconds per A4 page is still allowed
        "ocrmac": rows(0.30, 0.30, seconds=20.0),
        "vision": rows(0.0, 0.0, machine="Linux x86_64"),
    }
    assert ocr_test.choose(results) == "rapidocr"
    assert ocr_test.choose({"easyocr": rows(0.0, 0.0, machine="Linux x86_64")}) is None
    assert ocr_test.choose({"vision": rows(0.0, 0.0)}) is None


def test_pooled_interval_is_fixed_and_holds_the_rate():
    counts = [(1, 10), (0, 10), (3, 10), (2, 10)] * 5
    low, high = ocr_test.pooled_interval(counts)
    assert low <= 6 / 40 <= high
    assert ocr_test.pooled_interval(counts) == (low, high)
