from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_dvc_stages_and_params_are_consistent():
    pipeline = yaml.safe_load((ROOT / "dvc.yaml").read_text(encoding="utf-8"))
    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))

    assert set(pipeline["stages"]) == {"prepare", "train"}
    assert pipeline["stages"]["prepare"]["params"] == ["prepare.seed", "prepare.test_size"]
    assert pipeline["stages"]["train"]["params"] == [
        "train.seed",
        "train.ngram_max",
        "train.min_df",
    ]
    assert params["train"]["ngram_max"] == 2
    assert params["promote"]["min_f1"] == 0.80


def test_mlflow_project_declares_train_entry_point():
    project = yaml.safe_load((ROOT / "MLproject").read_text(encoding="utf-8"))
    env = yaml.safe_load((ROOT / "python_env.yaml").read_text(encoding="utf-8"))

    assert project["entry_points"]["train"]["parameters"]["ngram_max"]["default"] == 2
    assert "src/train.py --ngram-max {ngram_max}" in project["entry_points"]["train"]["command"]
    assert env["python"] == "3.11"
    assert any("mlflow==3.*" in item for item in env["dependencies"][0]["pip"])
