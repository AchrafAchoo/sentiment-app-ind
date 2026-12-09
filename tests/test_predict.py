import mlflow
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentiment_app.predict import predire_registre


def test_predire_registre_charge_le_modele_mlflow(tmp_path, monkeypatch):
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("sentiment-app")
    pipeline = Pipeline(
        [("tfidf", TfidfVectorizer()), ("clf", LogisticRegression())]
    ).fit(["bon excellent", "mauvais terrible"], ["positive", "negative"])
    with mlflow.start_run() as run:
        model_info = mlflow.sklearn.log_model(
            sk_model=pipeline,
            artifact_path="model",
        )

    assert predire_registre(model_info.model_uri, "excellent") == "positive"
