#!/usr/bin/env python3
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
