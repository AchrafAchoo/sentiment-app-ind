# Tableau de bord sentiment-app : guide d’installation et d’utilisation

Dec 18, 2026 · @Larhlimi

## Vue d’ensemble

Le tableau de bord est une application Streamlit qui réunit dans une seule fenêtre les deux interfaces du dépôt sentiment-app : l’analyse de sentiment des avis (TP3 à TP6) et l’assistant RAG qui répond sur le cours (TP7). Chaque interface a sa propre page, et une page d’accueil montre l’état des services.

Il ne modifie ni l’API, ni le modèle, ni l’index. Il appelle les routes de l’API, exactement comme le ferait curl.exe ou Ask-Rag. Après le TP7, une seule API FastAPI sert les deux interfaces sur le port 8000 ; le tableau de bord tourne à côté, sur le port 8503.

*Diagram: Une seule API sert les deux interfaces du tableau de bord (architecture · 3 pages, 1 API, 2 ressources)*

Le navigateur ne parle qu’au tableau de bord. Chaque page appelle ses propres routes de la même API ; l’accueil interroge en plus Ollama et MLflow directement.

## Structure des fichiers

L’archive tableau-de-bord.zip se décompresse à la racine du dépôt. Elle ajoute un dossier et un script, sans toucher aux fichiers existants.

```text
sentiment-app\
├── lancer_tableau.ps1        relance l’API et le tableau de bord
└── dashboard\
    ├── app.py                point d’entrée : menu des pages, adresses des services
    ├── commun.py             appels HTTP, état des services, messages d’erreur
    ├── README.md             commandes et dépannage
    └── vues\
        ├── accueil.py        état des services, accès aux interfaces, commandes
        ├── sentiment.py      un avis, un lot CSV, l’historique
        └── rag.py            questions au RAG, citations, passages
```

Le découpage reprend celui du TP5 : les pages affichent, commun.py parle à l’API. Une page ne fait jamais de requête elle-même ; elle appelle une fonction de commun.py, qui fixe un délai et traduit les pannes en messages lisibles.

| Fichier | Rôle | Routes appelées |
| --- | --- | --- |
| app.py | Crée le menu des trois pages et les champs d’adresse de la barre latérale | aucune |
| commun.py | Réglages, état de chaque service, appels à l’API, bandeau d’état commun | toutes |
| vues\\accueil.py | Quatre cartes d’état, deux liens vers les interfaces, onglets de commandes | GET /health, GET /v1/rag/stats, GET /api/tags (Ollama), GET /health (MLflow) |
| vues\\sentiment.py | Un avis, un lot CSV, historique de la session | POST /predict |
| vues\\rag.py | Question, réponse citée ou abstention, citations, passages | GET /openapi.json, POST /v1/rag/ask |
| lancer\_tableau.ps1 | Vérifie Ollama et le port, ouvre l’API puis le tableau de bord dans deux fenêtres | GET /health |

## Installation

L’installation tient en quatre commandes PowerShell, lancées à la racine du dépôt, pas en administrateur.

```powershell
cd C:\IA-DEV\TP6\sentiment-app
Expand-Archive "$HOME\Downloads\tableau-de-bord.zip" -DestinationPath . -Force
Unblock-File .\lancer_tableau.ps1
python -m pip install -U streamlit
```

| Commande | Rôle |
| --- | --- |
| `cd C:\IA-DEV\TP6\sentiment-app` | Se placer à la racine du dépôt, là où se trouvent api, .venv\\ et .env |
| `Expand-Archive … -DestinationPath . -Force` | Décompresse l’archive dans le dossier courant (le point) : on obtient dashboard\\ et lancer\_tableau.ps1 |
| `Unblock-File .\lancer_tableau.ps1` | Retire la marque « fichier venu d’Internet » que Windows pose sur un téléchargement ; sans elle, PowerShell refuse le script |
| `python -m pip install -U streamlit` | Met Streamlit à jour : le menu des pages (st.navigation) demande la version 1.40 ou plus |

Aucune autre bibliothèque n’est nécessaire. Le tableau de bord n’utilise que Streamlit, pandas et requests, déjà présents dans l’environnement virtuel : requests est installé avec Streamlit.

Si PowerShell refuse encore les scripts, autorisez-les une fois pour votre compte : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Pour garder le tableau de bord dans le dépôt : `git add dashboard lancer_tableau.ps1`, puis `git commit -m "Tableau de bord"`.

## Relancer l’application

Deux chemins mènent au même résultat : le script, qui fait tout, ou deux terminaux à la main. Dans les deux cas, Ollama doit tourner et le port 8000 doit être libre.

