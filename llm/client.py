"""Client du modèle de langage : le même code pour Ollama en local ou pour une API hébergée.

La configuration vient de l'environnement (fichier .env, ou variable de session qui l'emporte).
Ollama expose une interface compatible OpenAI sous /v1 : on utilise donc la bibliothèque openai.
"""
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _env(nom: str, defaut: str) -> str:
    return os.getenv(nom, defaut)


@dataclass
class LLMConfig:
    """Configuration lue dans l'environnement au moment de la création."""

    base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL", "http://localhost:11434/v1"))
    api_key: str = field(default_factory=lambda: _env("LLM_API_KEY", "ollama"))
    model: str = field(default_factory=lambda: _env("LLM_MODEL", "qwen2.5:3b"))
    temperature: float = field(default_factory=lambda: float(_env("LLM_TEMPERATURE", "0")))
    max_tokens: int = field(default_factory=lambda: int(_env("LLM_MAX_TOKENS", "512")))
    timeout: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT", "120")))

    @property
    def is_local(self) -> bool:
        """Vrai si le serveur est sur cette machine : rien ne la quitte."""
        return (urlparse(self.base_url).hostname or "") in ("localhost", "127.0.0.1", "::1")


@dataclass
class Reponse:
    texte: str
    latence_s: float
    tokens: dict


class LLMClient:
    def __init__(self, config: LLMConfig | None = None):
        self.config = config or LLMConfig()
        self._client = OpenAI(base_url=self.config.base_url, api_key=self.config.api_key,
                              timeout=self.config.timeout, max_retries=0)

    def chat(self, system: str, user: str, json_mode: bool = False,
             suite: list[dict] | None = None) -> Reponse:
        """Envoie une consigne (rôle system) et une question (rôle user).

        suite : messages supplémentaires (par exemple une sortie refusée et l'erreur associée).
        json_mode : demande au serveur une sortie JSON syntaxiquement valide.
        """
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        messages += suite or []
        options = {"response_format": {"type": "json_object"}} if json_mode else {}
        debut = time.perf_counter()
        r = self._client.chat.completions.create(
            model=self.config.model, messages=messages,
            temperature=self.config.temperature, max_tokens=self.config.max_tokens, **options)
        latence = time.perf_counter() - debut
        tokens = {}
        if r.usage is not None:
            tokens = {"prompt_tokens": r.usage.prompt_tokens, "completion_tokens": r.usage.completion_tokens}
        return Reponse(r.choices[0].message.content or "", round(latence, 1), tokens)
