"""Interface RAG : une question sur le cours, réponse citée ou abstention."""

import streamlit as st

from commun import (
    DELAI_RAG_S,
    ErreurService,
    bandeau_etat,
    champs_de_la_route,
    etat_rag,
    poser_question,
    url_rag,
)

EXEMPLES = [
    "Quelle commande télécharge le modèle de langage ?",
    "Pourquoi copier requirements.txt avant le code dans le Dockerfile ?",
    "Quelle est la capitale de l’Australie ?",
]

st.title("Assistant du cours (RAG local)")
url = url_rag()
etat = etat_rag(url)
bandeau_etat("API RAG", url, etat)

if etat.ok:
    c1, c2, c3 = st.columns(3)
    c1.metric("Chunks dans l’index", etat.details.get("chunks", "?"))
    c2.metric("Modèle de langage", etat.details.get("modele_llm", "?"))
    c3.metric("Modèle local", "oui" if etat.details.get("local") else "non")

if "historique_rag" not in st.session_state:
    st.session_state.historique_rag = []

# Options proposées seulement si la route les accepte (lu dans /openapi.json).
champs = champs_de_la_route(url, "/v1/rag/ask") or ["question"]
options = {}
with st.sidebar:
    st.markdown("**Options de l’assistant**")
    if "tp" in champs:
        tp = st.text_input("Limiter à un TP (ex. TP7), vide = tous", key="rag_tp")
        if tp.strip():
            options["tp"] = tp.strip()
    if "k" in champs:
        options["k"] = st.slider("Nombre de passages (k)", 1, 8, 4, key="rag_k")
    if st.session_state.historique_rag and st.button("Effacer l’historique", icon=":material/delete:"):
        st.session_state.historique_rag = []
        st.rerun()


def afficher(question: str, resultat: dict) -> None:
    answer = resultat.get("answer", {})
    abstention = bool(answer.get("hors_corpus", False))

    st.markdown(f"**Question :** {question}")
    if abstention:
        st.warning(answer.get("reponse", ""), icon=":material/block:")
    else:
        st.success(answer.get("reponse", ""), icon=":material/check_circle:")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Abstention", "oui" if abstention else "non")
    c2.metric("Modèle appelé", "oui" if resultat.get("llm_appele") else "non (seuil)")
    c3.metric("Citations rejetées", resultat.get("citations_rejetees", 0))
    latence = resultat.get("latence_s")
    c4.metric("Latence", f"{latence:.1f} s".replace(".", ",") if isinstance(latence, (int, float)) else "n.d.")
    confiance = answer.get("confiance")
    if isinstance(confiance, (int, float)):
        confiance = f"{confiance:.2f}".replace(".", ",")
    st.caption(f"Confiance déclarée par le modèle : {confiance if confiance is not None else 'n.d.'} "
               "(une valeur donnée par le modèle, pas une mesure).")

    citations, sources = answer.get("citations", []), resultat.get("sources", [])
    st.markdown(f"**Citations vérifiées par le code ({len(citations)})**")
    if not citations:
        st.write("Aucune citation.")
    for c in citations:
        st.markdown(f"{c.get('source', '?')}, section « {c.get('section', '?')} »")
        st.code(c.get("extrait", ""), language=None, wrap_lines=True)
    st.markdown(f"**Passages retrouvés ({len(sources)})**")
    if sources:
        st.dataframe(sources, hide_index=True, column_config={
            "source": st.column_config.TextColumn("source", width="medium"),
            "section": st.column_config.TextColumn("section", width="large"),
            "tp": st.column_config.TextColumn("tp", width="small"),
            "score": st.column_config.ProgressColumn("score", min_value=0.0, max_value=1.0,
                                                     format="%.2f", width="medium"),
        })
        st.caption("Le modèle n’a lu que ces passages. Un score se compare aux autres, "
                   "il ne se lit jamais seul.")
    with st.expander("JSON complet renvoyé par l’API"):
        st.json(resultat)


exemple = st.selectbox("Partir d’un exemple (facultatif)", ["(aucun)"] + EXEMPLES, key="rag_exemple")
with st.form("question_rag"):
    question = st.text_area("Votre question", value="" if exemple == "(aucun)" else exemple,
                            placeholder="Quelle commande télécharge le modèle de langage ?")
    envoyer = st.form_submit_button("Interroger", type="primary", icon=":material/send:",
                                    disabled=not etat.ok)

if envoyer:
    if len(question.strip()) < 3:
        st.error("La question doit contenir au moins 3 caractères (l’API répondrait 422).")
    else:
        with st.spinner(f"Recherche des passages, puis réponse du modèle (souvent 20 à 60 s, "
                        f"au plus {DELAI_RAG_S} s)..."):
            try:
                resultat = poser_question(url, {"question": question.strip(), **options})
            except ErreurService as exc:
                st.error(str(exc), icon=":material/error:")
            else:
                st.session_state.historique_rag.insert(0, (question.strip(), resultat))

if st.session_state.historique_rag:
    derniere_question, dernier_resultat = st.session_state.historique_rag[0]
    st.divider()
    afficher(derniere_question, dernier_resultat)
    if len(st.session_state.historique_rag) > 1:
        st.divider()
        st.subheader("Questions précédentes")
        for q, r in st.session_state.historique_rag[1:]:
            etat_q = "abstention" if r.get("answer", {}).get("hors_corpus") else "réponse"
            with st.expander(f"{q}  ({etat_q})"):
                afficher(q, r)

st.caption("Pour ajouter ou retirer des documents du corpus, utiliser l’onglet Corpus de ui\\rag_app.py "
           "ou le script ajouter_document.ps1.")
