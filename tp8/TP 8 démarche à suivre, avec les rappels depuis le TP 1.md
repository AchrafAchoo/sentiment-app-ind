# TP 8 : démarche à suivre, avec les rappels depuis le TP 1
Dec 23, 2026 · @Larhlimi
Le TP 8 automatise l’entraînement du TP 5 : un pipeline Kubeflow prépare les données, compare quatre modèles, choisit le meilleur et le promeut si son F1 atteint 0,80. Comptez 3 h en binôme : 20 min pour l’environnement, 2 h 15 pour les contrôles T1 à T5, 25 min pour la discussion.

Les fichiers du kit sont placés à la racine du dépôt (`pipeline.py`, `lancer.py`, `data/demo_reviews.csv`). Le Dockerfile du TP8 est `Dockerfile.tp8` afin de conserver le Dockerfile du TP6. Les commandes ci-dessous partent de la racine du dépôt.
## Rappels du TP 1 au TP 7
Le TP 8 reprend directement trois TP : le modèle du TP 1, les essais et le seuil du TP 5, Docker du TP 6. Les autres situent le modèle promu dans l’application.
| TP | Ce que vous avez construit | Commande repère | Ce qui sert au TP 8 |
| --- | --- | --- | --- |
| TP 1 : FastAPI | Un modèle TF-IDF et régression logistique, servi par une API | `python src/train.py` | Le même type de modèle, le découpage stratifié, le F1 macro |
| TP 2 : API protégée | Une route `/v1/predict` avec clé, rôles et erreurs stables | `uvicorn api.main:app --reload` | L’idée de contrat : des entrées et des sorties déclarées |
| TP 3 : Streamlit | Une page web qui appelle l’API | `python -m streamlit run ui/app.py` | La séparation des rôles : une étape, une responsabilité |
| TP 4 : paquet Python | Une roue `.whl` avec le modèle à l’intérieur | `python -m build --wheel` | Les dépendances déclarées et le test hors du dépôt |
| TP 5 : MLflow et DVC | Trois essais comparés, une promotion au seuil 0,80 | `python src/promote.py` puis `dvc repro` | Les trois essais, le seuil, la notion d’étape inchangée |
| TP 6 : Docker | Une image de l’API et une pile Compose | `docker compose up -d --build --wait` | `docker build`, `docker run`, le montage de dossier |
| TP 7 : RAG | Un assistant qui cite ses sources ou s’abstient | `python -m rag.ingest` | L’enchaînement d’étapes et la décision par un seuil |
**Attention aux scores.** Le F1 de 0,879 vient du TP 1, avec d’autres données et un autre découpage. Au TP 8, comparez vos résultats à ceux du TP 5 : 0,8445, 0,8368 et 0,7693.
### Du TP 5 au TP 8 : le même travail, enchaîné
| Au TP 5, à la main | Au TP 8, dans le pipeline |
| --- | --- |
| `src/prepare.py` nettoie et découpe les avis | Composant `preparer` |
| `src/train.py`, lancé avec `ngram_max` à 1, 2 et 3 | Composant `entrainer`, répété par `dsl.ParallelFor` (le kit ajoute aussi 4) |
| Recherche du meilleur run dans MLflow | Composant `choisir` |
| `src/promote.py` applique le seuil et pose l’alias `champion` | Condition `dsl.If`, puis composant `promouvoir` |
| `params.yaml` contient les réglages | Paramètres du pipeline : `source` et `seuil` |
## T0 : préparer l’environnement (20 min, avant la séance)
Tout se lance dans PowerShell, sans droits d’administrateur. L’environnement `.venv` n’est pas nécessaire : Python tourne dans le conteneur.
**1. Démarrer Docker Desktop, puis vérifier le moteur**
```powershell
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
docker info --format "{{.ServerVersion}} {{.OSType}}"
```
Attendu : un numéro de version suivi de `linux`. Le démarrage prend une à deux minutes. Si la commande échoue, attendez et relancez-la.
**2. Installer le kit dans votre dépôt**
```powershell
$depot = "C:\IA-DEV\TP6\sentiment-app"   # à adapter à votre poste
Expand-Archive "$HOME\Downloads\TP8_kit_etudiant.zip" -DestinationPath $depot -Force
cd $depot
dir
```
Attendu : `data\demo_reviews.csv`, `Dockerfile.tp8`, `lancer.py`, `pipeline.py` et `requirements.txt`. L’option `-Force` remplace les fichiers existants : ne relancez pas `Expand-Archive` après avoir modifié `pipeline.py`.
**3. Construire l’image**
```powershell
docker build -f Dockerfile.tp8 -t tp8-kfp .
docker image ls tp8-kfp
```
| Élément | Rôle |
| --- | --- |
| `docker build -f Dockerfile.tp8` | Construit l’image TP8 sans remplacer le Dockerfile du TP6 |
| `-t tp8-kfp` | Donne un nom à l’image |
| `.` | Contexte : la racine du dépôt |
L’image contient Python 3.12, KFP 2.18.3, pandas, scikit-learn et joblib. Elle ne contient pas votre code : vous pourrez modifier `pipeline.py` sans la reconstruire.
- [ ] Contrôle T0 : `docker image ls tp8-kfp` affiche une ligne
## T1 à T5 : dérouler le TP
Restez à la racine du dépôt jusqu’à la fin du T5. Notez vos durées : elles dépendent de votre poste, contrairement aux F1.
### T1 : lancer le pipeline (30 min)
Ouvrez d’abord `pipeline.py` et repérez les cinq `@dsl.component`, puis la fonction `pipeline_sentiment`.
```powershell
notepad pipeline.py
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py
```
| Élément | Rôle |
| --- | --- |
| `docker run` | Crée un conteneur à partir de l’image |
| `--rm` | Supprime le conteneur à la fin |
| `-v "${PWD}:/app"` | Rend la racine du dépôt visible dans le conteneur, en lecture et en écriture |
| `python lancer.py` | Exécute le pipeline au seuil 0,80, sans cache |
Attendu, sans les lignes d’état :
```
train : 217 avis, test : 73 avis
ngram_max = 1 : F1 macro = 0.8445
ngram_max = 2 : F1 macro = 0.8368
ngram_max = 3 : F1 macro = 0.7693
ngram_max = 4 : F1 macro = 0.7564
Meilleur F1 : 0.8445
Modèle promu (F1 = 0.8445)
```
**Lecture.** Les mots seuls (`ngram_max = 1`) donnent le meilleur score. Le modèle promu est le fichier `champion`, dans le sous-dossier `promouvoir` de `local_outputs`. Pour le retrouver :
```powershell
Get-ChildItem local_outputs -Recurse -Filter champion | Select-Object FullName
```
- [ ] Contrôle T1 : les trois scores du TP5 sont retrouvés ; l’essai 4 donne 0,7564
### T2 : compiler et lire le pipeline (25 min)
```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline.py
Select-String -Path pipeline.yaml -Pattern "image:", "condition:"
```
Attendu avec le kit fourni : cinq lignes `image:` et deux lignes `condition:` pour les branches de promotion et de refus. Aucune étape n’est exécutée : Python traduit le code en `pipeline.yaml`, le fichier que l’on enverrait à un cluster.
Cherchez ensuite ces quatre repères dans le fichier :
| Repère dans `pipeline.yaml` | Ce qu’il décrit |
| --- | --- |
| `dependentTasks` | Les étapes à terminer avant celle-ci : ce sont les flèches du graphe |
| `raw: '[1, 2, 3, 4]'` | La liste parcourue par `ParallelFor` |
| `condition:` | La comparaison entre le F1 et le seuil |
| `image:` | L’image Docker prévue pour chaque composant |
- [ ] Contrôle T2 : votre graphe est dessiné à la main, avec les dépendances lues dans le fichier
### T3 : provoquer un refus (15 min)
```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85
```
Attendu : les quatre F1, une fin en `SUCCESS`, un message `Refus : F1 = 0.8445, sous le seuil 0.85` et aucune ligne « Modèle promu ».
**Lecture.** `SUCCESS` signifie que les étapes prévues se sont bien déroulées, pas que le modèle a été promu. Le kit fourni contient déjà `signaler_refus`, qui rend cette décision visible.
- [ ] Contrôle T3 : vous distinguez le succès technique du pipeline de la décision de promotion
### T4 : mesurer le cache (20 min)
Lancez deux fois la même commande :
```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
```
Le kit fourni contient déjà `[1, 2, 3, 4]`. Pour observer l’invalidation du cache, faites d’abord les deux lancements avec `[1, 2, 3]`, puis ajoutez `4` pour le troisième lancement. Remettez ensuite la liste finale `[1, 2, 3, 4]`.
| Lancement | Étapes exécutées | Durée de référence |
| --- | --- | --- |
| Premier | Toutes | 7,8 à 8,3 s |
| Deuxième, rien n’a changé | Aucune | Environ 0,1 s |
| Après ajout de `ngram_max = 4` | Le nouvel essai, puis `choisir` et `promouvoir` | 2,8 s (référence du cours) |
**Lecture.** Au deuxième lancement, les F1 ne s’affichent pas : c’est normal, aucune étape n’est relancée. Le quatrième essai donne 0,7564 et ne change pas le modèle retenu.
- [ ] Contrôle T4 : vos trois durées sont notées
### T5 : rendre le refus explicite (45 min)
Le kit fourni contient déjà le cinquième composant `signaler_refus` et sa branche `dsl.Else()`. Vérifiez les deux cas sans réécrire ces éléments :
```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80
```
Attendu à 0,85 : `Refus : F1 = 0.8445, sous le seuil 0.85`. À 0,80 : `Modèle promu (F1 = 0.8445)`. Quatre essais s’affichent.
**Vérification supplémentaire.** Recompilez comme au T2 : le pipeline conserve cinq lignes `image:` et les branches promotion/refus.
- [ ] Contrôle T5 : le refus et la promotion ne s’affichent jamais ensemble
## Rapport et rendu Git
Les cinq questions de discussion et le barème sur 20 sont dans l’[énoncé du TP 8](https://claude.ai/artifact/Vho3cXKax2bBtuG6xSovCK). Créez `docs/RAPPORT_TP8.md` sur ce modèle :
```markdown
# Rapport du TP 8
Binôme :
## T1 : sortie du pipeline au seuil 0,80
## T2 : graphe dessiné à la main (photo ou schéma)
## T3 : sortie au seuil 0,85, et pourquoi ce silence est gênant
## T4 : durées
| Lancement | Durée | Étapes exécutées |
## T5 : code de signaler_refus, sorties à 0,85 et à 0,80
## Réponses aux questions 1 à 5
```
Puis publiez, depuis la racine du dépôt :
```powershell
git pull --no-rebase
git add Dockerfile.tp8 lancer.py pipeline.py data/demo_reviews.csv requirements.txt docs/RAPPORT_TP8.md
git status
git commit -m "TP8 : pipeline Kubeflow"
git tag tp8
git push origin main tp8
git ls-remote --tags origin tp8
```
Avant le commit, `git status` ne doit montrer ni `local_outputs`, ni `journal.txt`, ni `pipeline.yaml`. La dernière commande doit afficher une ligne terminée par `refs/tags/tp8`.
- [ ] `pipeline.py` contient les essais jusqu’à `ngram_max = 4` et le composant `signaler_refus`
- [ ] Le rapport contient vos propres durées
- [ ] Le schéma du workflow est prêt pour la présentation de 5 minutes
- [ ] L’étiquette `tp8` est visible sur GitHub
## Dépannage
| Symptôme | Cause probable | Action |
| --- | --- | --- |
| `failed to connect to the docker API at npipe` | Docker Desktop est arrêté | Le démarrer, puis relancer `docker info` |
| Docker Desktop reste sur « Starting » | WSL est bloqué | `wsl --shutdown`, quitter Docker Desktop, puis le rouvrir. Cela ferme aussi vos autres sessions WSL |
| `CERTIFICATE_VERIFY_FAILED` pendant la construction | Le réseau de l’établissement inspecte les connexions | Construire l’image sur un autre réseau |
| `can't open file '/app/lancer.py'` | Le volume monté ne correspond pas à la racine du dépôt | Relancer depuis la racine du dépôt |
| `NameError` dans un composant | Un import est resté hors de la fonction | Le placer dans la fonction : chaque composant est isolé |
| F1 différents de ceux annoncés | Les données ne sont pas celles du kit | Reprendre `data/demo_reviews.csv` du kit |
| Votre `print` n’apparaît pas | `lancer.py` filtre l’écran | Ajouter « F1 » au message, ou chercher dans `journal.txt` |
| Le deuxième lancement du T4 refait tout | L’option `--cache` manque | L’ajouter aux deux commandes |
