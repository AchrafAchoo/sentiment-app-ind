# TP6 : marche à suivre pour Windows (PowerShell)

Conteneuriser l'API sentiment-app et la déployer avec Docker Compose, **entièrement depuis PowerShell**.

Ce document suit les mêmes contrôles **T1 à T14** que `TP6_marche_a_suivre.md` : même rapport, même barème. La différence : les fichiers (Dockerfile, `.dockerignore`, `docker-compose.yml`) sont **créés par des commandes** à coller dans le terminal, sans éditeur (seule exception : `api\model.py` au T2, qui est votre propre code), et les pièges propres à Windows sont traités au bon endroit.

## 0. Ce qui a été vérifié, et ce qui ne l'a pas été

| Élément | Statut |
|---|---|
| Contenu de chaque fichier à coller | **Vérifié** : généré à partir des fichiers du corrigé, comparé octet par octet après normalisation des fins de ligne |
| Commandes `docker`, `docker compose`, `pytest`, kit, test de réception | **Exécutées sous Linux** (Docker 29.9.3, Compose 5.7.1) |
| Enchaînement T3 à T12 : fichiers créés à partir des blocs du document, puis `compose up` (T8, T9, T11), expérience du T9, changement de `.env` au T10, profil MLflow, test de réception 9/9 et `pytest` 32 passed (12 tests d'API + 20 de conformité) | **Rejoué sous Linux** avec les équivalents bash des commandes PowerShell |
| Dépôt avec fins de ligne **CRLF** (ce que produit Git for Windows) : Dockerfile, `docker-compose.yml`, `.env`, `requirements.txt`, code | **Simulé sous Linux** sur le dépôt adapté : 32 tests réussis et test de réception 9/9 |
| `.env` en UTF-8 avec BOM : accepté par Compose. En UTF-16 (ce que produit `echo ... > .env` en PowerShell 5.1) : **refusé**, message relevé (voir dépannage) | **Constaté** sous Linux |
| Syntaxe PowerShell (fonction `Ecrire`, here-strings, `Measure-Command`, `Invoke-RestMethod`, `Get-NetTCPConnection`) | ***Non vérifié*** : PowerShell n'a pas pu être exécuté dans l'environnement de préparation |
| Docker Desktop, WSL 2, pare-feu Windows, affichage des accents dans la console | ***Non vérifié*** |

Les blocs marqués *non vérifié* sont écrits d'après la documentation de PowerShell. **Testez ce document sur un poste Windows avant la séance** et signalez toute différence.

## 1. Préparer le poste (avant la séance)

### 1.1 Vérifier les outils

```powershell
$PSVersionTable.PSVersion
wsl --status
docker version
docker compose version
docker info --format "{{.OSType}}"
python --version
git --version
```

| Commande | Attendu |
|---|---|
| `$PSVersionTable.PSVersion` | `5.1` (Windows PowerShell) ou `7.x` (PowerShell 7) : les deux conviennent |
| `wsl --status` | Version par défaut : 2 |
| `docker version` | Une section `Client` **et** une section `Server`. Si `Server` est absent : Docker Desktop n'est pas démarré |
| `docker compose version` | `Docker Compose version v2` ou plus |
| `docker info --format "{{.OSType}}"` | `linux`. Si `windows` : clic droit sur l'icône Docker, **Switch to Linux containers** |
| `python --version` | 3.10 ou plus (3.12 recommandé) |

Docker Desktop doit afficher **Engine running** (icône de la baleine fixe, pas animée). Réglage à contrôler : *Settings, General, Use the WSL 2 based engine*.

### 1.2 Tester Docker et pré-télécharger les images

```powershell
docker run --rm hello-world
docker pull python:3.12-slim
docker pull ghcr.io/mlflow/mlflow:v3.4.0
```

L'image MLflow pèse environ 1,25 Go : à lancer **avant** la séance sur un bon réseau.

### 1.3 Choisir le dossier de travail

Placez le dépôt sous `C:\Users\<vous>\` (par exemple `C:\Users\<vous>\sentiment-app`), **pas** dans un dossier synchronisé par OneDrive : la synchronisation verrouille des fichiers et ralentit `.venv` et `docker build`. *(Recommandation, non vérifiée.)*

```powershell
cd $HOME\sentiment-app
git status
```

### 1.4 Autoriser l'activation de l'environnement virtuel

Si `.venv\Scripts\Activate.ps1` répond « l'exécution de scripts est désactivée sur ce système » :

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Cette commande ne concerne que **votre** compte. Alternative sans rien changer : utiliser l'invite classique (`cmd`) avec `.venv\Scripts\activate.bat`. *(Non vérifié.)*

### 1.5 Coller une fois par fenêtre : la fonction `Ecrire`

Elle crée un fichier **en UTF-8 sans BOM, avec fins de ligne LF**, exactement ce que Docker et Compose attendent. Elle évite les trois pièges de PowerShell 5.1 : `>` écrit en UTF-16, `Set-Content -Encoding UTF8` ajoute un BOM, et les chemins relatifs de .NET ne suivent pas `cd`.

```powershell
function Ecrire {
    param([string]$Chemin, [string]$Texte)
    $complet = Join-Path (Get-Location).Path $Chemin
    $dossier = Split-Path $complet -Parent
    if (-not (Test-Path $dossier)) { New-Item -ItemType Directory -Force $dossier | Out-Null }
    $lf = $Texte -replace "`r`n", "`n"
    if (-not $lf.EndsWith("`n")) { $lf += "`n" }
    [System.IO.File]::WriteAllText($complet, $lf, [System.Text.UTF8Encoding]::new($false))
    Write-Host "écrit : $Chemin"
}
```

| Élément | Rôle |
|---|---|
| `Join-Path (Get-Location).Path $Chemin` | Chemin absolu calculé depuis le dossier **courant de PowerShell** |
| `-replace "`r`n", "`n"` | Convertit les fins de ligne Windows en LF |
| `UTF8Encoding]::new($false)` | UTF-8 **sans** BOM |

**Usage** (à retenir, il revient souvent) :

```powershell
Ecrire 'chemin\du\fichier' @'
contenu du fichier
'@
```

Règles pour les blocs `@'` ... `'@` :

- `@'` termine la ligne de commande (rien après) ;
- `'@` est **seul, tout à gauche**, sur sa propre ligne ;
- le contenu est copié tel quel : `$`, `{`, `\` n'y sont pas interprétés.

Si vous fermez la fenêtre, collez de nouveau la fonction.

## Les pièges Windows en une page

| Piège | Que faire |
|---|---|
| `curl` est un alias de `Invoke-WebRequest` | Taper `curl.exe` (le vrai programme) ou `Invoke-RestMethod` |
| `echo "A=1" > .env` écrit du **UTF-16** en PowerShell 5.1 : Compose refuse le fichier | Créer ou modifier `.env` avec `Ecrire` |
| Guillemets JSON passés à `curl.exe -d` : mangés par PowerShell | Utiliser `Invoke-RestMethod` avec un texte entre apostrophes |
| Réponse JSON avec accents (`négatif`) affichée `nÃ©gatif` en PowerShell 5.1 | Installer PowerShell 7 (`winget install Microsoft.PowerShell`, puis `pwsh`) ou ignorer l'accent. *Non vérifié* |
| Chemins : `\` pour PowerShell, `/` dans `-v` et dans les fichiers Docker | Respecter la forme donnée dans chaque commande |
| Git for Windows convertit les fins de ligne et affiche `LF will be replaced by CRLF` | Normal et sans effet ici (cas simulé et validé) |
| Première exécution : fenêtre du pare-feu Windows | Autoriser Docker Desktop. *Non vérifié* |

## T1 : appliquer le kit et constater l'état de départ

Copiez `appliquer_tp6.py` (fourni par l'enseignant) à la racine du dépôt, puis :

```powershell
.venv\Scripts\Activate.ps1
python appliquer_tp6.py --check
python appliquer_tp6.py
Copy-Item .env.example .env
pytest -q tests\test_api.py
pytest -q tests\test_tp6_conformite.py
```

| Commande | Rôle |
|---|---|
| `python appliquer_tp6.py --check` | Vérifie Python, les fichiers du TP précédent, le modèle, Docker. N'écrit rien. |
| `python appliquer_tp6.py` | Dépose `scripts\smoke_test.py`, `tests\test_tp6_conformite.py`, `ui\Dockerfile`, `requirements-api.txt`, `requirements-ui.txt`, `docs\RAPPORT_TP6.md`, et ajoute les variables du TP6 à votre `.env.example`. N'écrase jamais un fichier modifié sans `--force`. |
| `Copy-Item .env.example .env` | Crée votre configuration locale (jamais versionnée). |
| `pytest -q ...` | 12 tests de l'API, puis 20 tests de conformité. |

**Attendu** : `--check` sans ATTENTION (`P4` en ATTENTION : Docker Desktop n'est pas démarré), `12 passed`, puis **19 failed, 1 passed** (normal : rien n'est encore écrit).

- [ ] **Contrôle T1**

## T2 : rendre le chemin du modèle configurable

Le modèle ne sera pas au même endroit dans le conteneur : le chemin doit venir de l'environnement. Repérez d'abord la ligne à changer :

```powershell
Select-String -Path api\model.py -Pattern "MODEL_PATH|def load_model|^import"
```

Ouvrez `api\model.py` (par exemple `code api\model.py` ou `notepad api\model.py`) et faites **deux modifications** :

1. ajouter en tête `import os` (avant `from pathlib import Path`) ;
2. remplacer la définition de `MODEL_PATH` par :

```python
MODEL_PATH = Path(os.getenv("MODEL_PATH", Path(__file__).parent.parent / "models" / "sentiment.joblib"))
```

Le reste du fichier (`load_model`, `model = load_model()`, `predict`, `SEUIL_ABSTENTION`) ne change pas. Le chemin par défaut est celui que vous utilisiez déjà : rien ne change pour vos tests sur le poste.

Enregistrez en **UTF-8** (barre d'état de VS Code). Puis :

```powershell
pytest -q tests\test_tp6_conformite.py
```

**Attendu** : `pytest -q tests\test_tp6_conformite.py` donne **18 failed, 2 passed** (le test `.gitignore` et le test du chemin du modèle) ; `pytest -q tests\test_api.py` reste à `12 passed`.

- [ ] **Contrôle T2**

## T3 : un premier Dockerfile (v1) et le piège du contexte

```powershell
Test-Path .dockerignore
```

Doit afficher `False` (pas encore de `.dockerignore`). Créez le Dockerfile v1 :

```powershell
Ecrire 'Dockerfile' @'
# Version 1 : naïve. Elle marche, mais chaque défaut est volontaire.
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements-api.txt
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
'@
```

**Quel fichier de dépendances ?** Le kit dépose `requirements-api.txt` : seulement ce que l'API utilise à l'exécution (`fastapi`, `uvicorn`, `pydantic`, `scikit-learn`, `joblib`). Votre `requirements.txt` regroupe les dépendances de tous les TP (MLflow, DVC, outils de test, bibliothèques lourdes) : on ne l'installe pas dans l'image, qui doit rester minimale.

Construisez **sans** `.dockerignore` et repérez la taille du contexte :

```powershell
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain 2>&1 | Select-String "transferring context"
```

| Élément | Rôle |
|---|---|
| `-f Dockerfile` | Fichier de construction |
| `-t sentiment-api:v1` | Nom et étiquette de l'image |
| `.` | Le **contexte** : tout le dossier courant est envoyé à Docker |
| `--progress=plain` | Affiche toutes les lignes (sinon la ligne du contexte disparaît) |
| `2>&1 \| Select-String ...` | Docker écrit sa progression sur la sortie d'erreur ; on la redirige puis on filtre la ligne utile. En PowerShell 5.1 elle peut être préfixée par `docker :`, c'est normal. Si rien ne s'affiche, le build a échoué : relancez la commande **sans** le filtre pour lire l'erreur. |

**Attendu** : une ligne du type `#5 transferring context: 621.60MB` (votre valeur dépend de votre `.venv`). **Notez-la dans le rapport.**

