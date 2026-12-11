#!/usr/bin/env python3
"""Journal d'usage de l'IA — Frig0 (CAP PROJET 4A).

Une entrée = un fichier TOML dans journal-ia/. Jamais de fichier partagé
édité par plusieurs branches, donc jamais de conflit Git. Le CSV est généré.

  python journal-ia/journal_ia.py new --a-quoi "..." --outil "..." --par-qui "..."
                                      --support code,tests [--lien ...]
                                      [--verifie "..."] [--gain "..."]
  python journal-ia/journal_ia.py check [--ci | --range BASE..HEAD]
  python journal-ia/journal_ia.py build [DOSSIER_DEPOT ...] [--depuis AAAA-MM-JJ] [--jusqu-a AAAA-MM-JJ]
                                        [-o journal-ia.csv] [--md journal-ia.md]

Python 3.11+ pour check/build (tomllib), aucune dépendance. Dans BE : `uv run python ...`.
"""
from __future__ import annotations

import argparse
import contextlib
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
# Où l'IA a servi. Obligatoire pour les entrées datées à partir de SUPPORT_REQUIRED_FROM
# (les entrées plus anciennes restent valides sans ce champ).
SUPPORTS = {
    "code": "code applicatif",
    "tests": "tests",
    "config": "configuration, CI, dépendances",
    "doc": "documentation dans le dépôt (README, schémas…)",
    "commit": "messages de commit",
    "mr": "description ou commentaires de merge request",
    "jira": "tickets, descriptions ou commentaires Jira",
    "rendu": "document hors dépôt : rapport, slides, matrice de choix…",
    "recherche": "exploration ou recherche ayant orienté une décision",
    "autre": "autre usage (à préciser dans « À quoi »)",
}
SUPPORT_REQUIRED_FROM = dt.date(2026, 10, 15)
# Supports qui ne passent pas par un fichier du dépôt : la CI ne peut pas les voir seule.
OUTSIDE_REPO = {"commit", "mr", "jira", "rendu", "recherche", "autre"}
COLUMNS = [
    ("date", "Date"),
    ("a_quoi", "À quoi"),
    ("support", "Support"),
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
    errs.extend(validate_support(e))
    return errs


def entry_date(e: dict) -> dt.date | None:
    d = e.get("date")
    if isinstance(d, dt.date):
        return d
    try:
        return dt.date.fromisoformat(d) if isinstance(d, str) else None
    except ValueError:
        return None


def validate_support(e: dict) -> list[str]:
    v = e.get("support")
    if v is None:
        d = entry_date(e)
        if d and d >= SUPPORT_REQUIRED_FROM:
            return [f"champ « support » manquant (valeurs possibles : {', '.join(SUPPORTS)})"]
        return []
    if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
        return ['« support » doit être une liste non vide, ex. support = ["code", "tests"]']
    unknown = [x for x in v if x not in SUPPORTS]
    if unknown:
        return [f"« support » : valeur(s) inconnue(s) {', '.join(unknown)} "
                f"(valeurs possibles : {', '.join(SUPPORTS)})"]
    return []


def parse_supports(raw: str | None) -> list[str]:
    return [x.strip().lower() for x in (raw or "").split(",") if x.strip()]


# ---------- new ----------

def slugify(s: str, n: int = 40) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:n].rstrip("-") or "entree"


def toml_list(v: list[str]) -> str:
    return "[" + ", ".join(json.dumps(x, ensure_ascii=False) for x in v) + "]"


def toml_str(v: str) -> str:
    if "\n" in v:
        return '"""\n' + v.replace("\\", "\\\\").replace('"""', '\\"\\"\\"') + '\n"""'
    return json.dumps(v, ensure_ascii=False)


def cmd_new(a) -> int:
    supports = parse_supports(a.support)
    unknown = [x for x in supports if x not in SUPPORTS]
    if unknown:
        sys.exit(f"--support : valeur(s) inconnue(s) {', '.join(unknown)}. "
                 f"Valeurs possibles : {', '.join(SUPPORTS)}")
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
        *([f"support = {toml_list(supports)}"] if supports else []),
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


