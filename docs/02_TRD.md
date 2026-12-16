# TRD : Technical Requirements Document

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Références : besoins dans [01_BRD.md](01_BRD.md), hypothèses H1 à H8 dans [00_README.md](00_README.md), données dans [06_database.md](06_database.md) et [07_schema.md](07_schema.md).

## 1. Principes d'architecture

1. **Pipeline piloté par le code, pas agent autonome.** Les étapes (collecter, nettoyer, trier, regrouper, résumer, publier) sont fixes et ordonnancées par notre code. Le modèle de langage n'intervient que sur des tâches bornées (classer, résumer, composer) avec des sorties JSON validées. C'est plus prévisible, moins cher et plus sûr face aux contenus malveillants des pages collectées.
2. **Séparation lecture et écriture.** Le site public lit des revues déjà publiées ; il n'appelle jamais l'IA ni les sources.
3. **Idempotence.** Chaque étape peut être rejouée sans créer de doublon (clés uniques sur URL normalisée et empreinte de contenu).
4. **Dégradation gracieuse.** Une source en panne est ignorée et signalée ; la revue part quand même.

## 2. Vue d'ensemble

```mermaid
flowchart LR
  subgraph Sources
    RSS[Flux RSS] 
    API[API arXiv, HN, Reddit]
    HTML[Pages HTML]
  end
  SCH[Planificateur] --> COL[Collecteur]
  Sources --> COL
  COL --> EXT[Extraction et nettoyage]
  EXT --> DED[Dédoublonnage]
  DED --> TRI[Tri IA : pertinence, thème, score]
  TRI --> EMB[Vectorisation locale]
  EMB --> CLU[Regroupement en sujets]
  CLU --> RES[Résumé IA par sujet]
  RES --> CMP[Composition de la revue]
  CMP --> PUB[Publication]
  PUB --> WEB[Site Next.js]
  PUB --> NL[Newsletter]
  PUB --> FEED[Flux RSS]
  DB[(PostgreSQL et pgvector)]
  COL & EXT & DED & TRI & EMB & CLU & RES & CMP & PUB <--> DB
  ADM[Administration] <--> DB
```

## 3. Composants

| Composant | Technologie | Rôle |
|---|---|---|
| `api` | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2 | API REST publique (lecture) et API d'administration |
| `worker` | Python 3.12, APScheduler, httpx, feedparser, trafilatura | Exécute le pipeline selon le calendrier |
| `web` | Next.js (App Router), TypeScript, Tailwind CSS | Site public et interface d'administration |
| `db` | PostgreSQL 16, extension pgvector | Stockage de tout l'état |
| `proxy` | Caddy | HTTPS automatique, en-têtes de sécurité, limitation de débit |
| Services externes | API Claude (Anthropic), fournisseur email européen (Brevo par exemple) | Intelligence et envoi des emails |

Pas de Redis ni de file de messages en version 1 : la table `pipeline_runs` et des verrous PostgreSQL (`pg_try_advisory_lock`) suffisent pour un seul worker.

## 4. Pipeline détaillé

### 4.1 Planification (H2)

| Tâche | Déclenchement | Durée visée |
|---|---|---|
| `collect` | Toutes les 2 h, de 0 h à 22 h | Moins de 5 min |
| `process` (tri, regroupement, résumé) | Après chaque `collect` | Moins de 10 min |
| `compose_daily` | 6 h 15 | Moins de 5 min |
| `publish_daily` | 7 h 00 (fin de la fenêtre de relecture H7) | Moins de 1 min |
| `compose_weekly` | Lundi 7 h 30 | Moins de 10 min |
| `send_newsletter` | Juste après chaque publication | Moins de 5 min |
| `purge` | Chaque nuit à 3 h 00 | Moins de 5 min |

Toutes les heures sont en fuseau Europe/Paris et configurables dans la table `settings`.

### 4.2 Collecte

* Un « connecteur » par type de source : `rss`, `arxiv_api`, `hn_api`, `reddit_api`, `html`.
* Requêtes HTTP avec `If-Modified-Since` et `ETag` pour ne pas retélécharger.
* User Agent explicite identifiant le robot et une URL de contact générique du site.
* Lecture et respect de `robots.txt` (mis en cache 24 h) ; délai minimal de 5 s entre deux requêtes vers un même domaine.
* Délai d'attente 15 s, 2 nouvelles tentatives avec attente exponentielle, taille de réponse plafonnée à 5 Mo.
* Après 5 échecs consécutifs, la source passe en état `degraded` et l'administrateur est alerté.

