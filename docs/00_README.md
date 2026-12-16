# Dossier de conception : agent de veille actualités IA

Version 0.1 du 16 décembre 2026. Auteur : Claude pour Réda.

Ce dossier décrit un agent qui collecte chaque jour l'actualité de l'intelligence artificielle sur le web, la trie, la résume en français et publie une revue sur le site de Réda, avec une newsletter en option.

## Contenu du dossier

| N° | Fichier | Rôle |
|---|---|---|
| 01 | [01_BRD.md](01_BRD.md) | Besoins métier : objectifs, périmètre, utilisateurs, exigences, indicateurs |
| 02 | [02_TRD.md](02_TRD.md) | Spécifications techniques : architecture, pipeline, API, IA, déploiement |
| 03 | [03_security.md](03_security.md) | Politique de sécurité, menaces, conformité RGPD et droit d'auteur |
| 04 | [04_project_plan.md](04_project_plan.md) | Plan de projet : phases, jalons, risques, décisions attendues |
| 05 | [05_UI_UX_design.md](05_UI_UX_design.md) | Parcours, écrans, maquettes filaires, système visuel, accessibilité |
| 06 | [06_database.md](06_database.md) | Choix de la base, modèle conceptuel, volumétrie, rétention, sauvegardes |
| 07 | [07_schema.md](07_schema.md) | Schéma physique SQL, contrats JSON de l'API et des sorties IA |
| 08 | [08_file_structure.md](08_file_structure.md) | Arborescence des fichiers du dépôt et rôle de chaque dossier |

## Hypothèses communes à tous les documents

Réda n'a pas encore précisé les sources, la fréquence ni le canal de livraison. Les documents reposent donc sur les hypothèses suivantes, numérotées pour être citées partout. Chacune peut être changée sans remettre en cause l'architecture.

| Code | Hypothèse | Valeur retenue |
|---|---|---|
| H1 | Sources | Environ 40 sources : blogs des laboratoires (OpenAI, Anthropic, Google DeepMind, Meta AI, Mistral AI, Hugging Face), médias tech anglophones (The Verge, TechCrunch, VentureBeat, MIT Technology Review, Ars Technica), médias francophones (L'Usine Digitale, Le Monde Informatique, Numerama, ActuIA), recherche (arXiv cs.AI, cs.CL, cs.LG), communautés (Hacker News, Reddit r/MachineLearning). Flux RSS et API officielles en priorité, extraction HTML seulement en dernier recours. |
| H2 | Fréquence | Collecte toutes les 2 heures. Revue quotidienne publiée à 7 h 00 (heure de Paris). Synthèse hebdomadaire le lundi à 8 h 00. |
| H3 | Livraison | Section « Veille IA » sur le site de Réda, newsletter email avec double opt-in, flux RSS de la revue. |
| H4 | Stack | Backend Python 3.12 (FastAPI et worker planifié), PostgreSQL 16 avec pgvector, frontend Next.js (TypeScript), Docker Compose sur un serveur hébergé dans l'Union européenne, API Claude d'Anthropic pour le tri et la rédaction. |
| H5 | Langue | Revue rédigée en français, sources multilingues. |
| H6 | Utilisateurs | Un administrateur (Réda), des lecteurs anonymes, des abonnés à la newsletter. |
| H7 | Publication | Publication automatique par défaut, avec une fenêtre de relecture de 30 minutes où l'administrateur peut corriger ou bloquer la revue. |
| H8 | Intégration au site | Sous-domaine dédié (par exemple veille.monsite.fr) par défaut, avec deux variantes possibles : widget JavaScript intégrable ou API JSON consommée par le site existant. |

## Questions ouvertes pour Réda

1. Sur quelle technologie tourne le site actuel (WordPress, Next.js, Webflow, autre) ? Cela fixe le mode d'intégration (H8).
2. La revue est elle publique ou réservée à des membres ?
3. Faut-il une newsletter dès la première version ?
4. Quel budget mensuel maximal pour l'IA et l'hébergement ?
5. Y a-t-il des sources à ajouter ou à exclure ?
