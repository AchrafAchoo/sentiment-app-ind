#!/usr/bin/env python
"""Promouvoit le meilleur run MLflow si son F1 atteint le seuil du projet."""
import argparse
import os
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient
import yaml

RACINE = Path(__file__).resolve().parents[1]
PARAMS = RACINE / "params.yaml"
EXPERIENCE = "sentiment-app"
NOM_MODELE = "sentiment"
ALIAS = "champion"


def seuil_configure() -> float:
    if not PARAMS.exists():
        raise FileNotFoundError(f"{PARAMS.name} absent à la racine du dépôt")
    config = yaml.safe_load(PARAMS.read_text(encoding="utf-8")) or {}
    return float(config.get("promote", {}).get("min_f1", 0.80))


def promouvoir(min_f1: float | None = None) -> int:
    """Enregistre le meilleur modèle terminé et affecte l'alias champion."""
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        raise RuntimeError("Définissez MLFLOW_TRACKING_URI avant la promotion.")
    if min_f1 is None:
        min_f1 = seuil_configure()

    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(EXPERIENCE)
    if experiment is None:
        print(f"Aucun run trouvé dans l'expérience {EXPERIENCE}.")
        return 1
    runs = client.search_runs(
        [experiment.experiment_id],
        filter_string="attributes.status = 'FINISHED'",
        order_by=["metrics.f1_macro DESC"],
        max_results=1,
    )
    if not runs:
        print(f"Aucun run terminé dans l'expérience {EXPERIENCE}.")
        return 1

    meilleur = runs[0]
    score = meilleur.data.metrics.get("f1_macro")
    if score is None:
        raise ValueError(f"Le run {meilleur.info.run_id} ne contient pas f1_macro.")
    if score < min_f1:
        print(
            f"Refusé : F1 {score:.4f} < seuil {min_f1:.2f} "
            f"(run {meilleur.info.run_id})"
        )
        return 1

    model_uri = meilleur.data.tags.get("sentiment.model_uri")
    if not model_uri:
        model_uri = f"runs:/{meilleur.info.run_id}/model"
    version = mlflow.register_model(model_uri=model_uri, name=NOM_MODELE)
    client.set_registered_model_alias(NOM_MODELE, ALIAS, version.version)
    print(
        f"Promu : version {version.version} (F1 {score:.4f}, "
        f"run {meilleur.info.run_id})"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-f1", type=float, help="remplace promote.min_f1")
    args = parser.parse_args()
    return promouvoir(args.min_f1)


if __name__ == "__main__":
    raise SystemExit(main())
