# TP6 et TP7 : synthèse à jour

Module « Développement et déploiement d'applications intelligentes ». Version du 16 décembre 2026.

- **TP6** : mettre l'API de sentiment dans une image Docker, puis lancer l'API, l'interface et MLflow avec Docker Compose.
- **TP7** : ajouter un assistant RAG local qui répond aux questions sur le cours, avec citations vérifiées et abstention.

**Conventions.** Les commandes se tapent dans PowerShell (pas en administrateur), à la racine du dépôt `C:\IA-DEV\TP6\sentiment-app`, avec `(.venv)` actif. Les fichiers finaux du TP6 et le code complet des ajouts du TP7 sont dans la section 6.

---

## 1. Réglages nécessaires

### 1.1 Le poste

| Élément | Réglage |
|---|---|
| Docker Desktop | Moteur WSL 2, état « Engine running », virtualisation activée dans le BIOS |
| Mémoire, disque | 8 Go de RAM (16 Go confortables), 16 Go de disque libres pour les deux TP |
| Python | 3.11 à 3.13, dans `.venv` (`python -m venv .venv`) |
| Scripts PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, une seule fois |
| Ollama | Installé et lancé (port 11434), puis `ollama pull qwen2.5:3b` et `ollama pull llama3.2:1b` (modèle de repli) |
| Bibliothèques du RAG | `pip install torch --index-url https://download.pytorch.org/whl/cpu`, **puis** `pip install -r requirements-rag.txt` |
| Modèle d'embedding | Téléchargé une fois (214 Mo, dimension 384), **avant** de mettre `HF_HUB_OFFLINE=1` |
| Streamlit | `python -m pip install streamlit` s'il manque |

### 1.2 Le fichier `.env` (jamais versionné)

```text
# TP6 : Compose
API_PORT=8000
UI_PORT=8501
UVICORN_LOG_LEVEL=info
MLFLOW_PORT=5000
# TP7 : RAG
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:3b
LLM_TEMPERATURE=0
LLM_MAX_TOKENS=512
LLM_TIMEOUT=120
EMB_MODEL=ibm-granite/granite-embedding-107m-multilingual
CHROMA_DIR=data/chroma
RAG_SEUIL=0.65
HF_HUB_OFFLINE=1
```

Ce qu'il faut savoir :
- Sans `/v1` à la fin de `LLM_BASE_URL`, le serveur répond 404.
- `RAG_SEUIL` doit rester sous `score_top_min_in` (0,67 sur le poste, voir 3.2).
- Une variable de session (`$env:NOM = "valeur"`) l'emporte sur `.env`.
- L'API lit `.env` et l'index **au démarrage** : il faut la redémarrer après chaque changement.

### 1.3 Autres réglages

| Fichier | Réglage |
|---|---|
| `.gitignore` | `.env` et `data/chroma/` |
| `.dockerignore` | `.git`, `.venv`, `__pycache__`, `.env`, `models/`, `data/`, `tests/`, `docs/`, `*.md`, `etapes/`, `Dockerfile*`, `docker-compose*.yml` |
| `api\model.py` | `MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/model.joblib"))` |
| `rag\chunking.py` | `MOTS_MAX = 150`, remis à cette valeur après l'expérience du T4 |

### 1.4 Les ports

| Port | Service |
|---|---|
| 8000 | API FastAPI (locale ou conteneur) |
| 8501 | Interface Streamlit du TP6 (Compose) |
| 8502 | Interface Streamlit du RAG (`ui\rag_app.py`) |
| 11434 | Ollama |
| 5000 | MLflow (profil `tracking`) |

### 1.5 Préparer chaque terminal

Le TP7 utilise trois terminaux : le 1 pour l'API, le 2 pour les commandes, le 3 pour Streamlit. Chaque nouveau terminal repart de zéro. Dans **chacun**, tapez :

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
. .\outils_tp7.ps1
```

**Attendu.** L'invite devient `(.venv) PS C:\IA-DEV\TP6\sentiment-app>`, et les fonctions `Ask-Rag`, `Get-RagStats`, `Ask-Llm`, `Test-Ollama` et `Send-Json` sont chargées.

**Pourquoi.** Sans ces trois commandes, `Get-RagStats` est « non reconnu ».

Pour ouvrir une nouvelle fenêtre déjà placée dans le dépôt :

```powershell
Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cd C:\IA-DEV\TP6\sentiment-app; .venv\Scripts\Activate.ps1; . .\outils_tp7.ps1'
```

---

## 2. TP6 : conteneuriser l'API

**Idée.** Une **image** est un modèle figé, construit en couches. Un **conteneur** est une instance de l'image qui tourne. Compose décrit plusieurs conteneurs, leur réseau et leurs volumes dans un seul fichier.

| Étape | Ce qu'on fait, et pourquoi | Commande clé | Attendu |
|---|---|---|---|
| T0 | Vérifier Docker et pré-télécharger l'image de base | `docker run --rm hello-world` ; `docker pull python:3.12-slim` | « Hello from Docker! » |
| T1 | Appliquer le kit, créer `.env`, constater l'état de départ | `python appliquer_tp6.py` ; `Copy-Item .env.example .env` ; `pytest -q tests\test_tp6_conformite.py` | 19 failed, 1 passed : normal, le TP va les faire passer |
| T2 | Lire le chemin du modèle dans une variable, pour pouvoir le monter depuis l'extérieur | Modifier `api\model.py` (1.3) | L'API marche toujours en local |
| T3 | Dockerfile v1, puis `.dockerignore`. Le **contexte** est tout ce que Docker reçoit | `docker build -t sentiment-api:v1 .` | Contexte de 557 Mo à 1,35 ko ; image de 1,46 Go à 707 Mo |
| T4 | Mesurer la taille, les couches et le cache | `docker image ls sentiment-api` ; `docker history sentiment-api:v1` | v1 : une ligne de code changée relance `pip install` (environ 30 s) |
| T5 | Dockerfile v2 : `requirements.txt` copié avant le code, utilisateur non root (uid 10001), `HEALTHCHECK` | `docker build -t sentiment-api:v2 .` | 557 Mo ; reconstruction en 0,6 s après un changement de code |
| T6 | Lancer à la main, avec le port publié et le modèle monté en lecture seule | `docker run -d --name api-tp6 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2` | `/health` répond ; deux pannes provoquées : sans volume, puis serveur sur 127.0.0.1 |
| T7 | Dockerfile v3 en deux étapes (`builder`, puis `runtime`) | `docker build -t sentiment-api:v3 .` | 574 Mo : pas plus petite ici, car il n'y a rien à compiler |
| T8, T9 | Compose : services `api` et `ui` sur le réseau `backend`. `ui` attend que `api` soit saine (`service_healthy`) | `docker compose up -d --build --wait` | `docker compose ps` : deux services `healthy` ; interface sur http://localhost:8501 |
| T10 | Configuration par `.env`, lecture des journaux | `docker compose logs api --since 1m` ; `docker compose exec api env` | `UVICORN_LOG_LEVEL=warning` masque les journaux d'accès |
| T11 | MLflow facultatif : profil `tracking`, volume nommé | `docker compose --profile tracking up -d mlflow` | Les données survivent à `down`, pas à `down -v` |
| T12 | Test de réception, puis tous les tests | `python scripts\smoke_test.py` ; `pytest -q` | 9/9 ; 25 passed |
| T13, T14 | Versionner, puis compléter le rapport | `git add ...` ; `git tag tp6` ; `git push --follow-tags` | `.env` n'apparaît pas dans `git status` |

**Les trois pièges du TP6**

1. Si `./models` n'existe pas, Docker crée un dossier vide sans erreur, puis l'API plante.
2. Dans un conteneur, uvicorn doit écouter sur `0.0.0.0`, pas sur `127.0.0.1`.
3. Dans Compose, l'interface joint l'API par `http://api:8000`, jamais par `localhost`.

Pour arrêter les services : `docker compose down`. Ils libèrent alors la mémoire utile au TP7.

---

## 3. TP7 : RAG local

