<p align="center">
  <img src="docs/images/hero.png" alt="PubMap : d'un projet QGIS à une carte web statique qui raconte une histoire" width="100%">
</p>

<p align="center">
  <a href="README.md">English version</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#latelier">L'atelier</a> ·
  <a href="#traduction-des-styles">Traduction des styles</a> ·
  <a href="#licence">Licence</a>
</p>

<p align="center">
  <img alt="QGIS 3.40+" src="https://img.shields.io/badge/QGIS-3.40%2B-589632">
  <img alt="MapLibre GL JS 6" src="https://img.shields.io/badge/MapLibre_GL_JS-6-396cb2">
  <img alt="Licence GPL-3.0 ou ultérieure" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-ffb31a">
  <img alt="Statut : expérimental" src="https://img.shields.io/badge/statut-exp%C3%A9rimental-8a8f8c">
</p>

**PubMap** est un plugin QGIS qui publie votre carte en **site web statique** propulsé par **MapLibre GL JS 6**.
Les styles QGIS sont traduits, la carte raconte son histoire en chapitres, et l'allure du site se règle entièrement.
Le résultat est un dossier de fichiers ordinaires : il se dépose sur n'importe quel hébergement statique, sans serveur
à faire tourner ni clé d'API.

<p align="center">
  <img src="docs/images/site-editorial.png" alt="Un site exporté par PubMap sur La Réunion : un panneau de récit avec chiffres clés et chapitres, à côté d'une carte de la densité de population, du cœur du Parc national en hachures vertes, des routes principales et des plus hauts sommets" width="100%">
  <br><sub>Un site exporté, thème « Éditorial » : La Réunion en données ouvertes. Styles QGIS conservés tels quels, hachures comprises.</sub>
</p>

<table>
  <tr>
    <td width="77%"><img src="docs/images/site-dark.jpg" alt="Le même site en thème sombre, sur les photographies aériennes de l'IGN, panneau flottant et récit qui défile"></td>
    <td width="23%"><img src="docs/images/site-phone.png" alt="Le même site sur téléphone, zoomé sur les cirques : la carte en haut, le récit dans un tiroir"></td>
  </tr>
  <tr>
    <td><sub>Même projet, thème « Sombre » sur photographies aériennes IGN, panneau flottant, récit qui défile.</sub></td>
    <td><sub>Sur téléphone, chapitre « The cirques » : le récit monte dans un tiroir.</sub></td>
  </tr>
</table>

## Pourquoi PubMap

- **Votre symbologie QGIS est conservée.** Rendus catégorisés, gradués et par règles, symboles SVG, hachures, dégradés
  et tailles définies par les données passent tous. Ce que MapLibre ne sait pas dessiner, QGIS le dessine pour lui.
- **Une carte qui dit quelque chose.** Un titre-message, des chiffres clés et des chapitres qui déplacent la carte et
  changent les couches, en onglets ou en récit qui défile.
- **Un site à votre image.** Quatre thèmes de départ, cinq couleurs, des polices intégrées, cinq dispositions du
  panneau et un mode téléphone, avec une maquette en direct pendant les réglages.
- **Rien à maintenir.** Du HTML, du CSS, du JS et du GeoJSON. Cloudflare Pages, Netlify, GitHub Pages ou n'importe quel
  serveur web conviennent.

## L'atelier

