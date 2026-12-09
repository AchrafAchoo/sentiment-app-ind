import json

import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient
from sklearn.model_selection import train_test_split

from src import train
from src.make_demo import generer


def test_journaliser_enregistre_params_metriques_artifact_et_modele(tmp_path, monkeypatch):
    database = (tmp_path / "mlflow.db").as_posix()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{database}")
    monkeypatch.setattr(train, "METRIQUES", tmp_path / "metrics.json")
    train.METRIQUES.write_text(json.dumps({"f1_macro": 0.8}), encoding="utf-8")
    df = pd.DataFrame(generer(), columns=["review", "label"])
    X_train, X_test, y_train, y_test = train_test_split(
        df["review"], df["label"], test_size=0.25, random_state=42, stratify=df["label"]
    )
    pipeline, metriques = train.entrainer(X_train, y_train, X_test, y_test)
    params = {"source": "demo", "seed": 42, "ngram_max": 2, "min_df": 2}

    run_id = train.journaliser(pipeline, metriques, params)
    client = MlflowClient(tracking_uri=f"sqlite:///{database}")
    run = client.get_run(run_id)

    assert run.data.params["ngram_max"] == "2"
    assert run.data.metrics["f1_macro"] == metriques["f1_macro"]
    assert client.list_artifacts(run_id, "reports")[0].path == "reports/metrics.json"
    model_uri = run.data.tags["sentiment.model_uri"]
    assert mlflow.sklearn.load_model(model_uri).predict(["Excellent service."])

