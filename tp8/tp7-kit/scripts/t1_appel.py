"""T1 : premier appel au modèle de langage, avec la latence et les tokens."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openai import APIConnectionError, APIStatusError  # noqa: E402

from llm.client import LLMClient  # noqa: E402

CONSIGNE = "Tu réponds en français, en une phrase."
QUESTIONS = ["Qu'est-ce que Docker Compose ?", "Qu'est-ce qu'un embedding ?"]

client = LLMClient()
c = client.config
print(f"cible : {c.base_url}  modèle : {c.model}  local : {c.is_local}\n")

for numero, question in enumerate(QUESTIONS, 1):
    try:
        r = client.chat(CONSIGNE, question)
    except APIStatusError as e:
        sys.exit(f"erreur : {type(e).__name__} (code {e.status_code}) : {e.message}")
    except APIConnectionError as e:
        sys.exit(f"erreur : {type(e).__name__} : serveur injoignable à l'adresse {c.base_url}")
    print(f"appel {numero} : {question}")
    print(f"  {r.texte.strip()}")
    print(f"  latence {r.latence_s} s, tokens {r.tokens}\n")
