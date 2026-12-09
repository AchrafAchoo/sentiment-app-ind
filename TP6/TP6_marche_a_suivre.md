# TP6 : marche à suivre pas à pas

Conteneuriser l'API sentiment-app et la déployer avec Docker Compose.

## Avant de commencer

**Conventions.**

- Terminal de référence : **PowerShell** (Windows). Les variantes Linux/macOS (bash) sont indiquées quand elles diffèrent.
- **Poste Windows** : la version `TP6_marche_a_suivre_WINDOWS.md` reprend ce parcours en PowerShell de bout en bout (fichiers créés par commandes, pièges Windows, dépannage).
- Toutes les commandes se lancent depuis la **racine du dépôt** `sentiment-app`, avec l'environnement virtuel activé.
- Les sorties attendues ont été relevées sous Linux avec Docker 29.9 et Compose 5.7. Sous Windows, les chemins et certains libellés diffèrent légèrement. Les **tailles et les durées sont des ordres de grandeur** : seul le sens de la variation compte.
- Les contrôles sont numérotés **T1 à T14**. Cochez-les au fil de l'eau et reportez vos mesures dans `docs/RAPPORT_TP6.md`.
- Un contrôle marqué *non vérifié* n'a pas pu être exécuté par l'auteur du TP dans son environnement (Windows, Codespaces) : signalez toute différence à l'enseignant.

**Rappel du vocabulaire.**

| Terme | Sens |
|---|---|
| Image | Modèle figé, en lecture seule, composé de couches empilées. |
| Conteneur | Instance en cours d'exécution d'une image. |
| Contexte de build | Ensemble des fichiers que `docker build` envoie au moteur Docker. |
| Volume (bind mount) | Dossier de l'hôte rendu visible dans le conteneur. |
| Service (Compose) | Description d'un conteneur à lancer : image, ports, volumes, variables. |

---

## T1 : appliquer le kit et constater l'état de départ

```powershell
.venv\Scripts\Activate.ps1
python appliquer_tp6.py --check
python appliquer_tp6.py
Copy-Item .env.example .env
pytest -q tests\test_api.py
pytest -q tests\test_tp6_conformite.py
```

Variante bash : `source .venv/bin/activate` puis `cp .env.example .env`.

| Commande | Rôle |
|---|---|
| `python appliquer_tp6.py --check` | Vérifie Python, les fichiers du TP précédent, le modèle, Docker. N'écrit rien. |
| `python appliquer_tp6.py` | Dépose `scripts/smoke_test.py`, `tests/test_tp6_conformite.py`, `ui/Dockerfile`, `requirements-api.txt`, `requirements-ui.txt`, `docs/RAPPORT_TP6.md`, et ajoute les variables du TP6 à votre `.env.example`. N'écrase jamais un fichier modifié sans `--force`. |
| `Copy-Item .env.example .env` | Crée votre fichier de configuration locale. **Il ne sera jamais versionné.** |
| `pytest -q tests\test_api.py` | Les 12 tests de l'API des TP précédents. |
| `pytest -q tests\test_tp6_conformite.py` | Les 20 tests de conformité du TP6. |

**Sortie attendue** (extrait de `--check`) :

```
== Prérequis du TP6 ==
  [OK    ] P1  Python 3.12.x (3.10 ou plus requis)
  [OK    ] P2  api/main.py présent
  ...
  [OK    ] P4  démon Docker joignable
```

`P4` en ATTENTION signifie que Docker Desktop n'est pas démarré : lancez-le, attendez l'icône « Engine running », relancez `--check`.

**Résultat des tests.** `test_api.py` : `12 passed`. `test_tp6_conformite.py` : **19 failed, 1 passed** (le seul test déjà réussi vérifie que `.env` est ignoré par Git). C'est normal : vous n'avez encore rien écrit.

- [ ] **Contrôle T1** : `--check` sans ATTENTION, 12 tests de l'API verts, 19 tests de conformité rouges.

---

## T2 : rendre le chemin du modèle configurable

Dans un conteneur, le modèle ne sera pas au même endroit que sur votre poste. Un chemin écrit en dur dans le code force à modifier l'image à chaque changement. La règle (principe « 12 facteurs ») : **la configuration vient de l'environnement**.

