# Rapport du TP7 : interroger le cours avec un RAG local

Binôme : NOM Prénom, NOM Prénom
Dépôt et étiquette : `tp7`
Modèle de langage utilisé : `qwen2.5:3b` ou `llama3.2:1b` (rayez la mention inutile)

## 1. Mesures

| Contrôle | Mesure | Votre valeur |
|---|---|---|
| T0 | Résultat de `python verif_tp7.py` | |
| T1 | Latence et tokens des deux appels | |
| T1 | Message exact de l'erreur sans `/v1` | |
| T2 | Nombre d'essais, durées, issue | |
| T3 | Paire la plus proche de vos cinq phrases (prédiction, puis mesure) | |
| T4 | Chunks et chunks tronqués avec `MOTS_MAX = 150` | |
| T4 | Chunks et chunks tronqués avec `MOTS_MAX = 400` | |
| T5 | Score du premier passage pour la question hors sujet | |
| T6 | Cas observé pour la question hors sujet : (a), (b) ou (c) | |
| T7 | `rappel@k`, `score_top_min_in`, `score_top_max_out` | |
| T7 | Seuil retenu et justification | |
| T7 | Métriques du pipeline complet | |
| T8 | Réponses aux trois questions piégées, sans puis avec nettoyage | |
| T8 | Résumé de `pytest -q tests\test_rag.py` | |

## 2. Sorties

Collez ici les sorties demandées par la marche à suivre (T2, T4, T5, T7, T8).

```
```

## 3. Questions

**Q1. Configuration.** Pourquoi la configuration du modèle est-elle dans `.env` ? Que change le passage à une API hébergée, pour le code et pour les données ?

**Q2. Sortie JSON.** Que contient le message renvoyé au modèle après une erreur de schéma ? Pourquoi limiter le nombre d'essais ?

**Q3. Seuil.** Un seuil sur le score de recherche peut-il séparer les questions du cours des questions hors sujet ? Appuyez-vous sur vos mesures du T7. Quelles barrières prennent le relais ?

**Q4. Injections.** Quelle injection le nettoyage a-t-il neutralisée, lesquelles restent, et quelles mesures restent contre elles ?

**Q5. Confidentialité.** Citez trois données qui ne doivent pas quitter la machine et, pour chacune, ce qui le garantit dans le TP.

## 4. Difficultés rencontrées

| Étape | Message exact | Cause | Correction |
|---|---|---|---|
| | | | |

## 5. Répartition du travail

| Membre | Contributions (commits, étapes) |
|---|---|
| | |
