"""Tests de conformité du TP6 (fournis par le kit).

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
