"""Pipeline de veille : collecter, trier, regrouper, résumer, composer, publier.

Chaque tâche est idempotente et protégée par un verrou PostgreSQL : deux exécutions
simultanées de la même tâche sont impossibles.
"""
from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from datetime import date, datetime, time as dtime, timedelta, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.orm import selectinload

from . import llm
from .config import settings
from .connectors import canonical_url, fetch_full_text, fetch_source, make_client
from .db import Article, Digest, DigestItem, PipelineRun, Source, Topic, engine, session_scope, utcnow

log = logging.getLogger(__name__)
TZ = ZoneInfo(settings.timezone)

TRIAGE_BATCH = 10
MAX_TRIAGE_PER_RUN = 300
MAX_SUMMARIES_PER_RUN = 60
SUMMARY_MIN_IMPORTANCE = 35
CLUSTER_WINDOW_H = 72
FRESHNESS_H = 36
MAX_AGE_DAYS = 3  # on ignore les articles publiés il y a plus de 3 jours
ESSENTIAL_MAX = 5
MAX_PER_THEME_ESSENTIAL = 2
TOOLS_MAX = 10
NEWS_MAX = 40

LOCK_IDS = {"collect": 101, "process": 102, "compose": 103, "publish": 104, "purge": 105}


# Exécution encadrée ----------------------------------------------------------

def run_task(task: str, fn: Callable[[dict], None]) -> dict:
    """Exécute fn sous verrou et trace l'exécution dans pipeline_runs."""
    stats: dict = {}
    with engine.connect() as lock_conn:
        got = lock_conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK_IDS.get(task, 199)}).scalar()
        if not got:
            log.info("Tâche %s déjà en cours, ignorée", task)
            return {"skipped": "already_running"}
        try:
            with session_scope() as s:
                run = PipelineRun(task=task)
                s.add(run)
                s.flush()
                run_id = run.id
            status, error = "success", None
            try:
                fn(stats)
                if stats.get("errors"):
                    status = "partial"
            except Exception as exc:  # noqa: BLE001
                log.exception("Échec de la tâche %s", task)
                status, error = "failed", f"{type(exc).__name__}: {exc}"[:2000]
            with session_scope() as s:
                s.execute(update(PipelineRun).where(PipelineRun.id == run_id).values(
                    status=status, finished_at=utcnow(), stats=stats, error=error))
            stats["status"] = status
            return stats
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_IDS.get(task, 199)})
            lock_conn.commit()


# Utilitaires -------------------------------------------------------------------

_WORD = re.compile(r"[a-z0-9]+")
STOP = set("""a an the of to in on for and or with by from at is are was be as its it this that new how why what
le la les de des du un une et ou en au aux pour par sur avec dans est son sa ses ce cette qui que""".split())


def tokens(title: str) -> set[str]:
    t = unicodedata.normalize("NFKD", title.lower()).encode("ascii", "ignore").decode()
    return {w for w in _WORD.findall(t) if w not in STOP and len(w) > 1}


def title_hash(title: str) -> int:
    key = " ".join(sorted(tokens(title)))
    return int.from_bytes(hashlib.sha1(key.encode()).digest()[:8], "big", signed=True)


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def slugify(value: str, suffix: int) -> str:
    v = unicodedata.normalize("NFKD", value.lower()).encode("ascii", "ignore").decode()
    v = re.sub(r"[^a-z0-9]+", "-", v).strip("-")[:70].strip("-")
    return f"{v or 'sujet'}-{suffix}"


def no_dash(text_: str) -> str:
    """Respecte la préférence éditoriale : pas de tiret comme ponctuation."""
    text_ = re.sub(r"\s*[—–]\s*", ", ", text_)
    return re.sub(r"\s+-\s+", ", ", text_)


def paris_today() -> date:
    return datetime.now(TZ).date()


# 1. Collecte -------------------------------------------------------------------

