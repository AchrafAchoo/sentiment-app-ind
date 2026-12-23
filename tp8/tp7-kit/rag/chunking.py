"""Découpage d'un document Markdown en passages (chunks).

1. On coupe aux titres Markdown (#, ##, ###), sans se laisser tromper par un # dans un bloc de code.
2. Une section trop longue est coupée en fenêtres de MOTS_MAX mots, qui se chevauchent de
   CHEVAUCHEMENT mots pour ne pas couper une idée à la frontière.
Le titre de la section est placé en tête de chaque chunk : il aide la recherche.
"""
import re
from dataclasses import dataclass

MOTS_MAX = 150
CHEVAUCHEMENT = 20

TITRE = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")


@dataclass
class Chunk:
    section: str
    texte: str


def sections(markdown: str) -> list[tuple[str, str]]:
    """Liste de (titre, corps) ; le texte avant le premier titre a un titre vide."""
    resultat, titre, lignes, dans_code = [], "", [], False
    for ligne in markdown.splitlines():
        if ligne.strip().startswith("```"):
            dans_code = not dans_code
        trouve = None if dans_code else TITRE.match(ligne)
        if trouve:
            if "".join(lignes).strip():
                resultat.append((titre, "\n".join(lignes).strip()))
            titre, lignes = trouve.group(2), []
        else:
            lignes.append(ligne)
    if "".join(lignes).strip():
        resultat.append((titre, "\n".join(lignes).strip()))
    return resultat


def fenetres(texte: str, mots_max: int | None = None, chevauchement: int | None = None) -> list[str]:
    mots_max = mots_max or MOTS_MAX
    chevauchement = CHEVAUCHEMENT if chevauchement is None else chevauchement
    mots = texte.split()
    if len(mots) <= mots_max:
        return [texte]
    pas = mots_max - chevauchement
    return [" ".join(mots[i:i + mots_max]) for i in range(0, len(mots) - chevauchement, pas)]


def decouper(markdown: str) -> list[Chunk]:
    chunks = []
    for titre, corps in sections(markdown):
        for morceau in fenetres(corps):
            chunks.append(Chunk(titre or "(début)", f"{titre}\n{morceau}" if titre else morceau))
    return chunks
