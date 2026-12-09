#!/usr/bin/env python3
"""Kit étudiant du TP6 : conteneuriser l'API et la déployer avec Docker Compose.

Se pose sur le dépôt sentiment-app (état attendu : fin du TP5, interface Streamlit). Il ajoute les outils
de vérification ; il n'écrit PAS le Dockerfile, le .dockerignore ni le docker-compose.yml :
c'est le travail du TP.

Usage (depuis la racine du dépôt) :
    python appliquer_tp6.py --check     # vérifie seulement les prérequis (P1 à P5)
    python appliquer_tp6.py             # vérifie puis dépose les fichiers du kit
    python appliquer_tp6.py --force     # remplace un fichier modifié (copie .bak conservée)
    python appliquer_tp6.py --repo CHEMIN

Le script est idempotent : le relancer ne change rien si tout est déjà en place.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SMOKE_TEST = r'''#!/usr/bin/env python3
"""Test de réception du TP6 : démarre la pile Docker Compose et vérifie le service.

Usage (depuis la racine du dépôt) :
    python scripts/smoke_test.py            # up, vérifications, down
    python scripts/smoke_test.py --keep     # laisse la pile démarrée à la fin
    python scripts/smoke_test.py --no-build # réutilise les images existantes

Code de sortie : 0 si toutes les vérifications passent, 1 sinon.
N'utilise que la bibliothèque standard : fonctionne sous Windows, Linux et macOS.
"""
import argparse
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
RESULTATS = []

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def lire_env() -> dict:
    """Lit .env (ou .env.example) sans dépendance externe."""
    fichier = RACINE / ".env"
    if not fichier.exists():
        fichier = RACINE / ".env.example"
    valeurs = {}
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, _, val = ligne.partition("=")
                valeurs[cle.strip()] = val.strip()
    return valeurs


def docker(*args, capture=True):
    return subprocess.run(
        ["docker", *args], cwd=RACINE, text=True, encoding="utf-8",
        capture_output=capture, check=False,
    )


def http(methode, url, charge=None, delai=5):
    donnees = json.dumps(charge).encode() if charge is not None else None
    req = urllib.request.Request(
        url, data=donnees, method=methode, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=delai) as rep:
            return rep.status, rep.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # réseau, délai dépassé, connexion refusée
        return 0, str(e)


def verifier(nom, condition, detail=""):
    RESULTATS.append(bool(condition))
    etat = "OK    " if condition else "ECHEC "
    print(f"  [{etat}] {nom}" + (f" ({detail})" if detail else ""))
    return bool(condition)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--keep", action="store_true", help="ne pas arrêter la pile à la fin")
    ap.add_argument("--no-build", action="store_true", help="ne pas reconstruire les images")
    ap.add_argument("--timeout", type=int, default=180, help="attente maximale de l'état healthy (s)")
    args = ap.parse_args()

    print("== Test de réception TP6 ==")
    if shutil.which("docker") is None:
        print("Docker est introuvable dans le PATH. Lancez Docker Desktop puis rouvrez le terminal.")
        return 1
    if docker("info").returncode != 0:
        print("Le démon Docker ne répond pas. Démarrez Docker Desktop et attendez qu'il soit prêt.")
        return 1

    if not (RACINE / ".env").exists() and (RACINE / ".env.example").exists():
        shutil.copy(RACINE / ".env.example", RACINE / ".env")
        print("Fichier .env absent : créé à partir de .env.example")

    env = lire_env()
    api = f"http://localhost:{env.get('API_PORT', '8000')}"
    ui = f"http://localhost:{env.get('UI_PORT', '8501')}"

    cmd = ["compose", "up", "-d", "--wait", "--wait-timeout", str(args.timeout)]
    if not args.no_build:
        cmd.append("--build")
    print("1) Démarrage : docker " + " ".join(cmd))
    demarrage = docker(*cmd)
    verifier("docker compose up --wait (services healthy)", demarrage.returncode == 0)
    if demarrage.returncode != 0:
        print(demarrage.stderr[-1500:])

    print("2) API")
    code, corps = http("GET", f"{api}/health")
    sante = {}
    try:
        sante = json.loads(corps)
    except ValueError:
        pass
    verifier("GET /health répond 200", code == 200, f"code {code}")
    verifier("l'API annonce son modèle", str(sante.get("status", "")).lower() == "ok" and bool(sante.get("model")), corps[:80])

    code, corps = http("POST", f"{api}/predict", {"text": "Livraison rapide, produit conforme, très satisfait"})
    verifier("POST /predict avis positif (pas NEGATIVE)", code == 200 and '"label":"NEGATIVE"' not in corps.replace(" ", "") and ('"label":"POSITIVE"' in corps.replace(" ", "") or '"label":"INDETERMINE"' in corps.replace(" ", "")), corps[:80])
    code, corps = http("POST", f"{api}/predict", {"text": "Produit cassé et service injoignable, à fuir"})
    verifier("POST /predict avis négatif (pas POSITIVE)", code == 200 and '"label":"POSITIVE"' not in corps.replace(" ", "") and ('"label":"NEGATIVE"' in corps.replace(" ", "") or '"label":"INDETERMINE"' in corps.replace(" ", "")), corps[:80])
    code, _ = http("POST", f"{api}/predict", {"text": ""})
    verifier("POST /predict texte vide refusé (422)", code == 422, f"code {code}")

    print("3) Interface")
    code, _ = http("GET", f"{ui}/_stcore/health")
    verifier("Streamlit répond (/_stcore/health)", code == 200, f"code {code}")

    print("4) Hygiène de l'image")
    uid = docker("compose", "exec", "-T", "api", "id", "-u")
    verifier("l'API ne tourne pas en root", uid.returncode == 0 and uid.stdout.strip() not in ("", "0"),
             f"uid {uid.stdout.strip()}")
    contenu = docker("compose", "exec", "-T", "api", "ls", "-a", "/app")
    verifier("aucun .env dans l'image", contenu.returncode == 0 and ".env" not in contenu.stdout.split())

    reussi = all(RESULTATS)
    if not reussi:
        print("\nDerniers journaux :")
        print(docker("compose", "logs", "--tail", "40").stdout)
    if args.keep:
        print("\nPile laissée démarrée (--keep). Arrêt : docker compose down")
    else:
        print("\n5) Arrêt : docker compose down")
        docker("compose", "down")

    print(f"\nRésultat : {sum(RESULTATS)}/{len(RESULTATS)} vérifications réussies")
    return 0 if reussi else 1


if __name__ == "__main__":
    sys.exit(main())
'''

TEST_CONFORMITE = r'''"""Tests de conformité du TP6 (fournis par le kit).

