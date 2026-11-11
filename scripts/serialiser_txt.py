"""Assemble les fichiers texte suivis par Git dans un seul fichier lisible."""

from __future__ import annotations

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "sentiment-app-serialise.txt"
EXCLUDED_PREFIXES = (".git/", ".venv/", "roue-tp6/", "node_modules/")
EXCLUDED_SUFFIXES = (".zip", ".gz", ".whl", ".joblib", ".parquet", ".pdf", ".ipynb")
MAX_SIZE = 1_000_000


def fichiers_suivis() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
    )
    paths = (Path(raw) for raw in result.stdout.decode().split("\0") if raw)
    return [
        path
        for path in paths
        if not path.as_posix().startswith(EXCLUDED_PREFIXES)
        and not path.as_posix().lower().endswith(EXCLUDED_SUFFIXES)
        and path.as_posix() != OUTPUT.relative_to(ROOT).as_posix()
        and (ROOT / path).stat().st_size <= MAX_SIZE
    ]


def est_texte(path: Path) -> bool:
    contenu = path.read_bytes()
    return b"\0" not in contenu


def main() -> None:
    fichiers = [path for path in fichiers_suivis() if est_texte(ROOT / path)]
    with OUTPUT.open("w", encoding="utf-8") as destination:
        destination.write("SENTIMENT-APP - SERIALISATION TEXTUELLE\n")
        destination.write("Les fichiers binaires, secrets et environnements sont exclus.\n\n")
        destination.write("FICHIERS INCLUS\n")
        destination.write("\n".join(f"- {path.as_posix()}" for path in fichiers))
        destination.write("\n\n")
        for path in fichiers:
            destination.write(f"\n{'=' * 80}\nFILE: {path.as_posix()}\n{'=' * 80}\n")
            destination.write((ROOT / path).read_text(encoding="utf-8", errors="replace"))
            destination.write("\n")
    print(f"Serialisation creee : {OUTPUT} ({len(fichiers)} fichiers)")


if __name__ == "__main__":
    main()