Remplacez dans `api/model.py` la définition de `MODEL_PATH` (et ajoutez `import os` en tête) :

```python
import os
...
MODEL_PATH = Path(os.getenv("MODEL_PATH", Path(__file__).parent.parent / "models" / "sentiment.joblib"))
```

Le reste du fichier (`load_model`, `predict`, `SEUIL_ABSTENTION`) ne change pas.

| Élément | Pourquoi |
|---|---|
| `os.getenv("MODEL_PATH", défaut)` | Lit la variable d'environnement, sinon utilise le chemin local habituel : rien ne change pour vos tests sur le poste. |
| `Path(__file__).parent.parent / "models" / "sentiment.joblib"` | Le chemin que vous utilisiez déjà : il reste la valeur par défaut. |
| Chargement à l'import (`model = load_model()`) | Votre module charge le modèle dès son import : si le fichier manque, l'API **ne démarre pas** (vous l'observerez en T6 et T9). |

```powershell
pytest -q
```

**Sortie attendue** : les tests de l'API passent toujours, et `test_chemin_du_modele_lu_dans_l_environnement` passe désormais. Pour le voir sans le bruit des autres tests : `pytest -q tests\test_tp6_conformite.py` donne **18 failed, 2 passed** (le test `.gitignore` et le test du chemin du modèle).

- [ ] **Contrôle T2** : 12 tests API verts et le test `chemin_du_modele` vert.

---

## T3 : un premier Dockerfile (v1) et le piège du contexte de build

Créez `Dockerfile` à la racine :

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements-api.txt
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Instruction | Rôle |
|---|---|
| `FROM python:3.12-slim` | Image de départ : Python 3.12 sur Debian allégé (environ 180 Mo). La version est **épinglée** pour obtenir le même résultat demain. |
| `WORKDIR /app` | Dossier de travail dans l'image (créé s'il n'existe pas). |
| `COPY . .` | Copie **tout** le contexte dans `/app`. C'est le défaut volontaire de cette version. |
| `RUN pip install ...` | Exécuté **au build** : installe les dépendances dans une nouvelle couche. |
| `CMD [...]` | Commande lancée **au démarrage** du conteneur. Forme *exec* (liste JSON) : uvicorn reçoit directement les signaux d'arrêt. `--host 0.0.0.0` : écouter sur toutes les interfaces du conteneur. |

**Quel fichier de dépendances ?** Le kit dépose `requirements-api.txt` : seulement ce que l'API utilise à l'exécution (`fastapi`, `uvicorn`, `pydantic`, `scikit-learn`, `joblib`). Votre `requirements.txt` regroupe les dépendances de tous les TP (MLflow, DVC, outils de test, bibliothèques lourdes) : on ne l'installe pas dans l'image, qui doit rester minimale.

**Construisez sans `.dockerignore`.** Vérifiez qu'il n'existe pas encore.

```powershell
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain
```

| Option | Rôle |
|---|---|
| `-f Dockerfile` | Fichier de construction à utiliser. |
| `-t sentiment-api:v1` | Nom et étiquette (tag) de l'image produite. |
| `.` | Le **contexte** : le dossier courant, envoyé tout entier à Docker. |
| `--progress=plain` | Affiche toutes les lignes (sinon la ligne du contexte disparaît). |

**À repérer dans la sortie** :

```
#5 transferring context: 621.60MB 4.3s done
```

Ce nombre est la taille du contexte. Ici il est énorme à cause du dossier `.venv` (environ 600 Mo sur le poste de l'auteur ; votre valeur dépend de votre `.venv`). **Notez-le dans le rapport.**

**Regardez maintenant ce que contient l'image :**

```powershell
docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"
```

| Élément | Rôle |
|---|---|
| `--rm` | Supprime le conteneur à la fin. |
| `--entrypoint sh` | Remplace le démarrage normal par un shell. |
| `-c "ls -a /app"` | Liste les fichiers (y compris cachés) de `/app`. |

**Sortie attendue** : on y voit `.env` et `.venv`. **Votre fichier de configuration (donc d'éventuels secrets) et votre environnement virtuel sont dans l'image.** Quiconque obtient l'image obtient le contenu de `.env`. L'image pèse ici **1,6 Go**.

**Corrigez** en créant `.dockerignore` à la racine :

```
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

`.dockerignore` fonctionne comme `.gitignore` : ce qui est listé n'est **pas envoyé** au moteur Docker. Reconstruisez :

```powershell
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain
```

**Sortie attendue** : `transferring context: 51.02kB`. On passe de plusieurs centaines de Mo à quelques ko.

Sauvegardez cette version pour pouvoir la reconstruire plus tard :

```powershell
New-Item -ItemType Directory -Force etapes | Out-Null
Copy-Item Dockerfile etapes\Dockerfile.v1
docker image prune -f
```

(`docker image prune -f` supprime l'ancienne image « fuyante » devenue sans nom.)

- [ ] **Contrôle T3** : vous avez relevé les deux tailles de contexte, constaté `.env` dans l'image, et créé `.dockerignore`. Les 4 tests `dockerignore_exclut` passent.

---

## T4 : mesurer la version 1

```powershell
docker image ls sentiment-api
docker history sentiment-api:v1
Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }
```

Variante bash pour la durée : `time docker build -f etapes/Dockerfile.v1 -t sentiment-api:v1 .`

**Sortie attendue** (ordres de grandeur) :

```
REPOSITORY      TAG   SIZE
sentiment-api   v1    ~700MB
```

`docker history` montre une couche `RUN pip install` d'environ **410 Mo**. Le troisième appel, relancé sans rien changer, doit durer **moins d'une seconde** (tout est en cache).

**Modifiez maintenant le code** et reconstruisez :

```powershell
Add-Content api\main.py "# test du cache"
Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }
```

Variante bash : `echo "# test du cache" >> api/main.py`.

**Constat attendu** : le build **réinstalle toutes les dépendances** (environ 25 à 30 s, comme à froid) alors que vous n'avez changé qu'un commentaire. Cause : `COPY . .` précède `RUN pip install` ; la copie a changé, donc **toutes les couches suivantes** sont invalidées.

Annulez la modification : `git restore api/main.py` (ne supprimez pas la « dernière ligne » à la main : dans votre dépôt elle contient l'accolade fermante du dictionnaire).

Notez dans le rapport : taille de l'image v1, temps à froid, temps après modification du code.

- [ ] **Contrôle T4** : mesures v1 relevées ; vous savez dire pourquoi le build est reparti de zéro.

---

## T5 : version 2 (cache, utilisateur non root, HEALTHCHECK)

Remplacez le contenu de `Dockerfile` par :

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MODEL_PATH=/models/sentiment.joblib

RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

COPY api ./api

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Instruction | Ce qu'elle apporte |
|---|---|
| `ENV PYTHONDONTWRITEBYTECODE=1` | Pas de fichiers `.pyc` écrits à l'exécution. |
| `ENV PYTHONUNBUFFERED=1` | Les `print` et logs sortent immédiatement : `docker logs` est en temps réel. |
| `ENV PIP_NO_CACHE_DIR=1` | Pip ne conserve pas son cache de téléchargement dans l'image (**environ 70 à 150 Mo économisés**). |
| `ENV MODEL_PATH=/models/sentiment.joblib` | Valeur par défaut du chemin du modèle **dans le conteneur**. |
| `RUN useradd --uid 10001 appuser` | Crée un utilisateur sans privilèges. |
| `COPY requirements-api.txt .` puis `RUN pip install` | Les dépendances sont installées **avant** la copie du code : tant que `requirements-api.txt` ne change pas, cette couche reste en cache. |
| `COPY api ./api` | Seul le code utile est copié (pas `tests/`, pas `data/`). |
| `USER appuser` | Le processus ne tourne plus en root : une faille dans l'API n'ouvre pas les droits administrateur du conteneur. |
| `EXPOSE 8000` | Documentation : le service écoute sur 8000. **Ne publie rien** (c'est `-p` ou `ports:` qui publie). |
| `HEALTHCHECK` | Docker appelle `/health` toutes les 10 s. `start_period` laisse 10 s de grâce au démarrage. L'image `slim` n'a pas `curl` : on utilise Python. |

```powershell
Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . | Out-Null }
Add-Content api\main.py "# test du cache"
Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . --progress=plain | Out-Null }
```

**Sortie attendue** : le premier build dure environ 20 à 30 s ; le second **moins de 2 s**, avec des lignes `CACHED` pour l'installation des dépendances. Même modification, résultat radicalement différent.

Annulez la modification avec `git restore api/main.py`. Puis modifiez `requirements-api.txt` (ajoutez une ligne de commentaire `# test`), reconstruisez, et constatez que **cette fois** l'installation est refaite (environ 20 s). Retirez le commentaire.

