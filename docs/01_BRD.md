# BRD : Business Requirements Document

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Les hypothèses H1 à H8 sont définies dans [00_README.md](00_README.md).

## 1. Contexte

L'actualité de l'intelligence artificielle est abondante, dispersée entre laboratoires, médias, publications scientifiques et communautés, et majoritairement en anglais. Suivre ce flux prend du temps et l'information importante se noie dans les doublons et les annonces mineures.

Réda souhaite un agent qui fait ce travail automatiquement et publie le résultat sur son site.

## 2. Objectifs métier

| Code | Objectif | Mesure de réussite |
|---|---|---|
| OB1 | Gagner du temps de veille | Lecture de la revue en moins de 10 minutes par jour |
| OB2 | Ne rien manquer d'important | Au moins 95 % des annonces majeures de la semaine présentes dans la revue (contrôle manuel hebdomadaire sur un échantillon) |
| OB3 | Offrir un contenu de valeur aux visiteurs du site | Taux de retour des lecteurs et nombre d'abonnés en hausse mois après mois |
| OB4 | Fiabilité | Revue publiée à l'heure au moins 98 % des jours |
| OB5 | Coût maîtrisé | Coût total (IA et hébergement) sous le plafond fixé par Réda |

## 3. Périmètre

### Dans le périmètre (version 1)

* Collecte automatique des sources (H1) selon la fréquence H2.
* Dédoublonnage et regroupement des articles qui traitent du même sujet.
* Classement par thème et score d'importance.
* Résumé en français de chaque sujet, avec liens vers les sources d'origine.
* Revue quotidienne et synthèse hebdomadaire publiées sur le site (H3, H8).
* Archive consultable avec recherche et filtres.
* Newsletter email et flux RSS.
* Espace d'administration : sources, relecture, statistiques, coûts.

### Hors périmètre (version 1)

* Comptes lecteurs, commentaires, personnalisation par lecteur.
* Application mobile.
* Contenus audio ou vidéo (podcast généré, par exemple).
* Republication intégrale d'articles tiers (interdite par le droit d'auteur, voir [03_security.md](03_security.md)).
* Collecte de réseaux sociaux nécessitant une connexion (X, LinkedIn).

## 4. Parties prenantes et utilisateurs

| Profil | Description | Besoins principaux |
|---|---|---|
| Administrateur | Réda, propriétaire du site | Contrôler les sources, relire si besoin, suivre coûts et qualité |
| Lecteur | Visiteur du site, anonyme | Lire vite l'essentiel, accéder aux sources, retrouver un sujet passé |
| Abonné | Lecteur inscrit à la newsletter | Recevoir la revue par email, se désinscrire facilement |

## 5. Exigences fonctionnelles

Priorité : M (indispensable), S (souhaitable), C (si le temps le permet).

| Code | Exigence | Priorité |
|---|---|---|
| EF01 | L'agent collecte les sources actives selon un calendrier configurable | M |
| EF02 | L'agent extrait titre, date, auteur, texte et langue de chaque article | M |
| EF03 | L'agent écarte les doublons exacts et les quasi-doublons | M |
| EF04 | L'agent regroupe les articles traitant du même événement en un « sujet » | M |
| EF05 | L'agent attribue à chaque sujet un ou plusieurs thèmes (modèles, recherche, produits, financement, régulation, open source, sécurité de l'IA, usages) | M |
| EF06 | L'agent attribue un score d'importance de 0 à 100 et justifie ce score en une phrase | M |
| EF07 | L'agent rédige un titre et un résumé en français de 60 à 120 mots par sujet, avec la liste des sources | M |
| EF08 | L'agent compose la revue quotidienne : l'essentiel (5 sujets maximum), puis les sujets par thème | M |
| EF09 | La revue est publiée automatiquement à l'heure prévue, sauf blocage par l'administrateur (H7) | M |
| EF10 | Le lecteur consulte l'archive par date, thème, source et mot-clé | M |
| EF11 | L'administrateur ajoute, modifie, suspend une source et voit son état de santé | M |
| EF12 | L'administrateur modifie un résumé ou retire un sujet avant ou après publication | M |
| EF13 | Le lecteur s'abonne à la newsletter avec double opt-in et se désinscrit en un clic | S |
| EF14 | La synthèse hebdomadaire met en perspective les tendances de la semaine | S |
| EF15 | Un flux RSS de la revue est disponible | S |
| EF16 | Le tableau de bord affiche le coût IA par jour et par étape | S |
| EF17 | Recherche sémantique dans l'archive (« trouver les sujets proches de… ») | C |
| EF18 | Alerte en temps réel pour un sujet très important (score supérieur à 90) | C |

## 6. Exigences non fonctionnelles

| Code | Exigence |
|---|---|
| ENF1 | Pages publiques chargées en moins de 2 secondes sur mobile 4G |
| ENF2 | Accessibilité conforme RGAA et WCAG 2.1 niveau AA |
| ENF3 | Hébergement des données dans l'Union européenne |
| ENF4 | Conformité RGPD pour les abonnés, respect du droit d'auteur et des fichiers robots.txt |
| ENF5 | Chaque résumé cite ses sources par un lien ; aucune affirmation sans source |
| ENF6 | Reprise automatique après panne d'une source sans bloquer la revue |
| ENF7 | Journalisation de chaque exécution et de chaque appel IA (coût, durée, résultat) |

## 7. Règles métier

* RM1 : un sujet n'entre dans la revue que s'il a au moins une source datée de moins de 36 heures.
* RM2 : l'essentiel du jour contient les 5 sujets au score le plus élevé, avec au maximum 2 sujets du même thème.
* RM3 : un sujet déjà publié n'est republié que s'il présente un fait nouveau ; il est alors marqué « mise à jour ».
* RM4 : le résumé ne contient aucune citation de plus de 25 mots d'une source.
* RM5 : les sources classées « fiabilité faible » ne peuvent pas porter seules un sujet de l'essentiel.

## 8. Indicateurs de suivi

* Nombre d'articles collectés, retenus, regroupés par jour.
* Taux d'échec par source.
* Ponctualité de publication.
* Coût IA par revue.
* Lectures par revue, taux d'ouverture et de clic de la newsletter, désinscriptions.
* Note qualité hebdomadaire donnée par l'administrateur (1 à 5).

## 9. Contraintes et dépendances

* Dépendance à l'API Claude d'Anthropic et à la disponibilité des sources.
* Conditions d'utilisation de chaque source à vérifier avant activation.
* Mode d'intégration au site existant à confirmer (question ouverte n°1).

## 10. Critères d'acceptation de la version 1

1. Sept revues quotidiennes consécutives publiées à l'heure sans intervention.
2. Échantillon de 30 résumés relus : aucune erreur factuelle majeure, chaque résumé a ses liens.
3. Audit d'accessibilité AA sans anomalie bloquante.
4. Revue de sécurité de [03_security.md](03_security.md) validée.
5. Coût mesuré sur une semaine inférieur au plafond défini.
