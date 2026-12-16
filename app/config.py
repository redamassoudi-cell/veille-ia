"""Configuration lue dans les variables d'environnement (Railway les injecte)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _database_url() -> str:
    url = _env("DATABASE_URL", "postgresql+psycopg://veille:veille@localhost:5432/veille")
    # Railway fournit postgres:// ou postgresql:// ; SQLAlchemy veut le pilote psycopg 3.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    model_triage: str = field(default_factory=lambda: _env("LLM_MODEL_TRIAGE", "claude-opus-5-5"))
    model_summary: str = field(default_factory=lambda: _env("LLM_MODEL_SUMMARY", "claude-opus-5-5"))
    model_compose: str = field(default_factory=lambda: _env("LLM_MODEL_COMPOSE", "claude-opus-5-5"))
    daily_budget_usd: float = field(default_factory=lambda: float(_env("DAILY_BUDGET_USD", "8")))
    admin_password: str = field(default_factory=lambda: _env("ADMIN_PASSWORD"))
    secret_key: str = field(default_factory=lambda: _env("SECRET_KEY"))
    site_name: str = field(default_factory=lambda: _env("SITE_NAME", "Veille IA"))
    public_url: str = field(default_factory=lambda: _env("PUBLIC_URL", "http://localhost:8000").rstrip("/"))
    timezone: str = field(default_factory=lambda: _env("TZ_NAME", "Europe/Paris"))
    scheduler_enabled: bool = field(default_factory=lambda: _env("SCHEDULER_ENABLED", "true").lower() == "true")
    collect_hours: str = field(default_factory=lambda: _env("COLLECT_HOURS", "0-22/2"))
    compose_time: str = field(default_factory=lambda: _env("COMPOSE_TIME", "06:15"))
    publish_time: str = field(default_factory=lambda: _env("PUBLISH_TIME", "07:00"))
    fetch_full_text: bool = field(default_factory=lambda: _env("FETCH_FULL_TEXT", "true").lower() == "true")
    user_agent: str = field(
        default_factory=lambda: _env(
            "BOT_USER_AGENT", "VeilleIABot/1.0 (+revue de presse IA ; respecte robots.txt)"
        )
    )


settings = Settings()

THEMES: dict[str, str] = {
    "modeles": "Modèles",
    "recherche": "Recherche",
    "produits": "Produits",
    "outils": "Outils IA",
    "financement": "Financement",
    "regulation": "Régulation",
    "open-source": "Open source",
    "securite-ia": "Sécurité de l'IA",
    "usages": "Usages",
}

# Prix par million de jetons (entrée, sortie), en dollars.
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-fable-5-2": (8.0, 40.0),
}
