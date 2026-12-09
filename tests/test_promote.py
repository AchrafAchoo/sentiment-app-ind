import mlflow
import pytest
from mlflow.tracking import MlflowClient
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from src.promote import promouvoir


def _creer_run(score: float) -> str:
    pipeline = Pipeline(
        [("tfidf", TfidfVectorizer()), ("clf", LogisticRegression())]
    ).fit(["bon", "excellent", "mauvais", "terrible"], ["positive", "positive", "negative", "negative"])
    with mlflow.start_run() as run:
        mlflow.log_metric("f1_macro", score)
        model = mlflow.sklearn.log_model(
            sk_model=pipeline,
            artifact_path="model",
        )
        mlflow.set_tag("sentiment.model_uri", model.model_uri)
        return run.info.run_id


def test_promouvoir_enregistre_le_meilleur_run_et_pose_l_alias(tmp_path, monkeypatch):
    database = (tmp_path / "mlflow.db").as_posix()
    uri = f"sqlite:///{database}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("sentiment-app")
    run_id = _creer_run(0.8368)

    assert promouvoir(min_f1=0.80) == 0

    client = MlflowClient(tracking_uri=uri)
    version = client.get_model_version_by_alias("sentiment", "champion")
    assert version.run_id == run_id


def test_promouvoir_refuse_un_score_sous_le_seuil(tmp_path, monkeypatch, capsys):
    database = (tmp_path / "mlflow.db").as_posix()
    uri = f"sqlite:///{database}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("sentiment-app")
    _creer_run(0.79)

    assert promouvoir(min_f1=0.80) == 1
    assert "Refusé" in capsys.readouterr().out
    with pytest.raises(mlflow.exceptions.MlflowException):
        MlflowClient(tracking_uri=uri).get_registered_model("sentiment")