def collect(stats: dict) -> None:
    stats.update(sources=0, new=0, duplicates=0, errors=0, not_modified=0)
    cutoff = utcnow() - timedelta(days=MAX_AGE_DAYS)
    with session_scope() as s:
        sources = list(s.scalars(select(Source).where(Source.status != "suspended")))
    with make_client() as http:
        for src in sources:
            stats["sources"] += 1
            try:
                res = fetch_source(http, src)
            except Exception as exc:  # noqa: BLE001
                stats["errors"] += 1
                with session_scope() as s:
                    db_src = s.get(Source, src.id)
                    db_src.consecutive_failures += 1
                    db_src.last_error = f"{type(exc).__name__}: {exc}"[:500]
                    if db_src.consecutive_failures >= 5:
                        db_src.status = "degraded"
                log.warning("Source %s en échec : %s", src.name, exc)
                continue
            if res.not_modified:
                stats["not_modified"] += 1
            with session_scope() as s:
                db_src = s.get(Source, src.id)
                db_src.etag, db_src.last_modified = res.etag, res.last_modified
                db_src.last_success_at = utcnow()
                db_src.consecutive_failures = 0
                db_src.last_error = None
                if db_src.status == "degraded":
                    db_src.status = "active"
                for it in res.items:
                    if it.published_at and it.published_at < cutoff:
                        continue
                    canon = canonical_url(it.url)
                    th = title_hash(it.title)
                    dup = s.scalar(select(Article.id).where(or_(
                        Article.url_canonical == canon,
                        and_(Article.source_id == src.id, Article.title_hash == th,
                             Article.fetched_at >= utcnow() - timedelta(days=3)),
                    )).limit(1))
                    if dup:
                        stats["duplicates"] += 1
                        continue
                    content = it.content_text
                    if settings.fetch_full_text and src.type == "rss" and len(content) < 400:
                        content = fetch_full_text(http, it.url) or content
                    s.add(Article(
                        source_id=src.id, url=it.url, url_canonical=canon, title=it.title[:500],
                        author=(it.author or "")[:200] or None, published_at=it.published_at or utcnow(),
                        language=src.language, content_text=content, title_hash=th, status="extracted",
                    ))
                    s.flush()
                    stats["new"] += 1


# 2. Tri, regroupement, résumé ---------------------------------------------------

def triage(stats: dict) -> None:
    stats.setdefault("triaged", 0)
    with session_scope() as s:
        pending = list(s.scalars(
            select(Article).options(selectinload(Article.source))
            .where(Article.status == "extracted").order_by(Article.fetched_at).limit(MAX_TRIAGE_PER_RUN)))
    for i in range(0, len(pending), TRIAGE_BATCH):
        batch = pending[i:i + TRIAGE_BATCH]
        docs = [{
            "article_id": a.id, "source": a.source.name, "source_category": a.source.category,
            "date": a.published_at.isoformat() if a.published_at else None,
            "title": a.title, "text": " ".join((a.content_text or "").split()[:1500]),
        } for a in batch]
        try:
            result = llm.call_json("triage", settings.model_triage, llm.SYSTEM_TRIAGE,
                                   llm.documents_block(docs), llm.TRIAGE_SCHEMA, llm.TriageResult, effort="low")
        except llm.BudgetExceeded:
            stats["budget_exceeded"] = True
            return
        except llm.LlmError as exc:
            stats["errors"] = stats.get("errors", 0) + 1
            log.warning("Tri en échec : %s", exc)
            continue
        by_id = {it.article_id: it for it in result.items}
        with session_scope() as s:
            for a in batch:
                it = by_id.get(a.id)
                art = s.get(Article, a.id)
                if it is None:
                    continue  # sera retenté au prochain passage
                art.is_relevant = it.relevant
                art.kind = "tool" if it.kind == "tool" else "news"
                art.themes = [t for t in it.themes if t in llm.THEME_SLUGS][:3]
                art.importance = max(0, min(100, it.importance))
                art.importance_reason = it.importance_reason[:300]
                art.entities = [{"name": e.name[:80], "kind": e.kind} for e in it.entities[:12]]
                art.status = "triaged" if it.relevant else "rejected"
                stats["triaged"] += 1


def _entity_names(ents: list[dict]) -> set[str]:
    return {e["name"].lower() for e in ents if e.get("kind") in ("organization", "product", "model")}


def cluster(stats: dict) -> None:
    stats.setdefault("clustered", 0)
    stats.setdefault("new_topics", 0)
    since = utcnow() - timedelta(hours=CLUSTER_WINDOW_H)
    with session_scope() as s:
        arts = list(s.scalars(select(Article).options(selectinload(Article.source))
                              .where(Article.status == "triaged").order_by(Article.published_at)))
        topics = list(s.scalars(select(Topic).options(selectinload(Topic.articles))
                                .where(Topic.last_article_at >= since, Topic.status != "hidden")))
        topic_tokens = {t.id: set().union(*(tokens(a.title) for a in t.articles)) if t.articles else set()
                        for t in topics}
        for a in arts:
            a_tok, a_ent = tokens(a.title), _entity_names(a.entities)
            best, best_score = None, 0.0
            for t in topics:
                if t.kind != (a.kind or "news"):
                    continue
                j = jaccard(a_tok, topic_tokens.get(t.id, set()))
                shared = len(a_ent & _entity_names(t.entities))
                ok = j >= 0.5 or (shared >= 2 and j >= 0.2) or (shared >= 1 and j >= 0.35)
                score = j + 0.1 * shared
                if ok and score > best_score:
                    best, best_score = t, score
            if best is None:
                best = Topic(slug=f"tmp-{a.id}", kind=a.kind or "news", themes=[], entities=[], key_points=[],
                             first_seen_at=a.published_at or utcnow(), last_article_at=a.published_at or utcnow())
                s.add(best)
                s.flush()
                best.slug = slugify(a.title, best.id)
                topics.append(best)
                topic_tokens[best.id] = set()
                stats["new_topics"] += 1
            a.topic_id = best.id
            a.status = "clustered"
            best.articles.append(a)
            topic_tokens[best.id] |= a_tok
            # Agrégats du sujet
            known = {e["name"].lower() for e in best.entities}
            best.entities = best.entities + [e for e in a.entities if e["name"].lower() not in known][:20]
            best.themes = list(dict.fromkeys(best.themes + a.themes))[:3]
            n_sources = len({x.source_id for x in best.articles})
            best.importance = min(100, max(x.importance or 0 for x in best.articles) + min(10, 3 * (n_sources - 1)))
            pub = a.published_at or utcnow()
            if pub > best.last_article_at:
                best.last_article_at = pub
            if not best.edited_by_admin:
                best.needs_summary = True
            stats["clustered"] += 1


