"""Score pipeline output against hand-checked truth.json files."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from statistics import mean

from app.ocr.schemas import ParsedReceipt, ReceiptLine, TruthReceipt

RAW_MATCH_THRESHOLD = 0.75


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(
        None, " ".join(a.casefold().split()), " ".join(b.casefold().split())
    ).ratio()


def match_lines(
    pred: list[ReceiptLine], truth: list[ReceiptLine], threshold: float = RAW_MATCH_THRESHOLD
) -> list[tuple[int, int]]:
    """Greedy one-to-one matching on the `raw` text."""
    candidates = sorted(
        ((_sim(p.raw, t.raw), i, j) for i, p in enumerate(pred) for j, t in enumerate(truth)),
        reverse=True,
    )
    used_p: set[int] = set()
    used_t: set[int] = set()
    pairs = []
    for score, i, j in candidates:
        if score < threshold:
            break
        if i not in used_p and j not in used_t:
            used_p.add(i)
            used_t.add(j)
            pairs.append((i, j))
    return sorted(pairs)


@dataclass
class ReceiptScore:
    id: str
    method: str | None = None
    mode: str | None = None
    error: str | None = None
    precision: float = 0.0
    recall: float = 0.0
    quantity_acc: float | None = None
    total_acc: float | None = None
    label_sim: float | None = None
    receipt_total_ok: bool = False
    check_ok: bool = False
    llm_calls: int | None = None
    tokens: int | None = None
    seconds: float | None = None


def score_receipt(receipt_id: str, pred: ParsedReceipt, truth: TruthReceipt) -> ReceiptScore:
    pairs = match_lines(pred.lines, truth.lines)
    s = ReceiptScore(
        id=receipt_id,
        method=pred.method.value,
        mode=pred.mode.value if pred.mode else None,
        llm_calls=pred.stats.llm_calls,
        tokens=pred.stats.prompt_tokens + pred.stats.completion_tokens,
        seconds=pred.stats.seconds,
    )
    s.precision = len(pairs) / len(pred.lines) if pred.lines else 0.0
    s.recall = len(pairs) / len(truth.lines) if truth.lines else 0.0
    if pairs:
        s.quantity_acc = mean(pred.lines[i].quantity == truth.lines[j].quantity for i, j in pairs)
        s.total_acc = mean(
            (
                pred.lines[i].total is not None
                and truth.lines[j].total is not None
                and abs(pred.lines[i].total) == abs(truth.lines[j].total)
            )
            for i, j in pairs
        )
        s.label_sim = mean(_sim(pred.lines[i].label, truth.lines[j].label) for i, j in pairs)
    s.receipt_total_ok = pred.total is not None and pred.total == truth.total
    s.check_ok = pred.check.ok
    return s


@dataclass
class Report:
    scores: list[ReceiptScore] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def summary(self, only_method: str | None = None) -> dict:
        ok = [
            s
            for s in self.scores
            if s.error is None and (only_method is None or s.method == only_method)
        ]

        def avg(attr: str) -> float | None:
            values = [getattr(s, attr) for s in ok if getattr(s, attr) is not None]
            return round(mean(values), 3) if values else None

        return {
            "receipts": len(self.scores),
            "errors": len(self.scores) - len(ok),
            "skipped_unverified": len(self.skipped),
            "routes": {m: sum(s.method == m for s in ok) for m in ("pdf_text", "vision")},
            "line_precision": avg("precision"),
            "line_recall": avg("recall"),
            "quantity_acc": avg("quantity_acc"),
            "line_total_acc": avg("total_acc"),
            "label_similarity": avg("label_sim"),
            "receipt_total_ok": avg("receipt_total_ok"),
            "total_check_pass": avg("check_ok"),
            "llm_calls_per_receipt": avg("llm_calls"),
            "tokens_per_receipt": avg("tokens"),
            "seconds_per_receipt": avg("seconds"),
        }

    def to_dict(self) -> dict:
        return {
            "summary": self.summary(),
            "receipts": [asdict(s) for s in self.scores],
            "skipped": self.skipped,
        }


COMPARE_METRICS = [
    "line_precision",
    "line_recall",
    "quantity_acc",
    "line_total_acc",
    "label_similarity",
    "receipt_total_ok",
    "total_check_pass",
    "llm_calls_per_receipt",
    "tokens_per_receipt",
    "seconds_per_receipt",
]


def compare_table(reports: dict[str, Report]) -> str:
    """Side-by-side summary of several runs (one column per mode).

    Only receipts that went through vision are averaged: native PDFs give the same
    result in every mode and would dilute the difference.
    """
    names = list(reports)
    summaries = {name: r.summary(only_method="vision") for name, r in reports.items()}
    width = max(len(m) for m in COMPARE_METRICS + ["receipts (vision route)"])
    lines = [f"{'metric':{width}}  " + "  ".join(f"{n:>12}" for n in names)]
    vision = {n: summaries[n]["routes"]["vision"] for n in names}
    lines.append(
        f"{'receipts (vision route)':{width}}  " + "  ".join(f"{vision[n]:>12}" for n in names)
    )
    for metric in COMPARE_METRICS:
        cells = []
        for n in names:
            v = summaries[n][metric]
            cells.append(f"{'-' if v is None else v:>12}")
        lines.append(f"{metric:{width}}  " + "  ".join(cells))
    return "\n".join(lines)