Ils vérifient la forme des fichiers Docker sans exiger que le démon Docker tourne.
Seuls les tests Compose appellent « docker compose config » (le client Docker suffit).
Chaque message d'échec dit quoi corriger.
"""
import importlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
DOCKERFILE = RACINE / "Dockerfile"


# ---------------------------------------------------------------- utilitaires
def instructions_dockerfile():
    """Retourne [(INSTRUCTION, arguments)] en joignant les lignes continuées par « \\ »."""
    if not DOCKERFILE.exists():
        pytest.fail("Dockerfile introuvable à la racine du dépôt (étape T3).")
    brut = DOCKERFILE.read_text(encoding="utf-8").replace("\r\n", "\n")
    lignes, courant = [], ""
    for ligne in brut.split("\n"):
        if not courant and ligne.strip().startswith("#"):
            continue
        if ligne.rstrip().endswith("\\"):
            courant += ligne.rstrip()[:-1] + " "
            continue
        courant += ligne
        if courant.strip():
            lignes.append(courant.strip())
        courant = ""
    resultat = []
    for l in lignes:
        mot, _, reste = l.partition(" ")
        resultat.append((mot.upper(), reste.strip()))
    return resultat


def compose_config():
    if shutil.which("docker") is None:
        pytest.skip("client docker absent : test Compose ignoré")
    if not (RACINE / ".env").exists():
        pytest.skip("fichier .env absent : copiez .env.example vers .env")
    if not (RACINE / "docker-compose.yml").exists():
        pytest.fail("docker-compose.yml introuvable (étape T8).")
    r = subprocess.run(
        ["docker", "compose", "--profile", "*", "config", "--format", "json"],
        cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 0, f"docker compose config échoue :\n{r.stderr}"
    return json.loads(r.stdout)


# ------------------------------------------------------- T2 : configuration de l'API
def test_chemin_du_modele_lu_dans_l_environnement(monkeypatch, tmp_path):
    source = RACINE / "models" / "sentiment.joblib"
    if not source.exists():
        pytest.skip("models/sentiment.joblib absent : python src/train.py")
    copie = tmp_path / "autre.joblib"
    shutil.copy(source, copie)
    import api.model as m

    try:
        monkeypatch.setenv("MODEL_PATH", str(copie))
        importlib.reload(m)
        assert m.MODEL_PATH == copie, (
            "api/model.py doit lire MODEL_PATH dans l'environnement : "
            "os.getenv('MODEL_PATH', <chemin local par défaut>)"
        )
    finally:
        monkeypatch.undo()
        importlib.reload(m)


# ------------------------------------------------------------ T3 : .dockerignore
@pytest.mark.parametrize("motif", [".git", ".venv", ".env", "__pycache__"])
def test_dockerignore_exclut(motif):
    fichier = RACINE / ".dockerignore"
    assert fichier.exists(), ".dockerignore manquant (étape T3)"
    lignes = {l.strip().rstrip("/") for l in fichier.read_text(encoding="utf-8").splitlines()}
    assert motif in lignes, f".dockerignore doit exclure « {motif} »"


def test_env_est_ignore_par_git():
    gi = (RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in [l.strip() for l in gi], "ajoutez « .env » à .gitignore : jamais de secrets dans Git"


# --------------------------------------------------------------- T3-T7 : Dockerfile
def test_images_de_base_epinglees_et_legeres():
    ins = instructions_dockerfile()
    bases = [a.split()[0] for m, a in ins if m == "FROM" and not a.split()[0].startswith("--")]
    assert bases, "aucune instruction FROM"
    for b in bases:
        assert ":" in b and not b.endswith(":latest"), f"épinglez la version de l'image : {b}"
        assert "slim" in b or "alpine" in b, f"préférez une variante légère (-slim) : {b}"


def test_pas_de_secret_dans_le_dockerfile():
    for m, a in instructions_dockerfile():
        if m in ("ENV", "ARG"):
            assert not re.search(r"(PASSWORD|SECRET|TOKEN|API_KEY)", a, re.I), (
                f"secret probable dans {m} {a} : passez-le à l'exécution (env_file, secrets)"
            )


def test_cache_dependances_avant_code():
    ins = instructions_dockerfile()
    idx_req = idx_pip = idx_code = None
    for i, (m, a) in enumerate(ins):
        if m == "COPY" and "--from" not in a:
            if "requirements" in a and idx_req is None:
                idx_req = i
            elif "requirements" not in a and idx_code is None:
                idx_code = i
        if m == "RUN" and "pip install" in a and idx_pip is None:
            idx_pip = i
    assert idx_req is not None, "copiez le fichier de dépendances seul avant le code (COPY requirements-api.txt .)"
    assert idx_pip is not None, "aucune instruction RUN pip install"
    assert idx_code is not None, "aucune instruction COPY du code (COPY api ./api)"
    assert idx_req < idx_pip < idx_code, (
        "ordre attendu : COPY requirements-api.txt, puis RUN pip install, puis COPY du code "
        "(sinon chaque modification du code réinstalle toutes les dépendances)"
    )


def test_pip_sans_cache():
    ins = instructions_dockerfile()
    texte = " ".join(f"{m} {a}" for m, a in ins)
    assert "--no-cache-dir" in texte or "PIP_NO_CACHE_DIR" in texte, (
        "évitez de garder le cache de pip dans l'image : ENV PIP_NO_CACHE_DIR=1"
    )


def test_utilisateur_non_root():
    users = [a.split(":")[0].strip() for m, a in instructions_dockerfile() if m == "USER"]
    assert users, "ajoutez une instruction USER (créez un utilisateur avec useradd)"
    assert users[-1] not in ("root", "0"), "l'utilisateur final ne doit pas être root"


def test_healthcheck_present():
    assert any(m == "HEALTHCHECK" for m, _ in instructions_dockerfile()), (
        "ajoutez un HEALTHCHECK qui interroge /health"
    )


def test_commande_forme_exec_et_hote_0000():
    cmds = [a for m, a in instructions_dockerfile() if m == "CMD"]
    assert cmds, "ajoutez une instruction CMD"
    cmd = cmds[-1]
    assert cmd.startswith("["), "utilisez la forme exec : CMD [\"uvicorn\", ...] (signaux transmis)"
    assert "uvicorn" in cmd and "api.main:app" in cmd
    assert "0.0.0.0" in cmd, (
        "uvicorn doit écouter sur 0.0.0.0 dans le conteneur ; 127.0.0.1 le rend injoignable depuis l'hôte"
    )


def test_construction_en_deux_etapes():
    ins = instructions_dockerfile()
    assert sum(1 for m, _ in ins if m == "FROM") >= 2, "étape T7 : deux instructions FROM (builder, runtime)"
    assert any(m == "COPY" and "--from=" in a for m, a in ins), "utilisez COPY --from=builder"


# ---------------------------------------------------------------- T8-T11 : Compose
def test_compose_services_api_et_ui():
    cfg = compose_config()
    assert {"api", "ui"} <= set(cfg["services"]), "services attendus : api et ui"


def test_compose_api_modele_en_volume_lecture_seule():
    api = compose_config()["services"]["api"]
    vols = [v for v in api.get("volumes", []) if v.get("target") == "/models"]
    assert vols, "montez ./models sur /models dans le service api"
    assert vols[0].get("read_only") is True, "montage en lecture seule : ./models:/models:ro"


def test_compose_api_port_et_configuration():
    api = compose_config()["services"]["api"]
    assert any(p.get("target") == 8000 for p in api.get("ports", [])), "publiez le port 8000 de l'API"
    env = api.get("environment", {})
    assert env.get("MODEL_PATH") == "/models/sentiment.joblib", "MODEL_PATH=/models/sentiment.joblib dans environment"
    assert "UVICORN_LOG_LEVEL" in env or "env_file" in api, "chargez .env avec env_file"


def test_compose_ui_attend_l_api_en_bonne_sante():
    ui = compose_config()["services"]["ui"]
    dep = ui.get("depends_on", {}).get("api", {})
    assert dep.get("condition") == "service_healthy", (
        "ui doit dépendre de api avec condition: service_healthy"
    )
    assert ui.get("environment", {}).get("API_URL") == "http://api:8000", (
        "dans Compose, l'API s'atteint par le NOM du service (http://api:8000), pas par localhost"
    )


def test_compose_api_a_un_controle_de_sante():
    cfg = compose_config()
    api = cfg["services"]["api"]
    dans_compose = "healthcheck" in api
    dans_dockerfile = any(m == "HEALTHCHECK" for m, _ in instructions_dockerfile())
    assert dans_compose or dans_dockerfile, "aucun healthcheck : depends_on service_healthy ne fonctionnera pas"


def test_compose_mlflow_est_facultatif():
    cfg = compose_config()
    ml = cfg["services"].get("mlflow")
    assert ml is not None, "étape T11 : ajoutez le service mlflow"
    assert "tracking" in ml.get("profiles", []), "mlflow doit appartenir au profil « tracking »"
'''

UI_DOCKERFILE = r'''# Image de l'interface Streamlit (fournie par le kit du TP6).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    API_URL=http://api:8000

RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

COPY requirements-ui.txt .
RUN pip install -r requirements-ui.txt

COPY ui ./ui

USER appuser
EXPOSE 8501

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2)"]

CMD ["streamlit", "run", "ui/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
'''

RAPPORT = r'''# Rapport de TP6 : conteneuriser l'API et la déployer avec Docker Compose

Binôme : ............................................   Date : ....................

Remplissez ce fichier au fil du TP (contrôles T3 à T12). Les valeurs servent à répondre aux questions de la fin.

## 1. Mesures

| Mesure | Valeur | Contrôle |
|---|---|---|
| Contexte envoyé à Docker, build v1 sans .dockerignore | | T3 |
| Contexte envoyé à Docker, build v1 avec .dockerignore | | T3 |
| Fichier .env visible dans l'image v1 construite sans .dockerignore (oui/non) | | T3 |
| Taille de l'image v1 | | T4 |
| Temps de build v1 à froid (s) | | T4 |
| Temps de build v1 après modification de api/main.py (s) | | T4 |
| Taille de l'image v2 | | T5 |
| Temps de build v2 à froid (s) | | T5 |
| Temps de build v2 après modification de api/main.py (s) | | T5 |
| Temps de build v2 après modification de requirements-api.txt (s) | | T5 |
| Taille de l'image v3 (multi-étapes) | | T7 |

## 2. Test de réception

Collez ici la sortie complète de `python scripts/smoke_test.py` (contrôle T12).

```
```

## 3. Réponses aux questions

1.
2.
3.
4.
5.

## 4. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
|---|---|---|
| | | |

## 5. Extension (facultative)

Décrivez ce que vous avez fait et comment vous l'avez vérifié.

## 6. Répartition du travail

| Membre | Contributions |
|---|---|
| | |
| | |
'''

REQ_UI = r'''# Dépendances d'exécution de l'interface Streamlit (TP6).
streamlit==1.39.*
httpx==0.27.*
pandas==2.2.*
'''

REQ_API = r'''# Dépendances d'exécution de l'API : seulement ce que l'image doit contenir (TP6).
fastapi==0.115.*
uvicorn[standard]==0.30.*
pydantic==2.9.*
scikit-learn==1.5.*
joblib==1.4.*
'''

ENV_TP6 = r'''
# TP6 : ports publiés et niveau de journalisation, lus par docker-compose.yml
API_PORT=8000
UI_PORT=8501
UVICORN_LOG_LEVEL=info
MLFLOW_PORT=5000
'''

FICHIERS_KIT = {
    "scripts/smoke_test.py": SMOKE_TEST,
    "tests/test_tp6_conformite.py": TEST_CONFORMITE,
    "ui/Dockerfile": UI_DOCKERFILE,
    "docs/RAPPORT_TP6.md": RAPPORT,
    "requirements-api.txt": REQ_API,
    "requirements-ui.txt": REQ_UI,
}
FICHIERS_SI_ABSENTS = {}


def sortie(code, ok, message):
    etat = "OK    " if ok else "ECHEC "
    print(f"  [{etat}] {code}  {message}")
    return ok


def avertir(code, message):
    print(f"  [ATTENTION] {code}  {message}")


def executer(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None


def verifier_prerequis(repo: Path) -> bool:
    print("== Prérequis du TP6 ==")
    fatal = True

    fatal &= sortie("P1", sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (3.10 ou plus requis)")
    for chemin in ("api/main.py", "api/model.py", "ui/app.py", "ui/client.py", "requirements.txt"):
        fatal &= sortie("P2", (repo / chemin).exists(), f"{chemin} présent")

    if (repo / "models" / "sentiment.joblib").exists():
        sortie("P3", True, "models/sentiment.joblib présent")
    else:
        avertir("P3", "models/sentiment.joblib absent : lancez « python src/make_demo.py » puis « python src/train.py »")

    docker = shutil.which("docker")
    if docker is None:
        avertir("P4", "Docker introuvable : installez Docker Desktop (WSL 2) ou utilisez GitHub Codespaces")
    else:
        v = executer("docker", "--version")
        sortie("P4", bool(v and v.returncode == 0), (v.stdout.strip() if v else "docker --version a échoué"))
        c = executer("docker", "compose", "version")
        if c is None or c.returncode != 0:
            avertir("P4", "« docker compose » indisponible : mettez Docker Desktop à jour")
        else:
            sortie("P4", True, c.stdout.strip())
        i = executer("docker", "info")
        if i is None or i.returncode != 0:
            avertir("P4", "le démon Docker ne répond pas : démarrez Docker Desktop et attendez qu'il soit prêt")
        else:
            sortie("P4", True, "démon Docker joignable")

    gitignore = repo / ".gitignore"
    contenu = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    if ".env" in [l.strip() for l in contenu]:
        sortie("P5", True, ".env déjà ignoré par Git")
    else:
        avertir("P5", ".env n'est pas dans .gitignore : le kit va l'ajouter")
    return bool(fatal)


def deposer(repo: Path, chemin: str, contenu: str, force: bool) -> str:
    cible = repo / chemin
    cible.parent.mkdir(parents=True, exist_ok=True)
    if cible.exists():
        existant = cible.read_text(encoding="utf-8").replace("\r\n", "\n")
        if existant == contenu:
            return "déjà à jour"
        if not force:
            return "présent et différent : conservé (utilisez --force pour remplacer)"
        shutil.copy(cible, cible.with_name(cible.name + ".bak"))
        cible.write_text(contenu, encoding="utf-8", newline="\n")
        return "remplacé (copie .bak conservée)"
    cible.write_text(contenu, encoding="utf-8", newline="\n")
    return "créé"


def completer_gitignore(repo: Path) -> str:
    gi = repo / ".gitignore"
    lignes = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    if ".env" in [l.strip() for l in lignes]:
        return "déjà à jour"
    with gi.open("a", encoding="utf-8", newline="\n") as f:
        if lignes and lignes[-1] != "":
            f.write("\n")
        f.write("# Secrets et configuration locale (TP6)\n.env\n")
    return "ligne .env ajoutée"


def completer_env_example(repo: Path) -> str:
    """Ajoute les variables du TP6 à .env.example sans toucher à vos lignes existantes."""
    f = repo / ".env.example"
    texte = f.read_text(encoding="utf-8") if f.exists() else ""
    if "API_PORT" in texte:
        return "déjà à jour"
    with f.open("a", encoding="utf-8", newline="\n") as h:
        if texte and not texte.endswith("\n"):
            h.write("\n")
        h.write(ENV_TP6.lstrip("\n") if not texte else ENV_TP6)
    return "variables TP6 ajoutées"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="racine du dépôt sentiment-app (défaut : dossier courant)")
    ap.add_argument("--check", action="store_true", help="vérifier les prérequis sans rien écrire")
    ap.add_argument("--force", action="store_true", help="remplacer les fichiers modifiés (avec .bak)")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()

    if not verifier_prerequis(repo):
        print("\nPrérequis manquants : vous n'êtes pas à la racine du dépôt sentiment-app, "
              "ou les TP précédents ne sont pas terminés.")
        return 1
    if args.check:
        print("\nVérification terminée. Aucun fichier écrit.")
        return 0

    print("\n== Dépôt des fichiers du kit ==")
    for chemin, contenu in FICHIERS_KIT.items():
        print(f"  {chemin:34s} {deposer(repo, chemin, contenu, args.force)}")
    for chemin, contenu in FICHIERS_SI_ABSENTS.items():
        if (repo / chemin).exists():
            print(f"  {chemin:34s} existe déjà : conservé")
        else:
            print(f"  {chemin:34s} {deposer(repo, chemin, contenu, False)}")
    print(f"  {'.gitignore':34s} {completer_gitignore(repo)}")
    print(f"  {'.env.example':34s} {completer_env_example(repo)}")

    print("\nÉtape suivante : suivez la marche à suivre à partir de T2.")
    print("Les tests de conformité échouent tant que vous n'avez pas écrit vos fichiers Docker :")
    print("    pytest -q tests/test_tp6_conformite.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