```powershell
Copy-Item Dockerfile etapes\Dockerfile.v2
docker image ls sentiment-api
```

**Taille attendue** : environ **590 Mo**, soit 170 Mo de moins que la v1 (760 Mo avec `.dockerignore`).

- [ ] **Contrôle T5** : mesures v2 relevées (froid, après code, après requirements) ; tests `cache_dependances_avant_code`, `pip_sans_cache`, `utilisateur_non_root`, `healthcheck_present`, `commande_forme_exec` verts.

---

## T6 : lancer le conteneur à la main

```powershell
docker run -d --name api-tp6 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2
docker ps
curl.exe http://localhost:8000/health
Invoke-RestMethod -Uri http://localhost:8000/predict -Method Post -ContentType "application/json" -Body '{"text":"Livraison rapide, produit conforme, très satisfait"}'
docker logs api-tp6
docker exec api-tp6 id
docker inspect api-tp6 --format "{{.State.Health.Status}}"
```

Variante bash : `-v "$PWD/models:/models:ro"` et `curl -s -X POST localhost:8000/predict -H 'Content-Type: application/json' -d '{"text":"..."}'`.

| Commande | Rôle |
|---|---|
| `docker run -d` | Lance le conteneur en arrière-plan (*detached*). |
| `--name api-tp6` | Donne un nom pour le retrouver. |
| `-p 8000:8000` | Publie le port : `port de l'hôte : port du conteneur`. |
| `-v "${PWD}/models:/models:ro"` | Monte le dossier `models` de l'hôte sur `/models`, en **lecture seule** (`ro`). Le modèle n'est pas dans l'image : il est fourni à l'exécution. |
| `docker ps` | Liste les conteneurs en cours. |
| `curl.exe` | Sous PowerShell, `curl` seul est un alias de `Invoke-WebRequest` : utilisez `curl.exe` ou `Invoke-RestMethod`. |
| `docker logs` | Affiche la sortie standard du conteneur. |
| `docker exec api-tp6 id` | Exécute `id` dans le conteneur : vérifie l'utilisateur. |
| `docker inspect ... Health.Status` | État du HEALTHCHECK : `starting`, `healthy` ou `unhealthy`. |