def ai_commits_in(rng: str) -> list[tuple[str, str]]:
    log = git("log", "--format=%H%x1f%s%x1f%B%x1e", rng)
    flagged = []
    for rec in filter(None, (r.strip() for r in log.split("\x1e"))):
        sha, subject, body = (rec.split("\x1f") + ["", ""])[:3]
        if AI_COMMIT.search(body):
            flagged.append((sha[:8], subject))
    return flagged


def exists_at(rev: str, path: str) -> bool:
    """Le fichier existe-t-il dans le commit contrôlé (pas seulement sur le disque) ?"""
    r = subprocess.run(["git", "cat-file", "-e", f"{rev}:{path}"], cwd=HERE.parent,
                       capture_output=True)
    return r.returncode == 0


JOURNAL_TRAILER = re.compile(r"^journal-ia:\s*(\S+)\s*$", re.IGNORECASE | re.MULTILINE)


def referenced_entries(rng: str) -> dict[str, list[str]]:
    """Fichiers d'entrée cités par le trailer « Journal-IA: » de chaque commit de la plage."""
    log = git("log", "--format=%H%x1f%B%x1e", rng)
    refs: dict[str, list[str]] = {}
    for rec in filter(None, (r.strip() for r in log.split("\x1e"))):
        sha, body = (rec.split("\x1f") + [""])[:2]
        refs[sha[:8]] = JOURNAL_TRAILER.findall(body)
    return refs


def check_range(rng: str) -> list[str]:
    flagged = ai_commits_in(rng)
    if not flagged:
        return []
    if added_entries(rng):
        return []
    # Un commit qui complète une tâche déjà journalisée (ex. correctif poussé après coup)
    # peut citer l'entrée existante dans son trailer « Journal-IA: » au lieu d'en créer une.
    head = rng.split("..")[-1] or "HEAD"
    refs = referenced_entries(rng)
    missing = []
    for sha, subject in flagged:
        cited = [r for r in refs.get(sha, []) if r.endswith(".toml") and exists_at(head, r)]
        if not cited:
            missing.append((sha, subject))
    if not missing:
        return []
    lst = "\n".join(f"      {s} {m}" for s, m in missing)
    return [f"commits assistés par IA sans entrée de journal dans cette MR/ce push :\n{lst}\n"
            "    → ajoutez un fichier journal-ia/*.toml (python journal-ia/journal_ia.py new ...)\n"
            "      ou, si le commit complète une tâche déjà journalisée, citez son entrée existante :\n"
            "      « Journal-IA: journal-ia/<fichier>.toml »"]


# ---------- description de MR ----------

# Cases du modèle .gitlab/merge_request_templates/Default.md. Chaque case est repérée
# par le commentaire <!-- journal:… --> qui la suit, sur la même ligne ou plus bas
# (l'éditeur visuel de GitLab le déplace sur sa propre ligne), et à défaut par son texte.
BOX = re.compile(r"^[ \t]*[-*][ \t]*\[([ xX])\](.*)$", re.MULTILINE)
BOX_ID = re.compile(r"<!--\s*journal:([\w-]+)\s*-->")
BOX_IDS = {"aucune", "depot", "hors-depot"}
BOX_WORDING = [("hors-depot", "hors dépôt"), ("aucune", "pas d'ia"), ("depot", "contenu du dépôt")]


def find_boxes(desc: str) -> dict[str, bool]:
    """{identifiant de case: cochée ?} pour les cases du journal trouvées dans la description."""
    desc = desc.replace("\r\n", "\n")
    matches = list(BOX.finditer(desc))
    boxes: dict[str, bool] = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(desc)
        block = desc[m.start(2) : end]
        tag = BOX_ID.search(block)
        box_id = tag.group(1) if tag else None
        if box_id is None:
            label = m.group(2).casefold().replace("\u2019", "'")
            box_id = next((k for k, words in BOX_WORDING if words in label), None)
        if box_id in BOX_IDS and box_id not in boxes:
            boxes[box_id] = m.group(1).lower() == "x"
    return boxes
# Traces laissées par les outils IA quand ils rédigent une description.
AI_MARKERS = re.compile(
    r"generated with \[?claude|🤖 generated"
    r"|co-authored-by:.*\b(claude|copilot|chatgpt|gpt|gemini|mistral)\b",
    re.IGNORECASE,
)


