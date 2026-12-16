# Arborescence des fichiers

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Structure cible du dépôt (monodépôt). Elle découle des composants décrits dans [02_TRD.md](02_TRD.md). Les noms de modules reprennent les étapes du pipeline pour qu'on retrouve facilement le code d'une étape.

```
veille-ia/
├── README.md                      Présentation, démarrage rapide
├── docs/                          Ce dossier de conception (00 à 08)
├── .env.example                   Variables d'environnement attendues, sans valeurs
├── .gitignore
├── docker-compose.yml             Services : proxy, web, api, worker, db
├── docker-compose.override.yml    Réglages de développement local
├── Makefile                       Raccourcis : make up, make test, make migrate
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                 Lint, tests, audit des dépendances, analyse de secrets
│   │   └── deploy.yml             Construction des images et déploiement sur étiquette
│   └── dependabot.yml
│
├── infra/
│   ├── caddy/Caddyfile            HTTPS, en-têtes de sécurité, limitation de débit
│   ├── postgres/init.sql          Extensions et rôles (app_migrator, app_worker, app_api)
│   ├── backup/
│   │   ├── backup.sh              pg_dump chiffré vers le stockage objet
│   │   └── restore_test.sh        Test de restauration mensuel
│   └── monitoring/uptime.md       Configuration de la sonde externe
│
├── backend/                       Code Python commun à l'API et au worker
│   ├── pyproject.toml             Dépendances figées (uv ou Poetry)
│   ├── alembic.ini
│   ├── migrations/versions/       Migrations Alembic (la première reprend 07_schema.md)
│   ├── src/veille/
│   │   ├── config.py              Lecture des variables d'environnement et de settings
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   └── models.py          Modèles SQLAlchemy
│   │   ├── schemas/               Modèles Pydantic : API et sorties IA
│   │   │   ├── api.py
│   │   │   └── llm.py             TriageResult, TopicSummary, DigestComposition
│   │   ├── connectors/            Un fichier par type de source
│   │   │   ├── base.py            Interface commune, robots.txt, client HTTP sûr (anti SSRF)
│   │   │   ├── rss.py
│   │   │   ├── arxiv.py
│   │   │   ├── hackernews.py
│   │   │   ├── reddit.py
│   │   │   └── html.py
│   │   ├── pipeline/              Une étape par fichier, dans l'ordre d'exécution
│   │   │   ├── collect.py
│   │   │   ├── extract.py
│   │   │   ├── dedupe.py
│   │   │   ├── triage.py
│   │   │   ├── embed.py
│   │   │   ├── cluster.py
│   │   │   ├── summarize.py
│   │   │   ├── compose.py
│   │   │   ├── publish.py
│   │   │   └── purge.py
│   │   ├── llm/
│   │   │   ├── client.py          Client Anthropic, repli, suivi des coûts, plafond quotidien
│   │   │   ├── guards.py          Contrôles post-génération (citations, liens, longueur)
│   │   │   └── prompts/           Consignes système versionnées
│   │   │       ├── triage.md
│   │   │       ├── summarize.md
│   │   │       ├── compose_daily.md
│   │   │       └── compose_weekly.md
│   │   ├── newsletter/
│   │   │   ├── sender.py          Envoi via le fournisseur email
│   │   │   └── templates/         Gabarits HTML et texte
│   │   ├── api/                   Application FastAPI
│   │   │   ├── main.py
│   │   │   ├── public.py          Routes /api/v1 publiques
│   │   │   ├── admin.py           Routes /api/v1/admin
│   │   │   ├── auth.py            Passkeys, TOTP, sessions, CSRF
│   │   │   └── feed.py            Flux RSS
│   │   └── worker/
│   │       ├── main.py            Point d'entrée du worker
│   │       └── scheduler.py       Calendrier APScheduler et verrous
│   ├── seeds/sources.yaml         Liste initiale des sources (H1)
│   └── tests/
│       ├── fixtures/              Réponses HTTP enregistrées, pages piégées
│       ├── eval/                  Jeu d'évaluation de 50 articles annotés
│       ├── test_connectors.py
│       ├── test_pipeline.py
│       ├── test_llm_contracts.py
│       ├── test_security.py       SSRF, injection de consignes
│       └── test_api.py
│
└── web/                           Application Next.js (site public et administration)
    ├── package.json
    ├── next.config.ts             En-têtes CSP, revalidation
    ├── tailwind.config.ts         Jetons de design (05_UI_UX_design.md)
    ├── public/
    │   ├── fonts/                 Fontes auto-hébergées
    │   └── widget.js              Widget intégrable (mode B)
    ├── src/
    │   ├── app/
    │   │   ├── layout.tsx
    │   │   ├── page.tsx           Revue du jour
    │   │   ├── revue/[date]/page.tsx
    │   │   ├── hebdo/[semaine]/page.tsx
    │   │   ├── sujet/[slug]/page.tsx
    │   │   ├── archive/page.tsx
    │   │   ├── theme/[slug]/page.tsx
    │   │   ├── newsletter/page.tsx
    │   │   ├── a-propos/page.tsx
    │   │   └── admin/
    │   │       ├── layout.tsx     Garde d'authentification
    │   │       ├── page.tsx       Tableau de bord
    │   │       ├── relecture/page.tsx
    │   │       ├── sources/page.tsx
    │   │       ├── executions/page.tsx
    │   │       └── parametres/page.tsx
    │   ├── components/
    │   │   ├── TopicCard.tsx
    │   │   ├── ThemeBadge.tsx
    │   │   ├── ImportanceMeter.tsx
    │   │   ├── SourceList.tsx
    │   │   ├── FilterChips.tsx
    │   │   ├── SubscribeForm.tsx
    │   │   └── EmptyState.tsx
    │   └── lib/
    │       ├── api.ts             Client typé de l'API
    │       └── types.ts           Types alignés sur 07_schema.md
    └── tests/
        ├── e2e/                   Parcours P1 à P5 (Playwright)
        └── a11y/                  Audit axe
```

## Conventions

* Python : formatage et lint avec Ruff, typage vérifié par mypy, tests avec pytest.
* TypeScript : ESLint et Prettier, mode strict.
* Les consignes système de l'IA sont des fichiers Markdown versionnés dans `llm/prompts/` : chaque modification passe par le jeu d'évaluation avant fusion.
* Aucune valeur secrète dans le dépôt ; `.env.example` liste les variables : `ANTHROPIC_API_KEY`, `DATABASE_URL_API`, `DATABASE_URL_WORKER`, `EMAIL_API_KEY`, `SESSION_SECRET`, `PUBLIC_BASE_URL`, `TZ=Europe/Paris`.
* Branches : `main` protégée, une branche par fonctionnalité, revue avant fusion, versions étiquetées `vX.Y.Z`.
