"""Application web : site public, API JSON, flux RSS et administration."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import threading
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import selectinload

from . import pipeline, scheduler
from .config import THEMES, settings
from .connectors import UnsafeUrlError, assert_public_https
from .db import (Article, AuditLog, Digest, DigestItem, LlmCall, PipelineRun, Source, Topic,
                 init_db, session_scope, utcnow)
from .sources_seed import seed_sources

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("veille")
BASE = Path(__file__).parent
TZ = pipeline.TZ

SECRET = settings.secret_key or secrets.token_hex(32)
if not settings.secret_key:
    log.warning("SECRET_KEY absente : les sessions admin seront perdues à chaque redémarrage.")
signer = URLSafeTimedSerializer(SECRET, salt="admin-session")
SESSION_MAX_AGE = 8 * 3600


def _bootstrap() -> None:
    try:
        with session_scope() as s:
            has_digest = s.scalar(select(func.count(Digest.id))) > 0
        if not has_digest and settings.anthropic_api_key:
            log.info("Aucune revue : lancement d'un premier cycle complet")
            pipeline.run_task("full_cycle", pipeline.full_cycle)
    except Exception:  # noqa: BLE001
        log.exception("Premier cycle en échec")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    added = seed_sources()
    log.info("Base prête, %s source(s) ajoutée(s)", added)
    scheduler.start()
    if settings.scheduler_enabled:
        threading.Thread(target=_bootstrap, daemon=True).start()
    yield
    scheduler.shutdown()


app = FastAPI(title=settings.site_name, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def date_fr(d) -> str:
    if d is None:
        return ""
    if isinstance(d, datetime):
        d = d.astimezone(TZ)
        return f"{d.day} {MOIS[d.month - 1]} {d.year} à {d.hour} h {d.minute:02d}"
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def short_date(d) -> str:
    if d is None:
        return ""
    d = d.astimezone(TZ) if isinstance(d, datetime) else d
    return f"{d.day:02d}/{d.month:02d}"


templates.env.filters["date_fr"] = date_fr
templates.env.filters["short_date"] = short_date
templates.env.globals.update(site_name=settings.site_name, themes=THEMES, public_url=settings.public_url)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    if request.url.path.startswith("/admin"):
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        resp.headers["Cache-Control"] = "no-store"
    return resp


# Requêtes communes -------------------------------------------------------------

def _digest_query():
    return select(Digest).options(
        selectinload(Digest.items).selectinload(DigestItem.topic)
        .selectinload(Topic.articles).selectinload(Article.source))


def latest_published(s) -> Digest | None:
    return s.scalar(_digest_query().where(Digest.status == "published", Digest.type == "daily")
                    .order_by(Digest.period_start.desc()).limit(1))


def digest_sections(d: Digest) -> dict:
    visible = [i for i in d.items if i.topic.status != "hidden" and i.topic.summary_fr]
    by_theme: dict[str, list] = {}
    for i in visible:
        if i.section == "theme":
            by_theme.setdefault(i.topic.themes[0] if i.topic.themes else "usages", []).append(i)
    return {
        "essential": [i for i in visible if i.section == "essential"],
        "by_theme": {k: by_theme[k] for k in THEMES if k in by_theme},
        "tools": [i for i in visible if i.section == "tools"],
    }


def topic_json(t: Topic, full: bool = False) -> dict:
    data = {"slug": t.slug, "kind": t.kind, "title": t.title_fr, "summary": t.summary_fr,
            "themes": t.themes, "importance": t.importance,
            "sources_count": len({a.source_id for a in t.articles})}
    if full:
        data.update(key_points=t.key_points, why_it_matters=t.why_it_matters,
                    first_seen_at=t.first_seen_at.isoformat(), updated_at=t.last_article_at.isoformat(),
                    sources=[{"name": a.source.name, "url": a.url, "language": a.language,
                              "published_at": a.published_at.isoformat() if a.published_at else None}
                             for a in t.articles])
    return data


# Pages publiques ---------------------------------------------------------------

@app.get("/healthz")
def healthz():
    with session_scope() as s:
        s.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with session_scope() as s:
        d = latest_published(s)
        if d:
            return templates.TemplateResponse(request, "digest.html", {"d": d, "sec": digest_sections(d), "is_home": True})
        recent = list(s.scalars(select(Topic).options(selectinload(Topic.articles))
                                .where(Topic.status == "active", Topic.summary_fr.is_not(None))
                                .order_by(Topic.last_article_at.desc()).limit(20)))
        return templates.TemplateResponse(request, "empty.html", {"recent": recent})


@app.get("/revue/{day}", response_class=HTMLResponse)
def digest_page(request: Request, day: date):
    with session_scope() as s:
        d = s.scalar(_digest_query().where(Digest.period_start == day, Digest.type == "daily",
                                           Digest.status == "published"))
        if not d:
            raise HTTPException(404, "Aucune revue pour cette date.")
        return templates.TemplateResponse(request, "digest.html", {"d": d, "sec": digest_sections(d), "is_home": False})


@app.get("/sujet/{slug}", response_class=HTMLResponse)
def topic_page(request: Request, slug: str):
    with session_scope() as s:
        t = s.scalar(select(Topic).options(selectinload(Topic.articles).selectinload(Article.source))
                     .where(Topic.slug == slug, Topic.status != "hidden", Topic.summary_fr.is_not(None)))
        if not t:
            raise HTTPException(404, "Sujet introuvable.")
        related = []
        if t.themes:
            related = list(s.scalars(select(Topic).where(
                Topic.id != t.id, Topic.status == "active", Topic.summary_fr.is_not(None),
                Topic.themes.contains([t.themes[0]])).order_by(Topic.last_article_at.desc()).limit(5)))
        return templates.TemplateResponse(request, "topic.html", {"t": t, "related": related})


def _search(s, q: str | None, theme: str | None, kind: str | None, page: int, per_page: int):
    stmt = select(Topic).options(selectinload(Topic.articles)).where(
        Topic.status == "active", Topic.summary_fr.is_not(None))
    if q:
        doc = func.to_tsvector("french", func.coalesce(Topic.title_fr, "") + " " + func.coalesce(Topic.summary_fr, ""))
        stmt = stmt.where(or_(doc.op("@@")(func.websearch_to_tsquery("french", q)),
                              Topic.title_fr.ilike(f"%{q[:80]}%")))
    if theme in THEMES:
        stmt = stmt.where(Topic.themes.contains([theme]))
    if kind in ("news", "tool"):
        stmt = stmt.where(Topic.kind == kind)
    total = s.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(s.scalars(stmt.order_by(Topic.last_article_at.desc()).offset((page - 1) * per_page).limit(per_page)))
    return total, rows


@app.get("/archive", response_class=HTMLResponse)
def archive(request: Request, q: str | None = None, theme: str | None = None, page: int = Query(1, ge=1, le=500)):
    with session_scope() as s:
        total, rows = _search(s, q, theme, None, page, 20)
        digests = list(s.scalars(select(Digest).where(Digest.status == "published")
                                 .order_by(Digest.period_start.desc()).limit(30)))
        return templates.TemplateResponse(request, "archive.html", {
            "rows": rows, "total": total, "q": q or "", "theme": theme or "", "page": page, "digests": digests})


@app.get("/outils", response_class=HTMLResponse)
def tools_page(request: Request, page: int = Query(1, ge=1, le=500)):
    with session_scope() as s:
        total, rows = _search(s, None, None, "tool", page, 24)
        return templates.TemplateResponse(request, "tools.html", {"rows": rows, "total": total, "page": page})


@app.get("/a-propos", response_class=HTMLResponse)
def about(request: Request):
    with session_scope() as s:
        sources = list(s.scalars(select(Source).where(Source.status != "suspended").order_by(Source.category, Source.name)))
    return templates.TemplateResponse(request, "about.html", {"sources": sources})


@app.get("/feed.xml")
def feed():
    with session_scope() as s:
        ds = list(s.scalars(_digest_query().where(Digest.status == "published")
                            .order_by(Digest.period_start.desc()).limit(20)))
        items = []
        for d in ds:
            sec = digest_sections(d)
            body = "".join(f"<h3>{escape(i.topic.title_fr or '')}</h3><p>{escape(i.topic.summary_fr or '')}</p>"
                           for i in sec["essential"])
            link = f"{settings.public_url}/revue/{d.period_start.isoformat()}"
            pub = (d.published_at or d.created_at).strftime("%a, %d %b %Y %H:%M:%S +0000")
            items.append(f"<item><title>Revue IA du {escape(date_fr(d.period_start))}</title><link>{link}</link>"
                         f"<guid>{link}</guid><pubDate>{pub}</pubDate><description>{escape(body)}</description></item>")
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{escape(settings.site_name)}</title>'
           f"<link>{settings.public_url}</link><description>Revue quotidienne de l'actualité IA</description>"
           f"<language>fr</language>{''.join(items)}</channel></rss>")
    return Response(xml, media_type="application/rss+xml; charset=utf-8")


# API JSON ------------------------------------------------------------------------

def api_error(status: int, code: str, message: str):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.get("/api/v1/themes")
def api_themes():
    return [{"slug": k, "label": v} for k, v in THEMES.items()]


@app.get("/api/v1/digests")
def api_digests(page: int = Query(1, ge=1, le=500)):
    with session_scope() as s:
        ds = list(s.scalars(select(Digest).where(Digest.status == "published")
                            .order_by(Digest.period_start.desc()).offset((page - 1) * 20).limit(20)))
        return {"page": page, "results": [{"type": d.type, "date": d.period_start.isoformat(),
                                           "published_at": d.published_at.isoformat() if d.published_at else None}
                                          for d in ds]}


@app.get("/api/v1/digests/{day}")
def api_digest(day: date):
    with session_scope() as s:
        d = s.scalar(_digest_query().where(Digest.period_start == day, Digest.status == "published"))
        if not d:
            return api_error(404, "not_found", "Aucune revue pour cette date.")
        sec = digest_sections(d)
        return {
            "type": d.type, "date": d.period_start.isoformat(),
            "published_at": d.published_at.isoformat() if d.published_at else None,
            "intro": d.intro_fr, "stats": {"articles": d.articles_count, "topics": len(d.items)},
            "essential": [dict(topic_json(i.topic), rank=n + 1, is_update=i.is_update) for n, i in enumerate(sec["essential"])],
            "by_theme": {k: [topic_json(i.topic) for i in v] for k, v in sec["by_theme"].items()},
            "tools": [topic_json(i.topic) for i in sec["tools"]],
        }


@app.get("/api/v1/topics/{slug}")
def api_topic(slug: str):
    with session_scope() as s:
        t = s.scalar(select(Topic).options(selectinload(Topic.articles).selectinload(Article.source))
                     .where(Topic.slug == slug, Topic.status != "hidden", Topic.summary_fr.is_not(None)))
        if not t:
            return api_error(404, "not_found", "Sujet introuvable.")
        return topic_json(t, full=True)


@app.get("/api/v1/search")
def api_search(q: str | None = None, theme: str | None = None, kind: str | None = None,
               page: int = Query(1, ge=1, le=500), per_page: int = Query(20, ge=1, le=50)):
    with session_scope() as s:
        total, rows = _search(s, q, theme, kind, page, per_page)
        return {"total": total, "page": page, "per_page": per_page,
                "results": [dict(topic_json(t), date=t.last_article_at.date().isoformat()) for t in rows]}


# Administration ------------------------------------------------------------------

_login_attempts: dict[str, list[float]] = defaultdict(list)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def csrf_for(token: str) -> str:
    return hmac.new(SECRET.encode(), b"csrf:" + token.encode(), hashlib.sha256).hexdigest()


def admin_session(request: Request) -> str:
    tok = request.cookies.get("adm")
    if not tok:
        raise HTTPException(303, headers={"Location": "/admin/login"})
    try:
        signer.loads(tok, max_age=SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        raise HTTPException(303, headers={"Location": "/admin/login"})
    return tok


def check_csrf(request: Request, csrf: str = Form(...), tok: str = Depends(admin_session)) -> str:
    if not hmac.compare_digest(csrf, csrf_for(tok)):
        raise HTTPException(403, "Jeton CSRF invalide.")
    return tok


def audit(action: str, entity: str, entity_id, detail: dict | None = None) -> None:
    with session_scope() as s:
        s.add(AuditLog(action=action, entity=entity, entity_id=str(entity_id), detail=detail or {}))


@app.get("/admin/login", response_class=HTMLResponse)
def login_form(request: Request):
    return templates.TemplateResponse(request, "admin_login.html", {"error": None,
                                                                    "configured": bool(settings.admin_password)})


@app.post("/admin/login")
def login(request: Request, password: str = Form(...)):
    ip = _client_ip(request)
    now = time.time()
    _login_attempts[ip] = [t for t in _login_attempts[ip] if now - t < 900]
    if len(_login_attempts[ip]) >= 5:
        return templates.TemplateResponse(request, "admin_login.html", {
            "error": "Trop de tentatives. Réessaie dans 15 minutes.", "configured": True}, status_code=429)
    ok = bool(settings.admin_password) and hmac.compare_digest(
        password.encode(), settings.admin_password.encode())
    if not ok:
        _login_attempts[ip].append(now)
        audit("login_failed", "admin", ip)
        return templates.TemplateResponse(request, "admin_login.html", {
            "error": "Mot de passe incorrect.", "configured": bool(settings.admin_password)}, status_code=401)
    _login_attempts.pop(ip, None)
    audit("login", "admin", ip)
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie("adm", signer.dumps(secrets.token_hex(16)), max_age=SESSION_MAX_AGE, httponly=True,
                    secure=settings.public_url.startswith("https"), samesite="strict")
    return resp


@app.post("/admin/logout")
def logout(_tok: str = Depends(check_csrf)):
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie("adm")
    return resp


@app.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request, tok: str = Depends(admin_session)):
    since = utcnow() - timedelta(hours=24)
    with session_scope() as s:
        draft = s.scalar(_digest_query().where(Digest.status == "draft").order_by(Digest.period_start.desc()).limit(1))
        last = latest_published(s)
        runs = list(s.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(15)))
        sources = list(s.scalars(select(Source).order_by(Source.category, Source.name)))
        counts = dict(s.execute(select(Article.source_id, func.count(Article.id))
                                .where(Article.fetched_at >= utcnow() - timedelta(days=7))
                                .group_by(Article.source_id)).all())
        review = list(s.scalars(select(Topic).where(Topic.status == "review")
                                .order_by(Topic.last_article_at.desc()).limit(20)))
        cost_24h = float(s.scalar(select(func.coalesce(func.sum(LlmCall.cost_usd), 0)).where(LlmCall.created_at >= since)))
        calls_24h = s.scalar(select(func.count(LlmCall.id)).where(LlmCall.created_at >= since))
        arts_24h = s.scalar(select(func.count(Article.id)).where(Article.fetched_at >= since))
        return templates.TemplateResponse(request, "admin.html", {
            "draft": draft, "draft_sec": digest_sections(draft) if draft else None, "last": last,
            "runs": runs, "sources": sources, "counts": counts, "review": review,
            "cost_24h": cost_24h, "calls_24h": calls_24h, "arts_24h": arts_24h,
            "budget": settings.daily_budget_usd, "jobs": scheduler.jobs(), "csrf": csrf_for(tok),
            "has_key": bool(settings.anthropic_api_key),
        })


TASKS = {
    "collect": pipeline.collect, "process": pipeline.process, "compose": pipeline.compose,
    "publish": pipeline.publish, "full_cycle": pipeline.full_cycle,
}


@app.post("/admin/run/{task}")
def admin_run(task: str, _tok: str = Depends(check_csrf)):
    if task not in TASKS:
        raise HTTPException(404)
    audit("run", "task", task)
    threading.Thread(target=pipeline.run_task, args=(task, TASKS[task]), daemon=True).start()
    return RedirectResponse("/admin?started=" + task, status_code=303)


@app.post("/admin/digest/{digest_id}/{action}")
def admin_digest(digest_id: int, action: str, _tok: str = Depends(check_csrf)):
    with session_scope() as s:
        d = s.get(Digest, digest_id)
        if not d:
            raise HTTPException(404)
        if action == "publish":
            pass
        elif action == "block":
            d.status = "blocked"
        elif action == "unblock":
            d.status = "draft"
        else:
            raise HTTPException(400)
        day = d.period_start
    if action == "publish":
        pipeline.run_task("publish", lambda st: pipeline.publish(st, force_day=day))
    audit(action, "digest", digest_id)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/topic/{topic_id}/edit")
def admin_topic_edit(topic_id: int, title: str = Form(...), summary: str = Form(...), _tok: str = Depends(check_csrf)):
    with session_scope() as s:
        t = s.get(Topic, topic_id)
        if not t:
            raise HTTPException(404)
        before = {"title": t.title_fr, "summary": t.summary_fr}
        t.title_fr, t.summary_fr = title.strip()[:200], summary.strip()[:2000]
        t.edited_by_admin, t.needs_summary = True, False
        if t.status == "review":
            t.status, t.review_reason = "active", None
    audit("edit", "topic", topic_id, {"before": before})
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/topic/{topic_id}/{action}")
def admin_topic(topic_id: int, action: str, _tok: str = Depends(check_csrf)):
    with session_scope() as s:
        t = s.get(Topic, topic_id)
        if not t or action not in ("hide", "show"):
            raise HTTPException(404)
        t.status = "hidden" if action == "hide" else "active"
    audit(action, "topic", topic_id)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/sources/{source_id}/toggle")
def admin_source_toggle(source_id: int, _tok: str = Depends(check_csrf)):
    with session_scope() as s:
        src = s.get(Source, source_id)
        if not src:
            raise HTTPException(404)
        src.status = "active" if src.status == "suspended" else "suspended"
        src.consecutive_failures = 0
    audit("toggle", "source", source_id)
    return RedirectResponse("/admin#sources", status_code=303)


@app.post("/admin/sources/add")
def admin_source_add(name: str = Form(...), feed_url: str = Form(...), language: str = Form("en"),
                     category: str = Form("news"), tos_checked: str | None = Form(None),
                     _tok: str = Depends(check_csrf)):
    if not tos_checked:
        raise HTTPException(400, "Coche la vérification des conditions d'utilisation de la source.")
    try:
        assert_public_https(feed_url)
    except UnsafeUrlError as exc:
        raise HTTPException(400, str(exc))
    with session_scope() as s:
        if s.scalar(select(Source.id).where(Source.feed_url == feed_url)):
            raise HTTPException(400, "Cette source existe déjà.")
        s.add(Source(name=name.strip()[:100], type="rss", feed_url=feed_url, site_url=feed_url,
                     language="fr" if language == "fr" else "en",
                     category="tools" if category == "tools" else "news"))
    audit("add", "source", feed_url)
    return RedirectResponse("/admin#sources", status_code=303)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if exc.status_code == 303:
        return RedirectResponse(exc.headers["Location"], status_code=303)
    if request.url.path.startswith("/api/"):
        return api_error(exc.status_code, "not_found" if exc.status_code == 404 else "invalid_request", str(exc.detail))
    return templates.TemplateResponse(request, "error.html", {"code": exc.status_code, "message": exc.detail},
                                      status_code=exc.status_code)
