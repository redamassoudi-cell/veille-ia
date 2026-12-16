# Plan de projet

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Références : [01_BRD.md](01_BRD.md), [02_TRD.md](02_TRD.md), [03_security.md](03_security.md).

## 1. Hypothèse de capacité

Une personne développeuse à temps partiel (environ 3 jours par semaine), aidée par Claude Code pour l'écriture du code, et Réda pour les décisions et la recette. Démarrage supposé le lundi 4 janvier 2027. Durée totale : 10 semaines jusqu'à la mise en production, puis 4 semaines de stabilisation.

## 2. Phases et livrables

| Phase | Semaines | Contenu | Livrables | Critère de sortie |
|---|---|---|---|---|
| 0. Cadrage | S1 | Réponses aux questions ouvertes, choix du mode d'intégration, liste finale des sources, budget | Dossier de conception v1.0 validé | Validation écrite de Réda |
| 1. Fondations | S2 | Dépôt, Docker Compose, CI, base de données et migrations, squelette API et site | Environnement local et staging opérationnels | `docker compose up` lance tous les services |
| 2. Collecte | S3 et S4 | Connecteurs RSS, arXiv, HN, Reddit, HTML ; robots.txt ; extraction ; dédoublonnage ; administration des sources | Collecte automatique sur staging | 7 jours de collecte sans perte de source saine |
| 3. Traitement IA | S5 et S6 | Tri, vectorisation, regroupement, résumés, composition ; jeu d'évaluation ; suivi des coûts | Revue brouillon générée chaque matin | Évaluation : précision du tri au moins 90 %, regroupement au moins 85 % |
| 4. Site et diffusion | S7 et S8 | Pages publiques, archive, recherche, administration de la relecture, newsletter, RSS, widget | Site complet sur staging | Recette fonctionnelle de toutes les exigences M |
| 5. Sécurité et recette | S9 | Contrôles de [03_security.md](03_security.md), audit d'accessibilité, tests de charge, documentation | Rapport de recette | Liste de contrôle sécurité entièrement cochée |
| 6. Mise en production | S10 | Déploiement, DNS, supervision, première revue publique | Service en ligne | Première revue publiée à l'heure |
| 7. Stabilisation | S11 à S14 | Calibrage des seuils, ajustement des consignes, ajout de sources, exigences S et C | Version 1.1 | Critères d'acceptation du BRD atteints |

## 3. Jalons

| Jalon | Date visée | Décideur |
|---|---|---|
| J1 Cadrage validé | 8 janvier 2027 | Réda |
| J2 Collecte stable | 29 janvier 2027 | Réda |
| J3 Première revue brouillon de qualité | 12 février 2027 | Réda |
| J4 Site complet sur staging | 26 février 2027 | Réda |
| J5 Go de mise en production | 5 mars 2027 | Réda |
| J6 Mise en ligne | 12 mars 2027 | Réda |
| J7 Fin de stabilisation | 9 avril 2027 | Réda |

## 4. Répartition des responsabilités

| Activité | Réda | Développement | Claude (agent en production) |
|---|---|---|---|
| Choix des sources et du ton éditorial | Décide | Conseille | |
| Architecture et code | Valide | Réalise | |
| Collecte et rédaction quotidienne | Supervise | Maintient | Réalise |
| Relecture des revues | Réalise (optionnel) | | |
| Sécurité et sauvegardes | Est informé | Réalise | |
| Budget | Décide | Suit | |

## 5. Budget prévisionnel mensuel (exploitation)

| Poste | Estimation |
|---|---|
| API Claude (Opus 5.5 pour toutes les étapes) | environ 110 $ (voir TRD section 5.3) |
| Serveur UE 4 vCPU, 8 Go | 15 à 30 € |
| Stockage des sauvegardes | moins de 5 € |
| Fournisseur email (moins de 1 000 abonnés) | 0 à 25 € |
| Nom de domaine et supervision | moins de 5 € |
| **Total** | **environ 140 à 180 € par mois** |

## 6. Risques

| Code | Risque | Probabilité | Impact | Réponse |
|---|---|---|---|---|
| R1 | Une source change de format ou bloque le robot | Élevée | Faible | Connecteurs testés, alertes, préférence pour RSS et API officielles |
| R2 | Résumés inexacts ou hallucinations | Moyenne | Élevé | Sorties structurées, citations vérifiées, fenêtre de relecture, jeu d'évaluation |
| R3 | Coût IA supérieur au prévu | Moyenne | Moyen | Plafond de dépense, compteur interne, options Haiku et Batch |
| R4 | Litige sur le droit d'auteur | Faible | Élevé | Résumés originaux, liens, respect des réserves d'usage |
| R5 | Injection de consignes via une page | Moyenne | Élevé | Mesures de la section 3 de [03_security.md](03_security.md) |
| R6 | Intégration difficile avec le site existant | Moyenne | Moyen | Mode sous-domaine par défaut, décision au cadrage |
| R7 | Disponibilité réduite de la personne développeuse | Moyenne | Moyen | Périmètre M d'abord, exigences S et C repoussables |

## 7. Décisions attendues de Réda (phase 0)

1. Technologie du site actuel et mode d'intégration (A, B ou C).
2. Revue publique ou réservée.
3. Newsletter en version 1 ou plus tard.
4. Plafond budgétaire mensuel, et usage éventuel de Haiku 5.5 pour le tri.
5. Liste définitive des sources.
6. Publication automatique ou relecture obligatoire.

## 8. Gouvernance

* Point hebdomadaire de 30 minutes : avancement, démonstration, décisions.
* Tableau de suivi des tâches (GitHub Projects) aligné sur les phases ci-dessus.
* Toute évolution de périmètre est notée dans le BRD avec sa date.