### En une commande

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.\lancer_tableau.ps1
```

Le script vérifie Ollama et le port 8000, ouvre l’API dans une nouvelle fenêtre, attend qu’elle réponde (jusqu’à 2 minutes), puis ouvre le tableau de bord dans une seconde fenêtre. Le navigateur s’ouvre seul sur http://localhost:8503. Son fonctionnement détaillé est plus bas, dans la section consacrée au script.

### À la main, avec deux terminaux

Terminal 1, l’API, qui sert les deux interfaces :

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
docker compose down            # si la pile du TP6 tourne encore
ollama list                    # Ollama répond, qwen2.5:3b est présent
uvicorn api.main:app --port 8000
```

Attendre la ligne `Application startup complete`.

Terminal 2, le tableau de bord :

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
python -m streamlit run dashboard\app.py --server.port 8503
```

| Commande | Rôle |
| --- | --- |
| `.venv\Scripts\Activate.ps1` | Active l’environnement virtuel : chaque nouveau terminal repart de zéro |
| `docker compose down` | Arrête la pile Docker du TP6, qui occupe le port 8000 et la mémoire dont le modèle de langage a besoin |
| `ollama list` | Vérifie qu’Ollama répond et que le modèle qwen2.5:3b est installé ; sinon, lancer l’application Ollama ou `ollama serve` |
| `uvicorn api.main:app --port 8000` | Lance l’API ; elle charge le modèle de sentiment, l’index et .env au démarrage |
| `python -m streamlit run dashboard\app.py --server.port 8503` | Lance le tableau de bord ; `python -m` garantit le Streamlit de l’environnement virtuel |

### Vérifier

```powershell
curl.exe -s http://localhost:8000/health     # {"status":"ok","model_loaded":true}
. .\outils_tp7.ps1
Get-RagStats                                 # chunks non nul, modele_llm, local
Test-Ollama
```

La page d’accueil fait la même vérification en un coup d’œil : quatre cartes vertes ou rouges.

### Arrêter, puis redémarrer après un changement

Ctrl+C dans la fenêtre de l’API, puis dans celle du tableau de bord. L’API lit .env et l’index au démarrage : après un changement de l’un ou de l’autre, il faut la redémarrer.

```powershell
python -m rag.ingest              # après l’ajout d’un document
python -m rag.ingest --vider      # après un retrait ou une modification
uvicorn api.main:app --port 8000  # redémarrer l’API
```

Le tableau de bord, lui, n’a pas besoin d’être relancé : il suffit de cliquer sur « Revérifier » dans l’accueil.

### Les ports

| Port | Service |
| --- | --- |
| 8000 | API FastAPI, sentiment et RAG |
| 8501 | Interface Streamlit du TP6 (Compose) |
| 8502 | Interface Streamlit du RAG, ui\\rag\_app.py |
| 8503 | Tableau de bord |
| 11434 | Ollama |
| 5000 | MLflow, facultatif (profil tracking) |

## Les trois pages

Le menu de gauche passe d’une page à l’autre ; chaque page a sa propre adresse (http://localhost:8503/sentiment, http://localhost:8503/rag). Sous le menu, « Adresses des services » permet de pointer vers une autre API sans relancer quoi que ce soit.

### Accueil

Quatre cartes donnent l’état des services, vérifié à chaque affichage et à chaque clic sur « Revérifier ».

| Service | Route vérifiée | En marche | En panne : message et commande affichée |
| --- | --- | --- | --- |
| API sentiment | GET /health | « Modèle chargé » | « API injoignable » : `uvicorn api.main:app --port 8000` ; « modèle non chargé » : `Test-Path models\model.joblib` |
| API RAG | GET /v1/rag/stats | Nombre de chunks, modèle, local | « Routes RAG absentes » (404) : routeur non branché dans api\\main.py ; « Index vide » : `python -m rag.ingest` |
| Ollama | GET /api/tags | Nombre de modèles installés et leurs noms | « Ollama injoignable » : `ollama serve` ; modèle de l’API absent : `ollama pull qwen2.5:3b` |
| MLflow | GET /health | « En marche » | « Arrêté (facultatif) » : `docker compose --profile tracking up -d mlflow` |

Une carte verte signale un service prêt, orange un service joignable mais incomplet, rouge un service arrêté, bleue un service facultatif arrêté. Le texte dit toujours l’état : la couleur ne le porte jamais seule.

Sous les cartes, deux encadrés ouvrent les interfaces ; leur lien est grisé tant que le service qu’il demande est arrêté. En bas, quatre onglets rappellent les commandes : en une commande, à la main, vérifier, arrêter.

### Sentiment

La page reprend l’interface du TP5 et l’enrichit, en trois onglets.

- **Un avis.** On choisit un exemple ou on saisit un avis, puis « Analyser ». Le verdict s’affiche en vert (positif), en rouge (négatif) ou en bleu (« Je ne sais pas »), avec trois indicateurs : verdict, confiance, latence. Une barre montre la confiance, avec le rappel du seuil d’abstention de 60 %.
- **Par lot (CSV).** Un fichier avec une colonne `text` donne un tableau des verdicts, un graphique de leur répartition et un bouton de téléchargement. Le fichier peut utiliser la virgule ou le point-virgule, être en UTF-8 ou en Windows-1252 (export Excel). Un avis qui contient une virgule non protégée par des guillemets est lu en entier quand `text` est la seule colonne.
- **Historique de la session.** Tous les avis analysés depuis l’ouverture de la page : nombre, confiance moyenne, nombre d’abstentions, répartition. Un bouton l’efface.

Les erreurs sont traduites, jamais affichées en trace Python : un texte vide donne « Texte refusé » (code 422), une API arrêtée « API injoignable ».

### Assistant RAG

La page reprend l’onglet « Interroger » de ui\\rag\_app.py. En haut, trois indicateurs décrivent l’index : nombre de chunks, modèle de langage, modèle local ou non. Dans la barre latérale, deux options : limiter la recherche à un TP et choisir le nombre de passages k (4 par défaut). Elles n’apparaissent que si la route les accepte : la page le lit dans /openapi.json.

Après « Interroger », la réponse s’affiche en vert, ou l’abstention en orange, avec quatre indicateurs tirés du JSON de l’API.

| Indicateur | Champ JSON | Ce qu’il dit |
| --- | --- | --- |
| Abstention | `answer.hors_corpus` | oui : le système s’abstient |
| Modèle appelé | `llm_appele` | non (seuil) : le seuil a arrêté la question avant le modèle |
| Citations rejetées | `citations_rejetees` | Citations inventées, retirées par le code |
| Latence | `latence_s` | Durée de l’appel au modèle, souvent 20 à 60 s sur un processeur |

Suivent les citations vérifiées par le code (source, section, extrait), le tableau des passages retrouvés avec une barre de score, et le JSON complet dans un panneau dépliable. Les questions précédentes restent consultables en bas de page.

Une question de moins de 3 caractères est refusée avant tout appel. La page attend la réponse au plus 300 s. Pour ajouter ou retirer des documents du corpus, on garde l’onglet Corpus de ui\\rag\_app.py ou le script ajouter\_document.ps1 : le tableau de bord ne modifie jamais le corpus.

## Le code expliqué

Trois principes guident le code : chaque appel réseau a un délai, chaque panne devient un message lisible, et aucune page n’affiche de trace Python.

### app.py : le point d’entrée

```python
st.set_page_config(page_title="Tableau de bord sentiment-app", page_icon="📊", layout="wide")

