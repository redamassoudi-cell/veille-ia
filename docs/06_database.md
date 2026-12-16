# Base de données

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Ce document présente les choix et le modèle conceptuel. Le schéma physique (SQL) et les contrats JSON sont dans [07_schema.md](07_schema.md).

## 1. Choix du moteur

**PostgreSQL 16 avec les extensions `pgvector`, `citext` et `pg_trgm`.**

| Besoin | Réponse de PostgreSQL |
|---|---|
| Données relationnelles (sources, articles, sujets, revues) | Natif, contraintes d'intégrité |
| Vecteurs pour le regroupement et la recherche sémantique | `pgvector`, index HNSW |
| Recherche plein texte en français et anglais | `tsvector` avec configurations `french` et `english` |
| Recherche floue sur les titres | `pg_trgm` |
| Données semi-structurées (statistiques, paramètres) | `jsonb` |
| File de tâches simple et verrous | `pg_try_advisory_lock`, table `pipeline_runs` |

Une seule base évite d'ajouter un moteur vectoriel ou un moteur de recherche séparé en version 1. Au-delà de 5 000 articles par jour ou d'un besoin de recherche avancée, un moteur dédié pourra être ajouté.

## 2. Modèle conceptuel

```mermaid
erDiagram
  SOURCES ||--o{ ARTICLES : publie
  ARTICLES }o--|| TOPICS : "regroupé dans"
  ARTICLES }o--o{ THEMES : "classé en"
  ARTICLES }o--o{ ENTITIES : cite
  TOPICS }o--o{ THEMES : "classé en"
  DIGESTS ||--o{ DIGEST_ITEMS : contient
  TOPICS ||--o{ DIGEST_ITEMS : "apparaît dans"
  DIGESTS ||--o{ NEWSLETTER_SENDS : "envoyée par"
  PIPELINE_RUNS ||--o{ LLM_CALLS : "déclenche"
  ADMIN_USERS ||--o{ AUDIT_LOGS : "réalise"
  ADMIN_USERS ||--o{ WEBAUTHN_CREDENTIALS : possède
  SUBSCRIBERS
  SETTINGS
  SUPPRESSION_LIST
```

## 3. Entités

| Entité | Description | Clé métier |
|---|---|---|
| `sources` | Site ou flux surveillé, avec son état de santé | URL du flux |
| `articles` | Contenu collecté, nettoyé, trié, vectorisé | URL canonique |
| `themes` | Liste fermée des 8 thèmes | slug |
| `entities` | Organisations, produits, modèles, personnes publiques cités | nom normalisé et type |
| `topics` | Sujet : regroupement d'articles sur un même événement, avec son résumé | slug |
| `digests` | Revue quotidienne ou synthèse hebdomadaire | type et date de début |
| `digest_items` | Place d'un sujet dans une revue (essentiel ou thème, rang) | revue et sujet |
| `subscribers` | Abonnés à la newsletter | email |
| `newsletter_sends` | Trace d'un envoi de revue | revue |
| `suppression_list` | Empreintes des emails désinscrits (opposition) | empreinte |
| `pipeline_runs` | Exécution d'une tâche planifiée | identifiant |
| `llm_calls` | Appel à l'API Claude, avec jetons et coût | identifiant |
| `admin_users`, `webauthn_credentials`, `admin_sessions` | Authentification de l'administrateur | email |
| `audit_logs` | Actions d'administration | identifiant |
| `settings` | Paramètres modifiables (horaires, seuils, modèles) | clé |

## 4. Cycles de vie

### Article
`collected` → `extracted` → `triaged` (pertinent ou non) → `clustered` → (le texte est purgé après 30 jours, les métadonnées restent)

### Sujet
`active` → (`review` si un contrôle échoue) → `active` ou `hidden`. Un sujet sans nouvel article depuis 72 h est `closed` : il n'accueille plus d'articles.

### Revue
`draft` → `published` ou `blocked`. Une revue publiée peut être `retracted` par l'administrateur.

### Abonné
`pending` → `active` → `unsubscribed` → supprimé 30 jours plus tard (empreinte conservée dans `suppression_list`).

## 5. Volumétrie estimée

| Table | Lignes par jour | Au bout d'un an | Taille estimée |
|---|---|---|---|
| `articles` | 400 | 146 000 | 1,5 Go avec texte, 400 Mo après purge du texte |
| `topics` | 40 | 15 000 | 50 Mo |
| `digests` et `digest_items` | 1 et 35 | 400 et 13 000 | moins de 10 Mo |
| `llm_calls` | 70 | 25 000 | moins de 20 Mo |
| `pipeline_runs` | 20 | purgées à 90 jours | négligeable |

Un disque de 40 Go suffit largement pour plusieurs années.

## 6. Index principaux

* `articles(url_canonical)` unique ; `articles(source_id, published_at desc)` ; `articles(topic_id)`.
* `articles.embedding` et `topics.centroid` : index HNSW en distance cosinus.
* `topics.search_vector` : index GIN pour la recherche plein texte.
* `topics(title_fr)` : index GIN trigramme.
* `digests(type, period_start)` unique.
* `subscribers(email)` unique (type `citext`).

## 7. Rétention et purge

| Donnée | Durée | Action |
|---|---|---|
| Texte intégral des articles | 30 jours | Colonne `content_text` mise à vide |
| Articles non pertinents | 30 jours | Suppression complète |
| Métadonnées des articles retenus | Illimitée | Conservées pour les liens des sujets |
| Sujets et revues publiés | Illimitée | Archive publique |
| `pipeline_runs` | 90 jours | Suppression |
| `llm_calls` | 13 mois | Suppression |
| `audit_logs` | 1 an | Suppression |
| Abonnés désinscrits | 30 jours | Suppression, empreinte conservée |

La tâche `purge` s'exécute chaque nuit à 3 h 00.

## 8. Comptes et droits

| Rôle PostgreSQL | Utilisé par | Droits |
|---|---|---|
| `app_migrator` | Migrations Alembic | Propriétaire du schéma |
| `app_worker` | Worker | Lecture et écriture sur toutes les tables métier, pas sur `admin_*` |
| `app_api` | API | Lecture sur les tables publiques, écriture sur `subscribers`, `topics`, `digests`, `sources`, `settings`, `audit_logs`, `admin_*` |
| `app_readonly` | Analyses ponctuelles | Lecture seule, sans `subscribers` ni `admin_*` |

## 9. Sauvegarde et restauration

* `pg_dump` compressé et chiffré chaque nuit à 2 h 30, envoyé sur un stockage objet européen.
* Rétention : 7 sauvegardes quotidiennes, 4 hebdomadaires, 3 mensuelles.
* Test de restauration automatisé chaque mois sur l'environnement de staging.
* Objectifs : perte de données maximale 24 h, remise en service en moins de 4 h.

## 10. Migrations

* Alembic, une migration par changement, revue avant fusion.
* Migrations compatibles avec la version précédente du code (ajout de colonne, puis bascule, puis suppression) pour déployer sans interruption.
