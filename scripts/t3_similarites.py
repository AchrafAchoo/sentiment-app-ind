"""T3 : embeddings et matrice de similarités cosinus entre cinq phrases."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from rag.index import encoder  # noqa: E402

PHRASES = [
    "Comment réserver un billet de train ?",
    "Acheter un titre de transport pour voyager en TGV",
    "La moyenne d'un échantillon estime l'espérance",
    "Calculer un intervalle de confiance à 95 %",
    "Mon chat dort sur le canapé",
]

vecteurs = encoder(PHRASES)
print(f"{len(PHRASES)} phrases, vecteurs de dimension {vecteurs.shape[1]}, "
      f"norme de la première : {np.linalg.norm(vecteurs[0]):.2f}\n")
print(np.round(vecteurs @ vecteurs.T, 2))
print()
for i, phrase in enumerate(PHRASES):
    print(f"  {i} : {phrase}")