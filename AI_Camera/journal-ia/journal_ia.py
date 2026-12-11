#!/usr/bin/env python3
"""Journal d'usage de l'IA — Frig0 (CAP PROJET 4A).

Une entrée = un fichier TOML dans journal-ia/. Jamais de fichier partagé
édité par plusieurs branches, donc jamais de conflit Git. Le CSV est généré.

  python journal-ia/journal_ia.py new --a-quoi "..." --outil "..." --par-qui "..." [--lien ...]
                                      [--verifie "..."] [--gain "..."]
  python journal-ia/journal_ia.py check [--ci | --range BASE..HEAD]
  python journal-ia/journal_ia.py build [DOSSIER_DEPOT ...] [--depuis AAAA-MM-JJ] [--jusqu-a AAAA-MM-JJ]
                                        [-o journal-ia.csv] [--md journal-ia.md]

Python 3.11+ pour check/build (tomllib), aucune dépendance. Dans BE : `uv run python ...`.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import unicodedata

try:
    import tomllib
except ImportError:  # Python < 3.11 : seule la commande `new` fonctionne
    tomllib = None
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACEHOLDER = "A_COMPLETER"
REQUIRED = ["date", "a_quoi", "outil", "par_qui", "verifie", "gain"]
HUMAN_FIELDS = {"verifie": "Ce qui a été vérifié", "gain": "Ce que ça nous a fait gagner"}
MIN_HUMAN_LEN = 20
COLUMNS = [
    ("date", "Date"),
    ("a_quoi", "À quoi"),
    ("outil", "Outil"),
    ("verifie", "Ce qui a été vérifié"),
    ("gain", "Ce que ça nous a fait gagner"),
    ("par_qui", "Par qui"),
    ("lien", "Lien"),
    ("depot", "Dépôt"),
]
# Commits considérés comme assistés par IA : trailer Journal-IA / Assisted-by,
# ou Co-Authored-By d'un outil IA (Claude Code l'ajoute par défaut).
AI_COMMIT = re.compile(
    r"^(journal-ia:|assisted-by:|co-authored-by:.*\b(claude|anthropic|copilot|chatgpt|openai|gpt|"
    r"gemini|mistral|codex|cursor|windsurf|devin)\b)",
    re.IGNORECASE | re.MULTILINE,
)


# ---------- lecture ----------

def fragments(root: Path) -> list[Path]:
    d = root / "journal-ia" if (root / "journal-ia").is_dir() else root
    return sorted(p for p in d.glob("*.toml") if not p.name.startswith("_"))


def need_tomllib() -> None:
    if tomllib is None:
        sys.exit("Python 3.11 ou plus requis pour check/build (ex. : uv run python journal-ia/journal_ia.py ...).")


def load(path: Path) -> dict:
    need_tomllib()
    with path.open("rb") as f:
        return tomllib.load(f)


def validate(path: Path) -> list[str]:
    need_tomllib()
    try:
        e = load(path)
    except tomllib.TOMLDecodeError as exc:
        return [f"TOML invalide : {exc}"]
    errs = []
    for k in REQUIRED:
        v = e.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            errs.append(f"champ « {k} » manquant ou vide")
    d = e.get("date")
    if isinstance(d, str):
        try:
            dt.date.fromisoformat(d)
        except ValueError:
            errs.append("date au mauvais format (AAAA-MM-JJ)")
    elif d is not None and not isinstance(d, dt.date):
        errs.append("date au mauvais format (AAAA-MM-JJ)")
    for k, v in e.items():
        if isinstance(v, str) and PLACEHOLDER in v:
            label = HUMAN_FIELDS.get(k, k)
            errs.append(f"« {label} » reste à compléter")
    for k, label in HUMAN_FIELDS.items():
        v = e.get(k)
        if isinstance(v, str) and v.strip() and PLACEHOLDER not in v and len(v.strip()) < MIN_HUMAN_LEN:
            errs.append(f"« {label} » trop court (au moins {MIN_HUMAN_LEN} caractères, soyez concrets)")
    return errs


# ---------- new ----------

def slugify(s: str, n: int = 40) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:n].rstrip("-") or "entree"


def toml_str(v: str) -> str:
    if "\n" in v:
        return '"""\n' + v.replace("\\", "\\\\").replace('"""', '\\"\\"\\"') + '\n"""'
    return json.dumps(v, ensure_ascii=False)


def cmd_new(a) -> int:
    today = dt.date.today()
    base = f"{today.isoformat()}-{slugify(a.par_qui, 15)}-{slugify(a.a_quoi)}"
    path = HERE / f"{base}.toml"
    i = 2
    while path.exists():
        path = HERE / f"{base}-{i}.toml"
        i += 1
    lines = [
        f"date = {today.isoformat()}",
        f"a_quoi = {toml_str(a.a_quoi)}",
        f"outil = {toml_str(a.outil)}",
        f"par_qui = {toml_str(a.par_qui)}",
        f"lien = {toml_str(a.lien or '')}",
        "",
        "# Les deux champs suivants sont écrits par l'humain, pas par l'IA.",
        f"verifie = {toml_str(a.verifie or PLACEHOLDER)}",
        f"gain = {toml_str(a.gain or PLACEHOLDER)}",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    print(path.relative_to(HERE.parent).as_posix())
    if tomllib is None:
        return 0
    errs = validate(path)
    if errs:
        print("À compléter avant de merger :", *errs, sep="\n  - ", file=sys.stderr)
    return 0


# ---------- check ----------

def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE.parent, check=True, capture_output=True, text=True).stdout


