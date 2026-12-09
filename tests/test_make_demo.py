from src.make_demo import generer


def test_generer_produit_290_avis_avec_labels_autorises():
    lignes = generer()

    assert len(lignes) == 290
    assert {label for _, label in lignes} == {"positive", "negative"}


def test_generer_produit_des_textes_uniques():
    textes = [texte for texte, _ in generer()]

    assert len(textes) == len(set(textes))


def test_generer_est_reproductible():
    assert generer() == generer()
