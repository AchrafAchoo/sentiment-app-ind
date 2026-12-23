"""Réglages et appels HTTP partagés par les pages du tableau de bord.

Les pages ne font jamais de requête elles-mêmes : elles passent par ces fonctions,
qui fixent un délai à chaque appel et traduisent les pannes en messages lisibles.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import requests
import streamlit as st

# Adresses par défaut, modifiables dans la barre latérale ou par variable d'environnement.
URL_SENTIMENT_DEFAUT = os.getenv("SENTIMENT_API_URL", os.getenv("API_URL", "http://localhost:8000"))
URL_RAG_DEFAUT = os.getenv("RAG_API_URL", os.getenv("API_URL", "http://localhost:8000"))
URL_OLLAMA_DEFAUT = os.getenv("OLLAMA_URL", "http://localhost:11434")
URL_MLFLOW_DEFAUT = os.getenv("MLFLOW_URL", "http://localhost:5000")

DELAI_ETAT_S = 3          # vérification d'un service
DELAI_PREDICTION_S = 10   # un avis
DELAI_RAG_S = 300         # un appel au modèle de langage peut dépasser une minute sur un processeur
SEUIL_ABSTENTION = 0.60   # valeur par défaut de l'API (SEUIL_ABSTENTION dans api\model.py)

CMD_API = "uvicorn api.main:app --port 8000"
CMD_OLLAMA = "ollama serve        # ou lancer l'application Ollama"
CMD_MLFLOW = "docker compose --profile tracking up -d mlflow"


class ErreurService(Exception):
    """Erreur dont le message peut être montré tel quel à l'utilisateur."""


@dataclass
class Etat:
    """État d'un service, tel que l'affiche la page d'accueil."""

    ok: bool
    resume: str
    details: dict = field(default_factory=dict)
    aide: str = ""          # commande qui démarre le service quand il est arrêté
    attention: str = ""     # service joignable mais incomplet (index vide, modèle absent...)


# ---------------------------------------------------------------------------
# Adresses choisies dans la barre latérale
# ---------------------------------------------------------------------------

def _adresse(cle: str, defaut: str) -> str:
    return str(st.session_state.get(cle) or defaut).strip().rstrip("/")


def url_sentiment() -> str:
    return _adresse("url_sentiment", URL_SENTIMENT_DEFAUT)


def url_rag() -> str:
    return _adresse("url_rag", URL_RAG_DEFAUT)


def url_ollama() -> str:
    return _adresse("url_ollama", URL_OLLAMA_DEFAUT)


def url_mlflow() -> str:
    return _adresse("url_mlflow", URL_MLFLOW_DEFAUT)


# ---------------------------------------------------------------------------
# États des services
# ---------------------------------------------------------------------------

def etat_sentiment(url: str) -> Etat:
    try:
        r = requests.get(f"{url}/health", timeout=DELAI_ETAT_S)
    except requests.RequestException:
        return Etat(False, "API injoignable", aide=CMD_API)
    if r.status_code != 200:
        return Etat(False, f"API en erreur ({r.status_code})", aide=CMD_API)
    corps = r.json()
    if corps.get("model_loaded") is False:
        return Etat(False, "API lancée, modèle non chargé", corps,
                    aide="Test-Path models\\model.joblib   # doit afficher True")
    return Etat(True, "Modèle chargé", corps)


def etat_rag(url: str) -> Etat:
    try:
        r = requests.get(f"{url}/v1/rag/stats", timeout=DELAI_ETAT_S)
    except requests.RequestException:
        return Etat(False, "API injoignable", aide=CMD_API)
    if r.status_code == 404:
        return Etat(False, "Routes RAG absentes", aide="Select-String -Path api\\main.py -Pattern rag_router")
    if r.status_code != 200:
        return Etat(False, f"API en erreur ({r.status_code})", aide=CMD_API)
    stats = r.json()
    etat = Etat(True, f"{stats.get('chunks', '?')} chunks indexés", stats)
    if stats.get("chunks") == 0:
        etat.attention = "Index vide : python -m rag.ingest, puis redémarrer l'API."
    return etat


