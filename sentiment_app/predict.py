#!/usr/bin/env python
"""Prédiction unitaire : la fonction que l'API de la semaine 3 appellera.

Usage :
  python src/predict.py "Livraison rapide, très satisfait"
  >>> from predict import predict ; predict("texte")
"""
import os
from functools import lru_cache
from pathlib import Path

import joblib

RACINE = Path(__file__).resolve().parents[1]


def chemin_modele() -> Path:
    configure = os.environ.get("SENTIMENT_MODELE")
    if configure:
        return Path(configure)
    depot = RACINE / "models" / "sentiment.joblib"
    if depot.exists():
        return depot
    return Path(__file__).with_name("modele") / "sentiment.joblib"


MODELE = chemin_modele()


@lru_cache(maxsize=1)
def charger_modele():
    """Chargé une seule fois par processus, pas à chaque appel."""
    if not MODELE.exists():
        raise FileNotFoundError(
            f"modèle introuvable : {MODELE}. Lancez python src/train.py, "
            "ou indiquez son chemin dans la variable SENTIMENT_MODELE"
        )
    return joblib.load(MODELE)


def predict(texte: str) -> dict:
    """Renvoie {'label': 'positive'|'negative', 'score': float}."""
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError("texte vide")
    pipeline = charger_modele()
    etiquette = pipeline.predict([texte])[0]
    score = float(pipeline.predict_proba([texte]).max())
    return {"label": etiquette, "score": round(score, 4)}


def predire_registre(uri: str, texte: str) -> str:
    """Prédit avec le modèle servi par MLflow, identifié par URI ou alias."""
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError("texte vide")
    import mlflow.pyfunc

    modele = mlflow.pyfunc.load_model(uri)
    return str(modele.predict([texte])[0])


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registre", help="URI MLflow, par exemple models:/sentiment@champion")
    parser.add_argument("textes", nargs="*")
    args = parser.parse_args()
    if not args.textes:
        parser.print_help()
        return 2
    for texte in args.textes:
        if args.registre:
            etiquette = predire_registre(args.registre, texte)
        else:
            etiquette = str(predict(texte)["label"])
        print(f"{etiquette} {texte}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
