<p align="center">
  <img src="docs/images/hero.png" alt="PubMap: turn a QGIS project into a static web map that tells a story" width="100%">
</p>

<p align="center">
  <a href="README.fr.md">Version française</a> ·
  <a href="#install">Install</a> ·
  <a href="#the-workshop">The workshop</a> ·
  <a href="#style-translation">Style translation</a> ·
  <a href="#licence">Licence</a>
</p>

<p align="center">
  <img alt="QGIS 3.40+" src="https://img.shields.io/badge/QGIS-3.40%2B-589632">
  <img alt="MapLibre GL JS 6" src="https://img.shields.io/badge/MapLibre_GL_JS-6-396cb2">
  <img alt="Licence GPL-3.0-or-later" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-ffb31a">
  <img alt="Status: experimental" src="https://img.shields.io/badge/status-experimental-8a8f8c">
</p>

**PubMap** is a QGIS plugin that publishes your map as a **static website** powered by **MapLibre GL JS 6**.
Your QGIS styles are translated, the map tells its story in chapters, and the look of the site is yours to set.
The result is a folder of plain files: put it on any static host, with no server to run and no API key.

<p align="center">
  <img src="docs/images/site-editorial.png" alt="An exported PubMap site about La Réunion: a story panel with key figures and chapters, next to a map of population density, the national park core in green hatches, the main roads and the highest summits" width="100%">
  <br><sub>An exported site, “Editorial” theme: La Réunion from open data. QGIS styles kept as they are, hatches included.</sub>
</p>

<table>
  <tr>
    <td width="77%"><img src="docs/images/site-dark.jpg" alt="The same site in the dark theme, over IGN aerial imagery, with a floating panel and a scrolling story"></td>
    <td width="23%"><img src="docs/images/site-phone.png" alt="The same site on a phone, zoomed on the cirques: the map on top, the story in a drawer below"></td>
  </tr>
  <tr>
    <td><sub>Same project, “Dark” theme over IGN aerial imagery, floating panel, scrolling story.</sub></td>
    <td><sub>On a phone, chapter “The cirques”: the story slides up in a drawer.</sub></td>
  </tr>
</table>

## Why PubMap

- **Your QGIS styling survives.** Categorized, graduated and rule-based renderers, SVG markers, hatches, gradients and
  data-defined sizes all come through. What MapLibre cannot draw, QGIS draws for it.
- **A map that says something.** A headline, key figures and chapters that move the map and switch layers, as tabs or
  as a scrolling story.
- **A site that looks like yours.** Four starting themes, five colours, bundled fonts, five panel layouts and a phone
  layout, with a live mock-up while you tune it.
- **Nothing to maintain.** Plain HTML, CSS, JS and GeoJSON. Cloudflare Pages, Netlify, GitHub Pages or any web server
  will do.

## The workshop

The plugin window walks you through five steps. It speaks English and French and comes in a dark or light theme.

<table>
  <tr>
    <td><img src="docs/images/workshop-layers.png" alt="Step 1, Layers: the QGIS layer tree with a switch per layer, and the settings of the selected layer"></td>
    <td><img src="docs/images/workshop-style.png" alt="Step 2, Style: four starting themes, colour pickers and a live mock-up of the site"></td>
  </tr>
  <tr>
    <td><b>01 Layers</b>: what the map shows and how each layer behaves.</td>
    <td><b>02 Style</b>: themes, colours, layout and fonts, with a live mock-up.</td>
  </tr>
  <tr>
    <td><img src="docs/images/workshop-story.png" alt="Step 3, Story: kicker, headline, introduction, key figures and chapters"></td>
    <td><img src="docs/images/workshop-basemap.png" alt="Step 4, Basemap: a grid of keyless basemaps"></td>
  </tr>
  <tr>
    <td><b>03 Story</b>: headline, key figures and chapters.</td>
    <td><b>04 Basemap</b>: keyless basemaps, area of interest, initial view.</td>
  </tr>
</table>

| Step | What you set |
|---|---|
| 01 Layers | published layers (QGIS folders kept, exclusive folders), name, QGIS style or proportional circles, popup fields, fields visitors can filter on, clusters of nearby points, labels, opacity, zoom range, simplification, GeoJSON download |
| 02 Style | starting theme (Light, Dark, Editorial, Glass), 5 colours, corner radius, shadow, glass, panel (left, right, floating, bottom, minimal), phone layout, bundled fonts, custom CSS and HTML |
| 03 Story | kicker, headline, introduction (light markdown), key figures, chapters (tabs or scrolling) with the extent captured from the canvas and their visible layers, sources |
| 04 Basemap | keyless basemaps (IGN Géoplateforme, OpenFreeMap) or your own (XYZ, WMTS, MapLibre style), hidden labels, greyscale, opacity, area of interest (outline + veil), initial view, zooms, map locked to its extent |
| 05 Publish | site language (English or French), local preview, export, summary (layers, features, size), translation and size warnings |

The **Configuration** button of the header saves all these settings to a `.json` file and loads them back, in the same
project or in another one: layers are matched by identifier, then by name.

### Map tools (each one can be switched off)

Search the data · address search (IGN for France, OpenStreetMap for the world) · filters by value, number, date or text · fullscreen · initial view · my location · scale bar · rotation and compass · name on hover ·
Ctrl + scroll for embedded maps · distance and area measurement (right-click to finish, the shape stays until its × is clicked) · attribute table (filter, sort, CSV) ·
share the view and iframe embed code · PNG export · print · coordinates under the cursor · QGIS project bookmarks ·
overview mini-map · globe.

## Style translation