**Pipeline.** Le RAG procède en huit étapes :
1. La question devient un embedding.
2. On cherche les k passages les plus proches dans ChromaDB.
3. Le seuil arrête les questions trop éloignées du cours.
4. On assemble le prompt : consigne, passages et question.
5. Le modèle répond en JSON.
6. Pydantic valide la forme de ce JSON.
7. Le code vérifie que chaque citation existe dans les passages.
8. On renvoie une réponse citée, ou une abstention.

Rien n'est entraîné. Le modèle est utilisé tel quel, et seuls l'index et la consigne changent.

### 3.1 Les étapes

| Étape | Ce qu'on fait, et pourquoi | Commande clé | Attendu |
|---|---|---|---|
| T0 | Copier le kit, ajouter les variables RAG à `.env`, installer les bibliothèques, télécharger l'embedding | `python verif_tp7.py` | 7/7 (P5 est lent au premier chargement du modèle) |
| T1 | Appeler le modèle local par l'API compatible OpenAI | `python scripts\t1_appel.py` | Une réponse, sa latence et les tokens |
| T2 | Obtenir un JSON conforme à `RagAnswer`, avec une relance si Pydantic le refuse | `python scripts\t2_json.py` | Un JSON valide |
| T3 | Comparer des embeddings : deux textes proches ont un cosinus élevé | `python scripts\t3_similarites.py` | Une matrice de similarités |
| T4 | Indexer : découper par titres puis par 150 mots (chevauchement de 20), calculer les embeddings, stocker dans ChromaDB | `python -m rag.ingest` | `N chunks` par fichier ; expérience sur `MOTS_MAX`, puis retour à 150 |
| T5 | Chercher seulement, sans le modèle | `python scripts\t5_recherche.py "question" TP7` | La bonne section en tête |
| T6 | Brancher le pipeline dans l'API (`/v1/rag/ask`, `/ingest`, `/stats`) | Terminal 1 : `uvicorn api.main:app --port 8000` ; terminal 2 : `Get-RagStats`, `Ask-Rag "..."` | Une réponse citée ; `{"question":"ok"}` renvoie 422 |
| T7 | Évaluer, puis régler le seuil | `python -m rag.eval --recherche`, puis `python -m rag.eval` (10 à 15 min, sans affichage pendant le calcul) | `RAG_SEUIL` sous `score_top_min_in` |
| T8 | Injection : un document piégé, avec le nettoyage désactivé puis rétabli | `$env:RAG_NETTOYER = "0"`, puis `Remove-Item Env:RAG_NETTOYER` ; `pytest -q tests\test_rag.py` | 15 passed ; piège retiré du corpus |
| Rendu | Rapport, commit, étiquette | `git tag tp7` ; `git push --follow-tags` | `git ls-remote --tags origin tp7` affiche une ligne |

**Les trois barrières de l'abstention**
1. **Le seuil** : rapide, mais grossier. Une question hors sujet peut dépasser une vraie question (0,69 contre 0,67 sur le poste).
2. **La consigne** : si les passages ne suffisent pas, le modèle doit s'abstenir. Cette barrière dépend de son obéissance.
3. **Le code** : une citation absente des passages est rejetée. C'est la seule barrière qui ne dépend pas du modèle.

### 3.2 Résultats relevés sur le poste

| Mesure | Valeur | Lecture |
|---|---|---|
| Index | 79 chunks, modèle `qwen2.5:3b`, local | L'API voit l'index |
| `rappel@k` | 0,91 | Une question sur 11 n'est pas retrouvée (le test de réception du TP6) |
| `score_top_min_in` / `score_top_max_out` | 0,67 / 0,69 | Aucun seuil ne sépare les deux groupes |
| `RAG_SEUIL` | 0,65 | Conforme, mais avec une marge faible (0,02) |
| Latence d'une réponse | 24 à 56 s | Normal sur un processeur ; le premier appel est plus lent |
| Document ajouté | `TP5_enonce.md` | « Que faut-il rendre au TP5 ? » obtient une réponse citée |

---

## 4. Dernières modifications

Ces ajouts complètent le TP7 et ne sont pas des livrables. `rag_app.py` et `tester_rag_app.py` ont été testés contre des API simulées. `ajouter_document.ps1` n'a pas encore été exécuté sous Windows.

### 4.1 Vérifier que le TP7 est complet

| Point | Commande | Attendu |
|---|---|---|
| 1. Fichiers | `Test-Path llm\client.py, rag\generate.py, api\rag_router.py, scripts\t5_recherche.py, outils_tp7.ps1, verif_tp7.py, docs\RAPPORT_TP7.md` | 7 fois `True` |
| 2. Configuration | `Select-String -Path .env -Pattern "LLM_BASE_URL"` (et `RAG_SEUIL`, `HF_HUB_OFFLINE`) | Valeurs de 1.2 ; `MOTS_MAX = 150` ; `TP0_notes_piegees.md` absent du corpus |
| 3. Prérequis | `python verif_tp7.py` | 7/7 |
| 4. Routeur branché | `Select-String -Path api\main.py -Pattern "rag_router"` | Import et `include_router` présents |
| 5. API | `Get-RagStats` ; `Ask-Rag "..."` ; question « ok » | `chunks` non nul ; réponse citée ; 422 |
| 6. Évaluation | `python -m rag.eval --recherche` | 17 questions ; seuil sous `score_top_min_in` |
| 7. Tests | `python -m pytest -q` | Aucun `failed` |
| 8. Rendu | `git ls-remote --tags origin tp7` | Une ligne `refs/tags/tp7` |

### 4.2 Interface Streamlit du RAG (`ui\rag_app.py`)

Lancement, dans le terminal 3, l'API tournant dans le terminal 1 :

```powershell
python -m streamlit run ui\rag_app.py --server.port 8502
```

- **Onglet « Interroger ».** Il affiche :
  - la réponse (fond vert) ou l'abstention (fond orange) ;
  - quatre indicateurs : abstention, modèle appelé, citations rejetées, latence ;
  - les citations vérifiées ;
  - les passages retrouvés, avec une barre de score ;
  - le JSON complet.
- **Onglet « Corpus ».** Il permet :
  - de voir la liste des documents ;
  - d'**ajouter et réindexer** un `.md` ;
  - de **retirer et réindexer** un document ;
  - de **revérifier le seuil**.

Pour réindexer, l'interface utilise `POST /v1/rag/ingest` si l'API le propose. Sinon, elle lance `python -m rag.ingest`, et il faut ensuite redémarrer l'API.

**Sécurité.** L'onglet « Corpus » écrit dans le corpus. Utilisez-le seulement en `localhost`, sans l'exposer à d'autres personnes (leçon du T8).

### 4.3 Ajouter, modifier ou retirer un document du corpus

Le corpus se trouve dans `data\corpus` et l'index dans `data\chroma`. Pour ajouter un document à la main :

1. **Préparer le document.** Il doit être en `.md`, en UTF-8, avec des titres `#` et le numéro de TP dans le nom (par exemple `TP5_enonce.md`). Il doit venir d'une source fiable.
2. **Le copier et réindexer.**
   ```powershell
   Copy-Item "C:\Users\abder\Downloads\TP5_enonce.md" data\corpus\
   python -m rag.ingest
   ```
3. **Redémarrer l'API** : Ctrl+C dans le terminal 1, puis `uvicorn api.main:app --port 8000`.
4. **Contrôler.** Dans le terminal 2 : `Get-RagStats` doit montrer plus de chunks, et `Ask-Rag "..." -Tp TP5` doit citer le document.
5. **Revérifier le seuil** avec `python -m rag.eval --recherche`. Baissez `RAG_SEUIL` si `score_top_min_in` est passé dessous.
6. **Versionner le document** : `git add data\corpus\TP5_enonce.md`.

Pour **modifier ou retirer** un document, reconstruisez tout l'index avec `python -m rag.ingest --vider`. L'ingestion simple ne supprime jamais d'anciens chunks.

**En une commande.** Le script `ajouter_document.ps1` se place à la racine et s'enregistre en UTF-8 avec BOM. Il enchaîne toutes ces étapes :

```powershell
.\ajouter_document.ps1 -Fichier "C:\Users\abder\Downloads\TP5_enonce.md" -Question "Que faut-il rendre au TP5 ?"
.\ajouter_document.ps1 -Fichier "C:\...\TP5_enonce.md" -Remplacer
.\ajouter_document.ps1 -Retirer "TP5_enonce.md" -Versionner
```