def _summary_problems(res: llm.TopicSummary, valid_ids: set[int]) -> list[str]:
    problems = []
    words = len(res.summary_fr.split())
    if not 45 <= words <= 150:
        problems.append(f"résumé de {words} mots")
    if not res.cited_article_ids or not set(res.cited_article_ids) <= valid_ids:
        problems.append("sources citées inconnues")
    blob = " ".join([res.title_fr, res.summary_fr, res.why_it_matters, *res.key_points])
    if re.search(r"https?://|www\.|@[a-z0-9-]+\.", blob, re.I):
        problems.append("lien ou adresse dans le texte")
    for quote in re.findall(r"[«\"“]([^»\"”]+)[»\"”]", blob):
        if len(quote.split()) > 25:
            problems.append("citation trop longue")
    return problems


def summarize(stats: dict) -> None:
    stats.setdefault("summarized", 0)
    stats.setdefault("to_review", 0)
    with session_scope() as s:
        todo = list(s.scalars(
            select(Topic).options(selectinload(Topic.articles).selectinload(Article.source))
            .where(Topic.needs_summary.is_(True), Topic.status != "hidden",
                   Topic.importance >= SUMMARY_MIN_IMPORTANCE,
                   Topic.last_article_at >= utcnow() - timedelta(hours=FRESHNESS_H + 12))
            .order_by(Topic.importance.desc()).limit(MAX_SUMMARIES_PER_RUN)))
    for t in todo:
        arts = sorted(t.articles, key=lambda a: -(a.importance or 0))[:6]
        docs = [{"article_id": a.id, "source": a.source.name, "language": a.language,
                 "date": a.published_at.isoformat() if a.published_at else None,
                 "title": a.title, "text": " ".join((a.content_text or "").split()[:1200])} for a in arts]
        prompt = (f"Type de sujet : {'outil' if t.kind == 'tool' else 'actualité'}.\n" + llm.documents_block(docs))
        result, problems = None, []
        for _attempt in range(2):
            try:
                result = llm.call_json("summary", settings.model_summary, llm.SYSTEM_SUMMARY, prompt,
                                       llm.SUMMARY_SCHEMA, llm.TopicSummary, effort="medium")
            except llm.BudgetExceeded:
                stats["budget_exceeded"] = True
                return
            except llm.LlmError as exc:
                problems = [str(exc)]
                result = None
                continue
            problems = _summary_problems(result, {a.id for a in arts})
            if not problems:
                break
        with session_scope() as s:
            topic = s.get(Topic, t.id)
            topic.needs_summary = False
            if result is None:
                topic.status, topic.review_reason = "review", "; ".join(problems)[:300]
                stats["to_review"] += 1
                continue
            topic.title_fr = no_dash(result.title_fr.strip())[:160]
            topic.summary_fr = no_dash(result.summary_fr.strip())
            topic.key_points = [no_dash(k.strip()) for k in result.key_points[:4]]
            topic.why_it_matters = no_dash(result.why_it_matters.strip())
            topic.summarized_at = utcnow()
            if problems:
                topic.status, topic.review_reason = "review", "; ".join(problems)[:300]
                stats["to_review"] += 1
            else:
                topic.status, topic.review_reason = "active", None
                stats["summarized"] += 1


def process(stats: dict) -> None:
    triage(stats)
    cluster(stats)
    summarize(stats)


# 3. Composition et publication --------------------------------------------------

def _publish_at(day: date) -> datetime:
    hh, mm = (int(x) for x in settings.publish_time.split(":"))
    return datetime.combine(day, dtime(hh, mm), TZ)


