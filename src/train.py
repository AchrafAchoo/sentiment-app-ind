#!/usr/bin/env python
"""Entraîne et sauvegarde le modèle de sentiment.

Usage :
  python src/train.py              # jeu de démonstration (data/demo_reviews.csv)
  python src/train.py --allocine   # vrai jeu public : 20 000 avis Allociné

Produit : models/sentiment.joblib et models/metrics.json
"""
import argparse
import json
import os
from datetime import date
from pathlib import Path

import joblib
import mlflow
import pandas as pd
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "demo_reviews.csv"
URL_ALLOCINE = (
    "https://huggingface.co/datasets/tblard/allocine/resolve/main/"
    "allocine/validation-00000-of-00001.parquet"
)
MODELE = RACINE / "models" / "sentiment.joblib"
METRIQUES = RACINE / "models" / "metrics.json"
PARAMETRES = RACINE / "params.yaml"
SEUIL_F1 = 0.85
GRAINE = 42


def charger_parametres() -> dict:
    if not PARAMETRES.exists():
        return {}
    contenu = yaml.safe_load(PARAMETRES.read_text(encoding="utf-8")) or {}
    return contenu.get("train", {})


def charger(allocine: bool) -> tuple[pd.DataFrame, str]:
    if allocine:
        df = pd.read_parquet(URL_ALLOCINE)
        df["label"] = df["label"].map({0: "negative", 1: "positive"})
        return df[["review", "label"]].dropna(), "allocine"
    if not DEMO.exists():
        raise SystemExit("data/demo_reviews.csv absent : lancez d'abord python src/make_demo.py")
    return pd.read_csv(DEMO), "demo"


def construire_pipeline(
    ngram_max: int = 2,
    min_df: int = 2,
    seed: int = GRAINE,
) -> Pipeline:
    """Vectoriseur et modèle dans un seul objet : la même transformation
    s'applique forcément à l'entraînement et en production."""
    if ngram_max < 1:
        raise ValueError("ngram_max doit être supérieur ou égal à 1")
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, ngram_max), min_df=min_df, sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
    ])


def entrainer(
    X_train: pd.Series,
    y_train: pd.Series,
    X_test: pd.Series,
    y_test: pd.Series,
    ngram_max: int = 2,
    min_df: int = 2,
    seed: int = GRAINE,
) -> tuple[Pipeline, dict]:
    pipeline = construire_pipeline(ngram_max, min_df, seed)
    pipeline.fit(X_train, y_train)
    rapport = classification_report(
        y_test,
        pipeline.predict(X_test),
        output_dict=True,
        zero_division=0,
    )
    metriques = {
        "f1_macro": round(rapport["macro avg"]["f1-score"], 4),
        "accuracy": round(rapport["accuracy"], 4),
        "recall_negative": round(rapport.get("negative", {}).get("recall", 0.0), 4),
        "n_train": len(X_train),
        "n_test": len(X_test),
    }
    return pipeline, metriques


def journaliser(pipeline: Pipeline, metriques: dict, params: dict) -> str:
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("sentiment-app")

    with mlflow.start_run() as run:
        mlflow.log_params(params)
        mlflow.log_metrics({
            cle: valeur
            for cle, valeur in metriques.items()
            if isinstance(valeur, (int, float))
        })
        if not METRIQUES.exists():
            raise FileNotFoundError(f"{METRIQUES} absent : écrivez les métriques avant journalisation")
        mlflow.log_artifact(str(METRIQUES), artifact_path="reports")
        model_info = mlflow.sklearn.log_model(pipeline, artifact_path="model")
        mlflow.set_tag("sentiment.model_uri", model_info.model_uri)
        return run.info.run_id


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocine", action="store_true", help="utiliser le jeu public Allociné")
    parser.add_argument("--ngram-max", type=int, help="taille maximale des groupes de mots")
    parser.add_argument("--min-df", type=int, help="fréquence documentaire minimale")
    parser.add_argument("--seed", type=int, help="graine aléatoire")
    args = parser.parse_args()

    config = charger_parametres()
    ngram_max = args.ngram_max if args.ngram_max is not None else config.get("ngram_max", 2)
    min_df = args.min_df if args.min_df is not None else config.get("min_df", 2)
    seed = args.seed if args.seed is not None else config.get("seed", GRAINE)
    df, source = charger(args.allocine)
    print(f"Source : {source}, {len(df)} avis ({(df.label == 'negative').sum()} négatifs)")

    # Découper AVANT toute transformation : sinon le jeu de test fuite dans l'entraînement
    X_train, X_test, y_train, y_test = train_test_split(
        df["review"], df["label"], test_size=0.2, random_state=seed, stratify=df["label"]
    )
    print(f"{len(X_train)} avis d'entraînement, {len(X_test)} de test")

    pipeline, metriques = entrainer(
        X_train, y_train, X_test, y_test,
        ngram_max=ngram_max,
        min_df=min_df,
        seed=seed,
    )
    print(f"Vocabulaire : {len(pipeline.named_steps['tfidf'].vocabulary_)} termes")

    f1 = metriques["f1_macro"]
    print(f"F1 macro sur le jeu de test : {f1:.3f} (seuil {SEUIL_F1})")

    MODELE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODELE)
    METRIQUES.write_text(json.dumps({
        "source": source,
        "date": date.today().isoformat(),
        **metriques,
        "seuil_f1": SEUIL_F1,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    journaliser(
        pipeline,
        metriques,
        {"source": source, "seed": seed, "ngram_max": ngram_max, "min_df": min_df},
    )
    print(f"Modèle : {MODELE.relative_to(RACINE)}")
    print(f"Métriques : {METRIQUES.relative_to(RACINE)} (versionné dans Git, contrairement au modèle)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