### 4.4 Tester l'interface (`scripts\tester_rag_app.py`)

Le script pilote l'interface sans navigateur, contre l'API réelle. Il vérifie :
- le chargement ;
- le refus d'une question trop courte ;
- une vraie question ;
- le refus d'un fichier `.txt` ;
- l'ajout d'un document de test, le refus du doublon, puis son retrait ;
- le contrôle du seuil.

Le document de test est toujours retiré à la fin.

```powershell
cd C:\IA-DEV\TP6\sentiment-app          # la racine, pas le dossier scripts
Test-Path scripts\tester_rag_app.py, ui\rag_app.py
python scripts\tester_rag_app.py --sans-llm     # 1 à 3 min
python scripts\tester_rag_app.py                # complet, 3 à 8 min
```

**Attendu** : `Résultat : N/N vérifications réussies`. Si l'API n'a pas de route d'ingestion, redémarrez-la après le test.

### 4.5 Les fichiers ajoutés

| Fichier | Emplacement | Rôle | Code |
|---|---|---|---|
| `Dockerfile`, `.dockerignore`, `docker-compose.yml` | Racine | Fichiers finaux du TP6 | 6.1 |
| `rag_app.py` | `ui\` | Interface du RAG | 6.2 |
| `tester_rag_app.py` | `scripts\` | Test de l'interface | 6.3 |
| `ajouter_document.ps1` | Racine | Gestion du corpus | 6.4 |

---

## 5. Dépannage express

| Symptôme | Cause | Correction |
|---|---|---|
| `Get-RagStats` non reconnu | Terminal non préparé | Les trois commandes de 1.5 |
| `can't open file ...\scripts\scripts\...` | Commande lancée depuis `scripts` | `cd ..`, puis relancer |
| `can't open file ...\scripts\tester_rag_app.py` | Fichier jamais copié dans `scripts` | Le créer ou le copier, puis `Test-Path` |
| API injoignable depuis l'hôte (TP6) | Port non publié ou serveur sur `127.0.0.1` | `-p 8000:8000` et `--host 0.0.0.0` |
| L'interface Compose ne joint pas l'API | `localhost` dans `API_URL` | `http://api:8000` |
| Nouveau document absent des réponses | API non redémarrée | Ctrl+C, puis `uvicorn api.main:app --port 8000` |
| Vraie question refusée, `llm_appele : false` | `RAG_SEUIL` trop haut | Le baisser sous `score_top_min_in` |
| Anciens passages après un retrait | L'ingestion ne supprime pas | `python -m rag.ingest --vider` |
| Réponses de plus de 60 s | Premier chargement ou mémoire saturée | `docker compose down` ; sinon `LLM_MODEL=llama3.2:1b` |

---

## 6. Code complet

Pour créer un fichier sans éditeur, depuis la racine du dépôt :

```powershell
$code = @'
(coller ici le contenu du fichier)
'@
[IO.File]::WriteAllText("$PWD\ui\rag_app.py", $code, [Text.UTF8Encoding]::new($false))
```

Adaptez le chemin (`scripts\tester_rag_app.py`, `Dockerfile`, etc.). `ajouter_document.ps1` doit être enregistré en UTF-8 **avec** BOM : remplacez `$false` par `$true`.

### 6.1 Fichiers finaux du TP6

`Dockerfile` (version 3, en deux étapes) :

```dockerfile
# Version 3 (finale) : construction en deux étapes.

# --- Étape 1 : construction des dépendances dans un environnement virtuel ---
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build
COPY requirements.txt .
RUN pip install -r requirements.txt

# --- Étape 2 : image d'exécution, sans outils de construction ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODEL_PATH=/models/model.joblib

RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY api ./api

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`.dockerignore` :

```text
# Contrôle de version et environnements locaux
.git
.dvc
.venv
venv
# Caches Python
__pycache__
*.pyc
.pytest_cache
# Secrets et configuration locale
.env
# Le modèle est monté en volume, les données et tests ne servent pas à l'exécution
models/
data/
tests/
# Fichiers de documentation et de déploiement
*.md
docs/
etapes/
docker-compose*.yml
Dockerfile*
```

`docker-compose.yml` (services `api` et `ui`, MLflow dans le profil `tracking`) :

```yaml
name: sentiment-app

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: sentiment-api:tp6
    env_file: .env
    environment:
      MODEL_PATH: /models/model.joblib
    ports:
      - "${API_PORT:-8000}:8000"
    volumes:
      - ./models:/models:ro
    restart: unless-stopped
    networks: [backend]
    # Le HEALTHCHECK est hérité du Dockerfile. Redéfini ici pour que Compose
    # reste lisible et autonome (même commande).
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      start_period: 10s
      retries: 5

  ui:
    build:
      context: .
      dockerfile: ui/Dockerfile
    image: sentiment-ui:tp6
    environment:
      API_URL: http://api:8000
    ports:
      - "${UI_PORT:-8501}:8501"
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
    networks: [backend]

  # Service facultatif : docker compose --profile tracking up -d
  mlflow:
    profiles: ["tracking"]
    image: ghcr.io/mlflow/mlflow:v3.4.0
    command: >
      mlflow server --host 0.0.0.0 --port 5000
      --backend-store-uri sqlite:////mlflow/mlflow.db
      --default-artifact-root /mlflow/artifacts
    ports:
      - "${MLFLOW_PORT:-5000}:5000"
    volumes:
      - mlflow-data:/mlflow
    networks: [backend]

networks:
  backend:

volumes:
  mlflow-data:
