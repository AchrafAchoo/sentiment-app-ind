# TP7 : aide-mémoire (RAG local, PowerShell)

Toutes les commandes se lancent depuis la racine du dépôt `sentiment-app`, environnement activé.

## 1. Le pipeline en une ligne

Question → embedding → recherche top-k dans ChromaDB → (seuil) → prompt = consigne + passages + question → LLM en JSON → validation Pydantic → vérification des citations → réponse citée ou abstention.

## 2. Commandes par contrôle

| Contrôle | Commande | À retenir |
|---|---|---|
| Départ | `cd C:\IA-DEV\sentiment-app` puis `.venv\Scripts\Activate.ps1` | Jamais depuis `system32` |
| Départ | `. .\outils_tp7.ps1` | Point, espace, chemin ; à refaire dans chaque terminal |
| T0 | `python verif_tp7.py` | 7 sur 7 attendu |
| T1 | `python scripts\t1_appel.py` | Latence, tokens |
| T2 | `python scripts\t2_json.py` | Relance après une erreur de schéma |
| T3 | `python scripts\t3_similarites.py` | Matrice de similarités |
| T4 | `python -m rag.ingest` | `--vider` efface l'index avant |
| T5 | `python scripts\t5_recherche.py "question" TP7` | Le second argument filtre par TP |
| T6 | `uvicorn api.rag_main:app --port 8000` | Terminal 1 ; `api.main:app` une fois le routeur branché |
| T6 | `Get-RagStats` · `Ask-Rag "question"` | Terminal 2 ; options `-Brut`, `-Tp TP7`, `-K 3` |
| T7 | `python -m rag.eval --recherche` | Recherche seule, quelques secondes |
| T7 | `python -m rag.eval` | Pipeline complet, plusieurs minutes |
| T8 | `$env:RAG_NETTOYER = "0"` · `Remove-Item Env:RAG_NETTOYER` | Désactive, puis rétablit le nettoyage |
| T8 | `pytest -q tests\test_rag.py` | 15 passed |
| Divers | `ollama list` · `Ask-Llm "question"` · `Test-Ollama` | Modèles présents, appel direct |

## 3. Variables de `.env`

| Variable | Valeur du cours | Rôle |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | Serveur du modèle ; `/v1` obligatoire |
| `LLM_MODEL` | `qwen2.5:3b` | `llama3.2:1b` si la mémoire manque |
| `LLM_TEMPERATURE` | `0` | Réponses reproductibles |
| `EMB_MODEL` | `ibm-granite/granite-embedding-107m-multilingual` | 384 dimensions, 512 tokens au plus |
| `CHROMA_DIR` | `data/chroma` | Dossier de l'index (hors Git) |
| `RAG_SEUIL` | `0.60`, puis réglé au T7 | Sous ce score, abstention sans appel au modèle |
| `HF_HUB_OFFLINE` | `1` | Aucun accès réseau pour les embeddings |

Une variable de session (`$env:NOM = "valeur"`) l'emporte sur `.env`. L'API lit `.env` et l'index **au démarrage** : la redémarrer après tout changement.

## 4. Les fichiers et leur rôle

| Fichier | Rôle |
|---|---|
| `llm\client.py` | Appel du modèle : `LLMClient().chat(system, user, json_mode=...)` |
| `rag\schemas.py` | Contrat de la réponse : `RagAnswer`, `Citation` |
| `rag\structured.py` | JSON validé, une relance avec l'erreur |
| `rag\prompts.py` | Consigne système en six règles |
| `rag\chunking.py` | Découpage par titres, puis par 150 mots |
| `rag\index.py` | Modèle d'embedding et collection ChromaDB |
| `rag\ingest.py` | Corpus → index (nettoie les commentaires HTML) |
| `rag\retrieve.py` | Question → passages avec score |
| `rag\generate.py` | Pipeline complet et vérification des citations |
| `rag\eval.py` | Métriques sur `data\eval\questions.jsonl` |
| `api\rag_router.py` | Routes `POST /v1/rag/ask`, `POST /v1/rag/ingest`, `GET /v1/rag/stats` |

## 5. Lire une réponse

| Champ | Sens |
|---|---|
| `reponse` | Texte rédigé par le modèle |
| `citations` | Extraits recopiés, vérifiés par le code |
| `hors_corpus` | `true` : abstention |
| `llm_appele` | `false` : le seuil a arrêté la question avant le modèle |
| `citations_rejetees` | Citations inventées, retirées par le code |
| `sources` | Passages retrouvés, avec leur score |

## 6. Les trois barrières de l'abstention

1. **Seuil** : garde-fou grossier ; il ne sépare pas toujours le hors sujet des vraies questions.
2. **Consigne** : règle 3 du prompt, « si les passages ne suffisent pas, s'abstenir ».
3. **Code** : `verifier_citations`, la seule barrière qui ne dépend pas du modèle.

## 7. Métriques

| Métrique | Sens |
|---|---|
| `rappel@k` | Le bon passage est parmi les k retrouvés |
| `score_top_min_in` / `score_top_max_out` | Pire question légitime / meilleure question hors sujet |
| `exactitude_citations` | Une citation valide pointe vers la bonne source |
| `fidelite_mots_cles` | Les mots-clés attendus sont dans la réponse |
| `abstention_hors_corpus` | Le système s'abstient hors corpus |

## 8. Les cinq pièges à retenir

- Un score ne se lit jamais seul : il se compare.
- Un chunk trop long est coupé à 512 tokens sans avertissement ; le code coûte cher en tokens.
- La validation Pydantic contrôle la forme, pas la vérité : une citation inventée passe.
- Le nettoyage retire les commentaires HTML, pas un faux texte visible : contrôler qui écrit dans le corpus.
- Sous PowerShell, `curl` est un alias : utiliser `Ask-Rag`, `Invoke-RestMethod` ou `curl.exe`.

## 9. Messages qui ne sont pas des erreurs

`Could not reach the Hub ... offline mode is enabled` · `loaded in torch.bfloat16` · `Token indices sequence length is longer than ... 512` · `\u0027` à la place des apostrophes avec `-Brut`.