**Sorties attendues** :

```
{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}
{"text":"Livraison rapide, produit conforme, très satisfait","label":"POSITIVE","score":0.7770157433705375}
uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
healthy
```

Les logs contiennent `Application startup complete`, puis une ligne `GET /health ... 200 OK` toutes les 10 s (le HEALTHCHECK) et la ligne `POST /predict ... 200 OK`. (Si `inspect` répond `starting`, attendez 10 s.)

**Deux pannes à provoquer volontairement.**

*Panne 1 : modèle absent.*

```powershell
docker stop api-tp6; docker rm api-tp6
docker run --rm --name sans-volume -p 8000:8000 sentiment-api:v2
```

**Sortie attendue** : une trace d'appels qui se termine par `FileNotFoundError: /models/sentiment.joblib non trouvé`. L'API échoue vite et clairement : votre `api/model.py` charge le modèle dès l'import, donc sans fichier le serveur ne démarre pas.

*Panne 2 : serveur lié à 127.0.0.1.*

```powershell
docker run -d --rm --name local-only -p 8001:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2 uvicorn api.main:app --host 127.0.0.1 --port 8000
curl.exe http://localhost:8001/health
docker stop local-only
```

**Sortie attendue** : l'appel **échoue** (sous Linux : `curl: (7) Failed to connect`; sous Windows, une erreur de connexion ou une réponse vide). Le conteneur tourne pourtant. Dans un conteneur, `127.0.0.1` désigne **le conteneur lui-même** : seul lui peut s'y connecter, pas l'hôte. Il faut écouter sur `0.0.0.0`.

