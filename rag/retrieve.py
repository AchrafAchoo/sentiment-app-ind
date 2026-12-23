"""Recherche : une question -> les k passages les plus proches, avec leur score."""
from dataclasses import dataclass

from rag.index import collection, encoder, modele_embedding


@dataclass
class Hit:
    score: float
    source: str
    section: str
    tp: str
    texte: str


class Retriever:
    def __init__(self, col=None):
        self.col = col if col is not None else collection()
        modele_embedding()  # chargé au démarrage, pas à la première question

    def search(self, question: str, k: int = 4, tp: str | None = None) -> list[Hit]:
        total = self.col.count()
        if total == 0:
            return []
        vecteur = encoder([question])[0].tolist()
        where = {"tp": tp.upper()} if tp else None
        r = self.col.query(query_embeddings=[vecteur], n_results=min(k, total), where=where,
                           include=["documents", "metadatas", "distances"])
        hits = []
        for doc, meta, distance in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
            hits.append(Hit(round(1.0 - float(distance), 4), meta["source"], meta["section"],
                            meta["tp"], doc))
        return hits
