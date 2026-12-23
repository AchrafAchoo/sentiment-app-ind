"""Modèle d'embedding et collection ChromaDB.

EMB_MODEL : modèle d'embedding (lu sur le disque si HF_HUB_OFFLINE=1).
CHROMA_DIR : dossier de l'index, relatif à la racine du dépôt.
"""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parents[1]
load_dotenv(RACINE / ".env")

EMB_MODEL = os.getenv("EMB_MODEL", "ibm-granite/granite-embedding-107m-multilingual")
CHROMA_DIR = os.getenv("CHROMA_DIR", "data/chroma")
COLLECTION = "cours"
MAX_TOKENS = 512  # au-delà, le modèle d'embedding ne lit pas la fin du texte


@lru_cache(maxsize=1)
def modele_embedding():
    """Chargé une seule fois. Publié en bfloat16 : on le convertit en float32."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMB_MODEL).float()


def encoder(textes):
    """Vecteurs normalisés (longueur 1) : la similarité cosinus devient un produit scalaire."""
    return modele_embedding().encode(list(textes), normalize_embeddings=True,
                                     convert_to_numpy=True, show_progress_bar=False)


def nb_tokens(texte: str) -> int:
    return len(modele_embedding().tokenizer(texte, add_special_tokens=True)["input_ids"])


def _dossier(chemin=None) -> Path:
    dossier = Path(chemin or CHROMA_DIR)
    return dossier if dossier.is_absolute() else RACINE / dossier


def _client(chemin=None):
    import chromadb
    from chromadb.config import Settings

    return chromadb.PersistentClient(path=str(_dossier(chemin)),
                                     settings=Settings(anonymized_telemetry=False))


def collection(chemin=None, nom: str = COLLECTION):
    """Collection persistante, distance cosinus."""
    return _client(chemin).get_or_create_collection(nom, metadata={"hnsw:space": "cosine"})


def supprimer_collection(chemin=None, nom: str = COLLECTION) -> None:
    client = _client(chemin)
    if nom in [c if isinstance(c, str) else c.name for c in client.list_collections()]:
        client.delete_collection(nom)