- [ ] **Contrôle T6** : `/health` et `/predict` répondent depuis votre poste, état `healthy`, utilisateur `appuser`, et vous avez reproduit les deux pannes.

---

## T7 : construction en deux étapes (v3)

Remplacez le contenu de `Dockerfile` par :

```dockerfile
# --- Étape 1 : construction des dépendances dans un environnement virtuel ---
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

# --- Étape 2 : image d'exécution, sans outils de construction ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODEL_PATH=/models/sentiment.joblib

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

| Élément | Rôle |
|---|---|
| `FROM ... AS builder` | Première étape, nommée. Tout ce qu'elle contient est **jetable** sauf ce qu'on en extrait. |
| `python -m venv /opt/venv` | Les dépendances sont installées dans un environnement virtuel, un seul dossier à transporter. |
| `FROM ... AS runtime` | Deuxième étape, **repart d'une image propre**. Seule elle devient l'image finale. |
| `COPY --from=builder /opt/venv /opt/venv` | Récupère uniquement le venv de la première étape. |

```powershell
docker build -t sentiment-api:v3 .
docker image ls sentiment-api
```

**Sortie attendue** : environ **607 Mo**. **Surprise : ce n'est pas plus petit que la v2 (590 Mo).** C'est normal, et c'est l'objet de la question Q3. Mesurez avant de conclure.

Vérifiez que l'image fonctionne comme la v2 (reprenez T6 avec `sentiment-api:v3`).

- [ ] **Contrôle T7** : taille v3 relevée ; test `construction_en_deux_etapes` vert ; `/health` répond.

---

## T8 : Docker Compose, premier service (api)

Un seul `docker run` demande déjà quatre options. À deux services, ce n'est plus tenable. **Compose** décrit la pile dans un fichier.

Créez `docker-compose.yml` :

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
      MODEL_PATH: /models/sentiment.joblib
    ports:
      - "${API_PORT:-8000}:8000"
    volumes:
      - ./models:/models:ro
    restart: unless-stopped
    networks: [backend]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      start_period: 10s
      retries: 5

networks:
  backend:
```

| Clé | Rôle |
|---|---|
| `name` | Nom du projet : préfixe des conteneurs et du réseau (`sentiment-app-api-1`). |
| `build` | Comment construire l'image (contexte et Dockerfile). |
| `image` | Nom donné à l'image construite. |
| `env_file: .env` | Charge les variables du fichier `.env` **dans le conteneur** (ex. `UVICORN_LOG_LEVEL`, lu par uvicorn). |
| `environment` | Variables fixées dans le fichier Compose ; elles l'emportent sur `env_file`. |
| `ports: "${API_PORT:-8000}:8000"` | `${API_PORT:-8000}` : valeur de `API_PORT` lue dans `.env` par Compose, sinon 8000. |
| `volumes: ./models:/models:ro` | Même montage qu'au T6. |
| `restart: unless-stopped` | Redémarre le conteneur s'il plante. |
| `networks: [backend]` | Réseau privé du projet : les services s'y joignent par leur **nom**. |
| `healthcheck` | Même sonde que dans le Dockerfile, rendue visible ici. |

```powershell
docker compose config
docker compose up -d --build --wait api
docker compose ps
curl.exe http://localhost:8000/health
docker compose logs api
docker compose down
```

| Commande | Rôle |
|---|---|
| `docker compose config` | Valide le fichier et affiche la configuration **résolue** (variables remplacées). À lancer au moindre doute. |
| `up -d --build --wait api` | Construit, démarre en arrière-plan, **attend** que le service soit `healthy`. |
| `ps` | État des services. |
| `logs api` | Journaux du service. |
| `down` | Arrête et supprime conteneurs et réseau (pas les volumes nommés). |

**Sortie attendue** de `ps` :

```
NAME                  IMAGE               SERVICE   STATUS                    PORTS
sentiment-app-api-1   sentiment-api:tp6   api       Up 11 seconds (healthy)   0.0.0.0:8000->8000/tcp
```

**Piège à éviter.** Si `./models` n'existe pas, Docker le **crée vide** sans erreur, puis l'API plante faute de modèle. Vérifiez que `models\sentiment.joblib` existe avant `up`.

- [ ] **Contrôle T8** : service `api` `healthy` via Compose. Tests `compose_services` (partiel), `modele_en_volume_lecture_seule`, `api_port_et_configuration` verts après T9.