def compose(stats: dict, day: date | None = None, publish_now: bool = False) -> None:
    day = day or paris_today()
    since = utcnow() - timedelta(hours=FRESHNESS_H)
    with session_scope() as s:
        existing = s.scalar(select(Digest).where(Digest.type == "daily", Digest.period_start == day))
        if existing and existing.status in ("published", "blocked") and not publish_now:
            stats["skipped"] = f"revue du {day} déjà {existing.status}"
            return
        eligible = list(s.scalars(
            select(Topic).options(selectinload(Topic.articles).selectinload(Article.source))
            .where(Topic.status == "active", Topic.summary_fr.is_not(None), Topic.last_article_at >= since)
            .order_by(Topic.importance.desc())))
        # RM3 : un sujet déjà publié ne revient que s'il a du neuf.
        eligible = [t for t in eligible if t.last_published_at is None or t.last_article_at > t.last_published_at]
        news = [t for t in eligible if t.kind == "news"][:NEWS_MAX]
        tools = [t for t in eligible if t.kind == "tool"][:TOOLS_MAX]
        if not news and not tools:
            stats["skipped"] = "aucun sujet éligible"
            return

        def low_only(t: Topic) -> bool:  # RM5
            return all(a.source.reliability == "low" for a in t.articles)

        candidates = [t for t in news[:25] if not low_only(t)]
        intro, chosen_ids = None, []
        if candidates:
            listing = "\n".join(f"{t.id} | {t.title_fr} | {', '.join(t.themes)} | {t.importance}" for t in candidates)
            try:
                comp = llm.call_json("compose", settings.model_compose, llm.SYSTEM_COMPOSE,
                                     f"Date : {day.isoformat()}\nSujets :\n{listing}", llm.COMPOSE_SCHEMA,
                                     llm.DigestComposition, effort="medium", max_tokens=4000)
                intro, chosen_ids = no_dash(comp.intro_fr.strip()), comp.essential_topic_ids
            except (llm.LlmError, llm.BudgetExceeded) as exc:
                log.warning("Composition IA indisponible, repli sur le score : %s", exc)
        # RM2 : contrôle et complément par le score.
        by_id = {t.id: t for t in candidates}
        essential, per_theme = [], {}
        for tid in list(chosen_ids) + [t.id for t in candidates]:
            t = by_id.get(tid)
            if t is None or t in essential:
                continue
            main = t.themes[0] if t.themes else "autre"
            if per_theme.get(main, 0) >= MAX_PER_THEME_ESSENTIAL:
                continue
            essential.append(t)
            per_theme[main] = per_theme.get(main, 0) + 1
            if len(essential) >= ESSENTIAL_MAX:
                break
        rest = [t for t in news if t not in essential]

        if existing:
            existing.items.clear()
            s.flush()
            digest = existing
        else:
            digest = Digest(type="daily", period_start=day, scheduled_at=_publish_at(day))
            s.add(digest)
        digest.intro_fr = intro
        digest.status = "draft"
        digest.articles_count = sum(len(t.articles) for t in news + tools)
        pos = 0
        for section, group in (("essential", essential), ("theme", rest), ("tools", tools)):
            for t in group:
                pos += 1
                digest.items.append(DigestItem(topic_id=t.id, section=section, position=pos,
                                               is_update=t.last_published_at is not None))
        s.flush()
        stats.update(digest_id=digest.id, essential=len(essential), topics=len(news), tools=len(tools))
    if publish_now:
        publish(stats, force_day=day)


def publish(stats: dict, force_day: date | None = None) -> None:
    now = utcnow()
    with session_scope() as s:
        q = select(Digest).options(selectinload(Digest.items)).where(Digest.status == "draft")
        q = q.where(Digest.period_start == force_day) if force_day else q.where(Digest.scheduled_at <= now)
        published = 0
        for d in s.scalars(q):
            d.status, d.published_at = "published", now
            ids = [i.topic_id for i in d.items]
            if ids:
                s.execute(update(Topic).where(Topic.id.in_(ids)).values(last_published_at=now))
            published += 1
        stats["published"] = published


def purge(stats: dict) -> None:
    """Rétention : texte des articles effacé après 30 jours (droit d'auteur, sobriété)."""
    with session_scope() as s:
        res = s.execute(update(Article).where(Article.fetched_at < utcnow() - timedelta(days=30),
                                              Article.content_text.is_not(None)).values(content_text=None))
        stats["purged"] = res.rowcount


def full_cycle(stats: dict) -> None:
    """Pour démarrer : collecte, traitement, composition et publication immédiate."""
    collect(stats)
    process(stats)
    compose(stats, publish_now=True)
