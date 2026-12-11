"""Arithmetic checks. They flag, they never block."""

from __future__ import annotations

from decimal import Decimal

from app.ocr.schemas import LineKind, ReceiptLine, TotalCheck

TOTAL_TOLERANCE = Decimal("0.01")
LINE_TOLERANCE = Decimal("0.02")
CENT = Decimal("0.01")


def signed_total(line: ReceiptLine) -> Decimal | None:
    if line.total is None:
        return None
    if line.kind is LineKind.DISCOUNT:
        return -abs(line.total)  # whatever sign the model used
    return line.total


def check_total(
    lines: list[ReceiptLine], declared: Decimal | None, tolerance: Decimal = TOTAL_TOLERANCE
) -> TotalCheck:
    amounts = [signed_total(line) for line in lines]
    known = [a for a in amounts if a is not None]
    missing = len(amounts) - len(known)
    computed = sum(known, Decimal("0"))
    gap = None if declared is None else computed - declared
    ok = gap is not None and missing == 0 and abs(gap) <= tolerance
    return TotalCheck(computed=computed, declared=declared, gap=gap, missing_totals=missing, ok=ok)


def line_warnings(lines: list[ReceiptLine]) -> list[str]:
    warnings = []
    for i, line in enumerate(lines):
        if line.quantity is None or line.unit_price is None or line.total is None:
            continue
        expected = (line.quantity * line.unit_price).quantize(CENT)
        if abs(expected - abs(line.total)) > LINE_TOLERANCE:
            warnings.append(
                f"line {i} ({line.raw!r}): {line.quantity} × {line.unit_price} = {expected}, "
                f"receipt says {line.total}"
            )
    return warnings