---

## T9 : deuxième service (ui) et dépendances

Ajoutez, sous `api`, le service `ui` (le fichier `ui/Dockerfile` vient du kit) :

```yaml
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
```

| Clé | Rôle |
|---|---|
| `API_URL: http://api:8000` | L'interface joint l'API par le **nom du service** `api`, sur le réseau Compose. `localhost` désignerait le conteneur de l'interface lui-même : erreur classique. |
| `depends_on: api: condition: service_healthy` | `ui` ne démarre qu'**après** que l'API est `healthy`. Sans `condition`, Compose attend seulement que le conteneur soit *lancé*, pas *prêt*. |

```powershell
docker compose up -d --build --wait
docker compose ps
```

Ouvrez **http://localhost:8501**, saisissez un avis, cliquez sur « Analyser ».

**Sortie attendue** : deux lignes `(healthy)`, l'interface, une fois l'avis « Livraison rapide, produit conforme, très satisfait » saisi puis « Analyser » cliqué, affiche « Avis positif » (*affichage dans le navigateur non vérifié ; l'appel de l'interface vers l'API, lui, a été vérifié dans Compose*).

**Expérience (à faire en prédisant d'abord).** Dans `docker-compose.yml`, remplacez temporairement `MODEL_PATH: /models/sentiment.joblib` par `MODEL_PATH: /models/absent.joblib`, puis :

```powershell
docker compose up -d --wait --wait-timeout 40
docker compose ps -a
docker compose logs api --tail 3
```

*Écrivez d'abord dans le rapport ce que vous attendez pour `ui`.* **Sortie attendue** :

```
 Container sentiment-app-ui-1 not started: condition "service_healthy" of service "api" not met
dependency failed to start: container sentiment-app-api-1 is unhealthy
SERVICE   STATUS
api       Restarting (3) Less than a second ago
ui        Created
```

L'API plante en boucle (`restart: unless-stopped`) et `ui` **n'est jamais démarrée** : c'est le rôle de `service_healthy`. Rétablissez `model.joblib`, puis `docker compose up -d --wait`.

- [ ] **Contrôle T9** : pile `api` + `ui` saine, interface fonctionnelle, expérience de panne reproduite et corrigée.

---

## T10 : configuration, variables d'environnement et logs

Il y a **deux rôles** distincts pour `.env` :

1. Compose y lit les valeurs pour remplacer `${API_PORT}` et `${UI_PORT}` dans le fichier YAML.
2. `env_file: .env` injecte ces mêmes variables **dans le conteneur** de l'API.

Éditez `.env` : remplacez `UVICORN_LOG_LEVEL=info` par `UVICORN_LOG_LEVEL=warning`.

```powershell
docker compose up -d --wait
curl.exe http://localhost:8000/health
docker compose logs api --since 1m
docker compose exec api env
docker compose config
```

**Sortie attendue** : Compose affiche `Container sentiment-app-api-1 Recreate` (le changement de `.env` est détecté) ; les logs ne contiennent **plus** la ligne `GET /health ... 200 OK` : le niveau `warning` masque les journaux d'accès. `env` montre `MODEL_PATH=/models/sentiment.joblib` et `UVICORN_LOG_LEVEL=warning`. Remettez `info` et relancez `up -d --wait`.

(`UVICORN_LOG_LEVEL` fonctionne sans aucun code supplémentaire : uvicorn lit toute variable préfixée `UVICORN_` comme une option de sa ligne de commande.)

**Règle sur les secrets.** Une clé d'API, un mot de passe : **jamais** dans le Dockerfile (`ENV`, `ARG`), jamais dans l'image, jamais dans Git. Une valeur écrite dans une couche est lisible par `docker history` et `docker inspect` pour toujours. On la fournit **à l'exécution** (`env_file`, secrets Compose, secrets de l'orchestrateur). Le test `pas_de_secret_dans_le_dockerfile` surveille les noms évidents.

- [ ] **Contrôle T10** : changement de niveau de log pris en compte sans modifier le code ni l'image.

---

## T11 : un service facultatif avec les profils (MLflow)

Ajoutez à `docker-compose.yml` (même niveau que `api` et `ui`) :

```yaml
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
```

et, en fin de fichier, à côté de `networks:` :

```yaml
volumes:
  mlflow-data:
```

| Clé | Rôle |
|---|---|
| `profiles: ["tracking"]` | Le service **n'est pas démarré** par un simple `docker compose up`. Il l'est seulement avec `--profile tracking`. |
| `mlflow-data:/mlflow` | Volume **nommé**, géré par Docker : la base SQLite survit à `down`. |

```powershell
docker compose up -d --wait
docker compose ps
docker compose --profile tracking up -d mlflow
curl.exe -s -o NUL -w "%{http_code}" http://localhost:5000/
docker compose --profile tracking down
docker volume ls
```

Variante bash : `curl -s -o /dev/null -w "%{http_code}\n" localhost:5000/`.

**Sortie attendue** : le premier `ps` ne montre **pas** mlflow ; le code HTTP est `200` ; après `down`, `docker volume ls` liste toujours `sentiment-app_mlflow-data`. Pour l'effacer : `docker compose down -v`.

**Attention** : l'image MLflow pèse environ **1,25 Go**. Le premier téléchargement peut durer plusieurs minutes sur un réseau d'établissement : lancez-le en début de séance (`docker pull ghcr.io/mlflow/mlflow:v3.4.0`).

- [ ] **Contrôle T11** : MLflow répond 200 avec le profil, est absent sans le profil, volume conservé après `down`. Test `mlflow_est_facultatif` vert.

---

## T12 : test de réception et tests de conformité

```powershell
python scripts\smoke_test.py
pytest -q
```

**Sortie attendue** :

```
== Test de réception TP6 ==
1) Démarrage : docker compose up -d --wait --wait-timeout 180 --build
  [OK    ] docker compose up --wait (services healthy)
2) API
  [OK    ] GET /health répond 200 (code 200)
  [OK    ] l'API annonce son modèle ({"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"})
  [OK    ] POST /predict avis positif (pas NEGATIVE) (...)
  [OK    ] POST /predict avis négatif (pas POSITIVE) (...)
  [OK    ] POST /predict texte vide refusé (422) (code 422)
3) Interface
  [OK    ] Streamlit répond (/_stcore/health) (code 200)
4) Hygiène de l'image
  [OK    ] l'API ne tourne pas en root (uid 10001)
  [OK    ] aucun .env dans l'image
5) Arrêt : docker compose down

Résultat : 9/9 vérifications réussies
```

et `pytest -q tests\test_api.py tests\test_tp6_conformite.py` : **32 passed** (12 tests API + 20 tests de conformité). Sur tout le dépôt (`pytest -q`), comparez avec le résultat d'**avant** le TP6 : le TP6 ne doit faire échouer aucun test qui passait (certains de vos tests dépendent de vos données `data/` et d'un état propre à votre poste).

