# Tableau de bord sentiment-app

Une application Streamlit qui réunit les deux interfaces du dépôt, chacune sur sa page :

| Page | Ce qu’elle montre | Route appelée |
|---|---|---|
| Accueil | État de l’API sentiment, de l’API RAG, d’Ollama et de MLflow ; commandes de relance | `GET /health`, `GET /v1/rag/stats`, `GET /api/tags` |
| Sentiment | Un avis, un lot CSV, l’historique de la session et la répartition des verdicts | `POST /predict` |
| Assistant RAG | Une question sur le cours : réponse citée ou abstention, citations vérifiées, passages retrouvés | `POST /v1/rag/ask` |

Après le TP7, une seule API sert les deux pages : `uvicorn api.main:app --port 8000`.

## Installation

Décompresser l’archive à la racine du dépôt : on obtient `dashboard\` et `lancer_tableau.ps1`.

```powershell
cd C:\IA-DEV\TP6\sentiment-app
Expand-Archive "$HOME\Downloads\tableau-de-bord.zip" -DestinationPath . -Force
Unblock-File .\lancer_tableau.ps1
python -m pip show streamlit        # version 1.40 ou plus ; sinon : python -m pip install -U streamlit
```

Aucune autre bibliothèque n’est nécessaire : le tableau de bord n’utilise que Streamlit, pandas et requests, déjà installés.

## Relancer l’application

### En une commande

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.\lancer_tableau.ps1
```

Le script vérifie Ollama et le port 8000, ouvre l’API dans une fenêtre, attend qu’elle réponde, puis ouvre le tableau de bord dans une autre fenêtre, sur http://localhost:8503.

### À la main, avec deux terminaux

Terminal 1, l’API :

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
docker compose down        # si la pile du TP6 tourne encore : libère le port 8000 et la mémoire
ollama list                # Ollama répond et qwen2.5:3b est présent
uvicorn api.main:app --port 8000
```

Attendre `Application startup complete`.

Terminal 2, le tableau de bord :

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
python -m streamlit run dashboard\app.py --server.port 8503
```

### Vérifier

```powershell
curl.exe -s http://localhost:8000/health    # {"status":"ok","model_loaded":true}
. .\outils_tp7.ps1
Get-RagStats                                # chunks non nul
```

### Arrêter

Ctrl+C dans la fenêtre de l’API, puis dans celle du tableau de bord.

## Les ports

| Port | Service |
|---|---|
| 8000 | API FastAPI (sentiment et RAG) |
| 8501 | Interface Streamlit du TP6 (Compose) |
| 8502 | Interface Streamlit du RAG (`ui\rag_app.py`) |
| 8503 | Ce tableau de bord |
| 11434 | Ollama |
| 5000 | MLflow (facultatif, profil `tracking`) |

## Adresses

Les adresses se changent dans la barre latérale (« Adresses des services ») ou par variable d’environnement avant le lancement : `SENTIMENT_API_URL`, `RAG_API_URL`, `OLLAMA_URL`, `MLFLOW_URL`. Par défaut, tout pointe sur `localhost`.

## Dépannage

| Symptôme | Cause | Correction |
|---|---|---|
| « API injoignable » sur les deux pages | API arrêtée | Terminal 1 : `uvicorn api.main:app --port 8000` |
| Sentiment marche, « Routes RAG absentes » | Routeur RAG non branché dans `api\main.py` | `Select-String -Path api\main.py -Pattern rag_router` |
| « Index vide » | Corpus jamais ingéré | `python -m rag.ingest`, puis redémarrer l’API |
| Ollama en rouge, question RAG sans réponse | Ollama arrêté | Lancer l’application Ollama ou `ollama serve` |
| Port 8000 déjà occupé | Pile Docker du TP6 encore lancée | `docker compose down` |
| `st.navigation` inconnu | Streamlit trop ancien | `python -m pip install -U streamlit` |

Pour ajouter ou retirer des documents du corpus, utiliser l’onglet Corpus de `ui\rag_app.py` ou `ajouter_document.ps1`.