def added_entries(rng: str) -> list[Path]:
    root = HERE.parent
    names = git("diff", "--name-only", "--diff-filter=AM", rng, "--", "journal-ia/").split()
    return [root / p for p in names if p.endswith(".toml") and not Path(p).name.startswith("_")]


def check_mr_description(
    desc: str, truncated: bool, ai_commits: bool, entries: list[dict]
) -> list[str]:
    """Contrôle la section « Journal d'usage de l'IA » de la description de MR."""
    boxes = find_boxes(desc)
    if not boxes.keys() >= BOX_IDS:
        hint = (" La description est tronquée par GitLab : la section doit rester en haut."
                if truncated else "")
        missing = ", ".join(sorted(BOX_IDS - boxes.keys()))
        start = "\n".join("      | " + line for line in desc.strip().splitlines()[:12])
        return ["description de MR : section « Journal d'usage de l'IA » absente ou modifiée "
                f"(case(s) introuvable(s) : {missing} ; reprenez le modèle Default.md)." + hint
                + f"\n    Début de la description reçue par la CI :\n{start or '      | (vide)'}"]
    errs = []
    none, repo, outside = boxes["aucune"], boxes["depot"], boxes["hors-depot"]
    if not (none or repo or outside):
        errs.append("description de MR : aucune case cochée dans « Journal d'usage de l'IA ».")
    if none and (repo or outside):
        errs.append("description de MR : « Pas d'IA » est coché en même temps qu'une case IA.")
    if none and ai_commits:
        errs.append("description de MR : « Pas d'IA » est coché "
                    "mais des commits sont assistés par IA.")
    if (repo or outside) and not entries:
        errs.append("description de MR : une case IA est cochée mais aucune entrée "
                    "journal-ia/*.toml n'est ajoutée dans cette MR.")
    if outside and entries and not any(OUTSIDE_REPO & set(e.get("support") or []) for e in entries):
        errs.append("description de MR : « hors dépôt » est coché mais aucune entrée "
                    f"de la MR n'a un « support » parmi {', '.join(sorted(OUTSIDE_REPO))}.")
    if AI_MARKERS.search(desc) and not outside:
        errs.append("description de MR : elle porte une mention d'outil IA mais la case "
                    "« rédigé avec l'IA (hors dépôt) » n'est pas cochée.")
    return errs


def mr_description_errors(rng: str, ai_commits: bool) -> list[str]:
    env = os.environ
    if env.get("CI_PIPELINE_SOURCE") != "merge_request_event":
        return []
    desc = env.get("CI_MERGE_REQUEST_DESCRIPTION")
    if desc is None:  # variable absente (GitLab ancien) : rien à contrôler
        print("ℹ description de MR non transmise par GitLab : contrôle ignoré")
        return []
    entries = []
    for p in added_entries(rng):
        if p.exists():
            with contextlib.suppress(tomllib.TOMLDecodeError):  # déjà signalé par validate()
                entries.append(load(p))
    truncated = env.get("CI_MERGE_REQUEST_DESCRIPTION_IS_TRUNCATED") == "true"
    return check_mr_description(desc, truncated, ai_commits, entries)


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
        msgs = check_range(rng)
        if a.ci:
            msgs += mr_description_errors(rng, bool(ai_commits_in(rng)))
        for msg in msgs:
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
            e["support"] = ", ".join(e.get("support") or [])
            rows.append({k: str(e.get(k, "")).strip() for k, _ in COLUMNS})
    rows.sort(key=lambda r: (r["date"], r["depot"]))
    with open(a.output, "w", encoding="utf-8-sig", newline="") as f:  # ; + BOM : s'ouvre bien dans Excel FR
        w = csv.writer(f, delimiter=";")
        w.writerow([h for _, h in COLUMNS])
        w.writerows([[r[k] for k, _ in COLUMNS] for r in rows])
    if a.md:
        md_keys = ("a_quoi", "support", "outil", "verifie", "gain", "par_qui")
        cols = [c for c in COLUMNS if c[0] in md_keys]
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
    n.add_argument("--support", required=True,
                   help="où l'IA a servi, séparé par des virgules : " + ", ".join(SUPPORTS))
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