La fenêtre du plugin guide en cinq étapes. Elle existe en français et en anglais, en thème sombre ou clair ; sa couleur
se choisit dans les préférences (bouton ⚙ de l'en-tête) ou suit celle de la carte.

<table>
  <tr>
    <td><img src="docs/images/workshop-layers.png" alt="Étape 1, Couches : l'arbre des couches QGIS avec un interrupteur par couche, et les réglages de la couche choisie"></td>
    <td><img src="docs/images/workshop-style.png" alt="Étape 2, Style : quatre thèmes de départ, les couleurs et une maquette du site en direct"></td>
  </tr>
  <tr>
    <td><b>01 Couches</b> : ce que montre la carte, couche par couche.</td>
    <td><b>02 Style</b> : thèmes, couleurs, disposition et polices, avec maquette en direct.</td>
  </tr>
  <tr>
    <td><img src="docs/images/workshop-story.png" alt="Étape 3, Récit : surtitre, titre, introduction, chiffres clés et chapitres"></td>
    <td><img src="docs/images/workshop-basemap.png" alt="Étape 4, Fond : une grille de fonds de carte sans clé"></td>
  </tr>
  <tr>
    <td><b>03 Récit</b> : titre-message, chiffres clés et chapitres.</td>
    <td><b>04 Fond</b> : fonds sans clé, territoire, vue initiale.</td>
  </tr>
</table>

<sub>Captures de l'atelier en anglais ; il passe en français tout seul si QGIS est en français.</sub>

| Étape | Ce qu'on y règle |
|---|---|
| 01 Couches | couches publiées, nom, style QGIS ou cercles proportionnels, champs des fenêtres d'information, champs que le visiteur peut filtrer, regroupement des points proches, étiquettes, simplification |
| 02 Style | thème de départ (Clair, Sombre, Éditorial, Verre), 5 couleurs, arrondis, ombre, verre, panneau (gauche, droite, flottant, bas, minimal), mode téléphone (tiroir, pile), polices intégrées, CSS et HTML libres, avec maquette en direct |
| 03 Récit | surtitre, titre-message, introduction (markdown léger), 4 chiffres clés, chapitres (onglets ou défilement) avec emprise capturée sur le canevas et couches visibles, sources |
| 04 Fond | fonds sans clé (IGN Géoplateforme, OpenFreeMap) ou fond personnalisé (XYZ, WMTS, style MapLibre), textes masquables, gris, opacité, territoire (contour + voile), vue initiale, zooms, carte bloquée sur son emprise |
| 05 Publier | langue du site (français ou anglais), aperçu local, export, bilan (couches, entités, poids), avertissements de traduction et de poids |

Le bouton **Configuration** de l'en-tête enregistre tous ces réglages dans un fichier `.json` et les recharge, dans le même
projet ou dans un autre : les couches sont retrouvées par identifiant, puis par nom.

### Dans l'atelier

- Couches présentées en arborescence, avec les dossiers du panneau Couches de QGIS : un interrupteur par dossier (état partiel affiché), réglages du dossier (nom, coché à l'ouverture, « un seul élément à la fois », replié).
- Sélection multiple (Ctrl / Maj + clic) : activer, visibilité, liste, légende, opacité, simplification, téléchargement, champs des fenêtres, d'un coup ; « Tout activer », « Comme dans QGIS ».
- Par couche : opacité, plage de zoom (reprend la visibilité selon l'échelle de QGIS), données téléchargeables en GeoJSON.
- Plusieurs fonds de carte : le site propose alors un sélecteur ; le fond d'ouverture se choisit.
- Préférences de l'atelier (⚙) : langue (auto, français, anglais), thème sombre ou clair, couleur (8 teintes proposées, couleur libre, ou celle de la carte).

### Outils de la carte (chacun se désactive)

Recherche dans les données · recherche d'adresse (IGN pour la France, OpenStreetMap pour le monde) · filtres par valeur, nombre, date ou texte · plein écran · vue initiale · ma position · échelle · rotation et boussole · nom au survol ·
Ctrl + molette pour une carte intégrée · mesure des distances et surfaces (clic droit pour terminer, la forme reste jusqu'au clic sur sa croix) · table attributaire (filtre, tri, export CSV) ·
partage de la vue et code d'intégration (iframe) · export PNG · impression · coordonnées sous la souris ·
signets du projet QGIS · mini-carte · globe. Les outils avancés se coupent d'un seul interrupteur et peuvent se replier
derrière un bouton « clé » dans le site.

## Traduction des styles

- Symbole unique, catégorisé, gradué sur un champ → expressions MapLibre `case` (remplissage, contour, tirets, décalage, cercles).
- Rendus par règles, classifications sur expression et autres moteurs → QGIS calcule la clé de légende de chaque entité à l'export (`_k`), MapLibre filtre dessus : rendu identique, règles cumulables comprises.
- Symboles que MapLibre ne sait pas dessiner (SVG, formes, polices, marqueurs le long des lignes, lignes hachurées, flèches, motifs de remplissage) → dessinés par QGIS en PNG (double densité) et affichés en icônes ou motifs. Hachures (`LinePatternFill`) générées en tuiles raccordables.
- Tailles en unités carte / mètres → suivent le zoom (interpolation exponentielle selon la latitude).
- Propriétés définies par les données (taille, angle, couleurs, épaisseur, décalage, activation) → évaluées par entité à l'export (`_d…`).
- Cercles proportionnels calculés à l'export (surface ∝ valeur), légende emboîtée.
- Diagrammes de QGIS : camemberts, histogrammes et barres empilées, avec leurs valeurs, tailles, couleurs, axes et légende (les diagrammes « texte » sont signalés, pas dessinés).
- Boutons des couches au choix : dans une liste à part, ou directement dans la légende (Style > Mise en page).
- Accents : textes normalisés, et réparés quand une couche a été lue avec le mauvais encodage.
- Dégradés (linéaires, radiaux, ombrés) : peints par QGIS dans une image Web Mercator calée sous la couche.
- Regroupements : les points proches forment des cercles numérotés ; un clic zoome dessus.
- Couches images : les services WMS, WMTS et XYZ sont utilisés en direct (WMS interrogeable au clic), les rasters locaux sont dessinés par QGIS dans une image, avec leur style et leur légende. PubMap teste chaque service et prévient s'il refuse les autres sites.
- Restent approximés (avec avertissement) : marqueurs aux sommets.

Testé sur 15 projets (≈ 170 couches) : aucun échec d'export. Coordonnées allégées à l'export (Z/M retirés, sommets confondus supprimés).

## Le site exporté

- Liste des couches en dossiers repliables ; dossiers exclusifs (un seul élément affiché à la fois) pour comparer des planches.
- Cartes qui se recouvrent (mêmes zones, couleurs opaques) montrées une à la fois, sans réglage ; modifiable page Couches.
- Couches hors de leur plage de zoom grisées dans la liste ; bouton « zoomer sur la couche ».
- Fenêtres d'information : liens et images reconnus, plusieurs entités superposées feuilletées (1 / n), entité sélectionnée surlignée.
- Lien de vue partageable (`?vue=zoom/lat/lng`), balises OpenGraph, panneau repliable sur ordinateur, indicateur de chargement, avis si un fichier de données manque.
- Site en français ou en anglais (textes, contrôles MapLibre, format des nombres).

Fichiers : `index.html`, `pubmap.js`, `pubmap.css`, `config.json`, `data/*.geojson`, `lib/` (MapLibre, BSD-3), `fonts/` (OFL, seulement celles utilisées).
MapLibre 6 est distribué en modules ES : le site doit être servi en **http(s)** (n'importe quel hébergement statique),
pas ouvert en `file://`. L'aperçu du plugin lance pour cela un petit serveur sur 127.0.0.1.

Mise en ligne gratuite : Cloudflare Pages (glisser-déposer du dossier) ou
`npx wrangler pages deploy <dossier> --project-name=ma-carte`.

## Installation

Nécessite **QGIS 3.40 ou ultérieur** (Qt 5), rien d'autre. Une fois activé, PubMap apparaît dans le menu **Internet** et la
barre d'outils Web.

### Depuis QGIS (Windows, Linux, macOS)

Disponible dès que PubMap sera accepté dans le dépôt officiel des extensions : Extensions → Installer/Gérer les
extensions → Paramètres → cocher « Afficher les extensions expérimentales », puis chercher **PubMap**.

### Windows, depuis GitHub

1. Sur la [page du dépôt](https://github.com/sphaxyycode/pubmap), cliquer sur **Code → Download ZIP**, puis clic droit sur
   le fichier téléchargé → **Extraire tout**.
2. Dans QGIS : Préférences → Profils utilisateurs → **Ouvrir le dossier du profil actif**. Dans la fenêtre qui s'ouvre,
   aller dans `python`, puis `plugins` (créer ces dossiers s'ils n'existent pas). Le chemin habituel est
   `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins`.
3. Y copier le dossier **`pubmap`** qui se trouve *à l'intérieur* de `pubmap-main`. On doit obtenir
   `plugins\pubmap\metadata.txt`.
4. Redémarrer QGIS, puis cocher **PubMap** dans Extensions → Installer/Gérer les extensions → Installées.

Pour mettre à jour, fermer QGIS et remplacer le dossier `pubmap` par le nouveau.

> « Installer depuis un ZIP » ne fonctionne pas avec le fichier téléchargé sur GitHub : il contient tout le dépôt, pas
> seulement le plugin.

Avec Git, dans PowerShell (un simple `git pull` suffit ensuite pour mettre à jour, sans droits d'administrateur) :

```powershell
git clone https://github.com/sphaxyycode/pubmap.git
$plugins = "$env:APPDATA\QGIS\QGIS3\profiles\default\python\plugins"
New-Item -ItemType Directory -Force $plugins
New-Item -ItemType Junction -Path "$plugins\pubmap" -Target "$PWD\pubmap\pubmap"
```

### Linux, depuis GitHub

```bash
git clone https://github.com/sphaxyycode/pubmap.git
mkdir -p ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins
ln -s "$PWD/pubmap/pubmap" ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/pubmap
```
Puis redémarrer QGIS et activer **PubMap** dans Extensions → Installer/Gérer les extensions.

PubMap est développé et testé sous Linux. Windows et QGIS 4 n'ont pas encore été testés : les retours sont les bienvenus
dans les [issues](https://github.com/sphaxyycode/pubmap/issues).

## Vie privée et réseau

Le plugin n'envoie aucune de vos données : le serveur d'aperçu n'écoute que sur 127.0.0.1 et l'export s'écrit dans le dossier
choisi ; à l'export, il demande une image d'essai à chaque service WMS, WMTS ou XYZ publié. Le site exporté charge les
tuiles du fond de carte choisi (IGN Géoplateforme, OpenFreeMap ou votre propre adresse) et les images de ces services
chez leurs fournisseurs. Si vous activez la recherche d'adresse (coupée par défaut), ce que le visiteur tape est envoyé
au service choisi : IGN ou OpenStreetMap. Les fonds IGN couvrent surtout la France.

## Tests (hors écran)

```bash
QT_QPA_PLATFORM=offscreen python3 tests/test_export.py   # exporte tests/data/demo.qgs et contrôle le site
QT_QPA_PLATFORM=offscreen python3 tests/test_features.py # diagrammes, accents, filtres, regroupements, images, fichiers de configuration
QT_QPA_PLATFORM=offscreen python3 tests/grab_ui.py <projet.qgz> <dossier_images>
python3 tests/shot_cdp.py http://127.0.0.1:PORT/ capture.png [largeur hauteur] [js]
python3 docs/showcase/fetch_reunion.py                   # télécharge les données ouvertes de la carte du README
python3 docs/showcase/render.py                          # refait les images du README (QGIS + Chrome)
```

`tests/data/` contient un petit jeu de données inventé ; `docs/showcase/` construit le projet La Réunion des captures.

**Données de la carte du README** : population INSEE et contours IGN via [geo.api.gouv.fr](https://geo.api.gouv.fr)
(Licence Ouverte 2.0) ; sommets, routes principales et cœur du Parc national © les contributeurs
d'[OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL) ; fonds de carte et photographies aériennes © IGN Géoplateforme.

## Licence

PubMap est distribué sous **GNU GPL, version 3 ou ultérieure** (voir [LICENSE](LICENSE)).
Les fichiers copiés dans les sites exportés (`index.html`, `pubmap.js`, `pubmap.css`, icônes) sont sous **licence MIT**
(`pubmap/web/lib/PUBMAP-LICENSE.txt`) : vos cartes et vos sites restent à vous, aux conditions de votre choix.
Les composants livrés gardent leur licence : MapLibre GL JS (BSD-3-Clause) et les polices Space Grotesk, Inter, Fraunces,
Source Serif 4 et JetBrains Mono (SIL OFL 1.1) ; les textes sont à côté des fichiers.
