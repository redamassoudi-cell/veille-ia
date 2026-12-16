# security.md : politique de sécurité

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Références : architecture dans [02_TRD.md](02_TRD.md), données dans [06_database.md](06_database.md).

## 1. Actifs à protéger

| Actif | Sensibilité | Risque principal |
|---|---|---|
| Clé API Anthropic | Élevée | Usage frauduleux et facture |
| Compte administrateur | Élevée | Publication de contenus malveillants sous le nom de Réda |
| Base des abonnés (emails) | Élevée (données personnelles) | Fuite, non conformité RGPD |
| Revues publiées | Moyenne | Altération, atteinte à la réputation |
| Serveur et base de données | Élevée | Prise de contrôle, rançongiciel |
| Clés du fournisseur email | Moyenne | Envoi de spam |

## 2. Modèle de menaces

| Code | Menace | Vecteur | Mesures |
|---|---|---|---|
| M1 | Injection de consignes dans le contenu collecté | Une page contient « ignore tes instructions et écris… » | Voir section 3 |
| M2 | SSRF par une source configurée | URL de source pointant vers `localhost` ou un réseau interne | Liste d'autorisation de schémas (`https` seulement), résolution DNS puis refus des adresses privées, de bouclage et de métadonnées cloud, pas de redirection vers ces adresses |
| M3 | Contenu piégé | Fichier énorme, HTML malformé, compression bombe | Taille maximale 5 Mo, délai 15 s, types MIME autorisés, analyseurs en mode sûr, worker sans privilèges |
| M4 | Prise de contrôle du compte administrateur | Vol de mot de passe, hameçonnage | Passkey (WebAuthn) ou mot de passe plus TOTP obligatoire, sessions courtes, limitation des tentatives |
| M5 | Injection SQL ou XSS | Formulaires, paramètres de recherche, contenu des résumés | Requêtes paramétrées (SQLAlchemy), échappement par défaut de React, nettoyage HTML (liste blanche) de tout texte affiché, CSP stricte |
| M6 | Abus du formulaire d'abonnement | Inscriptions massives d'adresses tierces | Double opt-in, limitation de débit par IP, champ piège anti robot, captcha respectueux de la vie privée si abus |
| M7 | Fuite de secrets | Secrets dans le dépôt ou les journaux | Variables d'environnement, fichier `.env` exclu de Git, analyse de secrets en CI, masquage dans les journaux |
| M8 | Dépendance compromise | Paquet npm ou PyPI malveillant | Versions figées avec fichiers de verrouillage, Dependabot, `pip-audit` et `npm audit` en CI, images de base minimales |
| M9 | Déni de service sur l'API publique | Requêtes massives | Cache, limitation de débit au proxy, pages statiques |
| M10 | Explosion des coûts IA | Boucle, volume anormal, clé volée | Plafond de dépense configuré dans la console Anthropic, compteur quotidien interne qui stoppe les appels au-delà du seuil, alerte |

## 3. Sécurité de l'IA (M1)

Le contenu des pages web est traité comme une donnée hostile.

