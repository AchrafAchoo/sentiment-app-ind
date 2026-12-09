import pandas as pd
import pytest

from src.make_demo import generer
from src.prepare import nettoyer, preparer


def test_nettoyer_retire_vides_doublons_et_labels_inconnus():
    source = pd.DataFrame(
        [
            {"review": "  Bon produit  ", "label": "positive"},
            {"review": "Bon produit", "label": "positive"},
            {"review": "   ", "label": "negative"},
            {"review": "À vérifier", "label": "unknown"},
            {"review": None, "label": "negative"},
        ]
    )

    resultat = nettoyer(source)

    assert resultat.to_dict("records") == [{"review": "Bon produit", "label": "positive"}]


def test_preparer_ecrit_un_decoupage_stratifie_sans_recouvrement(tmp_path):
    source = tmp_path / "demo.csv"
    pd.DataFrame(generer(), columns=["review", "label"]).to_csv(source, index=False)
    train_path, test_path = preparer(source, tmp_path / "prepared")
    train = pd.read_csv(train_path)
    test = pd.read_csv(test_path)

    assert (len(train), len(test)) == (217, 73)
    assert set(train["review"]).isdisjoint(test["review"])
    assert train["label"].value_counts().to_dict() == {"positive": 109, "negative": 108}
    assert test["label"].value_counts().to_dict() == {"negative": 37, "positive": 36}


def test_preparer_refuse_un_test_size_hors_intervalle(tmp_path):
    with pytest.raises(ValueError, match="test_size"):
        preparer(tmp_path / "absent.csv", tmp_path / "prepared", test_size=1.0)
