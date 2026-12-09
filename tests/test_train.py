import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from src.make_demo import generer
from src.train import construire_pipeline, entrainer


def test_construire_pipeline_refuse_un_ngramme_inferieur_a_un():
    with pytest.raises(ValueError, match="ngram_max"):
        construire_pipeline(0, 2, 42)


def test_construire_pipeline_applique_les_parametres():
    pipeline = construire_pipeline(3, 4, 17)

    assert pipeline.named_steps["tfidf"].ngram_range == (1, 3)
    assert pipeline.named_steps["tfidf"].min_df == 4
    assert pipeline.named_steps["clf"].random_state == 17


def test_entrainer_retourne_metriques_valides_et_vocabulaire_parametre():
    df = pd.DataFrame(generer(), columns=["review", "label"])
    X_train, X_test, y_train, y_test = train_test_split(
        df["review"], df["label"], test_size=0.25, random_state=42, stratify=df["label"]
    )
    ungramme, metriques = entrainer(X_train, y_train, X_test, y_test, ngram_max=1)
    trigramme, _ = entrainer(X_train, y_train, X_test, y_test, ngram_max=3)

    assert 0.0 <= metriques["f1_macro"] <= 1.0
    assert 0.0 <= metriques["accuracy"] <= 1.0
    assert len(trigramme.named_steps["tfidf"].vocabulary_) > len(
        ungramme.named_steps["tfidf"].vocabulary_
    )
