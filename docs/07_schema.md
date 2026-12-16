# Schéma de données

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Ce document donne le schéma physique PostgreSQL et les contrats JSON (sorties de l'IA et réponses de l'API). Les choix sont expliqués dans [06_database.md](06_database.md). Il sert de référence pour la première migration ; ce n'est pas encore du code de production.

## 1. Schéma SQL (PostgreSQL 16)

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

/* Types énumérés */
CREATE TYPE source_type      AS ENUM ('rss', 'arxiv_api', 'hn_api', 'reddit_api', 'html');
CREATE TYPE source_status    AS ENUM ('active', 'degraded', 'suspended');
CREATE TYPE reliability      AS ENUM ('high', 'medium', 'low');
CREATE TYPE article_status   AS ENUM ('collected', 'extracted', 'triaged', 'clustered', 'rejected', 'error');
CREATE TYPE topic_status     AS ENUM ('active', 'review', 'hidden', 'closed');
CREATE TYPE digest_type      AS ENUM ('daily', 'weekly');
CREATE TYPE digest_status    AS ENUM ('draft', 'published', 'blocked', 'retracted');
CREATE TYPE digest_section   AS ENUM ('essential', 'theme');
CREATE TYPE subscriber_status AS ENUM ('pending', 'active', 'unsubscribed');
CREATE TYPE run_status       AS ENUM ('running', 'success', 'partial', 'failed');
CREATE TYPE entity_kind      AS ENUM ('organization', 'product', 'model', 'person', 'other');

