"""Accueil : état des services, accès aux deux interfaces, commandes de relance."""

import streamlit as st

from commun import (
    etat_mlflow,
    etat_ollama,
    etat_rag,
    etat_sentiment,
    url_mlflow,
    url_ollama,
    url_rag,
    url_sentiment,
)

st.title("Tableau de bord sentiment-app")
st.caption("Deux interfaces sur la même API : l’analyse de sentiment des avis (TP3 à TP6) "
           "et l’assistant RAG qui répond sur le cours (TP7).")

# ---------------------------------------------------------------------------
# État des services
# ---------------------------------------------------------------------------

e_sentiment = etat_sentiment(url_sentiment())
e_rag = etat_rag(url_rag())
modele_llm = e_rag.details.get("modele_llm") if e_rag.ok else None
e_ollama = etat_ollama(url_ollama(), modele_llm)
e_mlflow = etat_mlflow(url_mlflow())

entete, bouton = st.columns([5, 1], vertical_alignment="bottom")
entete.subheader("État des services")
if bouton.button("Revérifier", icon=":material/refresh:"):
    st.rerun()

services = [
    ("API sentiment", url_sentiment(), e_sentiment, "GET /health"),
    ("API RAG", url_rag(), e_rag, "GET /v1/rag/stats"),
    ("Ollama", url_ollama(), e_ollama, "GET /api/tags"),
    ("MLflow", url_mlflow(), e_mlflow, "GET /health"),
]
for colonne, (nom, url, etat, route) in zip(st.columns(4), services):
    with colonne.container(border=True):
        st.markdown(f"**{nom}**")
        st.caption(f"{url} · {route}")
        if etat.ok and not etat.attention:
            st.success(etat.resume, icon=":material/check_circle:")
        elif etat.ok:
            st.warning(f"{etat.resume}. {etat.attention}", icon=":material/warning:")
        elif nom == "MLflow":
            st.info(etat.resume, icon=":material/pause_circle:")
        else:
            st.error(etat.resume, icon=":material/error:")
        if nom == "API RAG" and etat.ok:
            st.caption(f"Modèle : {etat.details.get('modele_llm', '?')} · "
                       f"local : {'oui' if etat.details.get('local') else 'non'}")
        if nom == "Ollama" and etat.ok and etat.details.get("modeles"):
            st.caption("Modèles : " + ", ".join(etat.details["modeles"]))
        if not etat.ok:
            st.caption("Pour le démarrer :")
            st.code(etat.aide, language="powershell", wrap_lines=True)

# ---------------------------------------------------------------------------
# Les deux interfaces
# ---------------------------------------------------------------------------

st.subheader("Les deux interfaces")
gauche, droite = st.columns(2)
with gauche.container(border=True):
    st.markdown("#### Analyse de sentiment")
    st.write("Un avis ou un fichier CSV d’avis : verdict positif, négatif ou indéterminé, "
             "avec la confiance du modèle.")
    st.caption("Route : POST /predict · besoin : API sentiment")
    st.page_link("vues/sentiment.py", label="Ouvrir l’interface sentiment", icon=":material/arrow_forward:",
                 disabled=not e_sentiment.ok)
with droite.container(border=True):
    st.markdown("#### Assistant RAG du cours")
    st.write("Une question sur le cours : réponse citée ou abstention, avec les passages retrouvés "
             "et les citations vérifiées par le code.")
    st.caption("Route : POST /v1/rag/ask · besoin : API RAG et Ollama")
    st.page_link("vues/rag.py", label="Ouvrir l’assistant RAG", icon=":material/arrow_forward:",
                 disabled=not e_rag.ok)

# ---------------------------------------------------------------------------
# Relancer l'application
# ---------------------------------------------------------------------------

st.subheader("Relancer l’application")
st.caption("PowerShell, à la racine du dépôt, pas en administrateur.")
script, main, verifier, arreter = st.tabs(["En une commande", "À la main", "Vérifier", "Arrêter"])

with script:
    st.write("Le script ouvre l’API et le tableau de bord, chacun dans sa fenêtre, "
             "après avoir vérifié Ollama et le port 8000.")
    st.code("cd C:\\IA-DEV\\TP6\\sentiment-app\n"
            "Unblock-File .\\lancer_tableau.ps1     # la première fois seulement\n"
            ".\\lancer_tableau.ps1", language="powershell", wrap_lines=True)

with main:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Terminal 1 : l’API (sentiment et RAG)**")
        st.code("cd C:\\IA-DEV\\TP6\\sentiment-app\n"
                ".venv\\Scripts\\Activate.ps1\n"
                "docker compose down        # si la pile du TP6 tourne encore\n"
                "ollama list                # Ollama répond, qwen2.5:3b est présent\n"
                "uvicorn api.main:app --port 8000", language="powershell", wrap_lines=True)
        st.caption("Attendre « Application startup complete » avant d’utiliser le tableau de bord.")
    with col2:
        st.markdown("**Terminal 2 : le tableau de bord**")
        st.code("cd C:\\IA-DEV\\TP6\\sentiment-app\n"
                ".venv\\Scripts\\Activate.ps1\n"
                "python -m streamlit run dashboard\\app.py --server.port 8503", language="powershell", wrap_lines=True)
        st.caption("Puis ouvrir http://localhost:8503 si le navigateur ne s’ouvre pas seul.")

with verifier:
    st.code("curl.exe -s http://localhost:8000/health        # {\"status\":\"ok\",\"model_loaded\":true}\n"
            ". .\\outils_tp7.ps1\n"
            "Get-RagStats                                    # chunks non nul, modele_llm, local\n"
            "Test-Ollama", language="powershell", wrap_lines=True)

with arreter:
    st.write("Ctrl+C dans la fenêtre de l’API, puis dans celle du tableau de bord.")
    st.write("Après un changement du corpus ou de .env : relancer l’ingestion si besoin, "
             "puis redémarrer l’API, qui lit l’index et .env au démarrage.")
    st.code("python -m rag.ingest          # ajout d’un document\n"
            "python -m rag.ingest --vider  # retrait ou modification d’un document\n"
            "uvicorn api.main:app --port 8000", language="powershell", wrap_lines=True)