pages = [
    st.Page("vues/accueil.py", title="Accueil", icon=":material/dashboard:", default=True),
    st.Page("vues/sentiment.py", title="Sentiment", icon=":material/reviews:"),
    st.Page("vues/rag.py", title="Assistant RAG", icon=":material/menu_book:"),
]
navigation = st.navigation(pages)

with st.sidebar:
    with st.expander("Adresses des services", icon=":material/settings:"):
        st.text_input("API sentiment", URL_SENTIMENT_DEFAUT, key="url_sentiment")
        st.text_input("API RAG", URL_RAG_DEFAUT, key="url_rag")
        ...

navigation.run()
```

| Élément | Explication |
| --- | --- |
| `st.set_page_config(...)` | Doit être le premier appel Streamlit ; `layout="wide"` donne toute la largeur aux tableaux |
| `st.Page(fichier, title, icon, default)` | Déclare une page ; `default=True` désigne celle qui s’ouvre en premier |
| `st.navigation(pages)` | Construit le menu de gauche et choisit la page demandée par l’adresse |
| Barre latérale dans app.py | Ce code s’exécute avant chaque page : les champs d’adresse restent visibles partout, et leur valeur est gardée dans `st.session_state` grâce à leur `key` |
| `navigation.run()` | Exécute le fichier de la page choisie |

### commun.py : le client

Les adresses par défaut viennent de l’environnement : `SENTIMENT_API_URL`, `RAG_API_URL`, `OLLAMA_URL`, `MLFLOW_URL`, puis `API_URL`, puis localhost. Les délais sont fixés une fois : 3 s pour vérifier un service, 10 s pour un avis, 300 s pour une question au RAG.

| Fonction | Route | Ce qu’elle renvoie |
| --- | --- | --- |
| `etat_sentiment(url)` | GET /health | Un objet `Etat` : vert si `model_loaded` vaut true |
| `etat_rag(url)` | GET /v1/rag/stats | Un `Etat` avec chunks, modele\_llm, local ; une alerte si l’index est vide |
| `etat_ollama(url, modele)` | GET /api/tags | Un `Etat` avec la liste des modèles ; une alerte si le modèle de l’API manque |
| `etat_mlflow(url)` | GET /health | Un `Etat` ; « Arrêté (facultatif) » sinon |
| `predire(url, texte)` | POST /predict | label, confidence et latence en ms ; `ErreurService` sur 422 ou panne |
| `champs_de_la_route(url, chemin)` | GET /openapi.json | Les champs acceptés par la route, mis en cache 30 s |
| `poser_question(url, corps)` | POST /v1/rag/ask | Le JSON complet ; `ErreurService` sur délai dépassé, 422 ou panne |
| `bandeau_etat(nom, url, etat)` | aucune | Affiche le bandeau vert, orange ou rouge en haut d’une page |

`Etat` est une petite classe de données : `ok`, `resume`, `details`, `aide` (la commande qui démarre le service) et `attention` (ce qui manque à un service joignable). `ErreurService` est une exception à nous : les pages n’attrapent qu’elle, si bien qu’un vrai bogue n’est jamais masqué. C’est le même choix que `ErreurClient` au TP5.

### Les vues : ce qu’il faut savoir de Streamlit

| Élément | Rôle dans le tableau de bord |
| --- | --- |
| Relecture du script à chaque clic | Chaque interaction relance la page de haut en bas : l’état des services est donc toujours à jour |
| `st.session_state` | Garde les historiques (`historique_sentiment`, `historique_rag`) entre deux relectures |
| `key="..."` | Identifiant stable d’un widget : nécessaire aux tests et pour garder sa valeur |
| `st.tabs`, `st.columns`, `st.container(border=True)` | Onglets, colonnes et cartes de la mise en page |
| `st.form` | Regroupe la question RAG et son bouton : rien ne part avant le clic sur « Interroger » |
| `st.spinner` | Montre que la réponse est en cours, pendant les 20 à 60 s d’un appel au modèle |
| `st.column_config.ProgressColumn` | Dessine la confiance ou le score sous forme de barre dans un tableau |
| `st.page_link(..., disabled=...)` | Lien vers une autre page, grisé si son service est arrêté |
| `@st.cache_data(ttl=30)` | Évite de relire /openapi.json à chaque clic |

## Le script lancer\_tableau.ps1

Le script remplace les deux terminaux : il vérifie ce qui peut l’être, puis ouvre l’API et le tableau de bord, chacun dans sa propre fenêtre PowerShell.

```powershell
.\lancer_tableau.ps1                                   # ports par défaut : 8000 et 8503
.\lancer_tableau.ps1 -PortApi 8000 -PortTableau 8503   # ports choisis
```

1. **Contrôle du dépôt.** Le script vérifie que .venv\\Scripts\\Activate.ps1 et dashboard\\app.py existent ; sinon il s’arrête. Il prévient si models\\model.joblib manque : la page Sentiment ne marchera pas (`dvc pull` ou `python -m src.train`).
2. **Ollama.** `Invoke-RestMethod http://localhost:11434/api/tags` doit répondre. Sinon, le script prévient sans s’arrêter : la page Sentiment marchera, pas l’assistant RAG.
3. **L’API.** `Get-NetTCPConnection -LocalPort 8000 -State Listen` regarde si le port est déjà pris. S’il l’est (API déjà lancée, ou pile Docker du TP6), le script prévient et ne lance rien. Sinon, il ouvre une nouvelle fenêtre qui active l’environnement et lance uvicorn, puis interroge /health toutes les 2 s, pendant 2 minutes au plus.
4. **Le tableau de bord.** Une seconde fenêtre active l’environnement, fixe `SENTIMENT_API_URL` et `RAG_API_URL` sur le port de l’API, puis lance Streamlit sur le port 8503. Streamlit ouvre le navigateur.

