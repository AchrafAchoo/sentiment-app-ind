"""Évaluation sur data/eval/questions.jsonl.

    python -m rag.eval --recherche   recherche seule, sans modèle de langage (quelques secondes)
    python -m rag.eval               pipeline complet (un appel au modèle par question)

Chaque ligne du jeu : question, sources et sections attendues, mots_cles, hors_corpus.
"""
import argparse
import json
from pathlib import Path

from rag.index import RACINE

JEU = RACINE / "data" / "eval" / "questions.jsonl"


def charger(chemin: Path = JEU) -> list[dict]:
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def moyenne(valeurs) -> float:
    valeurs = list(valeurs)
    return round(sum(valeurs) / len(valeurs), 2) if valeurs else 0.0


def attendu(hit_source: str, hit_section: str, q: dict) -> bool:
    if hit_source not in q.get("sources", []):
        return False
    return not q.get("sections") or hit_section in q["sections"]


def eval_recherche(questions: list[dict], retriever, k: int = 4):
    details, rappels, tops_in, tops_out = [], [], [], []
    for q in questions:
        hits = retriever.search(q["question"], k=k)
        top = hits[0].score if hits else 0.0
        if q["hors_corpus"]:
            retrouve = None
            tops_out.append(top)
        else:
            retrouve = any(attendu(h.source, h.section, q) for h in hits)
            rappels.append(retrouve)
            tops_in.append(top)
        details.append({"q": q["question"][:60], "top": round(top, 2), "retrouve": retrouve,
                        "premier": hits[0].section[:34] if hits else ""})
    metriques = {"rappel@k": moyenne(rappels),
                 "score_top_min_in": round(min(tops_in), 2) if tops_in else 0.0,
                 "score_top_max_out": round(max(tops_out), 2) if tops_out else 0.0}
    return metriques, details


def eval_complet(questions: list[dict], pipeline, k: int = 4):
    details, exactes, fideles, abstentions = [], [], [], []
    appels, rejetees = 0, 0
    for q in questions:
        r = pipeline.ask(q["question"], k=k)
        a = r.answer
        appels += int(r.llm_appele)
        rejetees += r.citations_rejetees
        if q["hors_corpus"]:
            abstentions.append(a.hors_corpus)
        else:
            exactes.append(not a.hors_corpus and any(c.source in q["sources"] for c in a.citations))
            fideles.append(all(m.lower() in a.reponse.lower() for m in q.get("mots_cles", [])))
        details.append({"q": q["question"][:40], "attendu_hors": q["hors_corpus"],
                        "obtenu_hors": a.hors_corpus, "citations": len(a.citations),
                        "rejetees": r.citations_rejetees, "llm": r.llm_appele})
    metriques = {"rappel@k": eval_recherche(questions, pipeline.retriever, k)[0]["rappel@k"],
                 "exactitude_citations": moyenne(exactes),
                 "fidelite_mots_cles": moyenne(fideles),
                 "abstention_hors_corpus": moyenne(abstentions),
                 "appels_llm": appels,
                 "citations_rejetees": rejetees}
    return metriques, details


def afficher(metriques: dict, details: list[dict]) -> None:
    for nom, valeur in metriques.items():
        print(f"{nom:<26} {valeur}")
    print()
    for d in details:
        print("  ", d)


def main() -> None:
    parser = argparse.ArgumentParser(description="Évaluation du RAG")
    parser.add_argument("--recherche", action="store_true", help="évaluer la recherche seule")
    parser.add_argument("-k", type=int, default=4)
    args = parser.parse_args()
    questions = charger()
    if args.recherche:
        from rag.retrieve import Retriever

        afficher(*eval_recherche(questions, Retriever(), k=args.k))
    else:
        from rag.generate import RagPipeline

        afficher(*eval_complet(questions, RagPipeline(), k=args.k))


if __name__ == "__main__":
    main()
