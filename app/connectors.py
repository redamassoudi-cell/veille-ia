"""Connecteurs de collecte : RSS, Hacker News, Hugging Face, GitHub.

Règles communes (voir 03_security.md) :
* https seulement, refus des adresses privées, de bouclage et de métadonnées (anti SSRF) ;
* respect de robots.txt, User Agent explicite, délai entre requêtes d'un même domaine ;
* délai d'attente 15 s, taille plafonnée à 5 Mo.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
import threading
import time
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import httpx

from .config import settings

log = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
TIMEOUT = httpx.Timeout(15.0)
MIN_DELAY_PER_DOMAIN = 5.0
TRACKING_PARAMS = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|ref_src|igshid|ocid)")


@dataclass
class RawItem:
    url: str
    title: str
    published_at: datetime | None = None
    author: str | None = None
    content_text: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class FetchResult:
    items: list[RawItem]
    etag: str | None = None
    last_modified: str | None = None
    not_modified: bool = False


class UnsafeUrlError(ValueError):
    pass


# Garde-fou SSRF ---------------------------------------------------------------

def assert_public_https(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise UnsafeUrlError("Seules les adresses https publiques sont acceptées.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"Nom de domaine introuvable : {parts.hostname}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                or ip.is_multicast or ip.is_unspecified):
            raise UnsafeUrlError(f"Adresse non publique refusée : {parts.hostname}")


# Politesse : robots.txt et délai par domaine --------------------------------

_robots_cache: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None]] = {}
_last_hit: dict[str, float] = {}
_lock = threading.Lock()


def _wait_turn(host: str) -> None:
    with _lock:
        last = _last_hit.get(host, 0.0)
        wait = MIN_DELAY_PER_DOMAIN - (time.monotonic() - last)
        _last_hit[host] = time.monotonic() + max(wait, 0)
    if wait > 0:
        time.sleep(wait)


def robots_allows(client: httpx.Client, url: str) -> bool:
    parts = urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    cached = _robots_cache.get(base)
    if cached is None or time.time() - cached[0] > 86400:
        parser: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
        try:
            r = client.get(base + "/robots.txt")
            if r.status_code == 200:
                parser.parse(r.text.splitlines())
            elif r.status_code in (401, 403):
                parser.disallow_all = True
            else:
                parser = None  # pas de robots.txt : tout est permis
        except httpx.HTTPError:
            parser = None
        _robots_cache[base] = (time.time(), parser)
        cached = _robots_cache[base]
    parser = cached[1]
    return True if parser is None else parser.can_fetch(settings.user_agent, url)


def make_client() -> httpx.Client:
    return httpx.Client(
        timeout=TIMEOUT,
        follow_redirects=False,
        headers={"User-Agent": settings.user_agent, "Accept-Language": "fr,en;q=0.8"},
    )


def safe_get(client: httpx.Client, url: str, headers: dict | None = None, check_robots: bool = True) -> httpx.Response:
    """GET avec contrôles SSRF à chaque redirection, robots.txt, délai et taille max."""
    for _ in range(5):
        assert_public_https(url)
        if check_robots and not robots_allows(client, url):
            raise PermissionError(f"robots.txt interdit {url}")
        _wait_turn(urlsplit(url).hostname or "")
        with client.stream("GET", url, headers=headers or {}) as r:
            if r.is_redirect and "location" in r.headers:
                url = str(r.url.join(r.headers["location"]))
                continue
            chunks, size = [], 0
            for chunk in r.iter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("Réponse trop volumineuse")
                chunks.append(chunk)
            # Le corps est déjà décompressé : on retire les en têtes d'encodage.
            headers_out = {k: v for k, v in r.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
            resp = httpx.Response(r.status_code, headers=headers_out, content=b"".join(chunks), request=r.request)
            return resp
    raise ValueError("Trop de redirections")


# Utilitaires ---------------------------------------------------------------

def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)]
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, urlencode(query), ""))


_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def html_to_text(html: str) -> str:
    return _WS.sub(" ", unescape(_TAG.sub(" ", html or ""))).strip()


def _parse_date(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, time.struct_time):
        return datetime(*value[:6], tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(str(value))
        except (TypeError, ValueError):
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# Connecteurs ---------------------------------------------------------------

def fetch_rss(client: httpx.Client, url: str, etag: str | None, last_modified: str | None, max_items: int) -> FetchResult:
    headers = {}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    r = safe_get(client, url, headers)
    if r.status_code == 304:
        return FetchResult([], etag, last_modified, not_modified=True)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    items = []
    for e in feed.entries[:max_items]:
        link = e.get("link")
        title = html_to_text(e.get("title", ""))
        if not link or not title:
            continue
        body = ""
        if e.get("content"):
            body = e.content[0].get("value", "")
        body = body or e.get("summary", "")
        items.append(RawItem(
            url=link, title=title,
            published_at=_parse_date(e.get("published_parsed") or e.get("updated_parsed")),
            author=e.get("author"), content_text=html_to_text(body)[:20000],
        ))
    return FetchResult(items, r.headers.get("etag"), r.headers.get("last-modified"))


def fetch_hn(client: httpx.Client, url: str, max_items: int) -> FetchResult:
    r = safe_get(client, url, check_robots=False)  # API publique documentée
    r.raise_for_status()
    items = []
    for h in r.json().get("hits", [])[:max_items]:
        hn_link = f"https://news.ycombinator.com/item?id={h['objectID']}"
        items.append(RawItem(
            url=h.get("url") or hn_link, title=h.get("title") or "",
            published_at=_parse_date(h.get("created_at")), author=h.get("author"),
            content_text=html_to_text(h.get("story_text") or "")[:5000],
            extra={"points": h.get("points"), "comments": h.get("num_comments"), "discussion": hn_link},
        ))
    return FetchResult([i for i in items if i.title])


def fetch_hf_models(client: httpx.Client, url: str, max_items: int, spaces: bool = False) -> FetchResult:
    r = safe_get(client, url, check_robots=False)
    r.raise_for_status()
    items = []
    for m in r.json()[:max_items]:
        mid = m.get("id") or m.get("modelId")
        if not mid:
            continue
        base = "https://huggingface.co/spaces/" if spaces else "https://huggingface.co/"
        tags = ", ".join((m.get("tags") or [])[:8])
        desc = (m.get("cardData") or {}).get("short_description") or ""
        kind = "Space" if spaces else "Modèle"
        text = (f"{kind} Hugging Face tendance. Likes : {m.get('likes', 0)}. "
                f"Tâche : {m.get('pipeline_tag') or m.get('sdk') or 'n.c.'}. Étiquettes : {tags}. {desc}")
        items.append(RawItem(
            url=base + mid, title=f"{mid} ({kind.lower()} Hugging Face)",
            published_at=_parse_date(m.get("lastModified") or m.get("createdAt")) or datetime.now(timezone.utc),
            content_text=text, extra={"likes": m.get("likes")},
        ))
    return FetchResult(items)


def fetch_github(client: httpx.Client, url: str, max_items: int) -> FetchResult:
    since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
    url = url.replace("{since_30d}", since)
    r = safe_get(client, url, headers={"Accept": "application/vnd.github+json"}, check_robots=False)
    r.raise_for_status()
    items = []
    for repo in r.json().get("items", [])[:max_items]:
        text = (f"Dépôt GitHub open source. Étoiles : {repo.get('stargazers_count')}. "
                f"Langage : {repo.get('language') or 'n.c.'}. Sujets : {', '.join(repo.get('topics', [])[:8])}. "
                f"Description : {repo.get('description') or ''}")
        items.append(RawItem(
            url=repo["html_url"], title=f"{repo['full_name']} : {(repo.get('description') or '')[:120]}",
            published_at=_parse_date(repo.get("created_at")), author=(repo.get("owner") or {}).get("login"),
            content_text=text, extra={"stars": repo.get("stargazers_count")},
        ))
    return FetchResult(items)


def fetch_source(client: httpx.Client, source) -> FetchResult:
    if source.type == "rss":
        return fetch_rss(client, source.feed_url, source.etag, source.last_modified, source.max_items)
    if source.type == "hn_api":
        return fetch_hn(client, source.feed_url, source.max_items)
    if source.type == "hf_api":
        return fetch_hf_models(client, source.feed_url, source.max_items)
    if source.type == "hf_spaces":
        return fetch_hf_models(client, source.feed_url, source.max_items, spaces=True)
    if source.type == "github_api":
        return fetch_github(client, source.feed_url, source.max_items)
    raise ValueError(f"Type de source inconnu : {source.type}")


def fetch_full_text(client: httpx.Client, url: str) -> str:
    """Texte principal d'une page (trafilatura). Vide si interdit ou en échec."""
    try:
        import trafilatura
        r = safe_get(client, url)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        return (trafilatura.extract(r.text, include_comments=False, include_tables=False) or "")[:20000]
    except Exception as exc:  # noqa: BLE001 : une page en échec ne bloque pas la collecte
        log.info("Texte complet indisponible pour %s : %s", url, exc)
        return ""
