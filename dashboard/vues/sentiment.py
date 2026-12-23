"""Interface sentiment : un avis, un lot CSV, l'historique de la session."""

import io

import pandas as pd
import streamlit as st

from commun import SEUIL_ABSTENTION, ErreurService, bandeau_etat, etat_sentiment, predire, url_sentiment

LIBELLES = {"positif": "Positif", "negatif": "Négatif", "indetermine": "Indéterminé"}
ORDRE = ["Positif", "Négatif", "Indéterminé"]
EXEMPLES = [
    "Livraison rapide, produit conforme, très satisfait",
    "Service injoignable, colis abîmé, très déçu",
    "Correct sans plus",
]

st.title("Analyse de sentiment")
url = url_sentiment()
bandeau_etat("API sentiment", url, etat_sentiment(url))

if "historique_sentiment" not in st.session_state:
    st.session_state.historique_sentiment = []


def afficher(resultat: dict) -> None:
    label, confiance = resultat["label"], resultat["confidence"]
    if label == "positif":
        st.success(f"Avis positif (confiance {confiance:.0%})", icon=":material/sentiment_satisfied:")
    elif label == "negatif":
        st.error(f"Avis négatif (confiance {confiance:.0%})", icon=":material/sentiment_dissatisfied:")
    else:
        st.info(f"Je ne sais pas (confiance {confiance:.0%}) : le modèle hésite et s’abstient "
                f"sous le seuil de {SEUIL_ABSTENTION:.0%}.", icon=":material/help:")
    c1, c2, c3 = st.columns(3)
    c1.metric("Verdict", LIBELLES.get(label, label))
    c2.metric("Confiance", f"{confiance:.0%}")
    c3.metric("Latence", f"{resultat['latence_ms']} ms")
    st.progress(min(max(confiance, 0.0), 1.0), text=f"Confiance du modèle : {confiance:.2f}".replace(".", ","))
    st.caption(f"Un classifieur à deux classes a au moins 50 % de confiance. Sous {SEUIL_ABSTENTION:.0%} "
               "(valeur par défaut de l’API), il répond « indetermine » plutôt que de forcer un verdict.")


def lire_csv(contenu: bytes) -> pd.DataFrame | None:
    """Lit le CSV des avis. Accepte UTF-8 ou Windows-1252, virgule ou point-virgule.

    Si la seule colonne est « text » et que des avis contiennent des virgules non
    protégées par des guillemets, chaque ligne est prise comme un avis entier.
    """
    for codage in ("utf-8-sig", "cp1252"):
        try:
            texte = contenu.decode(codage)
            break
        except UnicodeDecodeError:
            continue
    else:
        return None
    lignes = [ligne for ligne in texte.splitlines() if ligne.strip()]
    if lignes and lignes[0].strip().strip('"').lower() == "text":
        return pd.DataFrame({"text": [ligne.strip().strip('"') for ligne in lignes[1:]]})
    for separateur in (",", ";"):
        try:
            df = pd.read_csv(io.StringIO(texte), sep=separateur)
        except Exception:  # fichier mal formé : on essaie le séparateur suivant
            continue
        if "text" in df.columns:
            return df
    try:
        return pd.read_csv(io.StringIO(texte))
    except Exception:
        return None


def compter(labels: list[str]) -> pd.DataFrame:
    comptes = pd.Series([LIBELLES.get(x, x) for x in labels]).value_counts()
    return pd.DataFrame({"verdict": ORDRE, "avis": [int(comptes.get(v, 0)) for v in ORDRE]})


un_avis, par_lot, historique = st.tabs(["Un avis", "Par lot (CSV)", "Historique de la session"])

# --- Un avis ----------------------------------------------------------------
with un_avis:
    exemple = st.selectbox("Partir d’un exemple (facultatif)", ["(aucun)"] + EXEMPLES, key="exemple")
    texte = st.text_area("Avis à analyser", value="" if exemple == "(aucun)" else exemple,
                         height=120, key=f"avis_{exemple}")
    if st.button("Analyser", type="primary", key="analyser", icon=":material/play_arrow:"):
        try:
            resultat = predire(url, texte)
        except ErreurService as exc:
            st.warning(str(exc), icon=":material/warning:")
        else:
            st.session_state.historique_sentiment.insert(0, {
                "avis": texte.strip(),
                "verdict": LIBELLES.get(resultat["label"], resultat["label"]),
                "confiance": resultat["confidence"],
                "latence (ms)": resultat["latence_ms"],
            })
            afficher(resultat)

# --- Par lot ----------------------------------------------------------------
with par_lot:
    st.write("Fichier CSV avec une colonne **text**, un avis par ligne.")
    fichier = st.file_uploader("Fichier CSV", type="csv", key="csv")
    if fichier is not None:
        df = lire_csv(fichier.getvalue())
        if df is None:
            st.error("Fichier illisible : enregistrez-le en CSV (UTF-8), avec une colonne « text ».")
        elif "text" not in df.columns:
            st.error("La colonne « text » est obligatoire.")
        elif df is not None:
            lignes, barre = [], st.progress(0.0, text="Analyse en cours...")
            textes = df["text"].astype(str).tolist()
            for i, t in enumerate(textes, start=1):
                try:
                    r = predire(url, t)
                    lignes.append({"text": t, "verdict": LIBELLES.get(r["label"], r["label"]),
                                   "confiance": r["confidence"]})
                except ErreurService as exc:
                    lignes.append({"text": t, "verdict": str(exc), "confiance": None})
                barre.progress(i / len(textes), text=f"{i} / {len(textes)} avis")
            barre.empty()
            resultat = pd.DataFrame(lignes)
            gauche, droite = st.columns([3, 2])
            with gauche:
                st.dataframe(resultat, hide_index=True, column_config={
                    "confiance": st.column_config.ProgressColumn("confiance", min_value=0.0,
                                                                 max_value=1.0, format="%.2f"),
                })
                st.download_button("Télécharger les résultats (CSV)", resultat.to_csv(index=False),
                                   file_name="resultats.csv", mime="text/csv",
                                   icon=":material/download:")
            with droite:
                st.markdown("**Répartition des verdicts**")
                st.bar_chart(compter(resultat["verdict"].tolist()), x="verdict", y="avis",
                             color="#7a5000", horizontal=True)

# --- Historique ---------------------------------------------------------------
with historique:
    lignes = st.session_state.historique_sentiment
    if not lignes:
        st.write("Aucun avis analysé dans cette session.")
    else:
        df = pd.DataFrame(lignes)
        c1, c2, c3 = st.columns(3)
        c1.metric("Avis analysés", len(df))
        c2.metric("Confiance moyenne", f"{df['confiance'].mean():.0%}")
        c3.metric("Abstentions", int((df["verdict"] == "Indéterminé").sum()))
        gauche, droite = st.columns([3, 2])
        gauche.dataframe(df, hide_index=True, column_config={
            "confiance": st.column_config.ProgressColumn("confiance", min_value=0.0,
                                                         max_value=1.0, format="%.2f"),
        })
        with droite:
            st.markdown("**Répartition des verdicts**")
            st.bar_chart(compter(df["verdict"].tolist()), x="verdict", y="avis",
                         color="#7a5000", horizontal=True)
        if st.button("Effacer l’historique", icon=":material/delete:"):
            st.session_state.historique_sentiment = []
            st.rerun()
