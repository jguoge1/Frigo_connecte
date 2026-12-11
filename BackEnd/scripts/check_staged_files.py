"""Pre-commit hook: refuse secrets files and large files (SCRUM-61)."""

import sys
from pathlib import Path

MAX_BYTES = 5_000_000


def problem(path: Path) -> str | None:
    if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
        return "fichier de secrets (.env) : ne jamais le commiter"
    if path.is_file() and path.stat().st_size > MAX_BYTES:
        return f"fichier de plus de {MAX_BYTES // 1_000_000} Mo"
    return None


def main(paths: list[str]) -> int:
    bad = [(p, why) for p in paths if (why := problem(Path(p)))]
    for p, why in bad:
        print(f"refusé : {p} — {why}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
