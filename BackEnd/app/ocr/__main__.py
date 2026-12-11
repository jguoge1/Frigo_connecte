"""CLI.

uv run python -m app.ocr extract receipt.jpg [--mode two_step|single_call] [--raw] [-o out.json]
uv run python -m app.ocr init-truth dataset/receipts/<id>
uv run python -m app.ocr eval dataset/receipts [--mode two_step|single_call|compare] [-o out.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.ocr.evaluation import ReceiptScore, Report, compare_table, score_receipt
from app.ocr.pipeline import ReceiptPipeline
from app.ocr.schemas import TruthReceipt, VisionMode

TRUTH_FILE = "truth.json"


def _source_of(receipt_dir: Path) -> Path:
    sources = sorted(receipt_dir.glob("source.*"))
    if not sources:
        raise FileNotFoundError(f"no source.* file in {receipt_dir}")
    return sources[0]


def _write(text: str, out: Path | None) -> None:
    if out:
        out.write_text(text + "\n", encoding="utf-8")
        print(f"written: {out}", file=sys.stderr)
    else:
        print(text)


async def cmd_extract(pipe: ReceiptPipeline, args: argparse.Namespace) -> int:
    path = Path(args.file)
    if args.raw:
        raw, warnings = await pipe.extract_raw(path, args.force_vision)
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
        _write(raw.model_dump_json(indent=2), args.output)
        return 0
    mode = VisionMode(args.mode) if args.mode else None
    receipt = await pipe.extract(path, args.force_vision, mode)
    for w in receipt.warnings:
        print(f"warning: {w}", file=sys.stderr)
    st = receipt.stats
    print(
        f"{receipt.method.value}{' / ' + receipt.mode.value if receipt.mode else ''} · "
        f"{len(receipt.lines)} lines · total check {'OK' if receipt.check.ok else 'FAILED'} · "
        f"{st.llm_calls} call(s), {st.prompt_tokens + st.completion_tokens} tokens, {st.seconds}s",
        file=sys.stderr,
    )
    _write(receipt.model_dump_json(indent=2), args.output)
    return 0


async def cmd_init_truth(pipe: ReceiptPipeline, args: argparse.Namespace) -> int:
    receipt_dir = Path(args.dir)
    target = receipt_dir / TRUTH_FILE
    if target.exists() and not args.force:
        print(f"{target} exists (use --force to overwrite)", file=sys.stderr)
        return 1
    receipt = await pipe.extract(_source_of(receipt_dir))
    truth = TruthReceipt(
        **receipt.model_dump(include=set(TruthReceipt.model_fields)), verified=False
    )
    target.write_text(truth.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f'draft written: {target} — check every line, then set "verified": true', file=sys.stderr)
    return 0


async def cmd_eval(pipe: ReceiptPipeline, args: argparse.Namespace) -> int:
    if args.mode == "compare":
        modes = [VisionMode.TWO_STEP, VisionMode.SINGLE_CALL]
    else:
        modes = [VisionMode(args.mode) if args.mode else pipe.default_mode]
    reports = {m.value: Report() for m in modes}

    # Blocking file access is fine here: CLI, one receipt at a time.
    for receipt_dir in sorted(p for p in Path(args.dataset).iterdir() if p.is_dir()):  # noqa: ASYNC240
        truth_path = receipt_dir / TRUTH_FILE
        if not truth_path.exists():
            continue
        truth = TruthReceipt.model_validate_json(truth_path.read_text(encoding="utf-8"))
        if not truth.verified and not args.include_unverified:
            for r in reports.values():
                r.skipped.append(receipt_dir.name)
            continue
        reused = None  # a native PDF does not depend on the mode: run it once
        for mode in modes:
            if reused is not None:
                reports[mode.value].scores.append(reused)
                continue
            try:
                pred = await pipe.extract(_source_of(receipt_dir), args.force_vision, mode)
                score = score_receipt(receipt_dir.name, pred, truth)
                if pred.mode is None:
                    reused = score
            except Exception as exc:  # one bad receipt must not stop the run
                score = ReceiptScore(
                    id=receipt_dir.name, mode=mode.value, error=f"{type(exc).__name__}: {exc}"
                )
            reports[mode.value].scores.append(score)
            status = score.error or (
                f"{score.method}{'/' + score.mode if score.mode else ''} recall={score.recall:.2f} "
                f"check={'OK' if score.check_ok else 'KO'} calls={score.llm_calls} "
                f"tokens={score.tokens} {score.seconds}s"
            )
            print(f"{receipt_dir.name}: {status}", file=sys.stderr)

    if len(reports) > 1:
        print("\n" + compare_table(reports), file=sys.stderr)
        result = {name: r.to_dict() for name, r in reports.items()}
    else:
        (report,) = reports.values()
        print(json.dumps(report.summary(), indent=2), file=sys.stderr)
        result = report.to_dict()
    if args.output:
        _write(json.dumps(result, indent=2, ensure_ascii=False), args.output)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.ocr", description="Receipt OCR")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("extract", help="extract one receipt")
    p.add_argument("file")
    p.add_argument("--raw", action="store_true", help="step 1 only (text), no normalization")
    p.add_argument("--force-vision", action="store_true", help="skip the PDF text layer")
    p.add_argument("--mode", choices=[m.value for m in VisionMode], help="photos / scans only")
    p.add_argument("-o", "--output", type=Path)

    p = sub.add_parser("init-truth", help="write a draft truth.json to correct by hand")
    p.add_argument("dir")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("eval", help="score the pipeline on a dataset")
    p.add_argument("dataset")
    p.add_argument("--force-vision", action="store_true")
    p.add_argument("--include-unverified", action="store_true")
    p.add_argument(
        "--mode",
        choices=[m.value for m in VisionMode] + ["compare"],
        help="'compare' runs both modes on every photo / scan and prints them side by side",
    )
    p.add_argument("-o", "--output", type=Path)
    return parser


COMMANDS = {"extract": cmd_extract, "init-truth": cmd_init_truth, "eval": cmd_eval}


async def _main(args: argparse.Namespace) -> int:
    pipe = ReceiptPipeline.from_settings()
    try:
        return await COMMANDS[args.command](pipe, args)
    finally:
        await pipe.aclose()


def main() -> None:
    sys.exit(asyncio.run(_main(build_parser().parse_args())))


if __name__ == "__main__":
    main()
