from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path

import pytest

from app.ocr.checks import check_total, line_warnings
from app.ocr.evaluation import Report, compare_table, match_lines, score_receipt
from app.ocr.extractors import (
    PdfTextExtractor,
    UnsupportedFileError,
    UnusableTextError,
    VisionExtractor,
)
from app.ocr.extractors.pdf_text import Word, check_usable, words_to_lines
from app.ocr.normalizer import Normalizer
from app.ocr.pipeline import ReceiptPipeline
from app.ocr.schemas import (
    ExtractionMethod,
    LineKind,
    ReceiptLine,
    TruthReceipt,
    VisionMode,
    to_decimal,
)

from .conftest import NORMALIZED, RECEIPT_LINES, FakeClient, show, show_receipt


def make_pipeline(client: FakeClient) -> ReceiptPipeline:
    return ReceiptPipeline(
        PdfTextExtractor(),
        VisionExtractor(client, "vision-model"),
        Normalizer(client, "text-model", "vision-model"),
        client=client,
    )


def calls_of(client: FakeClient) -> list[str]:
    return [
        (
            "vision+json"
            if c["images"] and c["json_mode"]
            else "vision"
            if c["images"]
            else "normalizer"
        )
        for c in client.calls
    ]


# --- schemas -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1,99", "1.99"),
        ("1.234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("2,50-", "-2.50"),
        ("€3.10", "3.10"),
        (1.1, "1.1"),
        (3, "3"),
        (None, None),
        ("", None),
    ],
)
def test_to_decimal(value, expected):
    result = to_decimal(value)
    show("amount parsing", input=repr(value), parsed=result, expected=expected)
    assert result == (Decimal(expected) if expected else None)


def test_unknown_kind_becomes_other():
    line = ReceiptLine(raw="x", label="x", kind="bag")
    show("unknown line kind", input="'bag'", stored_as=line.kind.value)
    assert line.kind is LineKind.OTHER


# --- PDF text ----------------------------------------------------------------


def test_words_to_lines_groups_by_row_and_keeps_column_gap():
    words = [
        Word("1,89", 200, 220, 10.4, 18),
        Word("BRIOCHE", 10, 50, 10, 18),
        Word("LAIT", 10, 30, 30, 38),
        Word("0,99", 200, 220, 30.2, 38),
    ]
    lines = words_to_lines(words)
    show("words -> lines", words_in_shuffled_order=[w.text for w in words], rebuilt_lines=lines)
    assert len(lines) == 2
    assert lines[0].startswith("BRIOCHE") and lines[0].endswith("1,89")
    assert "  " in lines[0]  # gap preserved as several spaces


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("short", "too little"),
        ("(cid:12)" * 20 + " 1,00 2,00", "unmapped"),
        ("BRIOCHE TRANCHEE " * 5, "price"),
    ],
)
def test_check_usable_rejects(text, reason):
    verdict = check_usable([text])
    show("text layer rejected", text=text[:60], reason=verdict)
    assert reason in verdict


def test_pdf_text_extracts_native_layer(text_pdf: Path):
    raw = asyncio.run(PdfTextExtractor().extract(text_pdf))
    show(
        "native PDF text",
        printed_on_pdf=[f"{label:20} {price or ''}" for label, price in RECEIPT_LINES],
        extracted_lines=raw.lines,
    )
    assert raw.method is ExtractionMethod.PDF_TEXT
    assert any("BRIOCH.TRANCH.500G" in line and "1,89" in line for line in raw.lines)
    assert raw.lines[0].startswith("CARREFOUR")


def test_pdf_without_text_layer_is_unusable(scanned_pdf: Path):
    with pytest.raises(UnusableTextError) as exc:
        asyncio.run(PdfTextExtractor().extract(scanned_pdf))
    show("scanned PDF (image only)", result="rejected -> goes to vision", reason=exc.value)


# --- vision ------------------------------------------------------------------


def test_vision_downscales_and_sends_one_image(photo: Path):
    client = FakeClient(transcript="```\nLINE ONE 1,00\n\nLINE TWO 2,00\n```")
    raw = asyncio.run(VisionExtractor(client, "v", max_side=1000).extract(photo))
    show(
        "vision transcription",
        photo="3000x6000 px, downscaled to max 1000 px side",
        images_sent=client.calls[0]["images"],
        model_answer=client.transcript.splitlines(),
        lines_kept=raw.lines,
    )
    assert raw.lines == ["LINE ONE 1,00", "LINE TWO 2,00"]
    assert client.calls[0]["images"] == 1


