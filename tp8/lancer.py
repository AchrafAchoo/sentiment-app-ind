"""Exécute le pipeline en local, sans cluster.

Usage : python lancer.py [seuil] [--cache]
L'écran montre l'essentiel ; le journal complet est dans journal.txt.
"""
import re
import sys
import time

UTILE = re.compile(r"avis, test|F1|promu|finished with|Skipping|Durée|Error|Traceback")


class Filtre:
    """Écrit tout dans journal.txt et n'affiche que les lignes utiles."""

    def __init__(self, ecran, journal):
        self.ecran, self.journal = ecran, journal

    def write(self, texte):
        self.journal.write(texte)
        for ligne in texte.splitlines():
            if UTILE.search(ligne):
                self.ecran.write(ligne.strip() + "\n")
        return len(texte)

    def flush(self):
        self.ecran.flush()
        self.journal.flush()


journal = open("journal.txt", "w", encoding="utf-8")
sys.stdout = Filtre(sys.stdout, journal)
sys.stderr = Filtre(sys.stderr, journal)

from kfp import local  # noqa: E402  (après la mise en place du filtre)

from pipeline import pipeline_sentiment  # noqa: E402

options = [a for a in sys.argv[1:] if a != "--cache"]
seuil = float(options[0]) if options else 0.80
cache = "--cache" in sys.argv

local.init(runner=local.SubprocessRunner(use_venv=False), enable_caching=cache)
debut = time.perf_counter()
pipeline_sentiment(seuil=seuil)
print(f"Durée : {time.perf_counter() - debut:.1f} s (seuil {seuil}, cache {'actif' if cache else 'inactif'})")