### 4.3 Extraction et nettoyage

* trafilatura pour extraire le texte principal, le titre, l'auteur et la date.
* Détection de langue (bibliothèque `lingua`).
* Normalisation de l'URL (suppression des paramètres de suivi `utm_*`, `fbclid`, etc.).
* Le HTML brut n'est pas conservé ; seul le texte nettoyé est stocké, 30 jours maximum (voir [06_database.md](06_database.md)).

### 4.4 Dédoublonnage

* Doublon exact : unicité sur `url_canonical`.
* Quasi-doublon : empreinte SimHash du texte, distance de Hamming inférieure ou égale à 3.

### 4.5 Tri par l'IA

Un appel par lot de 10 articles. Entrée : titre, source, date, 1 500 premiers mots. Sortie JSON validée (schéma `TriageResult` dans [07_schema.md](07_schema.md)) :

* `relevant` (booléen) : l'article parle-t-il vraiment d'IA ?
* `themes` : liste parmi les 8 thèmes du BRD (EF05).
* `importance` : 0 à 100 et `importance_reason` en une phrase.
* `entities` : organisations, produits, modèles cités.

Les articles non pertinents sont conservés mais exclus des étapes suivantes.

### 4.6 Vectorisation et regroupement

* Vecteurs calculés localement sur le processeur avec un modèle multilingue léger (par exemple `intfloat/multilingual-e5-small`, 384 dimensions), sans coût d'API.
* Regroupement incrémental : un article rejoint le sujet existant le plus proche (similarité cosinus supérieure à 0,82 et entités communes) créé dans les 72 dernières heures ; sinon, il crée un nouveau sujet.
* Les seuils sont réglables et seront calibrés sur deux semaines de données réelles.

### 4.7 Résumé par sujet

Un appel par sujet nouveau ou modifié. Entrée : les articles du sujet (texte nettoyé). Sortie JSON `TopicSummary` : titre français, résumé de 60 à 120 mots, points clés, pourquoi c'est important, liste des identifiants d'articles cités. Le code vérifie que chaque identifiant cité existe bien dans l'entrée et que la règle RM4 (pas de citation de plus de 25 mots) est respectée ; sinon, une nouvelle tentative est faite, puis le sujet passe en relecture manuelle.

### 4.8 Composition et publication

* `compose_daily` sélectionne les sujets éligibles (RM1, RM3, RM5), calcule l'essentiel (RM2), puis demande à l'IA une introduction de 3 phrases et l'ordre de lecture. Résultat : une revue à l'état `draft`.
* L'administrateur reçoit un email avec un lien de relecture. Sans action de sa part, `publish_daily` passe la revue à l'état `published` à 7 h 00.
* La publication déclenche la régénération des pages statiques (revalidation à la demande de Next.js), le flux RSS et l'envoi de la newsletter.

## 5. Intelligence artificielle

### 5.1 Modèle et paramètres

| Paramètre | Valeur |
|---|---|
| SDK | `anthropic` (SDK Python officiel) |
| Modèle par défaut | `claude-opus-5-5` pour toutes les étapes |
| Option à décider par Réda | `claude-haiku-5-5` pour l'étape de tri (4.5), beaucoup moins chère, à valider sur un échantillon |
| Sorties | Structured outputs (`output_config.format` avec schéma JSON), validées une seconde fois par Pydantic |
| Effort | `low` pour le tri, `medium` pour les résumés, `high` pour la synthèse hebdomadaire |
| Mise en cache | Prompt caching sur les instructions système (stables) |
| Repli en cas de refus | Paramètre serveur `fallbacks: "default"` (en-tête bêta `server-side-fallback-2026-07-01`), et vérification systématique de `stop_reason` |
| Erreurs | Reprises automatiques du SDK (2), puis échec journalisé ; l'étape suivante continue avec ce qui est disponible |

Toute modification de modèle se fait par variable d'environnement, sans changer le code.

### 5.2 Défense contre l'injection de consignes

Le texte des pages collectées est une donnée non fiable. Il est toujours placé dans un bloc délimité, les instructions système précisent qu'il ne contient aucune consigne, et les sorties sont contraintes par schéma. Le modèle n'a accès à aucun outil. Détails dans [03_security.md](03_security.md).

### 5.3 Estimation de coût (ordre de grandeur, à mesurer)