# --- checks ------------------------------------------------------------------


def test_total_check_handles_discount_sign():
    lines = [
        ReceiptLine(raw="a", label="a", total="1.89"),
        ReceiptLine(raw="r", label="r", kind="discount", total="0.30"),  # positive from model
    ]
    check = check_total(lines, Decimal("1.59"))
    show(
        "total check with discount",
        lines=["item 1.89", "discount 0.30 (model forgot the minus sign)"],
        computed=check.computed,
        receipt_total=check.declared,
        ok=check.ok,
    )
    assert check.ok


def test_total_check_fails_on_missing_amount():
    lines = [ReceiptLine(raw="a", label="a", total="1.00"), ReceiptLine(raw="b", label="b")]
    check = check_total(lines, Decimal("1.00"))
    show(
        "total check with a line missing its amount",
        lines=["item 1.00", "item (no amount)"],
        computed=check.computed,
        missing_amounts=check.missing_totals,
        ok=check.ok,
    )
    assert not check.ok and check.missing_totals == 1


def test_line_warning_on_inconsistent_arithmetic():
    bad = ReceiptLine(raw="x", label="x", quantity=2, unit_price="1.00", total="3.00")
    weighed = ReceiptLine(
        raw="y", label="y", quantity="0.532", unit="kg", unit_price="3.99", total="2.12"
    )
    warnings = line_warnings([bad, weighed])
    show(
        "quantity x unit price = amount",
        lines=["2 x 1.00 = 3.00 (wrong)", "0.532 kg x 3.99 = 2.12 (rounded, correct)"],
        warnings=warnings,
    )
    assert len(warnings) == 1


# --- pipeline ----------------------------------------------------------------


def test_pipeline_text_pdf_skips_vision(text_pdf: Path):
    client = FakeClient()
    receipt = asyncio.run(make_pipeline(client).extract(text_pdf))
    show(
        "full pipeline: native PDF",
        llm_calls=calls_of(client),
        **show_receipt(receipt),
    )
    assert receipt.method is ExtractionMethod.PDF_TEXT
    assert [c["json_mode"] for c in client.calls] == [True]  # no vision call
    assert receipt.check.ok, receipt.warnings
    assert receipt.total == Decimal("2.84")
    assert receipt.lines[1].unit_price == Decimal("0.62")
    assert receipt.warnings == []


def test_pipeline_scanned_pdf_falls_back_to_vision(scanned_pdf: Path):
    client = FakeClient(normalized={"total": 1.0, "lines": []}, transcript="VISION TEXT 1,00")
    receipt = asyncio.run(make_pipeline(client).extract(scanned_pdf))
    show(
        "full pipeline: scanned PDF",
        llm_calls=calls_of(client),
        **show_receipt(receipt),
    )
    assert receipt.method is ExtractionMethod.VISION
    assert client.calls[0]["images"] == 1
    assert any("used vision" in w for w in receipt.warnings)


def test_pipeline_flags_hallucinated_line(text_pdf: Path):
    invented = {
        **NORMALIZED,
        "lines": NORMALIZED["lines"]
        + [{"raw": "CHAMPAGNE BRUT", "label": "Champagne", "kind": "item", "total": 30}],
    }
    receipt = asyncio.run(make_pipeline(FakeClient(normalized=invented)).extract(text_pdf))
    show("full pipeline: LLM invents an article", **show_receipt(receipt))
    assert any("CHAMPAGNE BRUT" in w and "not found" in w for w in receipt.warnings)
    assert not receipt.check.ok


def test_normalizer_retries_once_on_invalid_json(text_pdf: Path):
    client = FakeClient(normalized="not json at all")
    with pytest.raises(ValueError, match="after 2 attempts") as exc:
        asyncio.run(make_pipeline(client).extract(text_pdf))
    show(
        "LLM returns invalid JSON",
        llm_answer=client.normalized,
        calls=len(client.calls),
        error=exc.value,
    )
    assert len(client.calls) == 2


