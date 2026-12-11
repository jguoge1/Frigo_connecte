"""Tests de l'outil journal-ia/journal_ia.py (sans dépendance, stdlib seulement)."""

from __future__ import annotations

import datetime as dt
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "journal-ia" / "journal_ia.py"
TEMPLATE = ROOT / ".gitlab" / "merge_request_templates" / "Default.md"

spec = importlib.util.spec_from_file_location("journal_ia", SCRIPT)
jia = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jia)

OLD = dt.date(2026, 10, 14)
NEW = dt.date(2026, 10, 16)


def entry(**kw) -> dict:
    e = {
        "date": NEW,
        "a_quoi": "x",
        "outil": "Claude",
        "par_qui": "Ulysse",
        "verifie": "relu ligne à ligne et testé",
        "gain": "une demi-journée de rédaction",
        "support": ["code"],
    }
    e.update(kw)
    return {k: v for k, v in e.items() if v is not None}


def desc(aucune=" ", depot=" ", hors=" ", extra="") -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    text = text.replace("- [ ] Pas d'IA", f"- [{aucune}] Pas d'IA")
    text = text.replace(
        "- [ ] IA utilisée pour le contenu", f"- [{depot}] IA utilisée pour le contenu"
    )
    text = text.replace("- [ ] IA utilisée hors dépôt", f"- [{hors}] IA utilisée hors dépôt")
    return text + extra


# --- champ support -----------------------------------------------------------


def test_old_entry_without_support_stays_valid():
    assert jia.validate_support(entry(date=OLD, support=None)) == []


def test_new_entry_requires_support():
    errs = jia.validate_support(entry(support=None))
    print(errs)
    assert errs and "support" in errs[0]


@pytest.mark.parametrize("bad", [[], "code", ["code", "slides"], [1]])
def test_support_rejects_bad_values(bad):
    assert jia.validate_support(entry(support=bad))


def test_support_accepts_known_values():
    assert jia.validate_support(entry(support=["mr", "jira", "commit"])) == []


# --- description de MR -------------------------------------------------------


def test_template_has_the_three_boxes():
    assert jia.find_boxes(TEMPLATE.read_text(encoding="utf-8")) == dict.fromkeys(jia.BOX_IDS, False)


# Description telle que l'éditeur visuel de GitLab la réécrit : chaque commentaire
# déplacé sur sa propre ligne, après une ligne vide (cas réel, MR !2).
RICH_TEXT = """## Journal d'usage de l'IA

- [ ] Pas d'IA utilisée dans cette MR

  <!--journal:aucune-->
- [x] IA utilisée pour le contenu du dépôt (code, tests, doc, config) : entrée(s) ajoutée(s)

  <!--journal:depot-->
- [x] IA utilisée hors dépôt (description de cette MR, messages de commit, tickets Jira, rendus)

  <!--journal:hors-depot-->

## Quoi
"""


@pytest.mark.parametrize(
    "text",
    [
        RICH_TEXT,
        RICH_TEXT.replace("\n", "\r\n"),
        "\n".join(line for line in RICH_TEXT.splitlines() if "<!--" not in line),
    ],
    ids=["commentaires sur leur ligne", "fins de ligne Windows", "sans commentaires"],
)
def test_boxes_found_whatever_the_editor_did(text):
    boxes = jia.find_boxes(text)
    print(f"\n  {boxes}")
    assert boxes == {"aucune": False, "depot": True, "hors-depot": True}


def test_missing_box_error_shows_what_ci_received():
    errs = jia.check_mr_description("## Quoi\n- [x] autre chose", False, False, [])
    print("\n" + errs[0])
    assert "aucune" in errs[0] and "| ## Quoi" in errs[0]


def test_template_section_is_at_the_top():
    first = TEMPLATE.read_text(encoding="utf-8").lstrip().splitlines()[0]
    assert "Journal d'usage de l'IA" in first


CASES = [
    # (description, commits IA ?, entrées de la MR, fragment d'erreur attendu ou None)
    ("rien coché", desc(), False, [], "aucune case"),
    ("pas d'IA + commits IA", desc(aucune="x"), True, [], "commits sont assistés"),
    ("pas d'IA + case IA", desc(aucune="x", depot="x"), False, [entry()], "en même temps"),
    ("dépôt sans entrée", desc(depot="x"), True, [], "aucune entrée"),
    ("hors dépôt, support code seul", desc(hors="x"), False, [entry()], "support"),
    (
        "marqueur IA sans case",
        desc(depot="x", extra="\n🤖 Generated with [Claude Code]"),
        True,
        [entry()],
        "mention d'outil IA",
    ),
    ("pas d'IA, rien d'autre", desc(aucune="x"), False, [], None),
    ("dépôt + entrée", desc(depot="x"), True, [entry()], None),
    (
        "hors dépôt + entrée mr",
        desc(depot="x", hors="x", extra="\n🤖 Generated with [Claude Code]"),
        True,
        [entry(support=["code", "mr"])],
        None,
    ),
]


@pytest.mark.parametrize(
    ("name", "description", "ai", "entries", "expected"), CASES, ids=[c[0] for c in CASES]
)
def test_mr_description_rules(name, description, ai, entries, expected):
    errs = jia.check_mr_description(description, False, ai, entries)
    print(f"\n  {name}: {errs or 'OK'}")
    if expected is None:
        assert errs == []
    else:
        assert any(expected in e for e in errs), errs