- Single, categorized and graduated renderers become MapLibre `case` expressions.
- Rule-based renderers and expression classifications: QGIS computes each feature's legend key at export, MapLibre filters on it.
- Diagrams: pie charts, histograms and stacked bars, with QGIS's values, sizes, colours, order, axes and legend (text diagrams are reported, not drawn).
- Symbols MapLibre cannot draw (SVG, font markers, marker lines, hatches, arrows, pattern fills) are drawn by QGIS as PNG icons or patterns.
- Map-unit sizes follow the zoom; data-defined properties are evaluated per feature at export.
- Gradients are painted by QGIS into a Web Mercator image placed under the layer.
- Clusters: nearby points are grouped in numbered circles; a click zooms in.
- Raster layers: WMS, WMTS and XYZ services are used live (WMS can be queried on click), local rasters are drawn by QGIS
  into an image with their style and legend. PubMap tests each service and warns if it refuses other sites.
- Still approximated, with a warning: markers on vertices.

## The exported site

`index.html`, `pubmap.js`, `pubmap.css`, `config.json`, `data/*.geojson`, `lib/` (MapLibre, BSD-3), `fonts/` (OFL, only those used).
MapLibre 6 ships as ES modules: serve the site over **http(s)** (any static host), not from `file://`.
The plugin's preview starts a small server on 127.0.0.1 for that.

Free hosting: Cloudflare Pages (drag and drop the folder) or `npx wrangler pages deploy <folder> --project-name=my-map`.

## Install

Requires **QGIS 3.40 or later** (Qt 5), nothing else. Once enabled, PubMap appears in the **Web** menu and on the Web toolbar.

### From QGIS (Windows, Linux, macOS)

Available once PubMap is accepted in the official plugin repository: Plugins → Manage and Install Plugins → Settings →
tick “Show also experimental plugins”, then search for **PubMap**.

### Windows, from GitHub

1. On the [repository page](https://github.com/sphaxyycode/pubmap), click **Code → Download ZIP**, then right-click the
   downloaded file → **Extract All**.
2. In QGIS: Settings → User Profiles → **Open Active Profile Folder**. In the window that opens, go to `python`, then
   `plugins` (create these folders if they do not exist). The usual path is
   `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins`.
3. Copy the **`pubmap`** folder found *inside* `pubmap-main` into `plugins`. You should end up with
   `plugins\pubmap\metadata.txt`.
4. Restart QGIS, then tick **PubMap** in Plugins → Manage and Install Plugins → Installed.

To update, close QGIS and replace the `pubmap` folder with the new one.

> “Install from ZIP” does not work with the file downloaded from GitHub: it holds the whole repository, not just the plugin.

With Git, in PowerShell (updates then take a simple `git pull`, no administrator rights needed):

```powershell
git clone https://github.com/sphaxyycode/pubmap.git
$plugins = "$env:APPDATA\QGIS\QGIS3\profiles\default\python\plugins"
New-Item -ItemType Directory -Force $plugins
New-Item -ItemType Junction -Path "$plugins\pubmap" -Target "$PWD\pubmap\pubmap"
```

### Linux, from GitHub

```bash
git clone https://github.com/sphaxyycode/pubmap.git
mkdir -p ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins
ln -s "$PWD/pubmap/pubmap" ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/pubmap
```
Then restart QGIS and enable **PubMap** in Plugins → Manage and Install Plugins.

PubMap is developed and tested on Linux. Windows and QGIS 4 have not been tested yet: reports are welcome in the
[issues](https://github.com/sphaxyycode/pubmap/issues).

## Privacy and network

The plugin never sends your data: the preview server listens on 127.0.0.1 only and the export is written to a folder
you choose; at export time it requests one test image from each WMS, WMTS or XYZ service you publish. The exported site loads its basemap tiles from the provider you picked (IGN Géoplateforme, OpenFreeMap or
your own URL), and the images of the WMS, WMTS or XYZ layers you publish from their servers. If you turn on the address
search (off by default), what the visitor types is sent to the service you chose: IGN or OpenStreetMap. IGN basemaps mainly cover France.

## Tests (offscreen)

```bash
QT_QPA_PLATFORM=offscreen python3 tests/test_export.py          # exports tests/data/demo.qgs and checks the site
QT_QPA_PLATFORM=offscreen python3 tests/test_features.py        # diagrams, accents, filters, clusters, rasters, configuration files
QT_QPA_PLATFORM=offscreen python3 tests/fidelity.py render <project.qgz> <site_dir> <qgis.png>
python3 docs/showcase/fetch_reunion.py                           # downloads the open data of the README map
python3 docs/showcase/render.py                                  # rebuilds the README pictures (QGIS + Chrome)
```

`tests/data/` holds a small made-up data set. `docs/showcase/` builds the La Réunion project of the pictures.

**Data of the README map**: population INSEE and contours IGN through [geo.api.gouv.fr](https://geo.api.gouv.fr)
(Licence Ouverte 2.0); summits, main roads and national park core © [OpenStreetMap](https://www.openstreetmap.org/copyright)
contributors (ODbL); basemaps and aerial imagery © IGN Géoplateforme.

## Licence

PubMap is distributed under the **GNU GPL, version 3 or later** (see [LICENSE](LICENSE)).
The files copied into exported websites (`index.html`, `pubmap.js`, `pubmap.css`, icons) are under the **MIT licence**
(`pubmap/web/lib/PUBMAP-LICENSE.txt`): your maps and your sites stay yours, under the terms you choose.
Bundled components keep their own licence: MapLibre GL JS (BSD-3-Clause, `pubmap/web/lib/MAPLIBRE-LICENSE.txt`) and the
fonts Space Grotesk, Inter, Fraunces, Source Serif 4 and JetBrains Mono (SIL OFL 1.1, `LICENSE-*.txt` next to the fonts).
