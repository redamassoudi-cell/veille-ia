from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import llm, pipeline
from app.connectors import FetchResult, RawItem
from app.db import Article, Digest, LlmCall, Source, Topic, session_scope
from app.sources_seed import seed_sources

NOW = datetime.now(timezone.utc)

FAKE_ITEMS = {
    "src-a": [
        RawItem("https://a.example/gpt6?utm_source=rss", "OpenAI dévoile GPT-6, son nouveau modèle", NOW - timedelta(hours=2), content_text="OpenAI a présenté GPT-6 " * 30),
        RawItem("https://a.example/chips", "Nvidia annonce une nouvelle puce pour l'IA", NOW - timedelta(hours=3), content_text="Nvidia puce " * 30),
        RawItem("https://a.example/sport", "Résultats du match de football", NOW - timedelta(hours=1), content_text="football " * 30),
        RawItem("https://a.example/old", "Vieil article", NOW - timedelta(days=10), content_text="vieux"),
    ],
    "src-b": [
        RawItem("https://b.example/gpt-6", "GPT-6 : OpenAI dévoile son nouveau modèle", NOW - timedelta(hours=1), content_text="GPT-6 OpenAI " * 30),
        RawItem("https://a.example/gpt6", "Doublon exact par URL", NOW, content_text="x"),
    ],
    "src-tools": [
        RawItem("https://github.com/acme/agentkit", "acme/agentkit : framework d'agents", NOW - timedelta(hours=5), content_text="Dépôt GitHub " * 10),
    ],
}


def fake_fetch(_client, source):
    return FetchResult(list(FAKE_ITEMS.get(source.name, [])))


def fake_call_json(step, model, system, user, fmt, out, effort="low", max_tokens=16000):
    import json, re
    with session_scope() as s:
        s.add(LlmCall(step=step, model=model, input_tokens=1000, output_tokens=100, cost_usd=0.01, ok=True))
    if step == "triage":
        docs = json.loads(re.search(r"<documents>\n(.*)\n</documents>", user, re.S).group(1))
        items = []
        for d in docs:
            t = d["title"].lower()
            relevant = "football" not in t
            ents = []
            if "gpt" in t or "openai" in t:
                ents = [{"name": "OpenAI", "kind": "organization"}, {"name": "GPT-6", "kind": "model"}]
            elif "nvidia" in t:
                ents = [{"name": "Nvidia", "kind": "organization"}]
            items.append({"article_id": d["article_id"], "relevant": relevant,
                          "kind": "tool" if d["source_category"] == "tools" else "news",
                          "themes": ["outils"] if d["source_category"] == "tools" else ["modeles"],
                          "importance": 90 if "gpt" in t else 60, "importance_reason": "Test.", "entities": ents})
        return out.model_validate({"items": items})
    if step == "summary":
        docs = json.loads(re.search(r"<documents>\n(.*)\n</documents>", user, re.S).group(1))
        return out.model_validate({
            "title_fr": "Titre — de test", "summary_fr": " ".join(["mot"] * 80),
            "key_points": ["Point un", "Point deux"], "why_it_matters": "Parce que.",
            "cited_article_ids": [docs[0]["article_id"]]})
    if step == "compose":
        ids = [int(line.split("|")[0]) for line in user.splitlines() if "|" in line]
        return out.model_validate({"intro_fr": "Intro du jour.", "essential_topic_ids": ids[:5]})
    raise AssertionError(step)


def setup_sources():
    with session_scope() as s:
        s.add_all([
            Source(name="src-a", type="rss", feed_url="https://a.example/feed", site_url="https://a.example", category="news", reliability="high"),
            Source(name="src-b", type="rss", feed_url="https://b.example/feed", site_url="https://b.example", category="news"),
            Source(name="src-tools", type="github_api", feed_url="https://api.github.com/x", site_url="https://github.com", category="tools"),
        ])


def test_full_cycle(monkeypatch):
    monkeypatch.setattr(pipeline, "fetch_source", fake_fetch)
    monkeypatch.setattr(llm, "call_json", fake_call_json)
    setup_sources()

    stats = pipeline.run_task("full_cycle", pipeline.full_cycle)
    assert stats["status"] == "success", stats
    assert stats["new"] == 5  # 7 éléments, moins le vieil article et le doublon d'URL
    assert stats["duplicates"] == 1

    with session_scope() as s:
        assert s.scalar(select(func.count()).where(Article.status == "rejected")) == 1
        topics = list(s.scalars(select(Topic)))
        gpt = [t for t in topics if any("gpt" in a.title.lower() for a in t.articles)]
        assert len(gpt) == 1 and len(gpt[0].articles) == 2  # regroupement des deux articles GPT-6
        assert gpt[0].importance == 93  # 90 + bonus 2 sources
        assert gpt[0].title_fr == "Titre, de test"  # pas de tiret de ponctuation
        d = s.scalar(select(Digest))
        assert d.status == "published"
        sections = {i.section for i in d.items}
        assert sections >= {"essential", "tools"}

    # Rejouer ne crée pas de doublon et ne republie pas
    stats2 = pipeline.run_task("full_cycle", pipeline.full_cycle)
    assert stats2["new"] == 0

    c = TestClient(__import__("app.main", fromlist=["app"]).app)
    r = c.get("/")
    assert r.status_code == 200 and "L'essentiel" in r.text and "Outils IA à essayer" in r.text
    with session_scope() as s:
        slug = gpt[0].slug
        day = s.scalar(select(Digest.period_start))
    assert c.get(f"/sujet/{slug}").status_code == 200
    assert c.get(f"/api/v1/digests/{day.isoformat()}").json()["essential"][0]["slug"]
    assert c.get("/api/v1/search?q=titre").json()["total"] >= 1
    assert c.get("/outils").status_code == 200
    assert c.get("/archive?q=test&theme=modeles").status_code == 200
    assert "<rss" in c.get("/feed.xml").text
    assert c.get("/api/v1/topics/inconnu").status_code == 404


def test_budget_blocks_llm(monkeypatch):
    monkeypatch.setattr(llm.settings.__class__, "daily_budget_usd", 0.0, raising=False)
    object.__setattr__(llm.settings, "daily_budget_usd", 0.0)
    try:
        import pytest
        with pytest.raises(llm.BudgetExceeded):
            llm.call_json("triage", "claude-opus-5-5", "s", "u", llm.TRIAGE_SCHEMA, llm.TriageResult)
    finally:
        object.__setattr__(llm.settings, "daily_budget_usd", 8.0)


def test_seed_is_idempotent():
    first = seed_sources()
    assert first > 20
    assert seed_sources() == 0


def test_admin_requires_login_and_csrf():
    from app.main import app
    c = TestClient(app)
    r = c.get("/admin", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/admin/login"
    assert c.post("/admin/login", data={"password": "faux"}).status_code == 401
    r = c.post("/admin/login", data={"password": "motdepasse-de-test"}, follow_redirects=False)
    assert r.status_code == 303
    assert c.get("/admin").status_code == 200
    assert c.post("/admin/run/collect", data={"csrf": "mauvais"}, follow_redirects=False).status_code == 403