Regardez ce que contient l'image :

```powershell
docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"
```

**Attendu** : `.env` et `.venv` apparaissent. Votre configuration (donc d'éventuels secrets) est dans l'image.

Corrigez avec `.dockerignore` :

```powershell
Ecrire '.dockerignore' @'
# Contrôle de version et environnements locaux
.git
.dvc
.venv
venv
# Caches Python
__pycache__
*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
.coverage
htmlcov
.github
notebooks/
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
'@
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain 2>&1 | Select-String "transferring context"
```

**Attendu** : `transferring context: 51.02kB`.

Sauvegardez cette version et nettoyez l'ancienne image :

```powershell
New-Item -ItemType Directory -Force etapes | Out-Null
Copy-Item Dockerfile etapes\Dockerfile.v1
docker image prune -f
```

- [ ] **Contrôle T3** : deux tailles de contexte relevées, `.env` constaté dans l'image, `.dockerignore` créé (4 tests `dockerignore_exclut` verts).

## T4 : mesurer la version 1

```powershell
docker image ls sentiment-api
docker history sentiment-api:v1
(Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }).TotalSeconds
```

| Commande | Rôle |
|---|---|
| `docker history` | Une ligne par couche, avec sa taille |
| `Measure-Command { ... }` | Chronomètre le bloc. `.TotalSeconds` donne la durée en secondes. |
| `\| Out-Null` | Masque la sortie du build pour ne garder que la durée |

**Attendu** : image d'environ 700 Mo, couche `RUN pip install` d'environ 370 Mo, build relancé sans rien changer en **moins d'une seconde** (tout est en cache).

Modifiez maintenant le code (en gardant une sauvegarde) puis reconstruisez :

```powershell
Copy-Item api\main.py $env:TEMP\main.py.sauvegarde
Add-Content api\main.py "# test du cache"
(Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }).TotalSeconds
Copy-Item $env:TEMP\main.py.sauvegarde api\main.py -Force
```

**Constat attendu** : environ 30 s. Toutes les dépendances sont réinstallées alors que seul un commentaire a changé : `COPY . .` précède `pip install`, donc **toutes les couches suivantes** sont invalidées. La dernière commande restaure `api\main.py`.

Notez dans le rapport : taille v1, temps à froid, temps après modification.

- [ ] **Contrôle T4**

## T5 : version 2 (cache, utilisateur non root, HEALTHCHECK)

```powershell
Ecrire 'Dockerfile' @'
# Version 2 : couches ordonnées pour le cache, utilisateur non root, HEALTHCHECK.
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
'@
(Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . | Out-Null }).TotalSeconds
Copy-Item api\main.py $env:TEMP\main.py.sauvegarde
Add-Content api\main.py "# test du cache"
(Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . | Out-Null }).TotalSeconds
Copy-Item $env:TEMP\main.py.sauvegarde api\main.py -Force
```

| Instruction | Ce qu'elle apporte |
|---|---|
| `ENV PYTHONDONTWRITEBYTECODE=1` | Pas de fichiers `.pyc` à l'exécution |
| `ENV PYTHONUNBUFFERED=1` | Journaux immédiats dans `docker logs` |
| `ENV PIP_NO_CACHE_DIR=1` | Pas de cache de pip dans l'image (environ 70 à 150 Mo économisés) |
| `ENV MODEL_PATH=/models/sentiment.joblib` | Chemin du modèle **dans le conteneur** |
| `RUN useradd --uid 10001 appuser` puis `USER appuser` | Le processus ne tourne plus en root |
| `COPY requirements-api.txt .` puis `RUN pip install` puis `COPY api ./api` | Dépendances **avant** le code : couche en cache tant que `requirements-api.txt` ne change pas |
| `EXPOSE 8000` | Documentation seulement, ne publie rien |
| `HEALTHCHECK` | Docker appelle `/health` toutes les 10 s (Python, car l'image `slim` n'a pas `curl`) |

**Attendu** : premier build 20 à 30 s, second **moins de 2 s** (lignes `CACHED`).

Même test avec `requirements-api.txt` : l'installation doit **être refaite** (environ 20 s).

```powershell
Copy-Item requirements-api.txt $env:TEMP\requirements.sauvegarde
Add-Content requirements-api.txt "# test"
(Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . | Out-Null }).TotalSeconds
Copy-Item $env:TEMP\requirements.sauvegarde requirements-api.txt -Force
Copy-Item Dockerfile etapes\Dockerfile.v2
docker image ls sentiment-api
```

**Taille attendue** : environ **590 Mo**, soit 170 Mo de moins que la v1 (760 Mo avec `.dockerignore`).

- [ ] **Contrôle T5** : mesures v2 relevées (froid, après code, après requirements) ; tests `cache_dependances_avant_code`, `pip_sans_cache`, `utilisateur_non_root`, `healthcheck_present`, `commande_forme_exec` verts.

## T6 : lancer le conteneur à la main

```powershell
docker run -d --name api-tp6 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2
docker ps
curl.exe -s http://localhost:8000/health
$avis = '{"text":"Livraison rapide, produit conforme, très satisfait"}'
Invoke-RestMethod -Uri http://localhost:8000/predict -Method Post -ContentType 'application/json; charset=utf-8' -Body $avis | ConvertTo-Json -Compress
docker logs api-tp6
docker exec api-tp6 id
docker inspect api-tp6 --format "{{.State.Health.Status}}"
```

| Commande | Rôle |
|---|---|
| `docker run -d` | Lance en arrière-plan |
| `--name api-tp6` | Nom pour le retrouver |
| `-p 8000:8000` | Publie le port (hôte : conteneur) |
| `-v "${PWD}/models:/models:ro"` | Monte `models` de l'hôte sur `/models`, en **lecture seule**. `${PWD}` est le dossier courant (forme avec accolades, plus sûre dans une chaîne). |
| `curl.exe -s` | Appel HTTP, `-s` masque la barre de progression |
| `Invoke-RestMethod ... \| ConvertTo-Json -Compress` | Envoie le POST et réaffiche la réponse en JSON compact. `charset=utf-8` évite que les accents du texte soient mal encodés. |
| `docker exec api-tp6 id` | Exécute `id` dans le conteneur |
| `docker inspect ... Health.Status` | `starting`, `healthy` ou `unhealthy` |

**Attendu** :

```
{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}
{"text":"Livraison rapide, produit conforme, très satisfait","label":"POSITIVE","score":0.7770157433705375}
uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
healthy
```

Les logs contiennent `Application startup complete`, puis une ligne `GET /health ... 200 OK` toutes les 10 s (le HEALTHCHECK) et la ligne `POST /predict ... 200 OK`. Si `inspect` répond `starting`, attendez 10 s.

**Panne 1 : modèle absent.**

```powershell
docker stop api-tp6; docker rm api-tp6
docker run --rm --name sans-volume -p 8000:8000 sentiment-api:v2
```

**Attendu** : une trace d'appels qui se termine par `FileNotFoundError: /models/sentiment.joblib non trouvé`. L'API échoue vite et clairement : votre `api\model.py` charge le modèle dès l'import.

**Panne 2 : serveur lié à 127.0.0.1.**

```powershell
docker run -d --rm --name local-only -p 8001:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2 uvicorn api.main:app --host 127.0.0.1 --port 8000
curl.exe -s http://localhost:8001/health
docker stop local-only
```

**Attendu** : l'appel **échoue** (erreur de connexion ou réponse vide). Le conteneur tourne pourtant. Dans un conteneur, `127.0.0.1` désigne le conteneur lui-même. Il faut écouter sur `0.0.0.0`.

- [ ] **Contrôle T6** : `/health` et `/predict` répondent, état `healthy`, utilisateur `appuser`, deux pannes reproduites.

## T7 : construction en deux étapes (v3)

```powershell
Ecrire 'Dockerfile' @'
# Version 3 (finale) : construction en deux étapes.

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
'@
docker build -t sentiment-api:v3 .
docker image ls sentiment-api
```

| Élément | Rôle |
|---|---|
| `FROM ... AS builder` | Première étape, jetable : installe les dépendances dans `/opt/venv` |
| `FROM ... AS runtime` | Deuxième étape, repart d'une image propre |
| `COPY --from=builder /opt/venv /opt/venv` | Ne récupère que l'environnement virtuel |

**Attendu** : environ **607 Mo**. **Ce n'est pas plus petit que la v2 (590 Mo)** : c'est l'objet de la question Q3, mesurez avant de conclure.

Vérifiez que cette image fonctionne comme la v2 :

```powershell
docker run -d --name api-v3 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v3
curl.exe -s http://localhost:8000/health
docker stop api-v3; docker rm api-v3
```

- [ ] **Contrôle T7** : taille v3 relevée, `/health` répond, test `construction_en_deux_etapes` vert.

## T8 : Docker Compose, premier service (api)

```powershell
Ecrire 'docker-compose.yml' @'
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
    # Le HEALTHCHECK est hérité du Dockerfile. Redéfini ici pour que Compose
    # reste lisible et autonome (même commande).
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      start_period: 10s
      retries: 5

networks:
  backend:
'@
docker compose config
docker compose up -d --build --wait api
docker compose ps
curl.exe -s http://localhost:8000/health
docker compose logs api
docker compose down
```

| Clé du fichier | Rôle |
|---|---|
| `name` | Préfixe des conteneurs et du réseau (`sentiment-app-api-1`) |
| `build` / `image` | Comment construire l'image, et son nom |
| `env_file: .env` | Charge `.env` **dans le conteneur** |
| `environment` | Variables fixées ici, prioritaires sur `env_file` |
| `ports: "${API_PORT:-8000}:8000"` | `API_PORT` lu dans `.env`, sinon 8000 |
| `volumes: ./models:/models:ro` | Même montage qu'au T6 |
| `restart: unless-stopped` | Redémarre le conteneur s'il plante |
| `networks: [backend]` | Réseau privé : les services se joignent par leur **nom** |
| `healthcheck` | Même sonde que dans le Dockerfile, visible ici |

| Commande | Rôle |
|---|---|
| `docker compose config` | Valide le fichier et affiche la configuration résolue |
| `up -d --build --wait api` | Construit, démarre en arrière-plan, **attend** l'état `healthy` |
| `down` | Arrête et supprime conteneurs et réseau |

**Attendu** pour `ps` :

```
NAME                  IMAGE               SERVICE   STATUS                    PORTS
sentiment-app-api-1   sentiment-api:tp6   api       Up 11 seconds (healthy)   0.0.0.0:8000->8000/tcp
```

**Piège** : si `models\` n'existe pas, Docker le crée **vide** sans erreur et l'API plante. Contrôlez : `Test-Path models\sentiment.joblib` doit afficher `True`.

- [ ] **Contrôle T8**

## T9 : deuxième service (ui) et dépendances

```powershell
Ecrire 'docker-compose.yml' @'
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

networks:
  backend:
'@
docker compose up -d --build --wait
docker compose ps
Start-Process "http://localhost:8501"
```

`Start-Process` ouvre l'interface dans le navigateur. Saisissez un avis puis cliquez sur « Analyser ».

| Clé | Rôle |
|---|---|
| `API_URL: http://api:8000` | L'interface joint l'API par le **nom du service**. `localhost` désignerait son propre conteneur. |
| `depends_on: ... service_healthy` | `ui` démarre **après** que l'API est `healthy` (sinon : seulement « lancée ») |

**Attendu** : deux lignes `(healthy)` ; dans le navigateur, saisissez « Livraison rapide, produit conforme, très satisfait » puis cliquez sur « Analyser » : l'interface affiche « Avis positif » (*affichage dans le navigateur non vérifié ; l'appel de l'interface vers l'API a été vérifié dans Compose*).