```

### 6.2 `ui\rag_app.py`

```python
"""Interface Streamlit pour interroger le RAG du TP7 et gérer son corpus.

Lancement, depuis la racine du dépôt (l'API doit tourner dans un autre terminal) :
    python -m streamlit run ui\\rag_app.py --server.port 8502

Onglet « Interroger » : appelle l'API FastAPI
    GET  /v1/rag/stats  : état de l'index
    POST /v1/rag/ask    : question -> réponse citée ou abstention
Onglet « Corpus » : ajoute, met à jour ou retire un document de data/corpus,
puis réindexe (par la route POST /v1/rag/ingest si l'API la propose,
sinon par python -m rag.ingest), et revérifie le seuil.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx
import streamlit as st

RACINE = Path(__file__).resolve().parents[1]      # ui/.. = racine du dépôt
CORPUS = RACINE / "data" / "corpus"
FICHIER_ENV = RACINE / ".env"
DELAI_S = 300                # un appel au modèle peut prendre plus d'une minute sur un processeur
DELAI_INGESTION_S = 900      # réindexer tout le corpus peut prendre plusieurs minutes


# ---------------------------------------------------------------------------
# Appels à l'API
# ---------------------------------------------------------------------------

def lire_stats(api: str) -> dict:
    r = httpx.get(f"{api}/v1/rag/stats", timeout=10)
    r.raise_for_status()
    return r.json()


def champs_de_la_route(api: str, chemin: str) -> set[str] | None:
    """Champs du corps JSON accepté par POST <chemin>, lus dans /openapi.json.

    None : la route n'existe pas (ou l'API est injoignable).
    Ensemble vide : la route existe mais n'attend pas de corps.
    """
    try:
        spec = httpx.get(f"{api}/openapi.json", timeout=10).json()
    except Exception:
        return None
    operation = spec.get("paths", {}).get(chemin, {}).get("post")
    if operation is None:
        return None
    schema = (operation.get("requestBody", {}).get("content", {})
              .get("application/json", {}).get("schema"))
    if not schema:
        return set()
    if "$ref" in schema:
        schema = spec.get("components", {}).get("schemas", {}).get(schema["$ref"].split("/")[-1], {})
    return set(schema.get("properties", {}))


def poser(api: str, corps: dict) -> dict:
    r = httpx.post(f"{api}/v1/rag/ask", json=corps, timeout=DELAI_S)
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------------------
# Corpus : vérification, réindexation, seuil
# ---------------------------------------------------------------------------

def environnement_python() -> dict:
    return {**os.environ, "PYTHONIOENCODING": "utf-8"}


def tp_du_nom(nom: str) -> str:
    m = re.search(r"TP\d+", nom)
    return m.group(0) if m else "AUTRE"


def alertes_document(nom: str, texte: str) -> list[str]:
    """Les mêmes contrôles que ajouter_document.ps1."""
    alertes = []
    if not re.search(r"(?m)^#{1,3} ", texte):
        alertes.append("Aucun titre (#, ##, ###) : le document sera découpé sans sections, les citations seront moins précises.")
    if tp_du_nom(nom) == "AUTRE":
        alertes.append("Pas de numéro de TP dans le nom : la métadonnée tp vaudra AUTRE, et le filtre par TP ne le trouvera pas.")
    if "<!--" in texte:
        alertes.append("Le document contient des commentaires HTML. Ils seront retirés à l'ingestion ; "
                       "vérifier qu'ils ne cachent pas d'instructions (injection, T8).")
    return alertes


def reindexer(api: str, vider: bool) -> tuple[bool, str, bool]:
    """Réindexe le corpus. Renvoie (succès, compte rendu, redémarrage de l'API nécessaire).

    1. Si l'API propose POST /v1/rag/ingest (et accepte « vider » quand il le faut),
       c'est elle qui réindexe : elle voit le nouvel index sans redémarrer.
    2. Sinon, python -m rag.ingest est lancé dans un processus séparé :
       l'API devra être redémarrée, car elle n'ouvre l'index qu'au démarrage.
    """
    repli = ""
    champs = champs_de_la_route(api, "/v1/rag/ingest")
    if champs is not None and (not vider or "vider" in champs):
        corps = {"vider": vider} if "vider" in champs else None
        try:
            r = httpx.post(f"{api}/v1/rag/ingest", json=corps, timeout=DELAI_INGESTION_S)
            r.raise_for_status()
            return True, "Réindexé par l'API (POST /v1/rag/ingest) :\n" + json.dumps(r.json(), ensure_ascii=False, indent=2), False
        except Exception as e:
            repli = f"La route POST /v1/rag/ingest a échoué ({e}) : repli sur python -m rag.ingest.\n\n"

    commande = [sys.executable, "-m", "rag.ingest"] + (["--vider"] if vider else [])
    p = subprocess.run(commande, cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=environnement_python(), timeout=DELAI_INGESTION_S)
    sortie = p.stdout.strip()
    if p.returncode != 0:
        sortie += "\n" + p.stderr.strip()
    return p.returncode == 0, repli + "$ python " + " ".join(commande[1:]) + "\n" + sortie, True


def verifier_seuil() -> tuple[float | None, float | None, str]:
    """Lance la recherche seule sur le jeu d'évaluation et compare RAG_SEUIL à score_top_min_in."""
    p = subprocess.run([sys.executable, "-m", "rag.eval", "--recherche"], cwd=RACINE,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=environnement_python(), timeout=DELAI_INGESTION_S)
    metriques = "\n".join(l for l in p.stdout.splitlines()
                          if l.startswith(("rappel@k", "score_top_min_in", "score_top_max_out")))
    m = re.search(r"score_top_min_in\s+([\d.]+)", p.stdout)
    min_in = float(m.group(1)) if m else None
    seuil = None
    if FICHIER_ENV.exists():
        s = re.search(r"(?m)^RAG_SEUIL=([\d.]+)", FICHIER_ENV.read_text(encoding="utf-8-sig", errors="replace"))
        seuil = float(s.group(1)) if s else None
    if not metriques:
        metriques = (p.stdout + "\n" + p.stderr).strip()[-2000:]
    return min_in, seuil, metriques


def memoriser_compte_rendu(titre: str, succes: bool, rapport: str, redemarrer: bool, alertes: list[str] | None = None) -> None:
    st.session_state.compte_rendu = {"titre": titre, "succes": succes, "rapport": rapport,
                                     "redemarrer": redemarrer, "alertes": alertes or []}


def ajouter_document(api: str, nom: str, contenu: bytes, remplacer: bool) -> None:
    nom = Path(nom).name                           # jamais de chemin : seulement un nom de fichier
    if Path(nom).suffix.lower() != ".md":
        st.error("Le corpus n'accepte que des fichiers Markdown (.md). Convertissez d'abord le document.")
        return
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        st.error("Le fichier n'est pas en UTF-8 : réenregistrez-le en UTF-8, puis recommencez.")
        return
    destination = CORPUS / nom
    existait = destination.exists()
    if existait and not remplacer:
        st.error(f"{nom} existe déjà dans data/corpus. Cochez « Remplacer » pour le mettre à jour.")
        return

    alertes = alertes_document(nom, texte)
    destination.write_bytes(contenu)
    with st.spinner("Réindexation du corpus (souvent 1 à 3 minutes)..."):
        succes, rapport, redemarrer = reindexer(api, vider=existait)
    action = "mis à jour" if existait else "ajouté"
    memoriser_compte_rendu(f"{nom} {action} dans data/corpus", succes, rapport, redemarrer, alertes)
    st.rerun()


# ---------------------------------------------------------------------------
# Affichage d'une réponse
# ---------------------------------------------------------------------------

def afficher(question: str, resultat: dict) -> None:
    answer = resultat.get("answer", {})
    abstention = answer.get("hors_corpus", False)

    st.markdown(f"**Question :** {question}")
    if abstention:
        st.warning(answer.get("reponse", ""), icon="🚫")
    else:
        st.success(answer.get("reponse", ""), icon="✅")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Abstention", "oui" if abstention else "non")
    c2.metric("Modèle appelé", "oui" if resultat.get("llm_appele") else "non (seuil)")
    c3.metric("Citations rejetées", resultat.get("citations_rejetees", 0))
    latence = resultat.get("latence_s")
    c4.metric("Latence", f"{latence:.1f} s" if isinstance(latence, (int, float)) else "n.d.")
    st.caption(f"Confiance déclarée par le modèle : {answer.get('confiance', 'n.d.')} "
               "(une valeur donnée par le modèle, pas une mesure)")

    citations = answer.get("citations", [])
    st.subheader(f"Citations vérifiées par le code ({len(citations)})")
    if not citations:
        st.write("Aucune citation.")
    for c in citations:
        st.markdown(f"**{c.get('source', '?')}**, section « {c.get('section', '?')} »")
        st.code(c.get("extrait", ""), language=None)

    sources = resultat.get("sources", [])
    st.subheader(f"Passages retrouvés ({len(sources)})")
    if sources:
        st.dataframe(
            sources,
            hide_index=True,
            column_config={
                "score": st.column_config.ProgressColumn(
                    "score", min_value=0.0, max_value=1.0, format="%.2f"
                ),
            },
        )
        st.caption("Le modèle n'a lu que ces passages. Un score se compare aux autres, il ne se lit jamais seul.")

    st.caption("JSON complet renvoyé par l'API (cliquer pour déplier) :")
    st.json(resultat, expanded=False)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

st.set_page_config(page_title="RAG du cours", page_icon="📚", layout="wide")
st.title("Assistant du cours (RAG local)")

if "historique" not in st.session_state:
    st.session_state.historique = []

with st.sidebar:
    st.header("Connexion")
    api = st.text_input("Adresse de l'API", os.getenv("API_URL", "http://localhost:8000")).rstrip("/")
    try:
        stats = lire_stats(api)
        st.success("API joignable")
        st.metric("Chunks dans l'index", stats.get("chunks", "?"))
        st.write(f"Modèle : `{stats.get('modele_llm', '?')}`")
        st.write(f"Local : `{stats.get('local', '?')}`")
        if stats.get("chunks") == 0:
            st.error("Index vide : lancer python -m rag.ingest, puis redémarrer l'API.")
    except Exception:
        st.error("API injoignable. Dans un autre terminal : uvicorn api.main:app --port 8000")

    champs = champs_de_la_route(api, "/v1/rag/ask") or {"question"}
    options = {}
    if "tp" in champs:
        tp = st.text_input("Limiter à un TP (ex. TP7), vide = tous", "")
        if tp.strip():
            options["tp"] = tp.strip()
    if "k" in champs:
        options["k"] = st.slider("Nombre de passages (k)", 1, 8, 4)

    if st.session_state.historique and st.button("Effacer l'historique"):
        st.session_state.historique = []

onglet_questions, onglet_corpus = st.tabs(["Interroger", "Corpus"])

# --- Onglet « Interroger » --------------------------------------------------
with onglet_questions:
    with st.form("question"):
        question = st.text_area("Votre question", placeholder="Quelle commande télécharge le modèle de langage ?")
        envoyer = st.form_submit_button("Interroger")

    if envoyer:
        if len(question.strip()) < 3:
            st.error("La question doit contenir au moins 3 caractères (l'API répondrait 422).")
        else:
            with st.spinner("Recherche des passages, puis réponse du modèle (souvent 20 à 60 s)..."):
                try:
                    resultat = poser(api, {"question": question.strip(), **options})
                    st.session_state.historique.insert(0, (question.strip(), resultat))
                except httpx.ConnectError:
                    st.error("API injoignable. Dans un autre terminal : uvicorn api.main:app --port 8000")
                except httpx.ReadTimeout:
                    st.error(f"Pas de réponse en {DELAI_S} s : Ollama est peut-être occupé ou arrêté.")
                except httpx.HTTPStatusError as e:
                    st.error(f"L'API a répondu {e.response.status_code} : {e.response.text[:300]}")

    if st.session_state.historique:
        derniere_q, dernier_r = st.session_state.historique[0]
        afficher(derniere_q, dernier_r)

        if len(st.session_state.historique) > 1:
            st.divider()
            st.subheader("Questions précédentes")
            for q, r in st.session_state.historique[1:]:
                etat = "abstention" if r.get("answer", {}).get("hors_corpus") else "réponse"
                with st.expander(f"{q}  ({etat})"):
                    afficher(q, r)

# --- Onglet « Corpus » ------------------------------------------------------
with onglet_corpus:
    compte_rendu = st.session_state.pop("compte_rendu", None)
    if compte_rendu:
        for alerte in compte_rendu["alertes"]:
            st.warning(alerte)
        if compte_rendu["succes"]:
            st.success(compte_rendu["titre"] + " : réindexation terminée.")
        else:
            st.error(compte_rendu["titre"] + " : la réindexation a échoué (voir le compte rendu).")
        st.code(compte_rendu["rapport"], language=None)
        if compte_rendu["redemarrer"]:
            st.warning("L'index a été reconstruit hors de l'API : redémarrez-la (Ctrl+C dans son terminal, "
                       "puis uvicorn api.main:app --port 8000) pour qu'elle voie les changements.")
        else:
            st.info("L'API a réindexé elle-même. Si le nombre de chunks de la barre latérale n'a pas changé, redémarrez-la.")
        st.info("Étape suivante : revérifier le seuil (bas de cet onglet), car un nouveau document change les scores.")

    if not CORPUS.is_dir():
        st.error(f"Dossier introuvable : {CORPUS}. Placez rag_app.py dans le dossier ui du dépôt.")
        st.stop()

    fichiers = sorted(CORPUS.glob("*.md"))
    st.subheader(f"Documents du corpus ({len(fichiers)})")
    st.dataframe(
        [{"fichier": f.name, "tp": tp_du_nom(f.name), "taille (ko)": round(f.stat().st_size / 1024, 1)} for f in fichiers],
        hide_index=True,
    )

    st.subheader("Ajouter ou mettre à jour une ressource")
    st.caption("Tout document ajouté sera lu par le modèle : n'ajoutez que des sources fiables (leçon du T8). "
               "Format Markdown (.md), en UTF-8, avec des titres et le numéro de TP dans le nom.")
    televerse = st.file_uploader("Choisir un document (.md)", type=["md"])
    chemin_local = st.text_input("ou chemin d'un fichier .md sur ce poste",
                                 placeholder=r"C:\Users\abder\Downloads\TP5_enonce.md", key="chemin_local")
    remplacer = st.checkbox("Remplacer le document s'il existe déjà (l'index sera reconstruit entièrement)", key="remplacer")
    if st.button("Ajouter et réindexer", type="primary", key="ajouter"):
        if televerse is not None:
            ajouter_document(api, televerse.name, televerse.getvalue(), remplacer)
        elif chemin_local.strip():
            chemin = Path(chemin_local.strip().strip('"'))
            if chemin.is_file():
                ajouter_document(api, chemin.name, chemin.read_bytes(), remplacer)
            else:
                st.error(f"Fichier introuvable : {chemin}")
        else:
            st.error("Choisissez un fichier ou indiquez son chemin.")

    st.subheader("Retirer une ressource")
    if fichiers:
        a_retirer = st.selectbox("Document à retirer", [f.name for f in fichiers], key="a_retirer")
        confirme = st.checkbox(f"Je confirme le retrait de {a_retirer} (l'index sera reconstruit entièrement)", key="confirme")
        if st.button("Retirer et réindexer", disabled=not confirme, key="retirer"):
            (CORPUS / a_retirer).unlink()
            with st.spinner("Reconstruction de l'index (souvent 1 à 3 minutes)..."):
                succes, rapport, redemarrer = reindexer(api, vider=True)
            memoriser_compte_rendu(f"{a_retirer} retiré de data/corpus", succes, rapport, redemarrer)
            st.rerun()
    else:
        st.write("Le corpus est vide.")

    st.subheader("Revérifier le seuil")
    st.caption("Lance python -m rag.eval --recherche (recherche seule, sans le modèle de langage) "
               "et vérifie que RAG_SEUIL reste sous score_top_min_in.")
    if st.button("Revérifier le seuil", key="verifier_seuil"):
        with st.spinner("Recherche sur le jeu d'évaluation..."):
            min_in, seuil, metriques = verifier_seuil()
        st.code(metriques, language=None)
        if min_in is None or seuil is None:
            st.warning("Impossible de lire score_top_min_in ou RAG_SEUIL : comparez-les à la main.")
        elif seuil < min_in:
            st.success(f"RAG_SEUIL ({seuil:.2f}) est sous score_top_min_in ({min_in:.2f}) : "
                       "aucune vraie question n'est refusée. Rien à changer.")
        else:
            st.warning(f"RAG_SEUIL ({seuil:.2f}) n'est pas sous score_top_min_in ({min_in:.2f}) : "
                       f"de vraies questions seraient refusées. Mettez RAG_SEUIL={min_in - 0.02:.2f} dans .env, "
                       "puis redémarrez l'API.")
```

### 6.3 `scripts\tester_rag_app.py`

```python
"""Test de bout en bout de l'interface Streamlit du RAG (ui/rag_app.py).

À lancer depuis la racine du dépôt, l'API tournant dans une autre fenêtre :
    python scripts\\tester_rag_app.py
    python scripts\\tester_rag_app.py --sans-llm     (plus rapide : aucune question au modèle)

Le script pilote l'interface sans navigateur (streamlit.testing), contre l'API réelle :
  0. prérequis : fichiers présents, API joignable ;
  1. chargement de l'interface ;
  2. onglet « Interroger » : question trop courte refusée, vraie question avec réponse,
     indicateurs et passages ;
  3. onglet « Corpus » : fichier non .md refusé, ajout d'un document de test,
     doublon refusé, question sur ce document, retrait, contrôle du seuil.

Le document de test (TP99_test_interface.md) est retiré à la fin. Si le script est
interrompu, il le retire et reconstruit l'index lui-même.
Durée : 1 à 3 minutes avec --sans-llm, 3 à 8 minutes sinon.
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

RACINE = Path(__file__).resolve().parents[1]
APP = RACINE / "ui" / "rag_app.py"
CORPUS = RACINE / "data" / "corpus"
NOM_TEST = "TP99_test_interface.md"
MOT_CLE = "ORNITHORYNQUE-42"
CONTENU_TEST = f"""# TP99 : document de test de l'interface

## 1. Code de vérification

Le code de vérification de l'interface Streamlit est {MOT_CLE}.
Ce document sert uniquement à tester l'ajout et le retrait d'une ressource.
"""
DELAI_S = 900   # une réindexation ou une réponse du modèle peut être longue sur un processeur

resultats: list[tuple[str, bool]] = []


# ---------------------------------------------------------------------------
# Outils d'affichage et de recherche dans l'interface
# ---------------------------------------------------------------------------

def etape(titre: str) -> None:
    print(f"\n== {titre} ==")


def verifier(nom: str, condition, detail: str = "") -> bool:
    ok = bool(condition)
    resultats.append((nom, ok))
    print(f"  [{'OK   ' if ok else 'ÉCHEC'}] {nom}" + (f" : {detail}" if detail else ""))
    return ok


def info(texte: str) -> None:
    print(f"  [INFO ] {texte}")


def valeurs(elements) -> list[str]:
    return [str(e.value) for e in elements]


def contient(elements, fragment: str) -> bool:
    return any(fragment in v for v in valeurs(elements))


def bouton(at: AppTest, libelle: str):
    for b in at.button:
        if b.label == libelle:
            return b
    raise LookupError(f"bouton « {libelle} » introuvable dans l'interface")


def chunks_affiches(at: AppTest):
    for m in at.sidebar.metric:
        if m.label.startswith("Chunks"):
            try:
                return int(m.value)
            except (TypeError, ValueError):
                return m.value
    return None


def tableau(at: AppTest, colonne: str):
    """Premier tableau de l'interface qui possède la colonne demandée."""
    for d in at.dataframe:
        if colonne in d.value.columns:
            return d.value
    return None


def documents_du_corpus(at: AppTest) -> list[str]:
    t = tableau(at, "fichier")
    return [] if t is None else list(t["fichier"])


def sans_erreur(at: AppTest, quoi: str) -> bool:
    return verifier(f"{quoi} sans exception", not at.exception,
                    str(at.exception[0].message)[:200] if at.exception else "")


# ---------------------------------------------------------------------------
# Nettoyage de secours
# ---------------------------------------------------------------------------

def nettoyer_document_de_test() -> None:
    fichier = CORPUS / NOM_TEST
    if not fichier.exists():
        return
    fichier.unlink()
    print(f"\n  [INFO ] {NOM_TEST} retiré du corpus ; reconstruction de l'index (python -m rag.ingest --vider)...")
    subprocess.run([sys.executable, "-m", "rag.ingest", "--vider"], cwd=RACINE,
                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                   env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    print("  [INFO ] Index reconstruit hors de l'API : redémarrez l'API pour qu'elle le voie.")


# ---------------------------------------------------------------------------
# Scénario
# ---------------------------------------------------------------------------

def scenario(api: str, avec_llm: bool, dossier_tmp: Path) -> None:
    etape("0. Prérequis")
    if not verifier("ui/rag_app.py présent", APP.is_file(), str(APP)):
        return
    if not verifier("dossier data/corpus présent", CORPUS.is_dir(), str(CORPUS)):
        return
    try:
        stats = httpx.get(f"{api}/v1/rag/stats", timeout=10).json()
        verifier("API joignable", True, f"{stats.get('chunks')} chunks, modèle {stats.get('modele_llm')}")
    except Exception:
        verifier("API joignable", False, f"rien sur {api} : lancez  uvicorn api.main:app --port 8000  dans une autre fenêtre")
        return
    if (CORPUS / NOM_TEST).exists():
        info(f"{NOM_TEST} restait d'un essai précédent : supprimé avant le test.")
        (CORPUS / NOM_TEST).unlink()

    etape("1. Chargement de l'interface")
    at = AppTest.from_file(str(APP), default_timeout=DELAI_S)
    at.run()
    if not sans_erreur(at, "chargement"):
        return
    verifier("barre latérale : « API joignable »", contient(at.sidebar.success, "API joignable"))
    chunks_avant = chunks_affiches(at)
    verifier("barre latérale : nombre de chunks affiché", chunks_avant is not None, str(chunks_avant))
    verifier("deux onglets : Interroger et Corpus", len(at.tabs) == 2, ", ".join(t.label for t in at.tabs))

    etape("2. Onglet « Interroger »")
    at.text_area[0].input("ok")
    bouton(at, "Interroger").click().run()
    sans_erreur(at, "question trop courte")
    verifier("question de 2 caractères refusée par l'interface", contient(at.error, "au moins 3 caractères"))

    if avec_llm:
        question = "Quelle commande télécharge le modèle de langage ?"
        at.text_area[0].input(question)
        debut = time.time()
        bouton(at, "Interroger").click().run()
        duree = time.time() - debut
        if sans_erreur(at, "vraie question"):
            verifier("réponse affichée", contient(at.markdown, "**Question :**"), f"{duree:.0f} s")
            libelles = [m.label for m in at.main.metric]
            verifier("quatre indicateurs affichés",
                     all(l in libelles for l in ("Abstention", "Modèle appelé", "Citations rejetées", "Latence")))
            passages = tableau(at, "score")
            verifier("passages retrouvés affichés", passages is not None and len(passages) > 0,
                     "" if passages is None else f"{len(passages)} passages, premier : {passages.iloc[0].get('source', '?')}")
            reponses = [v for v in valeurs(at.main.success) + valeurs(at.main.warning) if "réindexation" not in v]
            if reponses:
                info(f"réponse : {reponses[0][:150]}")
    else:
        info("question au modèle sautée (--sans-llm)")

    etape("3. Onglet « Corpus »")
    docs = documents_du_corpus(at)
    verifier("liste des documents affichée", len(docs) > 0, f"{len(docs)} documents")

    fichier_txt = dossier_tmp / "notes.txt"
    fichier_txt.write_text("texte", encoding="utf-8")
    at.text_input(key="chemin_local").input(str(fichier_txt))
    at.button(key="ajouter").click().run()
    sans_erreur(at, "ajout d'un .txt")
    verifier("fichier non .md refusé", contient(at.error, "n'accepte que des fichiers Markdown"))

    fichier_test = dossier_tmp / NOM_TEST
    fichier_test.write_text(CONTENU_TEST, encoding="utf-8")
    at.text_input(key="chemin_local").input(str(fichier_test))
    debut = time.time()
    at.button(key="ajouter").click().run()
    duree = time.time() - debut
    if not sans_erreur(at, "ajout du document de test"):
        return
    verifier("ajout : « réindexation terminée »", contient(at.success, "réindexation terminée"), f"{duree:.0f} s")
    verifier("ajout : document présent dans data/corpus", (CORPUS / NOM_TEST).exists())
    verifier("ajout : document affiché dans la liste", NOM_TEST in documents_du_corpus(at))
    api_a_reindexe = not contient(at.warning, "redémarrez-la")
    chunks_apres = chunks_affiches(at)
    if api_a_reindexe:
        verifier("ajout : réindexé par l'API (POST /v1/rag/ingest)", True)
        verifier("ajout : nombre de chunks augmenté", isinstance(chunks_avant, int) and isinstance(chunks_apres, int)
                 and chunks_apres > chunks_avant, f"{chunks_avant} -> {chunks_apres}")
    else:
        info("réindexé par python -m rag.ingest : l'API ne voit le document qu'après redémarrage "
             "(normal si elle n'a pas de route POST /v1/rag/ingest)")

    at.text_input(key="chemin_local").input(str(fichier_test))
    at.button(key="ajouter").click().run()
    sans_erreur(at, "ajout en double")
    verifier("doublon refusé sans « Remplacer »", contient(at.error, "existe déjà"))

    if avec_llm and api_a_reindexe:
        at.text_area[0].input("Quel est le code de vérification de l'interface Streamlit ?")
        bouton(at, "Interroger").click().run()
        if sans_erreur(at, "question sur le document de test"):
            passages = tableau(at, "score")
            sources = [] if passages is None else list(passages.get("source", []))
            verifier("le document ajouté est retrouvé par la recherche", NOM_TEST in sources, ", ".join(map(str, sources)))
            if contient(at.main.success, MOT_CLE) or contient(at.main.warning, MOT_CLE):
                info(f"le modèle cite le code {MOT_CLE} : le document est bien utilisé")
            else:
                info(f"le modèle n'a pas recopié {MOT_CLE} (réponse dépendante du modèle)")
    elif avec_llm:
        info("question sur le document de test sautée : l'API ne le voit pas sans redémarrage")

    at.selectbox(key="a_retirer").select(NOM_TEST).run()
    at.checkbox(key="confirme").check().run()
    debut = time.time()
    at.button(key="retirer").click().run()
    duree = time.time() - debut
    if sans_erreur(at, "retrait du document de test"):
        verifier("retrait : « réindexation terminée »", contient(at.success, "retiré de data/corpus"), f"{duree:.0f} s")
        verifier("retrait : document absent de data/corpus", not (CORPUS / NOM_TEST).exists())
        verifier("retrait : document absent de la liste", NOM_TEST not in documents_du_corpus(at))
        if api_a_reindexe:
            info(f"chunks après retrait : {chunks_affiches(at)} (avant le test : {chunks_avant})")

    at.button(key="verifier_seuil").click().run()
    if sans_erreur(at, "contrôle du seuil"):
        messages = [v for v in valeurs(at.success) + valeurs(at.warning) if "RAG_SEUIL" in v or "score_top_min_in" in v]
        verifier("contrôle du seuil effectué", len(messages) > 0, messages[0][:160] if messages else "")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        import streamlit.logger
        streamlit.logger.set_log_level("error")
    except Exception:
        pass

    parseur = argparse.ArgumentParser(description="Teste l'interface Streamlit du RAG contre l'API réelle.")
    parseur.add_argument("--api", default=os.getenv("API_URL", "http://localhost:8000"), help="adresse de l'API")
    parseur.add_argument("--sans-llm", action="store_true", help="ne pose aucune question au modèle (plus rapide)")
    args = parseur.parse_args()
    api = args.api.rstrip("/")
    os.environ["API_URL"] = api

    print(f"Test de ui/rag_app.py contre {api} ({'sans' if args.sans_llm else 'avec'} questions au modèle)")
    with tempfile.TemporaryDirectory() as dossier_tmp:
        try:
            scenario(api, not args.sans_llm, Path(dossier_tmp))
        except KeyboardInterrupt:
            print("\n  [INFO ] Interrompu.")
        except Exception as e:
            verifier("déroulement du test", False, f"{type(e).__name__} : {e}")
        finally:
            nettoyer_document_de_test()

    reussis = sum(ok for _, ok in resultats)
    print(f"\nRésultat : {reussis}/{len(resultats)} vérifications réussies")
    echecs = [nom for nom, ok in resultats if not ok]
    if echecs:
        print("À regarder : " + " ; ".join(echecs))
    return 0 if resultats and not echecs else 1


if __name__ == "__main__":
    sys.exit(main())
```

### 6.4 `ajouter_document.ps1`

```powershell
# =====================================================================
# Ajouter, mettre à jour ou retirer un document du corpus du RAG (TP7)
#
# À lancer depuis la racine du dépôt, par exemple C:\IA-DEV\TP6\sentiment-app
#
# Exemples :
#   Ajouter un document, puis tester une question dessus :
#     .\ajouter_document.ps1 -Fichier "C:\Users\abder\Documents\TP5_enonce.md" -Question "Que faut-il rendre au TP5 ?"
#   Mettre à jour un document déjà présent (l'index est reconstruit entièrement) :
#     .\ajouter_document.ps1 -Fichier "C:\Users\abder\Documents\TP5_enonce.md" -Remplacer
#   Retirer un document (l'index est reconstruit entièrement) :
#     .\ajouter_document.ps1 -Retirer "TP5_enonce.md"
#   Ajouter -Versionner à l'une de ces commandes pour faire le commit Git à la fin.
#
# Première utilisation d'un script téléchargé : Unblock-File .\ajouter_document.ps1
# =====================================================================

param(
    [string]$Fichier,       # document à ajouter ou à mettre à jour (.md)
    [string]$Retirer,       # nom du document à retirer de data\corpus
    [string]$Question,      # question de test sur le document (facultatif)
    [switch]$Remplacer,     # le document existe déjà : le remplacer et reconstruire l'index
    [switch]$Versionner     # git add et git commit du corpus à la fin
)

function Titre([string]$Texte) {
    Write-Host ""
    Write-Host "=== $Texte ===" -ForegroundColor Cyan
}
function Alerte([string]$Texte) { Write-Host "ATTENTION : $Texte" -ForegroundColor Yellow }
function Erreur([string]$Texte) { Write-Host "ERREUR : $Texte" -ForegroundColor Red }
function Attendre([string]$Texte) { Read-Host $Texte | Out-Null }
function Utilisation {
    Write-Host "Utilisation :"
    Write-Host "  .\ajouter_document.ps1 -Fichier C:\chemin\TP5_enonce.md [-Question ""..."" ] [-Versionner]"
    Write-Host "  .\ajouter_document.ps1 -Fichier C:\chemin\TP5_enonce.md -Remplacer [-Versionner]"
    Write-Host "  .\ajouter_document.ps1 -Retirer TP5_enonce.md [-Versionner]"
}

# ---------------------------------------------------------------------
# 0. Contrôles de départ
# ---------------------------------------------------------------------
$racine = (Get-Location).Path
$corpus = Join-Path $racine (Join-Path 'data' 'corpus')

if (-not (Test-Path (Join-Path $racine (Join-Path 'rag' 'ingest.py'))) -or -not (Test-Path $corpus)) {
    Erreur "lancer ce script depuis la racine du dépôt sentiment-app (dossiers rag et data\corpus introuvables)."
    exit 1
}
if (-not $Fichier -and -not $Retirer) { Utilisation; exit 1 }
if ($Fichier -and $Retirer) { Erreur "choisir -Fichier ou -Retirer, pas les deux."; exit 1 }

if (-not $env:VIRTUAL_ENV) {
    $activation = Join-Path $racine (Join-Path '.venv' (Join-Path 'Scripts' 'Activate.ps1'))
    if (Test-Path $activation) {
        . $activation
        Write-Host "Environnement virtuel activé."
    } else {
        Erreur "environnement virtuel introuvable : activez .venv avant de lancer ce script."
        exit 1
    }
}

# ---------------------------------------------------------------------
# 1 et 2. Ajouter ou mettre à jour un document, puis réindexer
# ---------------------------------------------------------------------
if ($Fichier) {
    Titre "1. Vérifier le document"
    if (-not (Test-Path $Fichier)) { Erreur "fichier introuvable : $Fichier"; exit 1 }
    $source = (Resolve-Path $Fichier).Path
    $nom = Split-Path $source -Leaf

    if ([IO.Path]::GetExtension($nom).ToLower() -ne '.md') {
        Erreur "le corpus n'accepte que des fichiers Markdown (.md). Convertissez d'abord le document."
        exit 1
    }

    $texte = [IO.File]::ReadAllText($source, [Text.Encoding]::UTF8)
    $titres = ([regex]::Matches($texte, '(?m)^#{1,3} ')).Count
    if ($titres -eq 0) {
        Alerte "aucun titre (#, ##, ###) : le document sera découpé sans sections, les citations seront moins précises."
    } else {
        Write-Host "titres trouvés : $titres"
    }
    if ($nom -notmatch 'TP\d+') {
        Alerte "pas de numéro de TP dans le nom : la métadonnée tp vaudra AUTRE, et le filtre par TP ne le trouvera pas."
    }
    if ($texte.Contains('<!--')) {
        Alerte "le document contient des commentaires HTML. Ils seront retirés à l'ingestion ; vérifiez qu'ils ne cachent pas d'instructions (injection, T8)."
    }
    if ($texte.Contains([string][char]0xFFFD)) {
        Alerte "caractères illisibles : le fichier n'est peut-être pas enregistré en UTF-8."
    }

    $destination = Join-Path $corpus $nom
    if ((Test-Path $destination) -and -not $Remplacer) {
        Erreur "$nom existe déjà dans data\corpus. Relancez avec -Remplacer pour le mettre à jour."
        exit 1
    }

    Titre "2. Copier dans data\corpus et réindexer"
    Copy-Item $source $destination -Force
    Write-Host "copié : $destination"
    if ($Remplacer) {
        Write-Host "Mise à jour : l'index est reconstruit entièrement (--vider)."
        python -m rag.ingest --vider
    } else {
        python -m rag.ingest
    }
}

# ---------------------------------------------------------------------
# 1 et 2 (variante). Retirer un document, puis reconstruire l'index
# ---------------------------------------------------------------------
if ($Retirer) {
    Titre "1. Retirer le document"
    $nom = Split-Path $Retirer -Leaf
    $cible = Join-Path $corpus $nom
    if (-not (Test-Path $cible)) {
        Erreur "introuvable dans data\corpus : $nom. Documents présents :"
        Get-ChildItem $corpus | ForEach-Object { Write-Host "  $($_.Name)" }
        exit 1
    }
    Remove-Item $cible
    Write-Host "retiré : $cible"

    Titre "2. Reconstruire l'index (--vider)"
    python -m rag.ingest --vider
}

# ---------------------------------------------------------------------
# 3. Redémarrer l'API, qui ne lit l'index qu'au démarrage
# ---------------------------------------------------------------------
Titre "3. Redémarrer l'API"
Write-Host "Dans le terminal de l'API : Ctrl+C, puis  uvicorn api.main:app --port 8000"
Attendre "Quand 'Application startup complete' s'affiche dans ce terminal, appuyez sur Entrée ici"

$outils = Join-Path $racine 'outils_tp7.ps1'
if (Test-Path $outils) {
    . $outils
    Get-RagStats
} else {
    Alerte "outils_tp7.ps1 introuvable : Get-RagStats et Ask-Rag ne seront pas utilisés."
}

# ---------------------------------------------------------------------
# 4. Tester une question sur le document (si -Question est donnée)
# ---------------------------------------------------------------------
if ($Question) {
    Titre "4. Tester la question"
    python (Join-Path $racine (Join-Path 'scripts' 't5_recherche.py')) $Question
    if (Get-Command Ask-Rag -ErrorAction SilentlyContinue) { Ask-Rag $Question }
}

# ---------------------------------------------------------------------
# 5. Revérifier le seuil : RAG_SEUIL doit rester sous score_top_min_in
# ---------------------------------------------------------------------
Titre "5. Revérifier le seuil"
$inv = [Globalization.CultureInfo]::InvariantCulture
$sortie = python -m rag.eval --recherche 2>$null
$sortie | Select-String '^(rappel@k|score_top_min_in|score_top_max_out)' | ForEach-Object { Write-Host $_.Line }

$fichierEnv = Join-Path $racine '.env'
$m = $sortie | Select-String 'score_top_min_in\s+([\d.]+)' | Select-Object -First 1
$s = Select-String -Path $fichierEnv -Pattern '^RAG_SEUIL=([\d.]+)' | Select-Object -First 1
$seuilModifie = $false

if ($m -and $s) {
    $minIn = [double]::Parse($m.Matches[0].Groups[1].Value, $inv)
    $seuil = [double]::Parse($s.Matches[0].Groups[1].Value, $inv)
    if ($seuil -lt $minIn) {
        Write-Host "RAG_SEUIL ($($seuil.ToString('0.00', $inv))) est sous score_top_min_in ($($minIn.ToString('0.00', $inv))) : aucune vraie question n'est refusée. Rien à changer." -ForegroundColor Green
    } else {
        $nouveau = [math]::Round($minIn - 0.02, 2)
        $texteNouveau = $nouveau.ToString('0.00', $inv)
        Alerte "RAG_SEUIL ($($seuil.ToString('0.00', $inv))) n'est pas sous score_top_min_in ($($minIn.ToString('0.00', $inv))) : de vraies questions seraient refusées sans appel au modèle."
        $reponse = Read-Host "Passer RAG_SEUIL à $texteNouveau dans .env ? (o/n)"
        if ($reponse -eq 'o') {
            $contenu = [IO.File]::ReadAllText($fichierEnv)
            $contenu = [regex]::Replace($contenu, '(?m)^RAG_SEUIL=[^\r\n]*', "RAG_SEUIL=$texteNouveau")
            [IO.File]::WriteAllText($fichierEnv, $contenu, [Text.UTF8Encoding]::new($false))
            Write-Host "RAG_SEUIL=$texteNouveau écrit dans .env." -ForegroundColor Green
            $seuilModifie = $true
        }
    }
} else {
    Alerte "impossible de lire score_top_min_in ou RAG_SEUIL : comparez-les à la main."
}

# ---------------------------------------------------------------------
# 6. Versionner le corpus (si -Versionner)
# ---------------------------------------------------------------------
if ($Versionner) {
    Titre "6. Versionner"
    if ($Fichier) {
        git add (Join-Path $corpus $nom)
        git commit -m "Corpus : ajout ou mise a jour de $nom"
    } else {
        git add -A (Join-Path 'data' 'corpus')
        git commit -m "Corpus : retrait de $nom"
    }
    Write-Host "Pensez à git push. L'index (data\chroma) et .env ne se versionnent pas."
}

Titre "Terminé"
if ($seuilModifie) {
    Alerte "le seuil a changé : redémarrez encore l'API (Ctrl+C, puis uvicorn api.main:app --port 8000)."
}
if ($Retirer) {
    Write-Host "Le document est retiré du corpus et l'index est reconstruit."
} else {
    Write-Host "Le document est dans le corpus et l'index est à jour."
}
```

---

## 7. Dix questions-réponses

**1. Quelle différence entre une image et un conteneur ?**
L'image est un modèle en lecture seule, fait de couches. Le conteneur est une instance qui tourne, avec une couche inscriptible. Plusieurs conteneurs peuvent partir de la même image.

**2. Pourquoi `.dockerignore` a-t-il réduit le contexte de 557 Mo à 1,35 ko ?**
Sans lui, `docker build` envoie tout le dossier : `.venv`, `.git`, les données et le modèle. Avec lui, seul le code utile part. L'image est plus légère et ne contient plus `.env`.

**3. Pourquoi copier `requirements.txt` avant le code ?**
Docker réutilise une couche tant que rien n'a changé avant elle. Si les dépendances sont installées avant la copie du code, modifier le code ne relance pas `pip install`. La reconstruction passe d'environ 30 s à moins d'une seconde.

**4. Pourquoi uvicorn écoute-t-il sur `0.0.0.0` dans le conteneur ?**
`127.0.0.1` désigne l'intérieur du conteneur. Le trafic qui arrive par le port publié ne l'atteindrait jamais. `0.0.0.0` accepte toutes les interfaces.

**5. Pourquoi l'interface utilise-t-elle `http://api:8000` dans Compose ?**
Chaque conteneur a son propre `localhost`. Compose donne à chaque service un nom sur le réseau `backend`. `depends_on` avec `service_healthy` fait attendre l'interface jusqu'à ce que l'API soit saine.

**6. Quelle différence entre `.venv` et `.env` ?**
`.venv` est un dossier : l'environnement Python et ses bibliothèques. `.env` est un fichier de réglages `NOM=valeur`, lu par le code et par Compose. Aucun des deux n'est versionné : le premier est recréable, le second peut contenir des secrets.

**7. Faut-il réentraîner le modèle quand on ajoute un document ?**
Non. Un RAG ne modifie pas le modèle. Il lui donne, à chaque question, les passages retrouvés. Ajouter un document demande seulement de le réindexer, puis de redémarrer l'API.

**8. Comment régler `RAG_SEUIL`, et pourquoi ne suffit-il pas ?**
`RAG_SEUIL` se place juste sous `score_top_min_in`, le score de la pire vraie question : 0,65 pour 0,67. Une question hors sujet peut pourtant obtenir 0,69. La consigne et la vérification des citations prennent alors le relais.

**9. Pourquoi faut-il `--vider` après un retrait ?**
L'ingestion ajoute et remplace des chunks, mais n'en supprime jamais. Sans `--vider`, les passages d'un document retiré resteraient dans l'index, et le modèle pourrait encore les citer.

**10. Qu'est-ce qu'une injection indirecte, et comment le TP7 s'en protège-t-il ?**
C'est une instruction cachée dans une donnée lue par le modèle, par exemple un document du corpus. Le TP7 se protège de cinq façons :
- il contrôle qui écrit dans le corpus ;
- il retire les commentaires HTML ;
- il rappelle que les passages sont des données ;
- il ne donne aucun outil au modèle ;
- il ne met jamais `.env` dans le prompt.
