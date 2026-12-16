# Veille IA

Agent qui collecte toutes les deux heures l'actualité et les nouveaux outils de l'intelligence artificielle, les trie et les résume en français avec Claude, puis publie chaque matin à 7 h (heure de Paris) une revue sur un site web, avec archive, recherche, page Outils IA, flux RSS, API JSON et espace d'administration.

Le dossier de conception complet est dans [docs/](docs/00_README.md).

## Architecture (version 1, Railway)

| Élément | Rôle |
|---|---|
| Service `web` (ce dépôt, Dockerfile) | FastAPI : site public, API `/api/v1`, flux `/feed.xml`, administration `/admin`, et planificateur intégré (APScheduler) qui lance le pipeline |
| Base `Postgres` (Railway) | Sources, articles, sujets, revues, exécutions, coûts IA, journal d'audit. Tables créées automatiquement au démarrage |
| API Claude (Anthropic) | Tri (pertinence, thème, score, entités), résumé en français par sujet, composition de la revue. Sorties JSON contraintes par schéma |

Pipeline : `collect` (RSS, Hacker News, Hugging Face, GitHub, Product Hunt) puis `process` (tri, regroupement en sujets, résumés) toutes les 2 h ; `compose` à 6 h 15 (brouillon) ; `publish` à 7 h 00. Entre les deux, l'administrateur peut corriger, masquer un sujet ou bloquer la revue.

Au tout premier démarrage (base vide et clé Anthropic présente), un cycle complet est lancé et la première revue est publiée immédiatement.

## Mise en ligne sur Railway

1. Sur [railway.com](https://railway.com), **New Project** puis **Deploy from GitHub repo**, et choisir ce dépôt.
2. Dans le projet, **New** puis **Database** puis **PostgreSQL**.
3. Dans le service de l'application, onglet **Variables**, ajouter :
   * `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`
   * `ANTHROPIC_API_KEY` : clé créée sur [platform.claude.com](https://platform.claude.com) (Settings, API keys)
   * `ADMIN_PASSWORD` : mot de passe long de l'administration
   * `SECRET_KEY` : chaîne aléatoire d'au moins 32 caractères (signe les sessions)
   * `PUBLIC_URL` : l'adresse publique du site (étape 4)
4. Onglet **Settings**, section **Networking**, **Generate Domain** (ou ajouter ton propre domaine, par exemple `veille.monsite.fr`).
5. Railway redéploie à chaque modification de la branche `main`.

Garder **un seul réplica** : le planificateur tourne dans le service web (des verrous PostgreSQL empêchent tout doublon si deux instances coexistent pendant un déploiement).

Toutes les variables facultatives sont listées dans [.env.example](.env.example) (horaires, modèles, budget IA quotidien, nom du site).

## Coûts indicatifs

* Railway : offre Hobby, environ 5 $ par mois d'usage inclus ; ce service et sa base consomment en général entre 5 et 10 $ par mois.
* API Claude : avec Claude Opus 5.5 partout, de l'ordre de 2 à 4 $ par jour selon le volume. Le plafond `DAILY_BUDGET_USD` (8 $ par défaut, sur 24 h glissantes) arrête les appels IA s'il est atteint. Pour diviser fortement le coût du tri, définir `LLM_MODEL_TRIAGE=claude-haiku-5-5`.

## Développement local

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
# PostgreSQL 16 local avec une base veille_test
python -m pytest -q
DATABASE_URL=postgresql://veille:veille@localhost:5432/veille uvicorn app.main:app --reload
```

## Sécurité (résumé)

* Collecte : https uniquement, refus des adresses privées à chaque redirection (anti SSRF), robots.txt respecté, 5 s entre deux requêtes d'un même domaine, réponses plafonnées à 5 Mo.
* IA : textes collectés traités comme des données non fiables (bloc délimité, aucun outil, sortie contrainte par schéma, revalidation par Pydantic) ; repli serveur en cas de refus.
* Administration : mot de passe en variable d'environnement, session signée de 8 h (cookie HttpOnly, SameSite strict), jeton CSRF sur toutes les actions, 5 tentatives de connexion par 15 min, journal d'audit.
* En têtes : CSP stricte sans script, X Frame Options, nosniff ; `/admin` non indexé.

## Écarts assumés par rapport au dossier de conception (V1)

* Site rendu côté serveur par FastAPI (pas de Next.js) : un seul service à héberger, plus simple et moins cher.
* Regroupement des articles par similarité des titres et entités communes, sans vecteurs (pgvector n'est pas disponible sur le PostgreSQL standard de Railway).
* Administration par mot de passe unique ; passkey ou TOTP à ajouter en V2.
* Newsletter et synthèse hebdomadaire reportées en V2 (un fournisseur d'email est nécessaire).
* Thème supplémentaire « Outils IA » et section dédiée, à la demande de Réda.