**Expérience (prédisez d'abord ce qui arrivera à `ui`, notez-le dans le rapport).** On arrête d'abord la pile (pour repartir de zéro), puis on casse volontairement le chemin du modèle :

```powershell
docker compose down
$c = Get-Content docker-compose.yml -Raw -Encoding UTF8
Ecrire 'docker-compose.yml' ($c -replace 'MODEL_PATH: /models/sentiment.joblib', 'MODEL_PATH: /models/absent.joblib')
docker compose up -d --wait --wait-timeout 40
docker compose ps -a
docker compose logs api --tail 3
```

**Attendu** :

```
 Container sentiment-app-ui-1 not started: condition "service_healthy" of service "api" not met
dependency failed to start: container sentiment-app-api-1 is unhealthy
SERVICE   STATUS
api       Restarting (3) Less than a second ago
ui        Created
```

L'API plante en boucle et `ui` **n'est jamais démarrée** : c'est le rôle de `service_healthy`. Rétablissez le fichier d'origine (la variable `$c` le contient encore) :

```powershell
Ecrire 'docker-compose.yml' $c
docker compose up -d --wait
```

Si la fenêtre a été fermée entre-temps, recollez le bloc `Ecrire 'docker-compose.yml'` du début de ce contrôle.

- [ ] **Contrôle T9**

## T10 : configuration, variables d'environnement et logs

`.env` a deux rôles : Compose y lit les valeurs de `${API_PORT}` et `${UI_PORT}`, et `env_file` les injecte dans le conteneur de l'API.

```powershell
$e = Get-Content .env -Raw -Encoding UTF8
Ecrire '.env' ($e -replace 'UVICORN_LOG_LEVEL=info', 'UVICORN_LOG_LEVEL=warning')
docker compose up -d --wait
curl.exe -s http://localhost:8000/health
docker compose logs api --since 1m
docker compose exec -T api env | Select-String "MODEL_PATH|UVICORN"
docker compose config
```

| Commande | Rôle |
|---|---|
| `Get-Content .env -Raw` | Lit tout le fichier dans une variable |
| `-replace 'a', 'b'` | Remplace le texte `a` par `b` |
| `exec -T` | Pas de terminal interactif : la sortie peut être filtrée par `Select-String` |

**Attendu** : `Container sentiment-app-api-1 Recreate` (le changement de `.env` est détecté) ; les logs ne contiennent **plus** la ligne `GET /health ... 200 OK` (le niveau `warning` masque les journaux d'accès) ; `env` montre `MODEL_PATH=/models/sentiment.joblib` et `UVICORN_LOG_LEVEL=warning`.

Remettez la valeur d'origine :

```powershell
Ecrire '.env' $e
docker compose up -d --wait
```

`UVICORN_LOG_LEVEL` agit sans code supplémentaire : uvicorn lit toute variable préfixée `UVICORN_` comme une option de sa ligne de commande.

**Secrets.** Une clé d'API, un mot de passe : **jamais** dans le Dockerfile (`ENV`, `ARG`), jamais dans l'image, jamais dans Git. On les fournit à l'exécution (`env_file`, secrets Compose).

- [ ] **Contrôle T10**

## T11 : un service facultatif avec les profils (MLflow)

```powershell
Ecrire 'docker-compose.yml' @'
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
'@
docker compose up -d --wait
docker compose ps
docker compose --profile tracking up -d mlflow
for ($i = 0; $i -lt 30; $i++) { $code = curl.exe -s -o NUL -w "%{http_code}" http://localhost:5000/; if ($code -eq "200") { break }; Start-Sleep -Seconds 2 }
$code
docker compose --profile tracking down
docker volume ls
```

| Élément | Rôle |
|---|---|
| `profiles: ["tracking"]` | Le service n'est démarré qu'avec `--profile tracking` |
| `mlflow-data:/mlflow` | Volume **nommé**, géré par Docker : la base survit à `down` |
| boucle `for` | Interroge MLflow toutes les 2 s (30 essais au plus) jusqu'à obtenir `200` : le serveur met environ 10 à 20 s à démarrer (mesuré sous Linux : 9 essais de 2 s) |
| `curl.exe -s -o NUL -w "%{http_code}"` | Affiche seulement le code HTTP (`NUL` est la « poubelle » de Windows) |
| `$code` | Affiche le dernier code obtenu |

**Attendu** : le premier `ps` ne montre **pas** mlflow ; le code HTTP est `200` ; après `down`, `docker volume ls` liste toujours `sentiment-app_mlflow-data`. Pour l'effacer : `docker compose down -v`.

- [ ] **Contrôle T11**

## T12 : test de réception et tests de conformité

```powershell
python scripts\smoke_test.py
pytest -q tests\test_api.py tests\test_tp6_conformite.py
```

**Attendu** : `Résultat : 9/9 vérifications réussies` (démarrage `up --wait`, `/health`, l'API annonce son modèle, deux `/predict`, texte vide refusé en 422, interface Streamlit, utilisateur non root, aucun `.env` dans l'image, puis `down`), et `32 passed` pour les deux fichiers de tests ci-dessus.

Options : `--keep` (laisse la pile démarrée), `--no-build` (réutilise les images). Collez la sortie complète dans le rapport.

- [ ] **Contrôle T12**

## T13 : versionner proprement

```powershell
git status
git add Dockerfile .dockerignore docker-compose.yml .env.example .gitignore requirements-api.txt requirements-ui.txt api ui scripts tests docs etapes
git status
git commit -m "TP6 : conteneurisation de l'API et deploiement avec Docker Compose"
git tag tp6
git push --follow-tags
```

**À vérifier dans `git status`** : `.env` n'apparaît **nulle part**. S'il est listé, ne l'ajoutez pas : contrôlez `.gitignore`. Les messages `LF will be replaced by CRLF` sont normaux.

- [ ] **Contrôle T13**

## T14 : rapport et rendu

```powershell
code docs\RAPPORT_TP6.md
git add docs
git commit -m "TP6 : rapport"
git push
```

(`code` ouvre VS Code ; sinon `notepad docs\RAPPORT_TP6.md`.) Complétez : mesures, sortie du test de réception, réponses aux cinq questions, difficultés rencontrées, répartition du travail du binôme.

- [ ] **Contrôle T14**

## Dépannage spécifique à Windows

| Symptôme | Cause | Correction |
|---|---|---|
| `l'exécution de scripts est désactivée sur ce système` en activant `.venv` | Stratégie d'exécution PowerShell | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` *(non vérifié)* |
| `Ecrire : Le terme « Ecrire » n'est pas reconnu` | Nouvelle fenêtre : la fonction n'existe plus | Recoller la fonction du paragraphe 1.5 |
| Le terminal attend la suite après un bloc `Ecrire` | `'@` n'est pas seul en début de ligne (espaces, ou collé à la fin du contenu) | Taper `'@` seul sur la dernière ligne, sans espace devant, puis Entrée |
| `failed to read ... .env: ... unexpected character "\xff\xfe..."` | `.env` créé en UTF-16 (`echo ... > .env` en PowerShell 5.1) | Recréer avec `Ecrire '.env' @'...'@` (message **reproduit**) |
| `env file ...\.env not found` | `.env` n'existe pas | `Copy-Item .env.example .env` (message **reproduit**) |
| `failed to connect to the docker API at npipe:////./pipe/...` | Docker Desktop n'est pas démarré | Le lancer, attendre **Engine running** |
| `docker : #5 transferring context ...` | PowerShell 5.1 préfixe les lignes écrites sur la sortie d'erreur | Normal, sans conséquence *(non vérifié)* |
| `curl` renvoie un objet ou réclame des paramètres | `curl` est un alias | `curl.exe` ou `Invoke-RestMethod` |
| `trÃ¨s` au lieu de `très` | PowerShell 5.1 décode mal le JSON sans charset | PowerShell 7 (`pwsh`), ou ignorer : l'API est correcte *(non vérifié)* |
| `address already in use` sur le port 8000 | Port occupé | Voir ci-dessous |
| `WSL 2 requires an update` ou virtualisation désactivée | Prérequis système | `wsl --update` ; activer la virtualisation dans le BIOS *(non vérifié)* |
| `docker: 'compose' is not a docker command` | Ancienne installation | Mettre Docker Desktop à jour |
| `SSL: CERTIFICATE_VERIFY_FAILED` pendant le build | Proxy d'établissement | Demander les paramètres à l'enseignant ; ne pas utiliser `--trusted-host` sans accord |
| Build lent, ou erreurs de fichiers verrouillés | Dépôt dans un dossier OneDrive | Déplacer le dépôt sous `C:\Users\<vous>\` |

**Trouver le processus qui occupe un port** :

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object LocalPort, OwningProcess
Get-Process -Id <OwningProcess>
```

Alternative : `netstat -ano | findstr :8000`. Sinon, changez `API_PORT` dans `.env` (avec `Ecrire`, voir T10).

## Nettoyage en fin de séance

```powershell
docker compose --profile tracking down
docker image prune -f
docker system df
```

`docker system df` affiche l'espace utilisé. Pour tout récupérer : `docker system prune -a` (**supprime toutes les images non utilisées**, y compris celles des autres TP).