def test_missing_section_mentions_truncation():
    errs = jia.check_mr_description("## Quoi\nrien", True, False, [])
    assert "tronquée" in errs[0]


# --- bout en bout : check --ci dans un faux pipeline de MR --------------------


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "journal-ia").mkdir()
    shutil.copy(SCRIPT, tmp_path / "journal-ia" / "journal_ia.py")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.org")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "init")
    return tmp_path


def run_ci(repo: Path, base: str, description: str) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "CI_PIPELINE_SOURCE": "merge_request_event",
        "CI_MERGE_REQUEST_DIFF_BASE_SHA": base,
        "CI_COMMIT_SHA": git(repo, "rev-parse", "HEAD"),
        "CI_MERGE_REQUEST_DESCRIPTION": description,
    }
    return subprocess.run(
        [sys.executable, "journal-ia/journal_ia.py", "check", "--ci"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )


def add_entry(repo: Path, support: str) -> None:
    subprocess.run(
        [
            sys.executable,
            "journal-ia/journal_ia.py",
            "new",
            "--a-quoi",
            "Rédaction de la MR",
            "--outil",
            "Claude",
            "--par-qui",
            "Ulysse",
            "--support",
            support,
            "--verifie",
            "relu et corrigé avant publication",
            "--gain",
            "une heure de rédaction gagnée",
        ],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def test_ci_end_to_end(repo: Path):
    base = git(repo, "rev-parse", "HEAD")
    add_entry(repo, "mr,commit")
    git(repo, "add", ".")
    git(
        repo, "commit", "-q", "-m", "docs: entrée\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
    )

    ok = run_ci(repo, base, desc(hors="x", extra="\n🤖 Generated with [Claude Code]"))
    bad = run_ci(repo, base, desc(aucune="x"))
    print("\n  bonne description :", ok.stdout.strip())
    print("  « Pas d'IA » coché :", bad.stdout.strip().splitlines()[0])
    assert ok.returncode == 0, ok.stdout
    assert bad.returncode == 1 and "Pas d'IA" in bad.stdout


def test_ci_without_description_variable_skips(repo: Path):
    base = git(repo, "rev-parse", "HEAD")
    env = {k: v for k, v in os.environ.items() if k != "CI_MERGE_REQUEST_DESCRIPTION"}
    env.update(
        CI_PIPELINE_SOURCE="merge_request_event",
        CI_MERGE_REQUEST_DIFF_BASE_SHA=base,
        CI_COMMIT_SHA=base,
    )
    r = subprocess.run(
        [sys.executable, "journal-ia/journal_ia.py", "check", "--ci"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0 and "ignoré" in r.stdout


def test_build_has_support_column(repo: Path):
    add_entry(repo, "jira")
    subprocess.run(
        [sys.executable, "journal-ia/journal_ia.py", "build", "-o", "j.csv", "--md", "j.md"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    csv_text = (repo / "j.csv").read_text(encoding="utf-8-sig")
    print("\n" + (repo / "j.md").read_text(encoding="utf-8"))
    assert "Support" in csv_text.splitlines()[0] and ";jira;" in csv_text


# --- push d'un correctif qui cite une entrée déjà commitée ---------------------


def run_push_ci(repo: Path, before: str) -> subprocess.CompletedProcess:
    """Pipeline de branche (pas encore de MR) : seule la plage poussée est contrôlée."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CI_")}
    env.update(
        CI_PIPELINE_SOURCE="push",
        CI_COMMIT_BEFORE_SHA=before,
        CI_COMMIT_SHA=git(repo, "rev-parse", "HEAD"),
    )
    return subprocess.run(
        [sys.executable, "journal-ia/journal_ia.py", "check", "--ci"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )


def follow_up_commit(repo: Path, trailer: str) -> str:
    """Commite l'entrée, puis un correctif assisté par IA ; renvoie le SHA d'avant le correctif."""
    add_entry(repo, "code")
    git(repo, "add", ".")
    git(
        repo,
        "commit",
        "-q",
        "-m",
        "feat: travail\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
    )
    before = git(repo, "rev-parse", "HEAD")
    (repo / "fix.txt").write_text("correctif\n", encoding="utf-8")
    git(repo, "add", ".")
    git(
        repo,
        "commit",
        "-q",
        "-m",
        f"fix: correctif\n\n{trailer}\nCo-Authored-By: Claude <noreply@anthropic.com>",
    )
    return before


def test_follow_up_citing_existing_entry_passes(repo: Path):
    before = follow_up_commit(repo, "Journal-IA: PLACEHOLDER")
    # réécrit le trailer avec le vrai nom de fichier de l'entrée
    (entry,) = [p for p in (repo / "journal-ia").glob("*.toml") if not p.name.startswith("_")]
    msg = git(repo, "log", "-1", "--format=%B").replace("PLACEHOLDER", f"journal-ia/{entry.name}")
    git(repo, "commit", "-q", "--amend", "-m", msg)
    r = run_push_ci(repo, before)
    assert r.returncode == 0, r.stdout


def test_follow_up_citing_missing_entry_fails(repo: Path):
    before = follow_up_commit(repo, "Journal-IA: journal-ia/2026-01-01-inexistante.toml")
    r = run_push_ci(repo, before)
    assert r.returncode == 1 and "fix: correctif" in r.stdout


def test_follow_up_without_trailer_fails(repo: Path):
    before = follow_up_commit(repo, "")
    r = run_push_ci(repo, before)
    assert r.returncode == 1 and "citez son entrée existante" in r.stdout