def etat_ollama(url: str, modele_attendu: str | None = None) -> Etat:
    try:
        r = requests.get(f"{url}/api/tags", timeout=DELAI_ETAT_S)
    except requests.RequestException:
        return Etat(False, "Ollama injoignable", aide=CMD_OLLAMA)
    if r.status_code != 200:
        return Etat(False, f"Ollama en erreur ({r.status_code})", aide=CMD_OLLAMA)
    modeles = [m.get("name", "?") for m in r.json().get("models", [])]
    etat = Etat(True, f"{len(modeles)} modèle(s) installé(s)", {"modeles": modeles})
    if modele_attendu and not any(m == modele_attendu or m.startswith(modele_attendu + ":") for m in modeles):
        etat.attention = f"Modèle {modele_attendu} absent : ollama pull {modele_attendu}"
    return etat


def etat_mlflow(url: str) -> Etat:
    try:
        r = requests.get(f"{url}/health", timeout=DELAI_ETAT_S)
    except requests.RequestException:
        return Etat(False, "Arrêté (facultatif)", aide=CMD_MLFLOW)
    if r.status_code != 200:
        return Etat(False, f"En erreur ({r.status_code})", aide=CMD_MLFLOW)
    return Etat(True, "En marche")


# ---------------------------------------------------------------------------
# Sentiment
# ---------------------------------------------------------------------------

def predire(url: str, texte: str) -> dict:
    """POST /predict. Renvoie label, confidence et latence_ms."""
    debut = time.perf_counter()
    try:
        r = requests.post(f"{url}/predict", json={"text": texte}, timeout=DELAI_PREDICTION_S)
    except requests.RequestException as exc:
        raise ErreurService("API injoignable") from exc
    if r.status_code == 422:
        raise ErreurService("Texte refusé : il est vide ou ne contient que des blancs.")
    if r.status_code != 200:
        raise ErreurService(f"Erreur de l'API ({r.status_code})")
    corps = r.json()
    return {
        "label": corps.get("label", "?"),
        "confidence": float(corps.get("confidence", 0.0)),
        "latence_ms": round((time.perf_counter() - debut) * 1000),
    }


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------

@st.cache_data(ttl=30, show_spinner=False)
def champs_de_la_route(url: str, chemin: str) -> list[str] | None:
    """Champs du corps JSON accepté par POST <chemin>, lus dans /openapi.json.

    None : route absente ou API injoignable. Liste vide : route sans corps.
    """
    try:
        spec = requests.get(f"{url}/openapi.json", timeout=DELAI_ETAT_S).json()
    except (requests.RequestException, ValueError):
        return None
    operation = spec.get("paths", {}).get(chemin, {}).get("post")
    if operation is None:
        return None
    schema = (operation.get("requestBody", {}).get("content", {})
              .get("application/json", {}).get("schema"))
    if not schema:
        return []
    if "$ref" in schema:
        nom = schema["$ref"].split("/")[-1]
        schema = spec.get("components", {}).get("schemas", {}).get(nom, {})
    return sorted(schema.get("properties", {}))


def poser_question(url: str, corps: dict) -> dict:
    """POST /v1/rag/ask. Renvoie le JSON complet de l'API."""
    try:
        r = requests.post(f"{url}/v1/rag/ask", json=corps, timeout=DELAI_RAG_S)
    except requests.Timeout as exc:
        raise ErreurService(f"Pas de réponse en {DELAI_RAG_S} s : Ollama est peut-être occupé ou arrêté.") from exc
    except requests.RequestException as exc:
        raise ErreurService("API injoignable") from exc
    if r.status_code == 422:
        raise ErreurService("Question refusée par l'API (422) : 3 caractères au moins.")
    if r.status_code != 200:
        raise ErreurService(f"L'API a répondu {r.status_code} : {r.text[:300]}")
    return r.json()


# ---------------------------------------------------------------------------
# Affichage commun
# ---------------------------------------------------------------------------

def bandeau_etat(nom: str, url: str, etat: Etat) -> None:
    """Une ligne en haut de page : service prêt, incomplet ou arrêté."""
    if not etat.ok:
        st.error(f"{nom} : {etat.resume} ({url}). Pour le démarrer :", icon=":material/error:")
        st.code(etat.aide, language="powershell", wrap_lines=True)
    elif etat.attention:
        st.warning(f"{nom} : {etat.resume}. {etat.attention}", icon=":material/warning:")
    else:
        st.success(f"{nom} : {etat.resume} ({url})", icon=":material/check_circle:")