def test_unsupported_file(tmp_path: Path):
    path = tmp_path / "notes.txt"
    path.write_text("x")
    with pytest.raises(UnsupportedFileError) as exc:
        asyncio.run(make_pipeline(FakeClient()).extract(path))
    show("unsupported file", file=path.name, error=exc.value)


# --- evaluation --------------------------------------------------------------


def test_match_lines_and_score(text_pdf: Path):
    receipt = asyncio.run(make_pipeline(FakeClient()).extract(text_pdf))
    truth = TruthReceipt(**NORMALIZED, verified=True)
    truth.lines[0].raw = "BRIOCH TRANCH 500G"  # small OCR difference still matches
    assert len(match_lines(receipt.lines, truth.lines)) == 3
    score = score_receipt("r1", receipt, truth)
    show(
        "evaluation against truth.json",
        truth_raw_line_0=truth.lines[0].raw,
        predicted_raw_line_0=receipt.lines[0].raw,
        recall=score.recall,
        precision=score.precision,
        quantity_acc=score.quantity_acc,
        receipt_total_ok=score.receipt_total_ok,
    )
    assert score.recall == 1.0 and score.receipt_total_ok and score.quantity_acc == 1.0


# --- two-step vs single-call -------------------------------------------------

PHOTO_TRANSCRIPT = "\n".join(f"{label:20} {price or ''}" for label, price in RECEIPT_LINES)


@pytest.mark.parametrize("mode", list(VisionMode))
def test_photo_modes(photo: Path, mode: VisionMode):
    client = FakeClient(transcript=PHOTO_TRANSCRIPT)
    receipt = asyncio.run(make_pipeline(client).extract(photo, mode=mode))
    show(
        f"photo, mode {mode.value}",
        llm_calls=calls_of(client),
        stats=receipt.stats,
        **show_receipt(receipt),
    )
    assert receipt.mode is mode
    assert receipt.check.ok
    if mode is VisionMode.TWO_STEP:
        assert calls_of(client) == ["vision", "normalizer"]
    else:
        assert calls_of(client) == ["vision+json"]
        assert receipt.raw_lines == [line.raw for line in receipt.lines]
    assert receipt.stats.llm_calls == len(client.calls)


def test_native_pdf_ignores_mode(text_pdf: Path):
    client = FakeClient()
    receipt = asyncio.run(make_pipeline(client).extract(text_pdf, mode=VisionMode.SINGLE_CALL))
    show("native PDF with --mode single_call", llm_calls=calls_of(client), mode=receipt.mode)
    assert receipt.mode is None and calls_of(client) == ["normalizer"]


def test_eval_compare_end_to_end(tmp_path: Path, photo: Path, text_pdf: Path, monkeypatch, capsys):
    """`eval --mode compare` on a 2-receipt dataset: one photo, one native PDF."""
    from app.ocr import __main__ as cli

    dataset = tmp_path / "dataset"
    truth = TruthReceipt(**NORMALIZED, verified=True).model_dump_json()
    for name, src in (("r1_photo", photo), ("r2_pdf", text_pdf)):
        d = dataset / name
        d.mkdir(parents=True)
        (d / f"source{src.suffix}").write_bytes(src.read_bytes())
        (d / "truth.json").write_text(truth, encoding="utf-8")

    client = FakeClient(transcript=PHOTO_TRANSCRIPT)
    monkeypatch.setattr(
        cli.ReceiptPipeline, "from_settings", classmethod(lambda cls: make_pipeline(client))
    )
    monkeypatch.setattr("sys.argv", ["ocr", "eval", str(dataset), "--mode", "compare"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    err = capsys.readouterr().err
    with capsys.disabled():
        show("eval --mode compare (CLI output)", output=err.strip().splitlines())
    assert exit_info.value.code == 0
    # photo: 2 calls (two_step) + 1 call (single_call); PDF: 1 call, run once only
    assert len(client.calls) == 4
    assert "llm_calls_per_receipt" in err and "two_step" in err and "single_call" in err


def test_compare_table_format():
    reports = {"two_step": Report(), "single_call": Report()}
    table = compare_table(reports)
    show("compare table (empty dataset)", table=table.splitlines())
    assert table.splitlines()[0].split()[1:] == ["two_step", "single_call"]