Hypothèse : 400 articles collectés par jour, 200 nouveaux après dédoublonnage, 40 sujets résumés.

| Étape | Jetons entrée par jour | Jetons sortie par jour | Coût avec Opus 5.5 (4 $ et 20 $ par million) |
|---|---|---|---|
| Tri | 400 000 | 30 000 | environ 2,20 $ |
| Résumés | 240 000 | 16 000 | environ 1,30 $ |
| Composition | 30 000 | 3 000 | environ 0,20 $ |
| **Total** | | | **environ 3,70 $ par jour, soit 110 $ par mois** |

Leviers si le budget est plus serré : Haiku 5.5 pour le tri, API Batch (50 % moins cher) pour le tri non urgent, réduction du texte envoyé au tri. Hébergement : 15 à 30 euros par mois pour un serveur de 4 vCPU et 8 Go de mémoire.

## 6. API

Préfixe `/api/v1`. Format JSON. Contrats détaillés dans [07_schema.md](07_schema.md).

### Publique (lecture seule, sans authentification, mise en cache 5 min)

| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/digests?type=daily&page=1` | Liste des revues publiées |
| GET | `/digests/{date}` | Revue d'un jour |
| GET | `/topics/{slug}` | Détail d'un sujet et de ses sources |
| GET | `/search?q=&theme=&from=&to=` | Recherche dans l'archive |
| GET | `/themes` | Liste des thèmes |
| POST | `/subscribe` | Demande d'abonnement (envoie l'email de confirmation) |
| GET | `/subscribe/confirm?token=` | Confirmation |
| GET | `/unsubscribe?token=` | Désinscription en un clic |
| GET | `/feed.xml` | Flux RSS |

### Administration (session authentifiée, voir sécurité)

| Méthode | Chemin | Rôle |
|---|---|---|
| GET, POST, PATCH | `/admin/sources` | Gérer les sources |
| POST | `/admin/sources/{id}/test` | Tester une source |
| GET, PATCH | `/admin/digests/{id}` | Relire, modifier, bloquer, publier |
| PATCH | `/admin/topics/{id}` | Corriger un résumé, masquer un sujet |
| GET | `/admin/runs` | Historique des exécutions |
| GET | `/admin/stats` | Indicateurs et coûts |
| GET, PATCH | `/admin/settings` | Paramètres (horaires, seuils, modèles) |

## 7. Intégration au site (H8)

| Mode | Description | Quand le choisir |
|---|---|---|
| A. Sous-domaine (par défaut) | `veille.monsite.fr` servi par l'application Next.js, avec en-tête et pied de page reprenant la charte du site | Site existant sur n'importe quelle technologie |
| B. Widget | Script `<script src="https://veille.monsite.fr/widget.js">` qui affiche l'essentiel du jour dans une page du site | Mise en avant sur la page d'accueil |
| C. API seule | Le site existant consomme `/api/v1` et fait son propre rendu | Site déjà en Next.js, Nuxt ou WordPress avec thème sur mesure |

## 8. Déploiement et exploitation

* Un serveur Linux dans l'Union européenne, Docker Compose avec les services `proxy`, `web`, `api`, `worker`, `db`.
* Intégration continue GitHub Actions : lint, tests, analyse de dépendances, construction des images, déploiement sur étiquette de version.
* Environnements : `local`, `staging` (même serveur, base distincte), `production`.
* Sauvegarde PostgreSQL quotidienne chiffrée vers un stockage objet européen, rétention 30 jours, test de restauration mensuel.
* Supervision : sonde de disponibilité externe, alertes email si une revue n'est pas publiée à 7 h 10, si une exécution échoue deux fois de suite ou si le coût du jour dépasse le seuil.
* Journaux JSON structurés, conservés 30 jours.

## 9. Qualité et tests

* Tests unitaires sur chaque connecteur avec des réponses enregistrées.
* Tests de contrat sur les schémas JSON des sorties IA.
* Jeu d'évaluation de 50 articles annotés à la main pour mesurer tri et regroupement avant tout changement de modèle ou de consigne.
* Tests de bout en bout du site (Playwright) et audit d'accessibilité automatisé (axe).

## 10. Exigences de performance

| Mesure | Cible |
|---|---|
| Temps de réponse API publique (p95) | Moins de 300 ms |
| Pipeline complet après collecte | Moins de 15 min |
| Disponibilité du site | 99,5 % mensuel |
| Volume géré sans changement d'architecture | 5 000 articles par jour |
