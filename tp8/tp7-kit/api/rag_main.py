"""Application de secours du TP7 : elle n'expose que le RAG.

    uvicorn api.rag_main:app --port 8000

À utiliser tant que le routeur n'est pas branché dans api/main.py (T6), ou si votre api/main.py
pose problème.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.rag_router import router
from rag.generate import RagPipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.rag = RagPipeline()  # modèle d'embedding et index chargés une fois
    yield


app = FastAPI(title="sentiment-app : RAG du cours", version="0.7.0", lifespan=lifespan)
app.include_router(router)