La ligne qui ouvre une fenêtre est la même pour les deux services :

```powershell
$commandeApi = "Set-Location '$racine'; . '$activation'; uvicorn api.main:app --port $PortApi"
Start-Process powershell -ArgumentList '-NoExit', '-Command', $commandeApi
```

| Élément | Explication |
| --- | --- |
| `param([int]$PortApi = 8000, [int]$PortTableau = 8503)` | Deux options facultatives, avec leur valeur par défaut |
| `$PSScriptRoot` | Le dossier du script : il se lance correctement d’où qu’on l’appelle |
| `Start-Process powershell -ArgumentList '-NoExit', '-Command', …` | Ouvre une nouvelle fenêtre qui exécute la commande et reste ouverte (`-NoExit`), pour lire les journaux |
| `. '$activation'` | Point, espace, chemin : active l’environnement dans la nouvelle fenêtre |
| `` `$env:SENTIMENT_API_URL = … `` | L’accent grave empêche la première fenêtre de remplacer `$env:` : la variable est créée dans la seconde |
| Boucle sur /health | Attend que l’API ait chargé le modèle et l’index avant d’ouvrir le tableau de bord |

Le fichier est enregistré en UTF-8 avec BOM : sans cette marque, Windows PowerShell 5.1 afficherait mal les accents de ses messages. Pour tout arrêter : Ctrl+C dans chacune des deux fenêtres.

## Tests réalisés et limites

Les trois pages ont passé 36 vérifications sur 36, avec Streamlit 1.68, contre une API et un Ollama simulés. Ces services factices renvoient les formats de réponse décrits dans les documents du cours : /health, /predict, /v1/rag/stats, /v1/rag/ask, /openapi.json et /api/tags.

| Scénario | Ce qui a été vérifié | Résultat |
| --- | --- | --- |
| Services en marche | Accueil : trois services verts, MLflow signalé facultatif, commandes présentes · Sentiment : verdict positif, trois indicateurs, texte blanc refusé (422), abstention, historique de 2 avis · RAG : métriques de l’index, options tp et k, réponse citée, citation, tableau des passages, abstention sur une question hors sujet, historique, question trop courte refusée | 24 sur 24 |
| Tout arrêté | Aucune page ne plante ; les trois services sont signalés arrêtés ; les commandes de démarrage s’affichent ; « API injoignable » sur les deux interfaces | 12 sur 12 |
| Lot CSV dans le navigateur | Fichier à virgules avec des avis non protégés ; fichier à points-virgules avec plusieurs colonnes | Lus tous les deux |

Ce qui n’a pas été testé :

- **La vraie API.** Si un champ de sa réponse porte un autre nom que dans les documents, l’indicateur concerné affichera « ? » ou « n.d. ».
- **lancer\_tableau.ps1.** Le script n’a pas été exécuté sous Windows ; au premier essai, lire ses messages.
- **Le mode Docker.** Le tableau de bord tourne sur le poste. Pour qu’il interroge l’API du TP6 lancée par Compose, il suffit qu’elle publie le port 8000 ; les pages RAG demandent l’API locale du TP7.

## Dépannage

| Symptôme | Cause | Correction |
| --- | --- | --- |
| « API injoignable » sur les deux pages | API arrêtée | Terminal 1 : `uvicorn api.main:app --port 8000` |
| Sentiment marche, « Routes RAG absentes » | Routeur RAG non branché dans api\\main.py | `Select-String -Path api\main.py -Pattern rag_router` doit montrer l’import et `include_router` |
| « Index vide » | Corpus jamais ingéré | `python -m rag.ingest`, puis redémarrer l’API |
| Carte Ollama rouge, question RAG sans réponse | Ollama arrêté | Lancer l’application Ollama ou `ollama serve` |
| « Modèle qwen2.5:3b absent » | Modèle non téléchargé | `ollama pull qwen2.5:3b` |
| Réponse RAG au-delà de 60 s | Premier chargement du modèle ou mémoire saturée | Attendre ; `docker compose down` ; sinon `LLM_MODEL=llama3.2:1b` dans .env, puis redémarrer l’API |
| Le script signale le port 8000 occupé | API déjà lancée ou pile Docker du TP6 | `docker compose down`, ou utiliser l’API déjà lancée |
| « l’exécution de scripts est désactivée » | Politique d’exécution de PowerShell | `Unblock-File .\lancer_tableau.ps1` ; au besoin `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `st.navigation` ou `st.Page` inconnu | Streamlit trop ancien | `python -m pip install -U streamlit` |
| Un nouveau document n’apparaît pas dans les réponses | API non redémarrée après l’ingestion | Ctrl+C, puis `uvicorn api.main:app --port 8000` |
| Fichier CSV refusé | Pas de colonne `text`, ou format inconnu | Enregistrer en CSV UTF-8 avec une colonne `text` |