/* Sources */
CREATE TABLE sources (
  id                   BIGSERIAL PRIMARY KEY,
  name                 TEXT NOT NULL,
  type                 source_type NOT NULL,
  feed_url             TEXT NOT NULL UNIQUE,
  site_url             TEXT NOT NULL,
  language             CHAR(2) NOT NULL,
  reliability          reliability NOT NULL DEFAULT 'medium',
  status               source_status NOT NULL DEFAULT 'active',
  fetch_interval_min   INTEGER NOT NULL DEFAULT 120 CHECK (fetch_interval_min >= 30),
  etag                 TEXT,
  last_modified        TEXT,
  last_success_at      TIMESTAMPTZ,
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  tos_checked_at       TIMESTAMPTZ,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

/* Thèmes (liste fermée) */
CREATE TABLE themes (
  id     SMALLSERIAL PRIMARY KEY,
  slug   TEXT NOT NULL UNIQUE,
  label  TEXT NOT NULL
);
INSERT INTO themes (slug, label) VALUES
  ('modeles', 'Modèles'), ('recherche', 'Recherche'), ('produits', 'Produits'),
  ('financement', 'Financement'), ('regulation', 'Régulation'),
  ('open-source', 'Open source'), ('securite-ia', 'Sécurité de l''IA'), ('usages', 'Usages');

/* Sujets */
CREATE TABLE topics (
  id               BIGSERIAL PRIMARY KEY,
  slug             TEXT NOT NULL UNIQUE,
  title_fr         TEXT,
  summary_fr       TEXT,
  key_points       JSONB NOT NULL DEFAULT '[]',
  why_it_matters   TEXT,
  importance       SMALLINT CHECK (importance BETWEEN 0 AND 100),
  status           topic_status NOT NULL DEFAULT 'active',
  review_reason    TEXT,
  edited_by_admin  BOOLEAN NOT NULL DEFAULT false,
  centroid         VECTOR(384),
  first_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_article_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  summarized_at    TIMESTAMPTZ,
  search_vector    TSVECTOR GENERATED ALWAYS AS (
                     to_tsvector('french', coalesce(title_fr, '') || ' ' || coalesce(summary_fr, ''))
                   ) STORED
);
CREATE INDEX topics_search_idx   ON topics USING GIN (search_vector);
CREATE INDEX topics_title_trgm   ON topics USING GIN (title_fr gin_trgm_ops);
CREATE INDEX topics_centroid_idx ON topics USING hnsw (centroid vector_cosine_ops);
CREATE INDEX topics_status_last  ON topics (status, last_article_at DESC);

/* Articles */
CREATE TABLE articles (
  id                 BIGSERIAL PRIMARY KEY,
  source_id          BIGINT NOT NULL REFERENCES sources(id),
  topic_id           BIGINT REFERENCES topics(id) ON DELETE SET NULL,
  url                TEXT NOT NULL,
  url_canonical      TEXT NOT NULL UNIQUE,
  title              TEXT NOT NULL,
  author             TEXT,
  published_at       TIMESTAMPTZ,
  fetched_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  language           CHAR(2),
  content_text       TEXT,
  content_simhash    BIGINT,
  status             article_status NOT NULL DEFAULT 'collected',
  is_relevant        BOOLEAN,
  importance         SMALLINT CHECK (importance BETWEEN 0 AND 100),
  importance_reason  TEXT,
  embedding          VECTOR(384),
  error              TEXT,
  content_purged_at  TIMESTAMPTZ
);
CREATE INDEX articles_source_pub   ON articles (source_id, published_at DESC);
CREATE INDEX articles_topic        ON articles (topic_id);
CREATE INDEX articles_status       ON articles (status);
CREATE INDEX articles_simhash      ON articles (content_simhash);
CREATE INDEX articles_embedding    ON articles USING hnsw (embedding vector_cosine_ops);

CREATE TABLE article_themes (
  article_id BIGINT   NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
  theme_id   SMALLINT NOT NULL REFERENCES themes(id),
  PRIMARY KEY (article_id, theme_id)
);

CREATE TABLE topic_themes (
  topic_id BIGINT   NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  theme_id SMALLINT NOT NULL REFERENCES themes(id),
  PRIMARY KEY (topic_id, theme_id)
);

CREATE TABLE entities (
  id    BIGSERIAL PRIMARY KEY,
  name  TEXT NOT NULL,
  kind  entity_kind NOT NULL,
  UNIQUE (name, kind)
);

CREATE TABLE article_entities (
  article_id BIGINT NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
  entity_id  BIGINT NOT NULL REFERENCES entities(id),
  PRIMARY KEY (article_id, entity_id)
);

/* Revues */
CREATE TABLE digests (
  id             BIGSERIAL PRIMARY KEY,
  type           digest_type NOT NULL,
  period_start   DATE NOT NULL,
  period_end     DATE NOT NULL,
  intro_fr       TEXT,
  status         digest_status NOT NULL DEFAULT 'draft',
  scheduled_at   TIMESTAMPTZ NOT NULL,
  published_at   TIMESTAMPTZ,
  articles_count INTEGER NOT NULL DEFAULT 0,
  cost_usd       NUMERIC(10, 4) NOT NULL DEFAULT 0,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (type, period_start)
);

CREATE TABLE digest_items (
  digest_id  BIGINT NOT NULL REFERENCES digests(id) ON DELETE CASCADE,
  topic_id   BIGINT NOT NULL REFERENCES topics(id),
  section    digest_section NOT NULL,
  position   SMALLINT NOT NULL,
  is_update  BOOLEAN NOT NULL DEFAULT false,
  PRIMARY KEY (digest_id, topic_id)
);

/* Newsletter */
CREATE TABLE subscribers (
  id                      BIGSERIAL PRIMARY KEY,
  email                   CITEXT NOT NULL UNIQUE,
  status                  subscriber_status NOT NULL DEFAULT 'pending',
  confirm_token_hash      TEXT,
  unsubscribe_token_hash  TEXT NOT NULL,
  consent_at              TIMESTAMPTZ NOT NULL,
  consent_ip_truncated    TEXT,
  confirmed_at            TIMESTAMPTZ,
  unsubscribed_at         TIMESTAMPTZ,
  wants_daily             BOOLEAN NOT NULL DEFAULT true,
  wants_weekly            BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE suppression_list (
  email_sha256  TEXT PRIMARY KEY,
  added_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE newsletter_sends (
  id                 BIGSERIAL PRIMARY KEY,
  digest_id          BIGINT NOT NULL REFERENCES digests(id),
  sent_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  recipients_count   INTEGER NOT NULL,
  provider_batch_id  TEXT,
  status             run_status NOT NULL
);

/* Exploitation */
CREATE TABLE pipeline_runs (
  id           BIGSERIAL PRIMARY KEY,
  task         TEXT NOT NULL,
  status       run_status NOT NULL DEFAULT 'running',
  started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at  TIMESTAMPTZ,
  stats        JSONB NOT NULL DEFAULT '{}',
  error        TEXT
);
CREATE INDEX pipeline_runs_task_started ON pipeline_runs (task, started_at DESC);

CREATE TABLE llm_calls (
  id                 BIGSERIAL PRIMARY KEY,
  run_id             BIGINT REFERENCES pipeline_runs(id) ON DELETE SET NULL,
  step               TEXT NOT NULL,
  model              TEXT NOT NULL,
  effort             TEXT,
  input_tokens       INTEGER NOT NULL,
  output_tokens      INTEGER NOT NULL,
  cache_read_tokens  INTEGER NOT NULL DEFAULT 0,
  cost_usd           NUMERIC(10, 5) NOT NULL,
  duration_ms        INTEGER NOT NULL,
  stop_reason        TEXT,
  ok                 BOOLEAN NOT NULL,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX llm_calls_created ON llm_calls (created_at);

CREATE TABLE settings (
  key         TEXT PRIMARY KEY,
  value       JSONB NOT NULL,
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

/* Administration */
CREATE TABLE admin_users (
  id               BIGSERIAL PRIMARY KEY,
  email            CITEXT NOT NULL UNIQUE,
  password_hash    TEXT,
  totp_secret_enc  BYTEA,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_login_at    TIMESTAMPTZ
);

CREATE TABLE webauthn_credentials (
  id             BYTEA PRIMARY KEY,
  admin_id       BIGINT NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
  public_key     BYTEA NOT NULL,
  sign_count     BIGINT NOT NULL DEFAULT 0,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE admin_sessions (
  token_hash   TEXT PRIMARY KEY,
  admin_id     BIGINT NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at   TIMESTAMPTZ NOT NULL
);

CREATE TABLE audit_logs (
  id          BIGSERIAL PRIMARY KEY,
  admin_id    BIGINT REFERENCES admin_users(id),
  action      TEXT NOT NULL,
  entity      TEXT NOT NULL,
  entity_id   TEXT NOT NULL,
  before      JSONB,
  after       JSONB,
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### Paramètres initiaux (`settings`)

| Clé | Valeur par défaut |
|---|---|
| `schedule.collect_cron` | `"0 0-22/2 * * *"` |
| `schedule.daily_publish` | `"07:00"` |
| `schedule.review_window_min` | `30` |
| `schedule.weekly_publish` | `"MON 08:00"` |
| `clustering.similarity_threshold` | `0.82` |
| `clustering.window_hours` | `72` |
| `digest.essential_max` | `5` |
| `digest.max_per_theme_in_essential` | `2` |
| `llm.model.triage` | `"claude-opus-5-5"` |
| `llm.model.summary` | `"claude-opus-5-5"` |
| `llm.model.compose` | `"claude-opus-5-5"` |
| `llm.daily_budget_usd` | `8` |

## 2. Contrats JSON des sorties de l'IA

Ces schémas sont passés tels quels dans `output_config.format` de l'API Claude, puis revalidés par Pydantic.

### 2.1 `TriageResult` (tri d'un lot d'articles)

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["items"],
  "properties": {
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["article_id", "relevant", "themes", "importance", "importance_reason", "entities"],
        "properties": {
          "article_id": { "type": "integer" },
          "relevant": { "type": "boolean" },
          "themes": {
            "type": "array",
            "items": { "enum": ["modeles", "recherche", "produits", "financement", "regulation", "open-source", "securite-ia", "usages"] }
          },
          "importance": { "type": "integer", "minimum": 0, "maximum": 100 },
          "importance_reason": { "type": "string", "maxLength": 200 },
          "entities": {
            "type": "array",
            "items": {
              "type": "object",
              "additionalProperties": false,
              "required": ["name", "kind"],
              "properties": {
                "name": { "type": "string" },
                "kind": { "enum": ["organization", "product", "model", "person", "other"] }
              }
            }
          }
        }
      }
    }
  }
}
```

### 2.2 `TopicSummary` (résumé d'un sujet)

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["title_fr", "summary_fr", "key_points", "why_it_matters", "cited_article_ids", "is_new_fact"],
  "properties": {
    "title_fr": { "type": "string", "maxLength": 140 },
    "summary_fr": { "type": "string", "maxLength": 900 },
    "key_points": { "type": "array", "maxItems": 4, "items": { "type": "string", "maxLength": 200 } },
    "why_it_matters": { "type": "string", "maxLength": 300 },
    "cited_article_ids": { "type": "array", "minItems": 1, "items": { "type": "integer" } },
    "is_new_fact": { "type": "boolean" }
  }
}
```

Contrôles du code après réception : 60 à 120 mots pour `summary_fr`, chaque `cited_article_ids` présent dans l'entrée, aucune citation de plus de 25 mots, aucun lien ni adresse email.

### 2.3 `DigestComposition` (composition de la revue)

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["intro_fr", "essential_topic_ids"],
  "properties": {
    "intro_fr": { "type": "string", "maxLength": 600 },
    "essential_topic_ids": { "type": "array", "maxItems": 5, "items": { "type": "integer" } }
  }
}
```

Le code vérifie ensuite les règles RM2 et RM5 du BRD et corrige l'ordre si besoin.

## 3. Contrats de l'API publique

### `GET /api/v1/digests/{date}`

```json
{
  "type": "daily",
  "date": "2027-03-12",
  "published_at": "2027-03-12T07:00:00+01:00",
  "intro": "Trois phrases d'introduction.",
  "stats": { "articles": 412, "topics": 34 },
  "essential": [
    {
      "rank": 1,
      "slug": "mistral-modele-12b-apache",
      "title": "Titre du sujet",
      "summary": "Résumé de 60 à 120 mots.",
      "themes": ["modeles", "open-source"],
      "importance": 82,
      "is_update": false,
      "sources_count": 4
    }
  ],
  "by_theme": {
    "regulation": [ { "slug": "…", "title": "…", "importance": 64 } ]
  }
}
```

### `GET /api/v1/topics/{slug}`

```json
{
  "slug": "mistral-modele-12b-apache",
  "title": "Titre du sujet",
  "summary": "Résumé.",
  "key_points": ["Point 1", "Point 2"],
  "why_it_matters": "Explication.",
  "themes": ["modeles", "open-source"],
  "importance": 82,
  "first_seen_at": "2027-03-11T18:20:00+01:00",
  "updated_at": "2027-03-12T06:15:00+01:00",
  "sources": [
    { "name": "Source A", "url": "https://…", "language": "en", "published_at": "2027-03-11T17:02:00Z" }
  ],
  "related": [ { "slug": "…", "title": "…" } ]
}
```

### `GET /api/v1/search`

Paramètres : `q` (texte), `theme` (slug), `from` et `to` (dates ISO), `page` (défaut 1), `per_page` (défaut 20, maximum 50).

```json
{ "total": 57, "page": 1, "per_page": 20, "results": [ { "slug": "…", "title": "…", "summary": "…", "date": "2027-03-12", "themes": ["…"] } ] }
```

### `POST /api/v1/subscribe`

Requête : `{ "email": "lecteur@example.org", "daily": true, "weekly": true }`. Réponse toujours `202` avec `{ "status": "check_your_inbox" }`, que l'adresse existe déjà ou non (pas de divulgation).

### Erreurs

```json
{ "error": { "code": "not_found", "message": "Aucune revue pour cette date." } }
```

Codes : `400 invalid_request`, `404 not_found`, `429 rate_limited`, `500 internal_error`.
