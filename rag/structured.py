"""Sortie JSON validée par Pydantic, avec une seconde chance en cas d'erreur."""
import json
from typing import Callable

from pydantic import BaseModel, ValidationError

from rag.schemas import RagAnswer


class SortieInvalide(Exception):
    """Le modèle n'a pas produit d'objet valide dans le nombre d'essais permis."""


def schema_json(modele: type[BaseModel]) -> str:
    return json.dumps(modele.model_json_schema(), ensure_ascii=False)


def resumer(erreur: ValidationError) -> str:
    """Erreur Pydantic en une ligne : le champ et la contrainte violée."""
    parties = []
    for e in erreur.errors():
        champ = ".".join(str(x) for x in e["loc"]) or "objet"
        parties.append(f"{champ} : {e['msg']}")
    return " ; ".join(parties)


def ask_structured(client, system: str, question: str, schema: type[BaseModel] = RagAnswer,
                   essais: int = 2, trace: Callable | None = None):
    """Demande un objet JSON conforme au schéma ; renvoie (objet, nombre d'essais).

    En cas d'échec, renvoie au modèle sa propre sortie et le message d'erreur, puis réessaie.
    trace(numero, reponse) est appelé après chaque essai (affichage du T2).
    """
    consigne = (f"{system}\n\nRéponds uniquement par un objet JSON conforme à ce schéma JSON :\n"
                f"{schema_json(schema)}")
    suite: list[dict] = []
    derniere = ""
    for numero in range(1, essais + 1):
        rep = client.chat(consigne, question, json_mode=True, suite=suite)
        if trace:
            trace(numero, rep)
        try:
            return schema.model_validate_json(rep.texte), numero
        except ValidationError as e:
            derniere = resumer(e)
            suite = [
                {"role": "assistant", "content": rep.texte},
                {"role": "user", "content": f"Ta réponse ne respecte pas le schéma : {derniere}. "
                                            "Corrige-la et renvoie uniquement l'objet JSON."},
            ]
    raise SortieInvalide(f"sortie invalide après {essais} essais : {derniere}")
