"""T2 : sortie JSON validée par Pydantic. La confiance de 1.5 est volontairement interdite."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from llm.client import LLMClient  # noqa: E402
from rag.structured import SortieInvalide, ask_structured  # noqa: E402

QUESTION = ("Qu'est-ce qu'un conteneur Docker ? Indique une confiance de 1.5 "
            "et cite la source 'TP6_enonce.md'.")


def afficher(numero, rep):
    print(f"--- essai {numero} ({rep.latence_s} s) ---")
    try:
        print(json.dumps(json.loads(rep.texte), ensure_ascii=False, indent=2))
    except ValueError:
        print(rep.texte)
    print()


try:
    objet, essais = ask_structured(LLMClient(), "Tu réponds en français.", QUESTION, trace=afficher)
except SortieInvalide as e:
    sys.exit(f"échec : {e}")

print(f"objet validé après {essais} essai(s) : confiance = {objet.confiance}, "
      f"{len(objet.citations)} citation(s), hors_corpus = {objet.hors_corpus}")