Options utiles du test de réception : `--keep` (laisse la pile démarrée), `--no-build` (réutilise les images). Le script se termine par un code de sortie non nul en cas d'échec, ce qui le rend utilisable dans une intégration continue.

Collez la sortie complète dans le rapport.

- [ ] **Contrôle T12** : 9/9 et 32 passed.

---

## T13 : versionner proprement

```powershell
git status
git add Dockerfile .dockerignore docker-compose.yml .env.example .gitignore requirements-api.txt requirements-ui.txt api ui scripts tests docs etapes
git status
git commit -m "TP6 : conteneurisation de l'API et deploiement avec Docker Compose"
git tag tp6
git push --follow-tags
```

**À vérifier dans `git status`** : `.env` n'apparaît **nulle part**. S'il est listé, ne l'ajoutez pas : contrôlez `.gitignore`. Un secret commité reste dans l'historique même après suppression.

- [ ] **Contrôle T13** : commit poussé avec le tag `tp6`, sans `.env` ni `models/*.joblib`.

---

## T14 : rapport et rendu

Complétez `docs/RAPPORT_TP6.md` : mesures, sortie du test de réception, réponses aux cinq questions de l'énoncé, tableau de difficultés rencontrées, répartition du travail du binôme. Poussez le rapport.

- [ ] **Contrôle T14** : rapport complet et poussé.

---

## Variante GitHub Codespaces (si Docker Desktop est impossible) : *non vérifié*

