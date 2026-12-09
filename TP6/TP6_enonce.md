# TP6 : conteneuriser l'API et la déployer avec Docker Compose

Module « Développement et déploiement d'applications intelligentes » · Élèves ingénieurs · Durée indicative : **3 h** · Travail en binôme

## 1. Contexte

Votre API de sentiment (FastAPI, modèle TF-IDF et régression logistique, interface Streamlit) fonctionne sur votre poste. Elle ne fonctionnera pas forcément sur celui d'un collègue, ni sur un serveur : version de Python différente, dépendance manquante, chemin de fichier propre à votre machine. C'est le problème du « ça marche chez moi ».

Dans ce TP, vous empaquetez l'API dans une **image Docker** reproductible, vous la lancez dans un **conteneur**, puis vous décrivez la pile complète (API + interface Streamlit, avec MLflow en option) dans un fichier **Docker Compose** que n'importe qui démarre avec une seule commande.

Le fil rouge est le dépôt `sentiment-app` tel qu'il est à la fin du TP5 (interface Streamlit). Vous ne réécrivez pas l'API : vous la rendez **déployable**.

## 2. Objectifs mesurables

À la fin du TP, vous savez, et le prouvez par un test ou une mesure :

| # | Objectif | Preuve |
|---|---|---|
| O1 | Écrire un Dockerfile qui construit l'image de l'API et la démarre. | `GET /health` répond 200 depuis votre poste. |
| O2 | Ordonner les couches pour exploiter le cache. | Après modification d'un fichier de `api/`, le rebuild dure **moins de 5 s** et l'installation des dépendances est marquée `CACHED`. |
| O3 | Produire une image sûre et propre. | `docker exec` montre un utilisateur **non root** ; `.env` et `.venv` **absents** de l'image ; état `healthy`. |
| O4 | Externaliser la configuration. | `MODEL_PATH`, les ports et le niveau de log se règlent **sans modifier ni reconstruire l'image**. |
| O5 | Orchestrer plusieurs services avec Compose. | `docker compose up --wait` : `api` et `ui` sont `healthy`, `ui` démarre **après** `api`. |
| O6 | Valider de façon automatique. | `python scripts/smoke_test.py` : **9/9** ; `pytest -q tests/test_api.py tests/test_tp6_conformite.py` : **32 passed** (12 tests d'API + 20 tests de conformité), et aucun test qui passait avant le TP6 ne se met à échouer. |

## 3. Prérequis

- TP5 terminé : le dépôt `sentiment-app` passe ses tests d'API (`pytest -q tests/test_api.py`), l'interface Streamlit fonctionne, et le modèle existe dans `models/sentiment.joblib` (`python src/make_demo.py` puis `python src/train.py` si besoin).
- Docker installé et démarré (voir `TP6_prerequis.md`), ou un Codespace GitHub.
- Lecture préalable des diapositives du lot 1 (images, couches, Dockerfile).

## 4. Déroulement suggéré

| Temps | Étapes |
|---|---|
| 0 h 00 à 0 h 20 | T1, T2 : kit, état de départ, `MODEL_PATH` |
| 0 h 20 à 1 h 05 | T3 à T5 : Dockerfile v1, contexte, cache, version 2 |
| 1 h 05 à 1 h 25 | T6, T7 : conteneur manuel, deux étapes |
| 1 h 25 à 2 h 25 | T8 à T11 : Compose, `ui`, configuration, profil MLflow |
| 2 h 25 à 2 h 50 | T12, T13 : test de réception, versionnement |
| 2 h 50 à 3 h 00 | T14 : rapport |

Le premier téléchargement d'images (Python, MLflow) peut prendre plusieurs minutes sur un réseau d'établissement : lancez les `docker pull` du fichier de prérequis **avant** la séance.

## 5. Ce qu'il faut rendre

Dans le dépôt, poussé avec le tag `tp6` :

1. `Dockerfile` (version finale en deux étapes) et `.dockerignore`.
2. `docker-compose.yml` (services `api`, `ui`, `mlflow` avec profil `tracking`).
3. `api/model.py` modifié (chemin du modèle lu dans l'environnement) et `requirements-api.txt`, `requirements-ui.txt` (dépendances réduites aux seuls besoins de l'exécution).
4. `.env.example` et `.gitignore` (qui contient `.env`).
5. `docs/RAPPORT_TP6.md` complété : mesures, sortie du test de réception, réponses aux questions, difficultés.
6. `etapes/Dockerfile.v1` et `etapes/Dockerfile.v2` (vos versions intermédiaires).

**Ne rendez jamais** votre fichier `.env`, ni `models/*.joblib`.

## 6. Barème (20 points)

| Partie | Points |
|---|---|
| T1 à T2 : kit appliqué, `MODEL_PATH` configurable | 2 |
| T3 à T4 : `.dockerignore`, Dockerfile v1, mesures du contexte et du cache | 2 |
| T5 à T6 : Dockerfile v2 (cache, non root, HEALTHCHECK), conteneur lancé à la main | 3 |
| T7 : construction en deux étapes, mesure de taille | 1 |
| T8 à T11 : Compose (`api`, `ui`, configuration, profil `tracking`) | 4 |
| T12 : test de réception 9/9 et tests de conformité verts | 3 |
| Rapport : mesures cohérentes, difficultés documentées | 1 |
| Questions de compréhension Q1 à Q5 (0,8 point chacune) | 4 |
| **Total** | **20** |

Une **extension** réussie (section 8) rapporte jusqu'à 1 point de bonus, sans dépasser 20.

## 7. Questions de compréhension

Répondez dans le rapport, en vous appuyant sur **vos mesures** (quelques lignes par question).

**Q1. Cache.** Dans la version 1, modifier un commentaire dans `api/main.py` relance l'installation des dépendances. Dans la version 2, non. Expliquez le mécanisme précis qui produit cette différence, puis dites ce qui se passe si vous modifiez `requirements-api.txt` dans la version 2.

**Q2. Réseau.** (a) Pourquoi l'API doit-elle écouter sur `0.0.0.0` dans le conteneur alors qu'on la lance avec `127.0.0.1` sur son poste ? (b) Dans le service `ui`, pourquoi `API_URL` vaut-il `http://api:8000` et non `http://localhost:8000` ?

**Q3. Multi-étapes.** Votre image v3 est-elle plus petite que la v2 ? Justifiez avec vos chiffres. Qu'est-ce qui occupe l'essentiel de l'image ? Dans quel cas précis une construction en deux étapes réduit-elle fortement la taille ?

**Q4. Modèle.** Ici le modèle est monté en volume au lieu d'être copié dans l'image. Donnez deux avantages et deux inconvénients de ce choix. Dans quelle situation de production préféreriez-vous l'embarquer dans l'image ?

**Q5. Hygiène et secrets.** Citez deux risques concrets du build v1 sans `.dockerignore` (appuyez-vous sur ce que vous avez observé en T3). Si l'API devait appeler un service externe avec une clé secrète, comment la fourniriez-vous sans l'écrire dans l'image ni dans Git ?

## 8. Extension facultative (bonus)

**Image autonome.** Produisez `sentiment-api:autonome`, une image qui **embarque** le modèle et démarre sans aucun volume.

Contraintes :

- partez de l'image `sentiment-api:tp6` avec un second Dockerfile (`Dockerfile.autonome`) ;
- le fichier du modèle doit appartenir à l'utilisateur `appuser` ;
- prouvez que `docker run -p 8002:8000 sentiment-api:autonome` répond sur `/health` **sans** `-v` ;
- expliquez dans le rapport pourquoi votre première tentative échoue (indice : relisez votre `.dockerignore`) et comment vous l'avez résolue **sans** supprimer `models/` de ce fichier.

## 9. Règles de fonctionnement

- Travail en binôme ; chaque membre pousse au moins un commit.
- Les mesures du rapport doivent être **les vôtres** : les ordres de grandeur du document de marche à suivre servent à vérifier que vous êtes dans le bon sens, pas à être recopiés.
- Une panne rencontrée et documentée (message exact, cause, correction) vaut mieux qu'un rapport sans aucune difficulté.
