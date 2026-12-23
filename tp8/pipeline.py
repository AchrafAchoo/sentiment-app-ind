"""TP 8 : le pipeline sentiment-app décrit avec Kubeflow Pipelines.

Chaque composant tourne isolé : ses imports sont donc à l'intérieur de la fonction.
"""
from typing import List

from kfp import compiler, dsl
from kfp.dsl import Dataset, Input, Metrics, Model, Output

IMAGE = "python:3.12-slim"


@dsl.component(base_image=IMAGE)
def preparer(source: str, train: Output[Dataset], test: Output[Dataset]):
    """Nettoie les avis, retire les doublons, découpe en train et test."""
    import pandas as pd
    from sklearn.model_selection import train_test_split

    df = pd.read_csv(source).dropna(subset=["text", "label"])
    df["text"] = df["text"].str.split().str.join(" ")
    df = df[df["text"] != ""].drop_duplicates(subset=["text"])
    a, b = train_test_split(df, test_size=0.25, random_state=42, stratify=df["label"])
    a.to_csv(train.path, index=False)
    b.to_csv(test.path, index=False)
    print(f"train : {len(a)} avis, test : {len(b)} avis")


@dsl.component(base_image=IMAGE)
def entrainer(
    ngram_max: int,
    train: Input[Dataset],
    test: Input[Dataset],
    modele: Output[Model],
    metriques: Output[Metrics],
) -> float:
    """Entraîne TF-IDF + régression logistique, renvoie le F1 macro."""
    import json

    import joblib
    import pandas as pd
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import f1_score
    from sklearn.pipeline import make_pipeline

    a, b = pd.read_csv(train.path), pd.read_csv(test.path)
    m = make_pipeline(
        TfidfVectorizer(ngram_range=(1, ngram_max), min_df=2),
        LogisticRegression(max_iter=1000, random_state=42),
    )
    m.fit(a["text"], a["label"])
    f1 = float(f1_score(b["label"], m.predict(b["text"]), average="macro"))
    joblib.dump(m, modele.path)
    metriques.log_metric("f1_macro", f1)
    with open(metriques.path, "w") as f:
        json.dump({"f1_macro": f1}, f)
    print(f"ngram_max = {ngram_max} : F1 macro = {f1:.4f}")
    return f1


@dsl.component(base_image=IMAGE)
def choisir(
    scores: List[float], modeles: Input[List[Model]], meilleur: Output[Model]
) -> float:
    """Garde le modèle dont le F1 est le plus élevé."""
    import shutil

    f1 = max(scores)
    shutil.copy(modeles[scores.index(f1)].path, meilleur.path)
    print(f"Meilleur F1 : {f1:.4f}")
    return f1


@dsl.component(base_image=IMAGE)
def promouvoir(candidat: Input[Model], f1: float, champion: Output[Model]):
    """Copie le modèle retenu : c'est la version à servir."""
    import shutil

    shutil.copy(candidat.path, champion.path)
    print(f"Modèle promu (F1 = {f1:.4f})")


@dsl.component(base_image=IMAGE)
def signaler_refus(f1: float, seuil: float):
    """Explique pourquoi aucun modèle n'est promu."""
    print(f"Refus : F1 = {f1:.4f}, sous le seuil {seuil}")


@dsl.pipeline(name="sentiment-app")
def pipeline_sentiment(source: str = "/app/data/demo_reviews.csv", seuil: float = 0.80):
    donnees = preparer(source=source)
    with dsl.ParallelFor([1, 2, 3, 4]) as n:
        essai = entrainer(
            ngram_max=n,
            train=donnees.outputs["train"],
            test=donnees.outputs["test"],
        )
    choix = choisir(
        scores=dsl.Collected(essai.outputs["Output"]),
        modeles=dsl.Collected(essai.outputs["modele"]),
    )
    with dsl.If(choix.outputs["Output"] >= seuil):
        promouvoir(candidat=choix.outputs["meilleur"], f1=choix.outputs["Output"])
    with dsl.Else():
        signaler_refus(f1=choix.outputs["Output"], seuil=seuil)


if __name__ == "__main__":
    compiler.Compiler().compile(pipeline_sentiment, "pipeline.yaml")
    print("pipeline.yaml écrit")
