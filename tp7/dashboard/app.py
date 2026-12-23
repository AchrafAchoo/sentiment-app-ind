"""Tableau de bord de sentiment-app : deux interfaces sur la même API.

- Sentiment : l'analyse d'avis des TP3 à TP6 (POST /predict).
- Assistant RAG : les questions sur le cours du TP7 (POST /v1/rag/ask).

Lancement, depuis la racine du dépôt, l'API tournant dans un autre terminal :
    python -m streamlit run dashboard\\app.py --server.port 8503
"""

import streamlit as st

from commun import URL_MLFLOW_DEFAUT, URL_OLLAMA_DEFAUT, URL_RAG_DEFAUT, URL_SENTIMENT_DEFAUT

st.set_page_config(page_title="Tableau de bord sentiment-app", page_icon="📊", layout="wide")

pages = [
    st.Page("vues/accueil.py", title="Accueil", icon=":material/dashboard:", default=True),
    st.Page("vues/sentiment.py", title="Sentiment", icon=":material/reviews:"),
    st.Page("vues/rag.py", title="Assistant RAG", icon=":material/menu_book:"),
]
navigation = st.navigation(pages)

with st.sidebar:
    with st.expander("Adresses des services", icon=":material/settings:"):
        st.text_input("API sentiment", URL_SENTIMENT_DEFAUT, key="url_sentiment")
        st.text_input("API RAG", URL_RAG_DEFAUT, key="url_rag")
        st.text_input("Ollama", URL_OLLAMA_DEFAUT, key="url_ollama")
        st.text_input("MLflow (facultatif)", URL_MLFLOW_DEFAUT, key="url_mlflow")
        st.caption("Après le TP7, une seule API sert les deux interfaces : "
                   "uvicorn api.main:app --port 8000.")

navigation.run()
