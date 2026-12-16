# Design UI/UX

Agent de veille actualités IA. Version 0.1 du 16 décembre 2026.

Références : exigences dans [01_BRD.md](01_BRD.md), API dans [02_TRD.md](02_TRD.md).

## 1. Principes

1. **L'essentiel d'abord.** En 30 secondes, le lecteur sait ce qui compte aujourd'hui.
2. **Toujours la source.** Chaque sujet montre d'où vient l'information, en un clic.
3. **Calme et lisible.** Typographie confortable, pas de carrousel, pas de fenêtre surgissante, pas de publicité.
4. **Mobile en premier.** La majorité des lectures du matin se font sur téléphone.
5. **Transparence.** La revue est signalée comme générée avec l'aide de l'IA, avec la date et l'heure de mise à jour.

## 2. Personas

| Persona | Contexte | Attente |
|---|---|---|
| Sophie, lectrice pressée | Lit dans les transports, 5 minutes | L'essentiel en une page, lecture fluide sur mobile |
| Karim, professionnel de la tech | Veut creuser un sujet | Accès rapide aux sources, archive filtrable par thème |
| Réda, administrateur | Vérifie la revue avant 7 h | Relecture rapide, correction en ligne, bouton de blocage clair |

## 3. Plan du site

```
Accueil (revue du jour)
├── Revue d'un jour        /revue/2027-03-12
├── Synthèse hebdomadaire  /hebdo/2027-s11
├── Sujet                  /sujet/{slug}
├── Archive et recherche   /archive?theme=&q=
├── Thème                  /theme/{slug}
├── Newsletter             /newsletter
├── À propos et méthode    /a-propos
└── Administration         /admin
    ├── Tableau de bord
    ├── Relecture de la revue
    ├── Sources
    ├── Exécutions
    └── Paramètres
```

## 4. Parcours clés

### P1 Lire la revue du jour (lecteur)
Accueil → lecture de l'essentiel → clic sur un sujet → lecture du résumé et des points clés → clic sur une source (nouvel onglet).

### P2 Retrouver un sujet passé (lecteur)
Archive → saisie d'un mot-clé ou choix d'un thème → filtre par période → résultat → page du sujet.

### P3 S'abonner (lecteur)
Bloc d'abonnement en bas de la revue → saisie de l'email → message « vérifiez votre boîte » → clic dans l'email → page de confirmation.

### P4 Relire et publier (administrateur)
Email de 6 h 30 « Revue prête » → page de relecture → corrections en ligne ou masquage d'un sujet → « Publier maintenant » ou laisser partir à 7 h 00 → ou « Bloquer la publication ».

### P5 Ajouter une source (administrateur)
Sources → « Ajouter » → URL et type → « Tester » (aperçu des 5 derniers articles) → cocher « conditions d'utilisation vérifiées » → activer.

## 5. Maquettes filaires

### 5.1 Accueil, mobile

```
┌──────────────────────────────┐
│ ☰  Veille IA         [S'abonner]
├──────────────────────────────┤
│ Jeudi 12 mars 2027           │
│ Mise à jour 7 h 00 · 34 sujets│
│                              │
│ « Trois phrases d'introduction│
│ qui donnent le ton du jour. » │
│                              │
│ L'ESSENTIEL                  │
│ ┌──────────────────────────┐ │
│ │ 1  [Modèles]   ●●●●○     │ │
│ │ Titre du sujet en deux   │ │
│ │ lignes maximum           │ │
│ │ Résumé court, 2 lignes…  │ │
│ │ 4 sources · Lire ›       │ │
│ └──────────────────────────┘ │
│ ┌──────────────────────────┐ │
│ │ 2  [Régulation] ●●●●○    │ │
│ │ …                        │ │
│ └──────────────────────────┘ │
│                              │
│ PAR THÈME                    │
│ [Tous][Modèles][Recherche]…  │
│ • Titre de sujet      Lire › │
│ • Titre de sujet      Lire › │
│                              │
│ ┌──────────────────────────┐ │
│ │ Recevez la revue chaque  │ │
│ │ matin  [email   ][OK]    │ │
│ └──────────────────────────┘ │
│ Généré avec l'aide de l'IA · │
│ Méthode · Mentions légales   │
└──────────────────────────────┘
```

### 5.2 Page sujet, ordinateur

```
┌────────────────────────────────────────────────────────────┐
│ Veille IA   Revue  Hebdo  Archive  Thèmes      [S'abonner] │
├────────────────────────────────────────────────────────────┤
│ ‹ Revue du 12 mars                                         │
│ [Modèles] [Open source]          Importance ●●●●○ (82)     │
│ Titre du sujet                                             │
│ Mis à jour le 12 mars à 6 h 15 · 4 sources                 │
│                                                            │
│ Résumé (60 à 120 mots)              │ SOURCES              │
│ …                                   │ ▸ Source A · EN · 11/03│
│                                     │ ▸ Source B · FR · 12/03│
│ Points clés                         │ ▸ Source C · EN · 12/03│
│ • …                                 │                      │
│ • …                                 │ SUJETS PROCHES       │
│                                     │ ▸ …                  │
│ Pourquoi c'est important            │ ▸ …                  │
│ …                                   │                      │
└────────────────────────────────────────────────────────────┘
```