Google Colab **ne permet pas** d'exécuter Docker. Utilisez Codespaces :

1. Sur la page du dépôt, **Code > Codespaces > Create codespace**.
2. Dans le terminal (bash), refaites les étapes avec les variantes bash. Docker et Compose sont normalement préinstallés ; sinon, signalez-le à l'enseignant.
3. Les ports 8000 et 8501 apparaissent dans l'onglet **Ports** : ouvrez-les depuis là au lieu de `localhost`.
4. Le modèle n'est pas dans Git : lancez `python src/make_demo.py` puis `python src/train.py` dans le Codespace avant `docker compose up`.

---

## Table de dépannage

Les messages ci-dessous ont été **reproduits** et relevés tels quels (Linux).

| Symptôme | Cause | Correction |
|---|---|---|
| `env file ...\.env not found` | `.env` n'existe pas. | `Copy-Item .env.example .env` |
| `dependency failed to start: container sentiment-app-api-1 is unhealthy` | L'API ne démarre pas. Voir `docker compose logs api`. | Lisez la dernière ligne des logs. Cas fréquent : `FileNotFoundError: /models/sentiment.joblib non trouvé`. |
| `FileNotFoundError: /models/sentiment.joblib non trouvé` | Modèle absent : volume non monté, chemin faux, ou `models/` vide. | Vérifiez `models\sentiment.joblib` sur l'hôte (`python src/make_demo.py` puis `python src/train.py`) et le montage `./models:/models:ro`. |
| Le dossier `models/` est vide ou recréé par Docker | Avec un montage `./chemin:/cible`, Docker **crée le dossier hôte** s'il n'existe pas. | Supprimez le dossier vide, restaurez le modèle, relancez. |
| `driver failed programming external connectivity ... address already in use` | Le port 8000 (ou 8501, 5000) est déjà occupé sur l'hôte. | Changez `API_PORT` dans `.env`, ou trouvez le processus : `netstat -ano \| findstr :8000` (Windows), `lsof -i :8000` (Linux/macOS). |
| `curl: (7) Failed to connect` alors que le conteneur tourne | uvicorn écoute sur `127.0.0.1` dans le conteneur. | `--host 0.0.0.0` dans la commande. |
| L'interface affiche `API injoignable` | `API_URL` vaut `localhost` au lieu du nom de service. | `API_URL: http://api:8000` dans Compose. |
| `failed to connect to the docker API ... check ... the daemon is running` | Docker Desktop n'est pas démarré. | Lancez Docker Desktop, attendez « Engine running ». Sous Windows le chemin cité est un tube nommé (`npipe`). |
| `Could not find a version that satisfies the requirement ...` ou `SSL: CERTIFICATE_VERIFY_FAILED` pendant `pip install` du build | Le conteneur n'accède pas à PyPI : réseau d'établissement avec proxy ou inspection TLS. | Demandez les paramètres du proxy à l'enseignant (arguments `--build-arg HTTPS_PROXY=...`, certificat de l'établissement). N'utilisez pas `--trusted-host` sans accord. |
| Build lent, tout est reconstruit à chaque fois | Ordre des couches (`COPY . .` avant `pip install`) ou contexte énorme. | Reprenez T3 et T5. |
| `curl` renvoie un tableau d'objets ou demande des paramètres (PowerShell) | `curl` est un alias de `Invoke-WebRequest`. | `curl.exe` ou `Invoke-RestMethod`. *Non vérifié sur Windows.* |
| `InconsistentVersionWarning` au chargement du modèle | Le `.joblib` a été produit avec une autre version de scikit-learn que celle de l'image. | Les versions sont épinglées dans `requirements-api.txt` (scikit-learn 1.5.*) : entraînez avec la même version. *Non reproduit ici.* |
| Conteneur `unhealthy` pendant la première minute | `start_period` trop court sur une machine lente. | Augmentez `start_period` (30 s) dans le Dockerfile et dans Compose. |

---

## Nettoyage en fin de séance

```powershell
docker compose --profile tracking down
docker image prune -f
docker system df
```

`docker system df` affiche l'espace utilisé par les images, conteneurs, volumes et cache de build. Pour tout récupérer : `docker system prune -a` (**supprime toutes les images non utilisées**, y compris celles des autres TP).
