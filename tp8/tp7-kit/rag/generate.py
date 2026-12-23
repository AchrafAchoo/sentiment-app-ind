"""Pipeline RAG complet : recherche, seuil, génération JSON, vérification des citations.

Trois barrières mènent à l'abstention :
1. le seuil : si le meilleur passage est sous RAG_SEUIL, le modèle n'est pas appelé ;
2. la consigne : règle 3 du prompt, le modèle peut répondre hors_corpus ;
3. le code : verifier_citations retire toute citation absente des passages fournis.
"""
import os
import time

from openai import OpenAIError

from llm.client import LLMClient
from rag.prompts import SYSTEM, construire_message
from rag.retrieve import Retriever
from rag.schemas import RagAnswer, RagResponse, Source
from rag.structured import SortieInvalide, ask_structured

MESSAGE_SEUIL = "Le cours ne semble pas traiter cette question."
MESSAGE_CITATIONS = "Je ne peux pas étayer de réponse à partir du cours."
MESSAGE_INVALIDE = "Je ne peux pas produire de réponse valide à partir du cours."


def normaliser(texte: str) -> str:
    return " ".join(texte.lower().replace("’", "'").split())


def verifier_citations(answer: RagAnswer, hits) -> tuple[list, int]:
    """Garde une citation seulement si son extrait figure dans un passage fourni.

    La source et la section gardées sont celles du passage où l'extrait a été trouvé.
    """
    valides, rejetees = [], 0
    for c in answer.citations:
        extrait = normaliser(c.extrait).strip(" .…\"'«»")
        passage = next((h for h in hits if len(extrait) >= 3 and extrait in normaliser(h.texte)), None)
        if passage is None:
            rejetees += 1
        else:
            valides.append(c.model_copy(update={"source": passage.source, "section": passage.section}))
    return valides, rejetees


def abstention(message: str) -> RagAnswer:
    return RagAnswer(reponse=message, citations=[], confiance=0.0, hors_corpus=True)


class RagPipeline:
    def __init__(self, retriever: Retriever | None = None, client: LLMClient | None = None,
                 seuil: float | None = None):
        self.retriever = retriever or Retriever()
        self.client = client or LLMClient()
        self.seuil = float(os.getenv("RAG_SEUIL", "0.60")) if seuil is None else seuil

    def stats(self) -> dict:
        return {"collection": self.retriever.col.name, "chunks": self.retriever.col.count(),
                "modele_llm": self.client.config.model, "local": self.client.config.is_local,
                "seuil": self.seuil}

    def ask(self, question: str, tp: str | None = None, k: int = 4) -> RagResponse:
        debut = time.perf_counter()
        hits = self.retriever.search(question, k=k, tp=tp)
        sources = [Source(source=h.source, section=h.section, tp=h.tp, score=h.score) for h in hits]

        def reponse(answer: RagAnswer, llm_appele: bool, rejetees: int = 0) -> RagResponse:
            return RagResponse(answer=answer, sources=sources, llm_appele=llm_appele,
                               citations_rejetees=rejetees,
                               latence_s=round(time.perf_counter() - debut, 2))

        # Barrière 1 : le seuil
        if not hits or hits[0].score < self.seuil:
            return reponse(abstention(MESSAGE_SEUIL), llm_appele=False)

        # Barrière 2 : la consigne, avec une sortie JSON validée
        try:
            answer, _ = ask_structured(self.client, SYSTEM, construire_message(question, hits))
        except SortieInvalide:
            return reponse(abstention(MESSAGE_INVALIDE), llm_appele=True)
        except OpenAIError as e:
            return reponse(abstention(f"Réponse indisponible ({type(e).__name__})"), llm_appele=True)
        if answer.hors_corpus:
            return reponse(answer, llm_appele=True)

        # Barrière 3 : le code vérifie chaque citation
        valides, rejetees = verifier_citations(answer, hits)
        if not valides:
            return reponse(abstention(MESSAGE_CITATIONS), llm_appele=True, rejetees=rejetees)
        return reponse(answer.model_copy(update={"citations": valides}), llm_appele=True, rejetees=rejetees)
