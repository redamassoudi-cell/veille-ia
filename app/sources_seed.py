"""Sources initiales. Flux RSS et API officielles uniquement.

Chaque source peut être suspendue depuis l'administration. Les sources générales
(Numerama, par exemple) sont filtrées par le tri IA, qui écarte ce qui ne parle pas d'IA.
"""
from __future__ import annotations

from sqlalchemy import select

from .db import Source, session_scope

# (nom, type, url du flux, site, langue, catégorie, fiabilité, articles max par collecte)
SEED: list[tuple[str, str, str, str, str, str, str, int]] = [
    # Laboratoires et éditeurs
    ("OpenAI News", "rss", "https://openai.com/news/rss.xml", "https://openai.com/news", "en", "news", "high", 15),
    ("Google DeepMind", "rss", "https://deepmind.google/blog/rss.xml", "https://deepmind.google/discover/blog", "en", "news", "high", 15),
    ("Google AI Blog", "rss", "https://blog.google/technology/ai/rss/", "https://blog.google/technology/ai", "en", "news", "high", 15),
    ("Hugging Face Blog", "rss", "https://huggingface.co/blog/feed.xml", "https://huggingface.co/blog", "en", "news", "high", 15),
    ("Microsoft AI Blog", "rss", "https://blogs.microsoft.com/ai/feed/", "https://blogs.microsoft.com/ai", "en", "news", "high", 10),
    ("NVIDIA Blog", "rss", "https://blogs.nvidia.com/feed/", "https://blogs.nvidia.com", "en", "news", "medium", 10),
    # Médias anglophones
    ("The Verge AI", "rss", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "https://www.theverge.com/ai-artificial-intelligence", "en", "news", "high", 20),
    ("TechCrunch AI", "rss", "https://techcrunch.com/category/artificial-intelligence/feed/", "https://techcrunch.com/category/artificial-intelligence", "en", "news", "high", 20),
    ("VentureBeat AI", "rss", "https://venturebeat.com/category/ai/feed/", "https://venturebeat.com/category/ai", "en", "news", "medium", 20),
    ("MIT Technology Review AI", "rss", "https://www.technologyreview.com/topic/artificial-intelligence/feed", "https://www.technologyreview.com/topic/artificial-intelligence", "en", "news", "high", 15),
    ("Ars Technica AI", "rss", "https://arstechnica.com/ai/feed/", "https://arstechnica.com/ai", "en", "news", "high", 15),
    ("Wired AI", "rss", "https://www.wired.com/feed/tag/ai/latest/rss", "https://www.wired.com/tag/artificial-intelligence", "en", "news", "high", 15),
    # Médias francophones
    ("ActuIA", "rss", "https://www.actuia.com/feed/", "https://www.actuia.com", "fr", "news", "medium", 20),
    ("Le Monde Informatique IA", "rss", "https://www.lemondeinformatique.fr/flux/donnees-ia.xml", "https://www.lemondeinformatique.fr", "fr", "news", "high", 15),
    ("Numerama", "rss", "https://www.numerama.com/feed/", "https://www.numerama.com", "fr", "news", "medium", 20),
    ("Siècle Digital", "rss", "https://siecledigital.fr/feed/", "https://siecledigital.fr", "fr", "news", "medium", 20),
    # Recherche
    ("arXiv cs.AI", "rss", "https://rss.arxiv.org/rss/cs.AI", "https://arxiv.org/list/cs.AI/recent", "en", "news", "medium", 10),
    ("arXiv cs.CL", "rss", "https://rss.arxiv.org/rss/cs.CL", "https://arxiv.org/list/cs.CL/recent", "en", "news", "medium", 10),
    ("arXiv cs.LG", "rss", "https://rss.arxiv.org/rss/cs.LG", "https://arxiv.org/list/cs.LG/recent", "en", "news", "medium", 10),
    # Communautés
    ("Hacker News (IA)", "hn_api", "https://hn.algolia.com/api/v1/search_by_date?tags=story&query=AI%20OR%20LLM%20OR%20GPT%20OR%20Claude%20OR%20Gemini&numericFilters=points%3E60", "https://news.ycombinator.com", "en", "news", "medium", 25),
    ("Reddit r/MachineLearning", "rss", "https://www.reddit.com/r/MachineLearning/top/.rss?t=day", "https://www.reddit.com/r/MachineLearning", "en", "news", "low", 10),
    # Outils IA
    ("Product Hunt IA", "rss", "https://www.producthunt.com/feed?category=artificial-intelligence", "https://www.producthunt.com/topics/artificial-intelligence", "en", "tools", "medium", 20),
    ("Show HN (IA)", "hn_api", "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&query=AI%20OR%20LLM%20OR%20agent&numericFilters=points%3E25", "https://news.ycombinator.com/show", "en", "tools", "medium", 20),
    ("Hugging Face modèles tendance", "hf_api", "https://huggingface.co/api/models?sort=trendingScore&limit=15", "https://huggingface.co/models", "en", "tools", "high", 15),
    ("Hugging Face Spaces tendance", "hf_spaces", "https://huggingface.co/api/spaces?sort=trendingScore&limit=15", "https://huggingface.co/spaces", "en", "tools", "medium", 15),
    ("GitHub dépôts IA montants", "github_api", "https://api.github.com/search/repositories?q=topic%3Allm%20created%3A%3E{since_30d}%20stars%3A%3E200&sort=stars&order=desc&per_page=20", "https://github.com/topics/llm", "en", "tools", "medium", 15),
]


def seed_sources() -> int:
    """Ajoute les sources absentes ; ne modifie jamais une source existante."""
    added = 0
    with session_scope() as s:
        existing = set(s.scalars(select(Source.feed_url)))
        for name, typ, url, site, lang, cat, rel, max_items in SEED:
            if url in existing:
                continue
            s.add(Source(name=name, type=typ, feed_url=url, site_url=site, language=lang,
                         category=cat, reliability=rel, max_items=max_items))
            added += 1
    return added
