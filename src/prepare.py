#!/usr/bin/env python
"""Nettoie et découpe le jeu de démonstration pour l'entraînement DVC."""
import argparse
from pathlib import Path

import pandas as pd
import yaml
from sklearn.model_selection import train_test_split

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "demo_reviews.csv"
SORTIE = RACINE / "data" / "prepared"
PARAMS = RACINE / "params.yaml"
ETIQUETTES = {"positive", "negative"}


def charger_parametres() -> dict:
    if not PARAMS.exists():
        raise FileNotFoundError(f"{PARAMS.name} absent à la racine du dépôt")
    contenu = yaml.safe_load(PARAMS.read_text(encoding="utf-8")) or {}
    return contenu.get("prepare", {})


def nettoyer(df: pd.DataFrame) -> pd.DataFrame:
    """Retire les textes vides, les doublons et les étiquettes inconnues."""
    colonnes = {"review", "label"}
    manquantes = colonnes.difference(df.columns)
    if manquantes:
        raise ValueError(f"Colonnes manquantes : {', '.join(sorted(manquantes))}")

    nettoye = df.loc[:, ["review", "label"]].dropna().copy()
    nettoye["review"] = nettoye["review"].astype(str).str.strip()
    nettoye["label"] = nettoye["label"].astype(str).str.strip().str.lower()
    nettoye = nettoye[nettoye["review"].ne("") & nettoye["label"].isin(ETIQUETTES)]
    return nettoye.drop_duplicates(subset="review", keep="first").reset_index(drop=True)


def preparer(
    chemin_csv: Path = DEMO,
    dossier_sortie: Path = SORTIE,
    test_size: float | None = None,
    seed: int | None = None,
) -> tuple[Path, Path]:
    """Nettoie les avis et écrit un découpage stratifié train/test."""
    config = charger_parametres()
    test_size = config.get("test_size", 0.25) if test_size is None else test_size
    seed = config.get("seed", 42) if seed is None else seed
    if not 0 < test_size < 1:
        raise ValueError("test_size doit être strictement compris entre 0 et 1")

    df = nettoyer(pd.read_csv(chemin_csv))
    if df["label"].nunique() < 2:
        raise ValueError("Le découpage stratifié exige au moins deux classes")
    train, test = train_test_split(
        df,
        test_size=test_size,
        random_state=seed,
        stratify=df["label"],
    )

    dossier_sortie.mkdir(parents=True, exist_ok=True)
    chemin_train = dossier_sortie / "train.csv"
    chemin_test = dossier_sortie / "test.csv"
    train.to_csv(chemin_train, index=False)
    test.to_csv(chemin_test, index=False)
    affichage_sortie = (
        dossier_sortie.relative_to(RACINE)
        if dossier_sortie.is_relative_to(RACINE)
        else dossier_sortie
    )
    print(f"train : {len(train)} avis, test : {len(test)} avis -> {affichage_sortie}")
    return chemin_train, chemin_test


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=DEMO)
    parser.add_argument("--output-dir", type=Path, default=SORTIE)
    args = parser.parse_args()
    preparer(args.csv, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