### 5.3 Relecture, administration

```
┌────────────────────────────────────────────────────────────┐
│ Revue du 12 mars · BROUILLON · publication auto à 7 h 00   │
│ [Publier maintenant]  [Bloquer la publication]  [Aperçu]   │
├────────────────────────────────────────────────────────────┤
│ Introduction  [Modifier]                                   │
│ ⚠ 1 sujet signalé pour relecture                           │
│                                                            │
│ ⋮⋮ 1 Titre…   82  [Modifier] [Masquer] [Sources ▾]         │
│ ⋮⋮ 2 Titre…   79  [Modifier] [Masquer] [Sources ▾]         │
│ ⚠  3 Titre…   77  Motif : lien absent des sources          │
│ …                                                          │
│ Coût de cette revue : 3,52 $ · 412 articles · 34 sujets    │
└────────────────────────────────────────────────────────────┘
```

### 5.4 Sources, administration

Tableau : nom, type, langue, fiabilité, état (sain, dégradé, suspendu), dernier succès, articles sur 7 jours, actions (tester, suspendre, modifier).

## 6. Système visuel

### 6.1 Jetons de design

| Jeton | Valeur claire | Valeur sombre | Usage |
|---|---|---|---|
| `color.bg` | #FFFFFF | #0F1115 | Fond |
| `color.surface` | #F6F7F9 | #181B21 | Cartes |
| `color.text` | #14161A | #ECEEF2 | Texte principal |
| `color.text.muted` | #5B616E | #A3A9B6 | Métadonnées |
| `color.accent` | #3B4BDB | #8E9BFF | Liens, boutons |
| `color.important` | #C2410C | #FB923C | Marqueur d'importance |
| `color.border` | #E3E6EB | #2A2F38 | Séparateurs |
| `radius` | 10 px | 10 px | Cartes, boutons |
| `space` | échelle 4, 8, 12, 16, 24, 32, 48 px | | Marges |

Toutes les paires texte et fond respectent un contraste d'au moins 4,5:1. Les couleurs seront adaptées à la charte du site de Réda au cadrage.

### 6.2 Typographie

* Titres : Inter, 600, tailles 28 / 22 / 18 px (mobile) et 36 / 26 / 20 px (ordinateur).
* Texte : Inter ou police système, 17 px, interligne 1,6, 70 caractères par ligne au plus.
* Fontes auto-hébergées (pas d'appel à un service tiers).

### 6.3 Composants

| Composant | Variantes et états |
|---|---|
| Carte sujet | Essentiel (avec rang et résumé), compacte (titre seul), mise à jour (badge « mis à jour ») |
| Badge thème | 8 thèmes, couleur neutre et libellé texte (pas d'information portée par la seule couleur) |
| Indicateur d'importance | 5 points plus valeur numérique en texte accessible |
| Liste de sources | Nom, langue, date, icône de lien externe |
| Filtres | Puces sélectionnables, défilement horizontal sur mobile |
| Formulaire d'abonnement | Repos, saisie, erreur, envoi, succès |
| Bandeau administrateur | Brouillon, publié, bloqué |
| États vides | « Pas encore de revue aujourd'hui, elle arrive à 7 h » ; « Aucun résultat, essayez un autre mot » |

## 7. Accessibilité (RGAA, WCAG 2.1 AA)

* Navigation complète au clavier, focus visible, lien d'évitement « Aller au contenu ».
* Structure de titres logique, repères ARIA (`header`, `nav`, `main`, `footer`).
* Liens externes annoncés (« ouvre un nouvel onglet »).
* Respect de `prefers-reduced-motion` et `prefers-color-scheme`.
* Cibles tactiles d'au moins 44 × 44 px.
* Langue des citations étrangères déclarée (`lang="en"`).

## 8. Contenus et microcopie

* Ton : clair, factuel, sans jargon inutile ni superlatif.
* Le titre d'un sujet décrit le fait (« Mistral publie un modèle de 12 milliards de paramètres sous licence Apache »), jamais un appât à clic.
* Mention en pied de page : « Revue rédigée automatiquement avec l'aide de l'IA à partir des sources citées. Signalez une erreur. »
* Email de newsletter : objet « Veille IA du 12 mars : » suivi du titre du premier sujet.

## 9. Newsletter

Gabarit email responsive à une colonne : introduction, essentiel (5 sujets avec titre, 2 lignes, lien), lien « Lire la revue complète », pied avec désinscription et mentions. Version texte brut systématique.

## 10. Mesure de l'expérience

* Temps de lecture moyen de la revue, profondeur de défilement, clics vers les sources.
* Bouton « Ce résumé était utile ? Oui / Non » sur chaque sujet (exigence C, anonyme).
* Test utilisateur avec 5 personnes avant la mise en ligne.
