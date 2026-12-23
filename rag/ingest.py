"""Ingestion : corpus Markdown -> chunks -> embeddings -> index ChromaDB.

    python -m rag.ingest            ajoute ou remplace (upsert) les chunks du corpus
    python -m rag.ingest --vider    efface l'index avant d'ingérer

RAG_NETTOYER=0 (variable de session) : les commentaires HTML ne sont pas retirés (T8).
"""
import argparse
import os
import re
from pathlib import Path

from rag.chunking import decouper
from rag.index import MAX_TOKENS, RACINE, collection, encoder, nb_tokens, supprimer_collection

CORPUS = RACINE / "data" / "corpus"
COMMENTAIRE_HTML = re.compile(r"<!--.*?-->", re.S)


def nettoyer(texte: str) -> str:
    """Retire les commentaires HTML, invisibles une fois le Markdown affiché."""
    return COMMENTAIRE_HTML.sub("", texte)


def tp_de(nom: str) -> str:
    """Métadonnée tp : le numéro de TP lu dans le nom du fichier, sinon AUTRE."""
    trouve = re.search(r"TP\d+", nom, re.I)
    return trouve.group(0).upper() if trouve else "AUTRE"


def ingerer(dossier: Path = CORPUS, col=None, vider: bool = False,
            nettoyage: bool | None = None, verbeux: bool = True) -> int:
    if nettoyage is None:
        nettoyage = os.getenv("RAG_NETTOYER", "1") != "0"
    if col is None:
        if vider:
            supprimer_collection()
        col = collection()
    for fichier in sorted(Path(dossier).glob("*.md")):
        texte = fichier.read_text(encoding="utf-8")
        if nettoyage:
            texte = nettoyer(texte)
        chunks = decouper(texte)
        if not chunks:
            continue
        tronques = sum(1 for c in chunks if nb_tokens(c.texte) > MAX_TOKENS)
        ids = [f"{fichier.name}#{i}" for i in range(len(chunks))]
        col.upsert(
            ids=ids,
            embeddings=encoder([c.texte for c in chunks]).tolist(),
            documents=[c.texte for c in chunks],
            metadatas=[{"source": fichier.name, "section": c.section, "tp": tp_de(fichier.name)}
                       for c in chunks],
        )
        anciens = col.get(where={"source": fichier.name})["ids"]
        superflus = [i for i in anciens if i not in set(ids)]
        if superflus:
            col.delete(ids=superflus)
        if verbeux:
            print(f"{len(chunks):4d} chunks dont {tronques:2d} tronqués  {fichier.name}")
    total = col.count()
    if verbeux:
        print(f"total dans l'index : {total}")
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestion du corpus dans l'index ChromaDB")
    parser.add_argument("--vider", action="store_true", help="effacer l'index avant d'ingérer")
    args = parser.parse_args()
    ingerer(vider=args.vider)


if __name__ == "__main__":
    main()