def ci_range() -> str | None:
    env = os.environ
    head = env.get("CI_COMMIT_SHA")
    if env.get("CI_PIPELINE_SOURCE") == "merge_request_event":
        base = env.get("CI_MERGE_REQUEST_DIFF_BASE_SHA")
        return f"{base}..{head}" if base and head else None
    before = env.get("CI_COMMIT_BEFORE_SHA", "")
    if head and before and set(before) != {"0"}:
        return f"{before}..{head}"
    return None  # nouvelle branche : la MR fera la vérification


def check_range(rng: str) -> list[str]:
    log = git("log", "--format=%H%x1f%s%x1f%B%x1e", rng)
    flagged = []
    for rec in filter(None, (r.strip() for r in log.split("\x1e"))):
        sha, subject, body = (rec.split("\x1f") + ["", ""])[:3]
        if AI_COMMIT.search(body):
            flagged.append((sha[:8], subject))
    if not flagged:
        return []
    touched = [p for p in git("diff", "--name-only", "--diff-filter=AM", rng, "--", "journal-ia/").split()
               if p.endswith(".toml") and not Path(p).name.startswith("_")]
    if touched:
        return []
    lst = "\n".join(f"      {s} {m}" for s, m in flagged)
    return [f"commits assistés par IA sans entrée de journal dans cette MR/ce push :\n{lst}\n"
            "    → ajoutez un fichier journal-ia/*.toml (python journal-ia/journal_ia.py new ...)"]


def cmd_check(a) -> int:
    failed = False
    files = fragments(HERE.parent)
    for p in files:
        errs = validate(p)
        if errs:
            failed = True
            print(f"✗ journal-ia/{p.name}", *errs, sep="\n    - ")
    rng = a.range or (ci_range() if a.ci else None)
    if rng:
        for msg in check_range(rng):
            failed = True
            print(f"✗ {msg}")
    if failed:
        print("\nJournal d'usage de l'IA incomplet. Voir journal-ia/README.md.")
        return 1
    print(f"✓ {len(files)} entrée(s) valide(s)" + (f", plage {rng} vérifiée" if rng else ""))
    return 0


# ---------- build ----------

def cmd_build(a) -> int:
    roots = [Path(r) for r in a.roots] or [HERE.parent]
    depuis = dt.date.fromisoformat(a.depuis) if a.depuis else None
    jusqua = dt.date.fromisoformat(a.jusqu_a) if a.jusqu_a else None
    rows, bad = [], 0
    for root in roots:
        repo = os.environ.get("CI_PROJECT_NAME") if root == HERE.parent else None
        repo = repo or root.resolve().name
        for p in fragments(root):
            if validate(p):
                bad += 1
                continue
            e = load(p)
            d = e["date"] if isinstance(e["date"], dt.date) else dt.date.fromisoformat(e["date"])
            if (depuis and d < depuis) or (jusqua and d > jusqua):
                continue
            e["date"], e["depot"] = d.isoformat(), repo
            rows.append({k: str(e.get(k, "")).strip() for k, _ in COLUMNS})
    rows.sort(key=lambda r: (r["date"], r["depot"]))
    with open(a.output, "w", encoding="utf-8-sig", newline="") as f:  # ; + BOM : s'ouvre bien dans Excel FR
        w = csv.writer(f, delimiter=";")
        w.writerow([h for _, h in COLUMNS])
        w.writerows([[r[k] for k, _ in COLUMNS] for r in rows])
    if a.md:
        cols = [c for c in COLUMNS if c[0] in ("a_quoi", "outil", "verifie", "gain", "par_qui")]
        cell = lambda s: s.replace("|", "\\|").replace("\n", "<br>")
        out = ["| " + " | ".join(h for _, h in cols) + " |", "|" + "---|" * len(cols)]
        out += ["| " + " | ".join(cell(r[k]) for k, _ in cols) + " |" for r in rows]
        Path(a.md).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(rows)} entrée(s) → {a.output}" + (f", {a.md}" if a.md else "")
          + (f" ({bad} incomplète(s) ignorée(s))" if bad else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Journal d'usage de l'IA")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="créer une entrée")
    n.add_argument("--a-quoi", required=True)
    n.add_argument("--outil", required=True)
    n.add_argument("--par-qui", required=True)
    n.add_argument("--lien")
    n.add_argument("--verifie", help="écrit par l'humain")
    n.add_argument("--gain", help="écrit par l'humain")
    c = sub.add_parser("check", help="valider les entrées")
    c.add_argument("--ci", action="store_true", help="déduit la plage de commits des variables GitLab CI")
    c.add_argument("--range", help="plage de commits BASE..HEAD à contrôler")
    b = sub.add_parser("build", help="générer le CSV (et le tableau Markdown)")
    b.add_argument("roots", nargs="*", help="dossiers de dépôts (défaut : ce dépôt)")
    b.add_argument("--depuis")
    b.add_argument("--jusqu-a")
    b.add_argument("-o", "--output", default="journal-ia.csv")
    b.add_argument("--md")
    a = ap.parse_args()
    return {"new": cmd_new, "check": cmd_check, "build": cmd_build}[a.cmd](a)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
