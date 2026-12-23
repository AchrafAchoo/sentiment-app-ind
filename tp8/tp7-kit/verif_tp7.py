#!/usr/bin/env python3
"""Vérification des prérequis du TP7 (contrôle T0). N'écrit rien, ne contacte que cette machine.

    python verif_tp7.py

Code de sortie 1 si une vérification est en ÉCHEC.
"""
import importlib
import importlib.metadata as meta
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE))

resultats: list[str] = []


def ligne(etat: str, code: str, message: str) -> None:
    resultats.append(etat)
    print(f"  [{etat:<9}] {code}  {message}", flush=True)


def lire_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(RACINE / ".env")
    except ImportError:
        pass


def p1() -> None:
    ok = sys.version_info >= (3, 11)
    ligne("OK" if ok else "ÉCHEC", "P1", f"Python {platform.python_version()} (3.11 ou plus requis)")


BIBLIOTHEQUES = [("openai", "openai"), ("python-dotenv", "dotenv"), ("pydantic", "pydantic"),
                 ("sentence-transformers", "sentence_transformers"), ("chromadb", "chromadb"),
                 ("torch", "torch")]


def p2() -> bool:
    manquantes, versions = [], []
    for paquet, module in BIBLIOTHEQUES:
        try:
            importlib.import_module(module)
            versions.append(f"{paquet} {meta.version(paquet)}")
        except Exception:  # noqa: BLE001  une bibliothèque absente ou cassée
            manquantes.append(paquet)
    if manquantes:
        ligne("ÉCHEC", "P2", f"bibliothèques manquantes : {', '.join(manquantes)} (section 4)")
        return False
    if not meta.version("pydantic").startswith("2."):
        ligne("ÉCHEC", "P2", f"pydantic {meta.version('pydantic')} : la version 2 est requise (section 4)")
        return False
    ligne("OK", "P2", " | ".join(versions))
    return True


def appel(url: str, corps: dict | None = None, timeout: int = 10) -> dict:
    """Requête HTTP avec la seule bibliothèque standard (P3 à P5 ne dépendent pas de P2)."""
    import urllib.request

    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    requete = urllib.request.Request(url, data=donnees, headers={"Content-Type": "application/json",
                                     "Authorization": f"Bearer {os.getenv('LLM_API_KEY', 'ollama')}"})
    hote = urllib.request.urlparse(url).hostname or ""
    gestionnaires = [urllib.request.ProxyHandler({})] if hote in ("localhost", "127.0.0.1", "::1") else []
    with urllib.request.build_opener(*gestionnaires).open(requete, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def p3_p4_p5(bibliotheques_ok: bool) -> None:
    base = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
    modele = os.getenv("LLM_MODEL", "qwen2.5:3b")
    try:
        ids = [m["id"] for m in appel(f"{base}/models").get("data", [])]
    except Exception as e:  # noqa: BLE001
        ligne("ÉCHEC", "P3", f"serveur injoignable sur {base} ({type(e).__name__}) : Ollama est-il lancé ? (section 2)")
        ligne("ÉCHEC", "P4", "non vérifié (P3)")
        ligne("ÉCHEC", "P5", "non vérifié (P3)")
        return
    ligne("OK", "P3", f"serveur joignable sur {base} ({len(ids)} modèle(s))")

    if any(i == modele or i.split(":")[0] == modele for i in ids):
        ligne("OK", "P4", f"modèle {modele} présent")
    elif "llama3.2:1b" in ids:
        ligne("ATTENTION", "P4", f"{modele} absent, seul le repli llama3.2:1b est présent : mettez LLM_MODEL=llama3.2:1b dans .env")
        modele = "llama3.2:1b"
    else:
        ligne("ÉCHEC", "P4", f"modèle {modele} absent : ollama pull {modele} (section 3)")
        ligne("ÉCHEC", "P5", "non vérifié (P4)")
        return

    try:
        debut = time.perf_counter()
        r = appel(f"{base}/chat/completions", timeout=180, corps={
            "model": modele, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": "Réponds uniquement en JSON."},
                         {"role": "user", "content": 'Renvoie exactement {"ok": true}'}]})
        duree = time.perf_counter() - debut
        json.loads(r["choices"][0]["message"]["content"])
        ligne("OK", "P5", f"génération JSON valide en {duree:.1f} s (le premier appel charge le modèle)")
    except Exception as e:  # noqa: BLE001
        ligne("ÉCHEC", "P5", f"génération impossible ({type(e).__name__}) : mémoire insuffisante ? essayez llama3.2:1b (section 3)")


SONDE_EMBEDDING = r"""
import json, os, time
from sentence_transformers import SentenceTransformer
debut = time.perf_counter()
m = SentenceTransformer(os.environ["EMB_MODEL"]).float()
v = m.encode(["Comment lancer le serveur de l'API ?", "Démarrer l'API avec uvicorn",
              "Recette de la tarte aux pommes"], normalize_embeddings=True)
print(json.dumps({"dim": int(v.shape[1]), "proche": float(v[0] @ v[1]), "loin": float(v[0] @ v[2]),
                  "duree": time.perf_counter() - debut}))
"""


def p6(bibliotheques_ok: bool) -> None:
    nom = os.getenv("EMB_MODEL", "ibm-granite/granite-embedding-107m-multilingual")
    if not bibliotheques_ok:
        ligne("ÉCHEC", "P6", "modèle d'embedding non vérifié (ModuleNotFoundError) : installez d'abord les bibliothèques (section 4)")
        return
    env = dict(os.environ, HF_HUB_OFFLINE="1", EMB_MODEL=nom, TRANSFORMERS_VERBOSITY="error")
    r = subprocess.run([sys.executable, "-c", SONDE_EMBEDDING], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=300)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        erreur = (r.stderr.strip().splitlines() or ["erreur inconnue"])[-1][:90]
        ligne("ÉCHEC", "P6", f"modèle d'embedding absent du disque ou illisible ({erreur}) : téléchargez-le (section 5)")
        return
    court = nom.split("/")[-1]
    if d["dim"] != 384 or d["proche"] <= d["loin"]:
        ligne("ATTENTION", "P6", f"{court} : dimension {d['dim']}, proche {d['proche']:.2f}, loin {d['loin']:.2f}")
        return
    ligne("OK", "P6", f"embeddings {court} : dimension {d['dim']}, {d['duree']:.1f} s, "
                      f"proche {d['proche']:.2f} > loin {d['loin']:.2f}")


def p7() -> None:
    libre = shutil.disk_usage(RACINE).free / 1e9
    etat = "OK" if libre >= 2 else "ATTENTION"
    ligne(etat, "P7", f"{libre:.0f} Go libres sur le disque du dépôt" + ("" if libre >= 2 else " (2 Go conseillés)"))


def main() -> int:
    lire_env()
    print("== Prérequis du TP7 ==")
    p1()
    bibliotheques_ok = p2()
    p3_p4_p5(bibliotheques_ok)
    p6(bibliotheques_ok)
    p7()
    ok = resultats.count("OK")
    attention = resultats.count("ATTENTION")
    echecs = resultats.count("ÉCHEC")
    print(f"\nRésultat : {ok}/{len(resultats)} vérifications réussies, {attention} attention, {echecs} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
