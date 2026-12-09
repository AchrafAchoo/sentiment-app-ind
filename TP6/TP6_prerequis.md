# TP6 : prérequis à préparer une semaine avant

À faire **avant la séance**. Comptez 45 minutes, la plupart du temps d'attente de téléchargement. Si une étape échoue, prévenez l'enseignant dès maintenant : le jour du TP, il n'y aura pas le temps de dépanner une installation.

## 1. Ce dont vous avez besoin

| Élément | Minimum conseillé |
|---|---|
| Système | Windows 10/11 64 bits, macOS ou Linux |
| Mémoire | 8 Go de RAM (4 Go suffisent pour Docker mais la machine sera lente) |
| Disque | 10 Go libres (les images pèsent plusieurs centaines de Mo, MLflow 1,25 Go) |
| Compte | GitHub (pour le dépôt et, au besoin, Codespaces) |
| Dépôt | `sentiment-app` à l'état de fin de TP5 (interface Streamlit) |

## 2. Installer Docker

**Windows (Docker Desktop avec WSL 2) : *non vérifié par l'auteur*.**

1. Activez la virtualisation dans le BIOS si nécessaire (souvent déjà active).
2. Installez Docker Desktop depuis le site officiel de Docker et laissez l'option **WSL 2** cochée.
3. Redémarrez, lancez Docker Desktop, attendez que l'état passe à **Engine running**.
4. Vérifiez les conditions de licence de Docker Desktop auprès de votre établissement.

**macOS** : Docker Desktop, même procédure.

**Linux** : paquet `docker-ce` et plugin `docker-compose-plugin` (ou le paquet de votre distribution). Ajoutez votre utilisateur au groupe `docker`, puis reconnectez-vous.

**Pas d'installation possible ?** Utilisez GitHub Codespaces (section 5). Google Colab **ne convient pas** : on n'y exécute pas Docker.

## 3. Vérifier l'installation

Dans un terminal (PowerShell sous Windows) :

```powershell
docker --version
docker compose version
docker run --rm hello-world
```

**Sorties attendues** (les numéros de version peuvent différer) :

```
Docker version 29.x.x, build ...
Docker Compose version v5.x.x
...
Hello from Docker!
```

Si `docker compose version` n'est pas reconnue, mettez Docker Desktop à jour : le plugin Compose (commande `docker compose`, avec une espace) est celui du TP. L'ancien `docker-compose` (avec un trait d'union) n'est pas utilisé.

Si vous lisez `failed to connect to the docker API ... check ... the daemon is running`, Docker Desktop n'est pas démarré.

## 4. Pré-télécharger les images

```powershell
docker pull python:3.12-slim
docker pull ghcr.io/mlflow/mlflow:v3.4.0
```

| Image | Taille | Usage |
|---|---|---|
| `python:3.12-slim` | environ 180 Mo | Base de l'API et de l'interface. |
| `ghcr.io/mlflow/mlflow:v3.4.0` | environ 1,25 Go | Service MLflow facultatif (étape T11). |

La seconde est facultative si votre connexion est lente : l'étape T11 est la seule à en avoir besoin.

## 5. Variante GitHub Codespaces : *non vérifié*

1. Ouvrez votre dépôt sur GitHub, **Code > Codespaces > Create codespace on main**.
2. Dans le terminal du Codespace, lancez `docker --version` et `docker compose version`.
3. Docker est normalement disponible dans l'environnement par défaut. Si ce n'est pas le cas, prévenez l'enseignant.

Dans un Codespace, les ports publiés s'ouvrent depuis l'onglet **Ports**, pas via `localhost` dans votre navigateur local.

## 6. Vérifier votre dépôt

Dans le dossier `sentiment-app`, environnement virtuel activé :

```powershell
pytest -q tests\test_api.py
dir models\sentiment.joblib
```

Attendu : `12 passed`, et le fichier `sentiment.joblib` existe. S'il manque : `python src/make_demo.py` puis `python src/train.py`.

Vérifiez aussi que votre `.gitignore` contient bien la ligne `.env` ou que vous êtes prêt à l'ajouter (le kit du TP6 s'en charge).

## 7. Lecture avant la séance

Parcourez les diapositives du lot 1 : pourquoi conteneuriser, image et couches, premier Dockerfile. Vous n'avez pas à tout retenir : les contrôles du TP vous feront manipuler chaque notion.

## 8. Liste de contrôle

- [ ] `docker --version` et `docker compose version` répondent
- [ ] `docker run --rm hello-world` affiche le message de bienvenue
- [ ] `docker pull python:3.12-slim` terminé
- [ ] `pytest -q tests\test_api.py` : 12 passed
- [ ] `models\sentiment.joblib` présent
- [ ] Compte GitHub accessible, dépôt cloné