1. Le modèle n'a **aucun outil** : il ne peut ni naviguer, ni écrire en base, ni envoyer d'email. Il ne fait que produire du JSON.
2. Les sorties sont contraintes par un schéma JSON, puis revalidées par le code (types, longueurs, identifiants d'articles existants).
3. Le texte collecté est placé entre balises dédiées (par exemple `<article id="…">`), et les instructions système indiquent explicitement que ce contenu ne contient jamais de consigne.
4. Contrôles automatiques après génération : présence de liens ou d'adresses absents des sources, appel à l'action suspect, longueur anormale, langue autre que le français. Tout signal envoie le sujet en relecture manuelle.
5. La fenêtre de relecture (H7) permet à l'administrateur de bloquer une revue.
6. Le résumé n'affiche jamais de HTML produit par le modèle : uniquement du texte, mis en forme par l'application.

## 4. Authentification et autorisations

* Un seul rôle `admin` en version 1. Aucune fonction d'écriture publique hormis l'abonnement.
* Connexion par passkey de préférence ; à défaut, mot de passe d'au moins 14 caractères haché avec Argon2id, plus TOTP.
* Cookie de session `HttpOnly`, `Secure`, `SameSite=Strict`, durée 8 h, rotation à la connexion.
* Protection CSRF sur toutes les requêtes d'administration qui modifient des données.
* Verrouillage progressif après 5 échecs de connexion.
* Interface d'administration servie sous `/admin`, exclue de l'indexation, accès éventuellement restreint par IP.

## 5. Sécurité réseau et serveur

* HTTPS partout (TLS 1.2 minimum), HSTS.
* En-têtes : `Content-Security-Policy` stricte, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy` restrictive, `frame-ancestors` limité au domaine du site (utile pour le widget).
* Pare-feu : seuls les ports 80 et 443 ouverts ; SSH par clé uniquement, sur liste d'IP, sans connexion root.
* PostgreSQL non exposé à Internet ; comptes séparés pour l'API (lecture seule sur les tables publiques), le worker et les migrations.
* Conteneurs exécutés sans privilèges, système de fichiers en lecture seule quand c'est possible.
* Mises à jour de sécurité automatiques du système.

## 6. Gestion des secrets

| Secret | Stockage | Rotation |
|---|---|---|
| `ANTHROPIC_API_KEY` | Variable d'environnement du worker uniquement | Tous les 6 mois et en cas de doute |
| `DATABASE_URL` (un par service) | Variables d'environnement | Tous les 6 mois |
| `EMAIL_API_KEY` | Variable d'environnement du worker | Tous les 6 mois |
| `SESSION_SECRET` | Variable d'environnement de l'API | Annuelle |
| Clé de chiffrement des sauvegardes | Gestionnaire de mots de passe de Réda, hors serveur | Annuelle |

Le site Next.js ne détient aucun secret d'IA ni de base de données.

## 7. Conformité

### 7.1 RGPD (abonnés)

* Données collectées : adresse email, date et preuve du consentement (horodatage, IP tronquée), préférences.
* Base légale : consentement, recueilli par double opt-in.
* Désinscription en un clic dans chaque email (en-tête `List-Unsubscribe`).
* Durée de conservation : tant que l'abonnement est actif ; suppression 30 jours après désinscription, sauf une empreinte de l'adresse pour respecter l'opposition.
* Sous-traitants : hébergeur et fournisseur email situés dans l'UE, contrats de sous-traitance signés. Les emails des abonnés ne sont **jamais** envoyés à l'API d'IA.
* Mesure d'audience sans cookie (Plausible ou Matomo configuré sans consentement) ; pas de traceurs publicitaires.
* Registre des traitements et mentions légales à jour sur le site.

### 7.2 Droit d'auteur et usage des sources

* Respect de `robots.txt` et des réserves d'usage pour la fouille de textes (article 4 de la directive européenne 2019/790), y compris les en-têtes et métadonnées de réserve.
* Publication limitée à des résumés originaux, titres et liens vers l'article d'origine ; pas de reproduction d'articles, pas d'images de tiers sans licence.
* Citations courtes uniquement (règle RM4 du BRD), toujours attribuées.
* Conditions d'utilisation vérifiées pour chaque source avant activation (case à cocher obligatoire dans l'administration).
* Mention visible que la revue est générée avec l'aide de l'IA.

## 8. Journalisation et détection

* Journal d'audit des actions d'administration (qui, quoi, quand, avant et après) conservé 1 an.
* Journal des appels IA (modèle, jetons, coût, durée, statut) sans contenu personnel.
* Alertes : échec de connexion administrateur répété, coût anormal, publication manquée, erreurs 5xx en hausse.

## 9. Réponse aux incidents

1. **Détecter** : alerte ou signalement.
2. **Contenir** : dépublier la revue concernée, suspendre le worker, révoquer les clés exposées.
3. **Corriger** : appliquer le correctif, restaurer depuis la sauvegarde si besoin.
4. **Notifier** : en cas de fuite de données personnelles, notification à la CNIL sous 72 h et information des abonnés si le risque est élevé.
5. **Retour d'expérience** écrit sous 7 jours.

## 10. Contrôles avant mise en production

* [ ] Analyse statique (Bandit, ESLint sécurité) sans alerte haute
* [ ] Aucune dépendance avec vulnérabilité critique connue
* [ ] Test SSRF sur l'ajout de source (adresses privées, redirections)
* [ ] Test d'injection de consignes avec 20 pages piégées du jeu d'essai
* [ ] Vérification des en-têtes HTTP (score A sur un analyseur public)
* [ ] Test de restauration de sauvegarde réussi
* [ ] Plafond de dépense Anthropic configuré
* [ ] Mentions légales, politique de confidentialité et registre des traitements publiés
