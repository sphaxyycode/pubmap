// SPDX-License-Identifier: MIT (see lib/PUBMAP-LICENSE.txt)
// PubMap: engine of the exported site (MapLibre GL JS 6, ES module, no application server).
// All the content comes from config.json, written by the QGIS plugin.
import * as maplibregl from './lib/maplibre-gl.mjs';

const $ = (s) => document.querySelector(s);
const LANG = document.documentElement.lang === 'en' ? 'en' : 'fr';
const fmt = new Intl.NumberFormat(LANG === 'en' ? 'en-GB' : 'fr-FR', { maximumFractionDigits: 2 });

// ---------------------------------------------------------------- site language (key = French text)
const EN = {
  'La carte ne peut pas se charger.': 'The map cannot load.',
  'Ce site doit être ouvert depuis un hébergement web (ou l’aperçu de PubMap), pas en double-cliquant le fichier index.html.':
    'This site must be opened from a web host (or the PubMap preview), not by double-clicking index.html.',
  'Carte réalisée avec': 'Map made with',
  'Zoomer': 'Zoom in', 'Dézoomer': 'Zoom out', 'Remettre le nord en haut': 'Reset north',
  'Plein écran': 'Fullscreen', 'Quitter le plein écran': 'Exit fullscreen',
  'Ma position': 'My location', 'Position indisponible': 'Location unavailable',
  'Ctrl + molette pour zoomer la carte': 'Ctrl + scroll to zoom the map',
  '⌘ + molette pour zoomer la carte': '⌘ + scroll to zoom the map',
  'Deux doigts pour déplacer la carte': 'Use two fingers to move the map',
  'Vue initiale': 'Initial view', 'Rechercher…': 'Search…', 'Rechercher dans la carte': 'Search the map',
  'Fond de carte': 'Basemap', 'Couches': 'Layers', 'Légende': 'Legend', 'Code source sur GitHub': 'Source code on GitHub',
  'Télécharger les données (GeoJSON)': 'Download the data (GeoJSON)', 'Télécharger': 'Download',
  'Déplier ou replier': 'Expand or collapse', 'Un seul élément affiché à la fois': 'One item shown at a time', '1 à la fois': '1 at a time',
  'Zoomez pour afficher cette couche': 'Zoom in to show this layer', 'Dézoomez pour afficher cette couche': 'Zoom out to show this layer',
  'Mesurer une distance': 'Measure a distance', 'Mesurer une surface': 'Measure an area', 'Table attributaire': 'Attribute table',
  'Enregistrer la carte en image (PNG)': 'Save the map as an image (PNG)', 'Imprimer': 'Print',
  'Partager ou intégrer la carte': 'Share or embed the map',
  'Cliquez pour placer les points.': 'Click to place points.',
  'Cliquez les sommets de la surface.': 'Click the corners of the area.',
  'Clic droit ou double-clic pour terminer.': 'Right-click or double-click to finish.', 'Terminer': 'Finish',
  'Effacer cette mesure': 'Remove this measurement', 'Effacer les mesures et fermer': 'Clear the measurements and close',
  'Afficher les': 'Show the', 'autres': 'others', 'Réduire la légende': 'Show less',
  'Filtres': 'Filters', 'Réinitialiser': 'Reset', 'contient…': 'contains…', 'de': 'from', 'à': 'to', 'minimum': 'minimum', 'maximum': 'maximum',
  'Rechercher ou saisir une adresse…': 'Search or type an address…', 'Rechercher une adresse…': 'Search an address…',
  'Chercher cette adresse': 'Look up this address', 'Entrée pour lancer la recherche': 'Press Enter to search',
  'Aucune adresse trouvée': 'No address found', 'Service d’adresses indisponible': 'Address service unavailable',
  'Ce lieu est hors de la zone de la carte': 'This place is outside the area of the map',
  'entités regroupées : cliquez pour zoomer': 'grouped features: click to zoom in', 'Interrogation de la couche…': 'Querying the layer…',
  'périmètre': 'perimeter', 'Fermer': 'Close', 'Carte': 'Map', 'Partager cette vue': 'Share this view',
  'Intégrer dans une page': 'Embed in a page', 'Copier': 'Copy', 'Copié ✓': 'Copied ✓', 'Partager…': 'Share…',
  'Couche': 'Layer', 'Filtrer les lignes…': 'Filter rows…', 'Filtrer les lignes': 'Filter rows', 'Seulement la vue': 'Only this view',
  '500 premières lignes affichées : filtrez pour affiner.': 'First 500 rows shown: filter to narrow down.',
  'Signets': 'Bookmarks', 'Signets…': 'Bookmarks…', 'Zoomer sur la couche': 'Zoom to layer', 'Zoomer sur': 'Zoom to',
  'Afficher le panneau': 'Show the panel', 'Masquer le panneau': 'Hide the panel',
  'Masquer les outils': 'Hide the tools', 'Afficher les outils (mesure, table, partage…)': 'Show the tools (measure, table, share…)',
  'oui': 'yes', 'non': 'no', 'Précédente': 'Previous', 'Suivante': 'Next', 'Données introuvables': 'Data not found',
  'Chargement des données…': 'Loading data…',
};
const t = (s) => (LANG === 'en' ? EN[s] ?? s : s);

let cfg;
try {
  const r = await fetch('config.json');
  if (!r.ok) throw new Error(r.status);
  cfg = await r.json();
} catch (e) {
  document.getElementById('pm-carte').innerHTML =
    `<div class="pm-erreur"><p><b>${t('La carte ne peut pas se charger.')}</b><br>` +
    `${t('Ce site doit être ouvert depuis un hébergement web (ou l’aperçu de PubMap), pas en double-cliquant le fichier index.html.')}</p></div>`;
  throw e;
}

// ---------------------------------------------------------------- theme and layout
const T = cfg.theme, L = cfg.layout, root = document.documentElement.style;
const hexA = (hex, a) => {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};
const luminance = (hex) => {
  const n = parseInt(hex.replace('#', ''), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
    .map((c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; })
    .reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0);
};
const SHADOWS = { aucune: 'none', douce: '0 8px 30px rgba(0,0,0,.12)', forte: '0 18px 50px rgba(0,0,0,.28)' };
Object.entries({
  '--accent': T.accent, '--on-accent': luminance(T.accent) > 0.45 ? '#111' : '#fff',
  '--panel-bg': T.panelBg, '--panel-bg-alpha': T.glass ? hexA(T.panelBg, T.dark ? 0.55 : 0.62) : T.panelBg,
  '--text': T.text, '--muted': T.muted, '--map-bg': T.mapBg, '--radius': `${T.radius}px`,
  '--shadow': SHADOWS[T.shadow] || SHADOWS.douce,
  '--font-title': `"${cfg.fonts.fontTitle.family}", ${cfg.fonts.fontTitle.stack}`,
  '--font-body': `"${cfg.fonts.fontBody.family}", ${cfg.fonts.fontBody.stack}`,
  '--title-size': `${T.titleSize}px`, '--body-size': `${T.bodySize}px`, '--panel-width': `${L.width}px`,
}).forEach(([k, v]) => root.setProperty(k, v));
document.body.classList.add(`layout-${L.panel}`, `mobile-${L.mobile}`, `mode-${cfg.story.mode}`);
if (T.dark) document.body.classList.add('sombre');
if (T.glass) document.body.classList.add('verre');
if (cfg.advanced?.css) {
  const st = document.createElement('style');
  st.id = 'pm-css-libre';
  st.textContent = cfg.advanced.css;
  document.head.append(st);
}

// ---------------------------------------------------------------- text (very light markdown, escaped)
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// French typography: no line starts with : ; ! ? » and none ends with «
const typo = (s) => (LANG === 'fr' ? String(s ?? '').replace(/ ([:;!?»])/g, '\u00a0$1').replace(/« /g, '«\u00a0') : String(s ?? ''));
function md(text) {
  return esc(typo(text)).split(/\n{2,}/).filter((p) => p.trim()).map((p) => '<p>' + p
    .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+|#[^)\s]*)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\n/g, '<br>') + '</p>').join('');
}
const M = cfg.meta;
$('#pm-surtitre').textContent = typo(M.kicker);
$('#pm-titre').textContent = typo(M.title);
$('#pm-intro').innerHTML = md(M.intro);
$('#pm-chiffres').innerHTML = cfg.figures.map((f) => `<div class="pm-chiffre"><strong>${esc(f.value)}</strong><span>${esc(f.label)}</span></div>`).join('');
if (M.credits) {
  $('#pm-credits').classList.add('plein');
  $('#pm-credits .pm-texte').innerHTML = md(M.credits);
}
$('#pm-pied').innerHTML = (cfg.advanced?.html || '') + `<p class="pm-genere">${t('Carte réalisée avec')} ${esc(cfg.generator)} · ` +
  `<a href="https://maplibre.org/" target="_blank" rel="noopener">MapLibre</a>${cfg.projectUrl ? ` · <a class="pm-github" href="${esc(cfg.projectUrl)}" target="_blank" rel="noopener" title="${t('Code source sur GitHub')}">` +
  '<svg viewBox="0 0 16 16" width="12" height="12" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8"/></svg> GitHub</a>' : ''}</p>`;
$('#pm-poignee').addEventListener('click', () => $('#pm-panneau').classList.toggle('ouvert'));
if (L.panel === 'gauche' || L.panel === 'droite') {   // fold the panel on desktop: the map takes the whole screen
  const bt = document.createElement('button');
  bt.type = 'button';
  bt.id = 'pm-replier';
  const sync = () => {
    const off = document.body.classList.contains('panneau-cache');
    bt.title = t(off ? 'Afficher le panneau' : 'Masquer le panneau');
    bt.setAttribute('aria-label', bt.title);
    bt.setAttribute('aria-expanded', String(!off));
  };
  bt.addEventListener('click', () => { document.body.classList.toggle('panneau-cache'); sync(); setTimeout(() => window.pubmap?.resize(), 260); });
  document.getElementById('pm-app').append(bt);
  sync();
}

// ---------------------------------------------------------------- basemap
const BASES = cfg.basemaps?.length ? cfg.basemaps : [cfg.basemap];
let B = BASES[0];
function rasterStyle(b) {
  const layers = [{ id: 'fond-couleur', type: 'background', paint: { 'background-color': T.mapBg } }];
  const sources = {};
  if (b.type === 'raster') {
    sources.fond = { type: 'raster', tiles: [b.url], tileSize: 256, attribution: b.attribution, maxzoom: 19 };
    layers.push({ id: 'fond', type: 'raster', source: 'fond',
      paint: { 'raster-opacity': b.opacity, 'raster-saturation': b.grey ? -1 : 0 } });
  }
  return { version: 8, sources, layers };
}
const styleFor = (b) => (b.type === 'vector' ? b.url : rasterStyle(b));
// Vector basemaps: hide their labels and pictograms if asked, otherwise show place names in the site's
// language (OpenFreeMap styles put the English name first: "Corsica", "Reunion" without its accent)
const PLACE = ['coalesce', ['get', `name:${LANG}`], ...(LANG === 'en' ? [['get', 'name_en']] : []), ['get', 'name:latin'], ['get', 'name']];
const labelLayout = (l, b) => {
  if (b.type !== 'vector' || l.type !== 'symbol') return null;
  if (b.hideLabels) return { visibility: 'none' };
  return /"name(_en|:latin)"/.test(JSON.stringify(l.layout?.['text-field'] ?? '')) ? { 'text-field': PLACE } : null;
};
const epure = (layers, b) => layers.map((l) => { const x = labelLayout(l, b); return x ? { ...l, layout: { ...(l.layout || {}), ...x } } : l; });

const V = cfg.view;
const REDUIT = matchMedia('(prefers-reduced-motion: reduce)').matches;
const VUE = (() => {
  const v = new URLSearchParams(location.search).get('vue');
  const n = v ? v.split('/').map(Number) : [];
  return n.length >= 3 && n.every(Number.isFinite) ? { zoom: n[0], center: [n[2], n[1]], bearing: n[3] || 0 } : null;
})();
const TL = { scale: true, home: true, fullscreen: true, search: true, ...(cfg.tools || {}) };
const map = new maplibregl.Map({
  container: 'pm-carte',
  style: styleFor(B),
  bounds: VUE ? undefined : V.bounds || undefined,
  ...(VUE ? { center: VUE.center, zoom: VUE.zoom, bearing: VUE.bearing } : {}),
  fitBoundsOptions: { padding: padding() },
  minZoom: V.minZoom, maxZoom: V.maxZoom,
  attributionControl: false,
  cooperativeGestures: !!TL.cooperative,
  locale: {
    'NavigationControl.ZoomIn': t('Zoomer'), 'NavigationControl.ZoomOut': t('Dézoomer'),
    'NavigationControl.ResetBearing': t('Remettre le nord en haut'),
    'FullscreenControl.Enter': t('Plein écran'), 'FullscreenControl.Exit': t('Quitter le plein écran'),
    'GeolocateControl.FindMyLocation': t('Ma position'), 'GeolocateControl.LocationNotAvailable': t('Position indisponible'),
    'CooperativeGesturesHandler.WindowsHelpText': t('Ctrl + molette pour zoomer la carte'),
    'CooperativeGesturesHandler.MacHelpText': t('⌘ + molette pour zoomer la carte'),
    'CooperativeGesturesHandler.MobileHelpText': t('Deux doigts pour déplacer la carte'),
  },
});
map.on('error', (e) => console.error('[PubMap]', e.error?.message || e));
function notice(msg) {
  const n = document.createElement('div');
  n.className = 'pm-avis';
  n.setAttribute('role', 'status');
  n.textContent = msg;
  document.getElementById('pm-carte').append(n);
  setTimeout(() => n.remove(), 9000);
}
{ // data loading indicator
  const l = document.createElement('div');
  l.id = 'pm-chargement';
  l.innerHTML = `<i></i>${t('Chargement des données…')}`;
  document.getElementById('pm-carte').append(l);
}
window.pubmap = map;
if (!TL.compass) { map.dragRotate.disable(); map.touchZoomRotate.disableRotation(); map.keyboard.disableRotation(); map.touchPitch.disable(); }

// Home-made button: back to the initial view
class HomeControl {
  onAdd() {
    this.el = document.createElement('div');
    this.el.className = 'maplibregl-ctrl maplibregl-ctrl-group';
    this.el.innerHTML = `<button type="button" class="pm-maison" title="${t('Vue initiale')}" aria-label="${t('Vue initiale')}"><span class="maplibregl-ctrl-icon"></span></button>`;
    this.el.firstChild.addEventListener('click', () => V.bounds && map.fitBounds(V.bounds, { padding: padding(), duration: 900, bearing: 0, pitch: 0 }));
    return this.el;
  }
  onRemove() { this.el.remove(); }
}
// Search in the data (popup title or label field)
class SearchControl {
  onAdd() {
    this.el = document.createElement('div');
    this.el.className = 'maplibregl-ctrl pm-recherche';
    this.el.innerHTML = `<input type="search" placeholder="${t('Rechercher…')}" aria-label="${t('Rechercher dans la carte')}" autocomplete="off"><ul role="listbox"></ul>`;
    return this.el;
  }
  onRemove() { this.el.remove(); }
}

// Small tool icons (strokes, current text colour)
const ICO = {
  regle: '<path d="M3 17 17 3l4 4L7 21z"/><path d="m7 13 2 2M10 10l2 2M13 7l2 2"/>',
  surface: '<path d="M4 7 12 3l8 5-2 11H6z"/>',
  partage: '<circle cx="6" cy="12" r="2.4"/><circle cx="18" cy="6" r="2.4"/><circle cx="18" cy="18" r="2.4"/><path d="m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6"/>',
  image: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-8 8"/>',
  imprimer: '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
  tableau: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 4v16"/>',
  filtre: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
  outils: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.2L4 16.8V20h3.2l5.3-5.3a4 4 0 0 0 5.2-5.4l-2.4 2.4-2.4-.6-.6-2.4z"/>',
};
const icon = (k) => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICO[k]}</svg>`;
class ButtonsControl {   // group of tool buttons
  constructor(buttons, folded) { this.buttons = buttons; this.folded = folded; }
  onAdd() {
    this.el = document.createElement('div');
    this.el.className = 'maplibregl-ctrl maplibregl-ctrl-group pm-outils';
    if (this.folded) {   // advanced tools folded behind a "wrench" button
      const key = 'pubmap-outils-ouverts';
      const open = (() => { try { return localStorage.getItem(key) === '1'; } catch { return false; } })();
      const tg = document.createElement('button');
      tg.type = 'button';
      tg.className = 'pm-outil pm-outil-plier';
      tg.innerHTML = icon('outils');
      const sync = (on) => {
        this.el.classList.toggle('replie', !on);
        tg.classList.toggle('actif', on);
        tg.title = t(on ? 'Masquer les outils' : 'Afficher les outils (mesure, table, partage…)');
        tg.setAttribute('aria-label', tg.title);
        tg.setAttribute('aria-expanded', String(on));
      };
      tg.addEventListener('click', () => {
        const on = this.el.classList.contains('replie');
        sync(on);
        try { localStorage.setItem(key, on ? '1' : '0'); } catch { /* storage unavailable */ }
        if (!on) { measure.pause(); document.querySelector('.pm-partage')?.remove(); }
      });
      this.el.append(tg);
      sync(open);
    }
    this.buttons.forEach((b) => {
      const bt = document.createElement('button');
      bt.type = 'button';
      bt.className = `pm-outil pm-outil-${b.id}`;
      bt.title = b.title;
      bt.setAttribute('aria-label', b.title);
      bt.innerHTML = icon(b.icon);
      bt.addEventListener('click', (e) => b.run(bt, e));
      this.el.append(bt);
      b.el = bt;
    });
    return this.el;
  }
  onRemove() { this.el.remove(); }
}

// Controls on the side opposite the panel
const cote = L.panel === 'droite' ? 'left' : 'right';
const GEOCODER = ['ban', 'osm'].includes(TL.geocoder) ? TL.geocoder : null;
const search = TL.search || GEOCODER ? new SearchControl() : null;
if (search) map.addControl(search, `top-${cote}`);
map.addControl(new maplibregl.NavigationControl({ showCompass: !!TL.compass, visualizePitch: false }), `top-${cote}`);
if (TL.home) map.addControl(new HomeControl(), `top-${cote}`);
if (TL.fullscreen) map.addControl(new maplibregl.FullscreenControl({ container: document.getElementById('pm-app') }), `top-${cote}`);
if (TL.geolocate) map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true }, fitBoundsOptions: { maxZoom: 16 } }), `top-${cote}`);
if (TL.scale) map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), `bottom-${cote}`);
map.addControl(new maplibregl.AttributionControl({ compact: true }), `bottom-${cote}`);
const TOOLBTN = [
  TL.measure && { id: 'regle', icon: 'regle', title: t('Mesurer une distance'), run: (b) => measure.toggle('line', b) },
  TL.measure && { id: 'surface', icon: 'surface', title: t('Mesurer une surface'), run: (b) => measure.toggle('area', b) },
  TL.table && { id: 'tableau', icon: 'tableau', title: t('Table attributaire'), run: () => openTable() },
  TL.png && { id: 'image', icon: 'image', title: t('Enregistrer la carte en image (PNG)'), run: () => exportPNG() },
  TL.print && { id: 'imprimer', icon: 'imprimer', title: t('Imprimer'), run: () => printMap() },
  TL.share && { id: 'partage', icon: 'partage', title: t('Partager ou intégrer la carte'), run: (b) => openShare(b) },
].filter(Boolean);
if (TOOLBTN.length) map.addControl(new ButtonsControl(TOOLBTN, TL.advancedFolded !== false && TOOLBTN.length > 1), `top-${cote}`);
// QGIS project bookmarks
class BookmarksControl {
  onAdd() {
    this.el = document.createElement('div');
    this.el.className = 'maplibregl-ctrl pm-signets';
    this.el.innerHTML = `<select aria-label="${t('Signets')}"><option value="">${t('Signets…')}</option>${cfg.bookmarks.map((b, i) => `<option value="${i}">${esc(b.name)}</option>`).join('')}</select>`;
    const sel = this.el.firstChild;
    sel.onchange = () => { const b = cfg.bookmarks[+sel.value]; if (b) map.fitBounds(b.bounds, { padding: padding(), duration: REDUIT ? 0 : 1100 }); sel.value = ''; };
    return this.el;
  }
  onRemove() { this.el.remove(); }
}
if (TL.bookmarks && cfg.bookmarks?.length) map.addControl(new BookmarksControl(), `top-${cote}`);
// Overview mini-map: basemap only, with the frame of the view
class MiniMapControl {
  onAdd() {
    this.el = document.createElement('div');
    this.el.className = 'maplibregl-ctrl pm-minicarte';
    requestAnimationFrame(() => this.init());
    return this.el;
  }
  init() {
    const mini = new maplibregl.Map({ container: this.el, style: styleFor(B), attributionControl: false, interactive: false,
      center: map.getCenter(), zoom: Math.max(0, map.getZoom() - 5) });
    const frame = () => {
      const b = map.getBounds();
      const ring = [[b.getWest(), b.getSouth()], [b.getEast(), b.getSouth()], [b.getEast(), b.getNorth()], [b.getWest(), b.getNorth()], [b.getWest(), b.getSouth()]];
      const data = { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [ring] } };
      if (mini.getSource('cadre')) mini.getSource('cadre').setData(data);
      mini.jumpTo({ center: map.getCenter(), zoom: Math.max(0, map.getZoom() - 5) });
    };
    mini.on('load', () => {
      mini.addSource('cadre', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      mini.addLayer({ id: 'cadre-f', type: 'fill', source: 'cadre', paint: { 'fill-color': T.accent, 'fill-opacity': 0.15 } });
      mini.addLayer({ id: 'cadre-l', type: 'line', source: 'cadre', paint: { 'line-color': T.accent, 'line-width': 2 } });
      frame();
    });
    map.on('move', frame);
    this.el.addEventListener('click', () => {});
    this.mini = mini;
  }
  onRemove() { this.mini?.remove(); this.el.remove(); }
}
if (TL.minimap && window.innerWidth > 760) map.addControl(new MiniMapControl(), `bottom-${cote}`);
if (TL.globe) {
  const globe = () => { try { map.setProjection({ type: 'globe' }); } catch (err) { console.warn('[PubMap] globe', err); } };
  map.on('style.load', globe);
}
if (TL.coords) {
  const box = document.createElement('div');
  box.className = `pm-coords pm-coords-${cote === 'right' ? 'left' : 'right'}`;  // opposite the mini-map
  box.setAttribute('aria-live', 'off');
  document.getElementById('pm-carte').append(box);
  const f5 = (v) => v.toFixed(5);
  map.on('mousemove', (e) => { box.textContent = `${f5(e.lngLat.lat)}, ${f5(e.lngLat.lng)} · z${map.getZoom().toFixed(1)}`; box.hidden = false; });
  map.getCanvas().addEventListener('mouseleave', () => { box.hidden = true; });
  box.hidden = true;
}

function padding() {
  const w = L.width + 32;
  if (window.innerWidth <= 760) return 30;
  if (L.panel === 'flottant' || L.panel === 'minimal' || (T.glass && L.panel === 'gauche')) return { top: 30, bottom: 30, right: 30, left: w };
  if (T.glass && L.panel === 'droite') return { top: 30, bottom: 30, left: 30, right: w };
  return 40;
}

// ---------------------------------------------------------------- layers
const COMBO = L.toggles === 'legende';
const LISTE = COMBO ? '#pm-legende' : '#pm-calques';   // element holding the layer switches
const ids = {};            // layer id -> MapLibre ids
const markers = {};        // layer id -> HTML labels
const visible = {};
const interactive = [];

// Images (icons, patterns) drawn by QGIS at export; added again after a basemap change
const IMGS = {};
const putImage = (n) => { if (IMGS[n] && !map.hasImage(n)) map.addImage(n, IMGS[n].data, { pixelRatio: IMGS[n].ratio }); };
map.setMissingStyleImageResolver((id) => (id.startsWith('dia|') ? putDiagram(id) : id.startsWith('grp|') ? putCluster(id) : putImage(id)));   // (also after a basemap change)
async function loadImages() {
  await Promise.all(Object.entries(cfg.images || {}).map(async ([n, im]) => {
    try { IMGS[n] = { data: (await map.loadImage(im.url)).data, ratio: im.ratio }; putImage(n); } catch (err) { console.error('[PubMap] image', n, err); }
  }));
}

// ---------------------------------------------------------------- QGIS diagrams (pie charts, histograms, stacked bars)
// Each one is drawn on demand as an image: the name "dia|layer|feature" gives what to draw.
const GEO = 128;   // size in pixels of the image of a diagram whose size is set in ground units
const diaScale = (d, p) => (d.geo ? GEO / Math.max(p._dw, p._dh) : 1);
function drawDiagram(d, p) {
  const k = diaScale(d, p), w = p._dw * k, h = p._dh * k, v = p._d, ratio = 2;
  const sum = v.reduce((s, x) => s + x, 0), max = Math.max(...v, 0);
  const upright = d.orient === 'up' || d.orient === 'down', long = upright ? h : w;
  const neg = d.type === 'bars' && max > 0 ? (Math.max(0, -Math.min(...v)) * long) / max : 0;
  const m = Math.ceil(d.width + neg + 1);           // same margin on every side: the centre stays the centre
  const c = document.createElement('canvas');
  c.width = Math.min(1024, Math.ceil((w + 2 * m) * ratio)); c.height = Math.min(1024, Math.ceil((h + 2 * m) * ratio));
  const g = c.getContext('2d');
  g.scale(ratio, ratio); g.translate(m, m);
  g.strokeStyle = d.stroke; g.lineWidth = d.width; g.lineJoin = 'miter';
  const box = (x, y, bw, bh, i) => { g.beginPath(); g.rect(x, y, bw, bh); g.fillStyle = d.colors[i] || '#999'; g.fill(); g.stroke(); };
  if (d.type === 'pie') {
    const r = w / 2, full = v.filter((x) => x).length === 1;
    let a = ((p._da ?? d.start) * Math.PI) / 180;   // QGIS start angle, read clockwise from the east as canvas does
    v.forEach((x, i) => {
      if (!x || !sum) return;
      const b = a + (x / sum) * 2 * Math.PI * (d.clockwise ? 1 : -1);
      g.beginPath();
      if (!full) g.moveTo(r, r);
      g.arc(r, r, r, a, full ? a + 2 * Math.PI : b, !full && b < a);
      g.closePath(); g.fillStyle = d.colors[i] || '#999'; g.fill(); g.stroke();
      a = b;
    });
  } else if (d.type === 'bars') {
    const f = max > 0 ? long / max : 0, bw = d.bar * k, step = bw + d.gap * k;
    v.forEach((x, i) => {
      const len = x * f, at = i * step;
      if (d.orient === 'up') box(at, h, bw, -len, i);
      else if (d.orient === 'down') box(at, 0, bw, len, i);
      else if (d.orient === 'right') box(0, at, len, bw, i);
      else box(w, at, -len, bw, i);
    });
  } else {
    const order = v.map((x, i) => [x, i]).filter(([x]) => x).sort((a, b) => (a[0] > 0) - (b[0] > 0) || (a[0] < 0 ? b[1] - a[1] : a[1] - b[1]));
    const tot = order.reduce((s, [x]) => s + Math.abs(x), 0), gap = d.gap * k, f = (long - gap * (order.length - 1)) / (tot || 1);
    let at = 0;
    for (const [x, i] of order) {
      const len = Math.abs(x) * f;
      if (d.orient === 'up') box(0, h - at - len, w, len, i);
      else if (d.orient === 'down') box(0, at, w, len, i);
      else if (d.orient === 'right') box(at, 0, len, h, i);
      else box(w - at - len, 0, len, h, i);
      at += len + gap;
    }
  }
  if (d.axis) {
    g.strokeStyle = d.axis.color; g.lineWidth = d.axis.width; g.beginPath();
    const base = { up: [0, h, w, h, 0, 0], down: [0, 0, w, 0, 0, h], right: [0, 0, 0, h, w, 0], left: [w, 0, w, h, 0, 0] }[d.orient];
    g.moveTo(base[4], base[5]); g.lineTo(base[0], base[1]);
    if (d.orient === 'left') { g.moveTo(base[0], base[1]); }
    g.lineTo(base[2], base[3]); g.stroke();
  }
  return { data: g.getImageData(0, 0, c.width, c.height), ratio };
}
const DIA = {};          // layer id -> features holding a diagram
function putDiagram(name) {
  const [, id, i] = name.split('|');
  const p = DIA[id]?.[+i]?.properties;
  if (!p || map.hasImage(name)) return;
  const im = drawDiagram(byId[id].diagram, p);
  map.addImage(name, im.data, { pixelRatio: im.ratio });
}
function addDiagrams(c, data) {
  const d = c.diagram, pts = [];
  DIA[c.id] = data.features;
  data.features.forEach((f, i) => {
    const p = f.properties;
    const at = p._lab || (f.geometry?.type === 'Point' ? f.geometry.coordinates : f.geometry?.type === 'MultiPoint' ? f.geometry.coordinates[0] : null);
    if (!p._d || !at) return;
    const big = Math.max(p._dw, p._dh);
    pts.push({ type: 'Feature', geometry: { type: 'Point', coordinates: at },
      properties: { ...p, _di: i, _dm: big, _off: [p._dw / 2 + d.dist, -p._dh / 2 - d.dist] }   // above right, QGIS's first choice
      });
  });
  if (!pts.length) return;
  map.addSource(`dia-${c.id}`, { type: 'geojson', data: { type: 'FeatureCollection', features: pts } });
  REDRAW[c.id].push((test) => map.getSource(`dia-${c.id}`).setData({ type: 'FeatureCollection', features: pts.filter(test) }));
  const mpp = 78271.517 * Math.max(Math.cos((d.lat * Math.PI) / 180), 0.05);
  // one stop per zoom level: MapLibre caps the size of an icon at each stop
  const size = (z) => ['*', ['get', '_dm'], 2 ** z / (mpp * GEO)];
  const lid = `${c.id}-diagrammes`;
  const lo = [c.minzoom, d.minzoom].filter((z) => z != null), hi = [c.maxzoom, d.maxzoom].filter((z) => z != null);
  add({ id: lid, type: 'symbol', source: `dia-${c.id}`, ...(c.filter ? { filter: c.filter } : {}),
    ...(lo.length ? { minzoom: Math.max(...lo) } : {}), ...(hi.length ? { maxzoom: Math.min(...hi) } : {}),
    layout: { visibility: visible[c.id] ? 'visible' : 'none', 'icon-image': ['concat', `dia|${c.id}|`, ['get', '_di']],
      'icon-allow-overlap': d.all, 'icon-ignore-placement': d.all, 'icon-padding': 0, 'symbol-sort-key': ['-', ['get', '_dm']],
      ...(d.geo ? { 'icon-size': ['interpolate', ['exponential', 2], ['zoom'], ...Array.from({ length: 25 }, (_, z) => [z, size(z)]).flat()] } : {}),
      ...(d.beside && !d.geo ? { 'icon-offset': ['array', 'number', 2, ['get', '_off']] } : {}) },
    paint: fade('symbol', {}, c.opacity) });
  ids[c.id].push(lid);
  interactive.unshift(lid);
}
// ---------------------------------------------------------------- clusters: nearby points grouped in a numbered circle
const CLUSTERS = {};     // MapLibre layer id -> layer
function putCluster(name) {
  const [, id, n] = name.split('|');
  if (map.hasImage(name)) return;
  const col = byId[id].cluster.color, count = +n, ratio = 2;
  const r = Math.min(30, 13 + 4.5 * Math.log10(count)), size = 2 * (r + 5);
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(size * ratio);
  const g = c.getContext('2d');
  g.scale(ratio, ratio);
  const disc = (rad, a) => { g.globalAlpha = a; g.beginPath(); g.arc(size / 2, size / 2, rad, 0, 2 * Math.PI); g.fillStyle = col; g.fill(); };
  disc(r + 4, 0.28); disc(r, 1);
  g.fillStyle = luminance(col) > 0.4 ? '#111' : '#fff';
  g.font = `600 ${count > 999 ? 11 : 12.5}px ${getComputedStyle(document.documentElement).getPropertyValue('--font-body')}`;
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(count < 1000 ? n : new Intl.NumberFormat(LANG, { notation: 'compact', maximumFractionDigits: 1 }).format(count), size / 2, size / 2 + 0.5);
  map.addImage(name, g.getImageData(0, 0, c.width, c.height), { pixelRatio: ratio });
}
function addClusters(c) {
  const lid = `${c.id}-groupes`;
  add({ id: lid, type: 'symbol', source: srcOf(c), filter: ['has', 'point_count'], ...zoomRange(c),
    layout: { visibility: c.visible ? 'visible' : 'none', 'icon-image': ['concat', `grp|${c.id}|`, ['to-string', ['get', 'point_count']]],
      'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-sort-key': ['get', 'point_count'] },
    paint: fade('symbol', {}, c.opacity) });
  ids[c.id].push(lid);
  CLUSTERS[lid] = c;
}
function clusterAt(point) {
  const layers = Object.keys(CLUSTERS).filter((l) => map.getLayer(l));
  const f = layers.length ? map.queryRenderedFeatures(point, { layers })[0] : null;
  return f ? { f, c: CLUSTERS[f.layer.id] } : null;
}
async function openCluster({ f, c }, lngLat) {
  const src = map.getSource(srcOf(c)), id = f.properties.cluster_id;
  const zoom = await src.getClusterExpansionZoom(id);
  if (zoom <= c.cluster.maxZoom) { map.easeTo({ center: f.geometry.coordinates, zoom: zoom + 0.2, duration: REDUIT ? 0 : 600 }); return; }
  const leaves = await src.getClusterLeaves(id, 12, 0);   // points at the same place: page through them
  openPopup(c, leaves[0].properties, lngLat, leaves.map((x) => ({ c, props: x.properties })));
}

// ---------------------------------------------------------------- filters chosen by the visitor
const FILTERS = {};      // layer id -> { field: { values } | { min, max } | { text } }
const REDRAW = {};       // layer id -> functions handing the kept features to the sources
const passes = (c, p) => Object.entries(FILTERS[c.id] || {}).every(([k, x]) => {
  let v = p[k];
  if (v == null || v === '') return false;
  if (x.values) return x.values.has(String(v));
  if (x.text) return norm(v).includes(x.text);
  if (x.date) v = String(v).slice(0, 10);
  return (x.min == null || v >= x.min) && (x.max == null || v <= x.max);
});
function refilter(c) {
  const on = Object.keys(FILTERS[c.id] || {}).length > 0;
  (REDRAW[c.id] || []).forEach((fn) => fn((f) => !on || passes(c, f.properties)));
  (markers[c.id] || []).forEach((m) => { m._off = on && !passes(c, m._p); });
  if (c.overlay) map.setLayoutProperty(`${c.id}-degrade`, 'visibility', visible[c.id] && !on ? 'visible' : 'none');
  map.once('idle', declutter);
  window.dispatchEvent(new Event('pm-filtre'));
}
function buildFilters() {
  const box = $('#pm-filtres');
  const layers = cfg.layers.filter((c) => c.filters?.length);
  if (!layers.length) return;
  const kinds = {};
  box.innerHTML = `<h3 class="pm-liste-titre">${t('Filtres')}</h3>` + layers.map((c) => {
    const feats = DATAS[cfg.layers.indexOf(c)].features;
    const fields = c.filters.map((x, i) => {
      const counts = new Map();
      feats.forEach((f) => { const v = f.properties[x.name]; if (v != null && v !== '') counts.set(v, (counts.get(v) || 0) + 1); });
      const vals = [...counts.keys()];
      if (vals.length < 2) return '';
      const num = vals.every((v) => typeof v === 'number'), date = !num && vals.every((v) => /^\d{4}-\d\d-\d\d/.test(v));
      const kind = (num || date) && vals.length > 10 ? (num ? 'nombre' : 'date') : vals.length <= 60 ? 'valeurs' : 'texte';
      kinds[`${c.id}/${i}`] = { name: x.name, kind, vals };
      const attr = `data-c="${c.id}" data-i="${i}"`;
      let body;
      if (kind === 'valeurs') {
        vals.sort((a, b) => (num ? a - b : String(a).localeCompare(String(b), LANG, { numeric: true })));
        body = `<div class="pm-puces">${vals.map((v, k) => `<button type="button" ${attr} data-v="${k}" aria-pressed="false">${esc(typeof v === 'boolean' ? t(v ? 'oui' : 'non') : num ? cellHTML(v, x.code) : v)}<small>${fmt.format(counts.get(v))}</small></button>`).join('')}</div>`;
      } else if (kind === 'texte') {
        body = `<input type="search" ${attr} data-b="text" placeholder="${t('contient…')}" aria-label="${esc(x.label)}">`;
      } else {
        const ends = num ? [vals.reduce((a, b) => Math.min(a, b)), vals.reduce((a, b) => Math.max(a, b))] : [...vals.map((v) => v.slice(0, 10))].sort().filter((_, k, a) => !k || k === a.length - 1);
        const fld = (b, e, lab) => `<label>${t(lab)} <input type="${num ? 'number' : 'date'}" step="any" ${attr} data-b="${b}" ${num ? `placeholder="${esc(e)}"` : `min="${ends[0]}" max="${ends[1]}"`} aria-label="${esc(x.label)} : ${t(b === 'min' ? 'minimum' : 'maximum')}"></label>`;
        body = `<div class="pm-bornes">${fld('min', ends[0], 'de')}${fld('max', ends[1], 'à')}</div>`;
      }
      return `<div class="pm-filtre-champ"><span>${esc(x.label)}</span>${body}</div>`;
    }).join('');
    return fields && `<div class="pm-filtre" data-l="${c.id}"><div class="pm-filtre-tete"><b>${esc(c.name)}</b><em></em><button type="button" class="pm-filtre-raz" hidden>${t('Réinitialiser')}</button></div>${fields}</div>`;
  }).join('');
  if (!box.querySelector('.pm-filtre')) { box.innerHTML = ''; return; }   // nothing worth filtering
  const status = (c) => {
    const el = box.querySelector(`.pm-filtre[data-l="${c.id}"]`), feats = DATAS[cfg.layers.indexOf(c)].features;
    const on = Object.keys(FILTERS[c.id] || {}).length > 0;
    el.querySelector('em').textContent = on ? `${fmt.format(feats.filter((f) => passes(c, f.properties)).length)} / ${fmt.format(feats.length)}` : '';
    el.querySelector('.pm-filtre-raz').hidden = !on;
  };
  let wait = null;
  const apply = (c, ms = 0) => { clearTimeout(wait); wait = setTimeout(() => { refilter(c); status(c); }, ms); };
  const rule = (el) => {
    const c = byId[el.dataset.c], k = kinds[`${el.dataset.c}/${el.dataset.i}`];
    return { c, k, F: (FILTERS[c.id] ||= {}) };
  };
  box.addEventListener('click', (e) => {
    const raz = e.target.closest('.pm-filtre-raz');
    if (raz) {
      const el = raz.closest('.pm-filtre');
      delete FILTERS[el.dataset.l];
      el.querySelectorAll('input').forEach((x) => { x.value = ''; });
      el.querySelectorAll('[aria-pressed]').forEach((x) => x.setAttribute('aria-pressed', 'false'));
      apply(byId[el.dataset.l]);
      return;
    }
    const b = e.target.closest('.pm-puces button');
    if (!b) return;
    const { c, k, F } = rule(b);
    const on = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', String(on));
    const set = F[k.name]?.values || new Set(), v = String(k.vals[+b.dataset.v]);
    if (on) set.add(v); else set.delete(v);
    if (set.size) F[k.name] = { values: set }; else delete F[k.name];
    apply(c);
  });
  box.addEventListener('input', (e) => {
    const el = e.target;
    if (!el.dataset.b) return;
    const { c, k, F } = rule(el);
    if (el.dataset.b === 'text') {
      const q = norm(el.value.trim());
      if (q) F[k.name] = { text: q }; else delete F[k.name];
    } else {
      const cur = { ...F[k.name], date: k.kind === 'date' };
      cur[el.dataset.b] = el.value === '' ? null : k.kind === 'date' ? el.value : +el.value;
      if (cur.min == null && cur.max == null) delete F[k.name]; else F[k.name] = cur;
    }
    apply(c, 180);
  });
}

// Features under the pointer; a diagram stands for the feature it describes
function under(point) {
  return map.queryRenderedFeatures(point, { layers: interactive.filter((l) => map.getLayer(l)) })
    .map((f) => (f.source.startsWith('dia-') ? { layer: f.layer, source: `src-${f.source.slice(4)}`, id: f.properties._di, properties: f.properties } : f));
}

// Source of a layer: shared by the layers of the same file, unless grouping or filters make its content its own
const ownSource = (c) => !!(c.raster || c.cluster || c.filters?.length || c.diagram);
const srcOf = (c) => `src-${ownSource(c) ? c.id : cfg.layers.find((x) => x.file === c.file && !ownSource(x)).id}`;
const add = (def) => map.addLayer({ ...def, metadata: { pm: 1 } });

// Layer opacity: multiplies the opacities of each type (keeps the zoom interpolation at the top)
const OPAC = { fill: ['fill-opacity'], line: ['line-opacity'], circle: ['circle-opacity', 'circle-stroke-opacity'],
  symbol: ['icon-opacity', 'text-opacity'], raster: ['raster-opacity'], heatmap: ['heatmap-opacity'] };
const scaleBy = (v, k) => (typeof v === 'number' ? +(v * k).toFixed(3)
  : Array.isArray(v) && v[0] === 'interpolate' && v[2]?.[0] === 'zoom' ? [...v.slice(0, 3), ...v.slice(3).map((x, i) => (i % 2 ? scaleBy(x, k) : x))]
    : ['*', v, k]);
function fade(type, paint, k) {
  if (k == null || k >= 1) return paint;
  const out = { ...paint };
  for (const key of OPAC[type] || []) out[key] = scaleBy(out[key] ?? 1, k);
  if (type === 'fill' && !out['fill-pattern']) out['fill-antialias'] = false;  // adjoining edges without double ink
  return out;
}
const zoomRange = (c) => ({ ...(c.minzoom != null ? { minzoom: c.minzoom } : {}), ...(c.maxzoom != null ? { maxzoom: c.maxzoom } : {}) });
const inZoom = (c, z = map.getZoom()) => (c.minzoom == null || z >= c.minzoom) && (c.maxzoom == null || z < c.maxzoom);

function switchBase(id) {
  const nb = BASES.find((b) => b.id === id);
  if (!nb || nb === B) return;
  B = nb;
  map.setStyle(styleFor(B), {
    transformStyle: (prev, next) => {
      const keep = prev.layers.filter((l) => l.metadata?.pm);
      const sources = { ...next.sources };
      keep.forEach((l) => { if (l.source && prev.sources[l.source]) sources[l.source] = prev.sources[l.source]; });
      return { ...next, sources, layers: [...epure(next.layers, B), ...keep] };
    },
  });
  map.once('style.load', () => Object.keys(IMGS).forEach(putImage));
}

map.once('style.load', () => {
  for (const l of map.getStyle().layers) Object.entries(labelLayout(l, B) || {}).forEach(([k, v]) => map.setLayoutProperty(l.id, k, v));
});
map.on('load', async () => {
  await loadImages();
  const failed = [];
  const files = {};   // layers with the same outlines share one file: read once
  const read = (url) => (files[url] ||= fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }));
  const datas = await Promise.all(cfg.layers.map((c) => (c.raster ? Promise.resolve({ type: 'FeatureCollection', features: [] }) : read(c.file))
    .catch((err) => { console.error('[PubMap]', c.file, err); failed.push(c.name); return { type: 'FeatureCollection', features: [] }; })));
  DATAS = datas;
  document.getElementById('pm-chargement')?.remove();
  if (failed.length) notice(`${t('Données introuvables')} : ${failed.join(', ')}`);
  let terr = null;
  if (cfg.territory) terr = await fetch(cfg.territory.file).then((r) => r.json());

  // Veil outside the area of interest, under the data
  if (terr && cfg.territory.mask > 0) {
    const holes = [];
    for (const f of terr.features) {
      const g = f.geometry;
      const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
      polys.forEach((p) => holes.push(p[0]));
    }
    map.addSource('pm-voile', { type: 'geojson', data: { type: 'Feature', properties: {},
      geometry: { type: 'Polygon', coordinates: [[[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]], ...holes] } } });
    add({ id: 'pm-voile', type: 'fill', source: 'pm-voile',
      paint: { 'fill-color': T.dark ? '#000000' : '#ffffff', 'fill-opacity': cfg.territory.mask } });
  }

  // Line ends ("first / last vertex" markers of QGIS): one point per end,
  // with the bearing of the line there (degrees from north, in Mercator as on screen).
  function lineEnds(fc) {
    const merc = ([x, y]) => [x * Math.PI / 180, Math.log(Math.tan(Math.PI / 4 + y * Math.PI / 360))];
    const cap = (a, b) => { const p = merc(a), q = merc(b); return Math.atan2(q[0] - p[0], q[1] - p[1]) * 180 / Math.PI; };
    const out = [];
    for (const f of fc.features || []) {
      const g = f.geometry;
      if (!g) continue;
      const lines = g.type === 'LineString' ? [g.coordinates] : g.type === 'MultiLineString' ? g.coordinates : [];
      for (const l of lines) {
        if (l.length < 2) continue;
        const n = l.length;
        out.push({ type: 'Feature', properties: { ...f.properties, _bout: 'first', _cap: cap(l[0], l[1]) },
          geometry: { type: 'Point', coordinates: l[0] } });
        out.push({ type: 'Feature', properties: { ...f.properties, _bout: 'last', _cap: cap(l[n - 2], l[n - 1]) },
          geometry: { type: 'Point', coordinates: l[n - 1] } });
      }
    }
    return { type: 'FeatureCollection', features: out };
  }

  // Data: config.json lists it top to bottom; MapLibre stacks bottom to top
  [...cfg.layers].reverse().forEach((c) => {
    const data = datas[cfg.layers.indexOf(c)];
    ids[c.id] = [];
    visible[c.id] = c.visible;
    if (c.raster) { addRaster(c); return; }
    data.features.forEach((f, i) => { f.id = i; });   // stable ids: they survive the visitor's filters
    const K = c.cluster;
    const keep = (fc, test) => ({ type: 'FeatureCollection', features: fc.features.filter(test) });
    if (!map.getSource(srcOf(c))) map.addSource(srcOf(c), { type: 'geojson', data,
      ...(K ? { cluster: true, clusterRadius: K.radius, clusterMaxZoom: K.maxZoom, ...(c.filter ? { filter: c.filter } : {}) } : {}) });
    REDRAW[c.id] = [(test) => map.getSource(srcOf(c)).setData(keep(data, test))];
    const alone = K ? ['!', ['has', 'point_count']] : null;
    if (c.overlay) {  // gradients painted by QGIS, placed under the layer
      map.addSource(`ov-${c.id}`, { type: 'image', url: c.overlay.url, coordinates: c.overlay.coordinates });
      add({ id: `${c.id}-degrade`, type: 'raster', source: `ov-${c.id}`, ...zoomRange(c),
        paint: fade('raster', { 'raster-fade-duration': 0, 'raster-resampling': 'linear' }, c.opacity),
        layout: { visibility: c.visible ? 'visible' : 'none' } });
      ids[c.id].push(`${c.id}-degrade`);
    }
    if (c.parts.some((p) => p.ends)) {
      map.addSource(`bouts-${c.id}`, { type: 'geojson', data: lineEnds(data) });
      REDRAW[c.id].push((test) => map.getSource(`bouts-${c.id}`).setData(lineEnds(keep(data, test))));
    }
    c.parts.forEach((p, i) => {
      const lid = `${c.id}-${i}`;
      const def = { id: lid, type: p.type, source: p.ends ? `bouts-${c.id}` : srcOf(c),
        paint: fade(p.type, p.paint || {}, c.opacity), ...zoomRange(c),
        layout: { ...(p.layout || {}), visibility: c.visible ? 'visible' : 'none' } };
      const f = [alone, c.filter, p.filter, p.ends && ['in', ['get', '_bout'], ['literal', p.ends]]].filter((x) => x);
      if (f.length) def.filter = f.length > 1 ? ['all', ...f] : f[0];
      if (p.type === 'line' && !def.layout['line-join']) def.layout['line-join'] = 'round';
      add(def);
      ids[c.id].push(lid);
      if (!p.ends && p.type !== 'heatmap' && (p.type !== 'line' || c.kind === 'line')) interactive.push(lid);
    });
    // Hover: accent outline driven by the "hover" state
    const hov = `${c.id}-survol`;
    const on = ['case', ['any', ['boolean', ['feature-state', 'hover'], false], ['boolean', ['feature-state', 'sel'], false]], 1, 0];
    if (c.kind === 'polygon') {
      add({ id: hov, type: 'line', source: srcOf(c), ...zoomRange(c), ...(c.filter ? { filter: c.filter } : {}),
        layout: { visibility: c.visible ? 'visible' : 'none' },
        paint: { 'line-color': T.accent, 'line-width': 2.2, 'line-opacity': on } });
    } else if (c.kind === 'point') {
      const circ = c.parts.find((p) => p.type === 'circle');
      const plus1 = (v) => (Array.isArray(v) && v[0] === 'interpolate'
        ? [...v.slice(0, 3), ...v.slice(3).map((x, i) => (i % 2 ? plus1(x) : x))] : Array.isArray(v) ? ['+', v, 1] : v + 1);
      const r = circ ? plus1(circ.paint['circle-radius'] ?? 5) : Math.max(...c.parts.map((p) => p.size || 0), 10) / 2 + 2;
      add({ id: hov, type: 'circle', source: srcOf(c), ...zoomRange(c), ...(alone ? { filter: alone } : c.filter ? { filter: c.filter } : {}),
        layout: { visibility: c.visible ? 'visible' : 'none' },
        paint: { 'circle-radius': r, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': T.accent, 'circle-stroke-width': 2.5, 'circle-stroke-opacity': on } });
    } else {
      add({ id: hov, type: 'line', source: srcOf(c), ...zoomRange(c), layout: { visibility: c.visible ? 'visible' : 'none' },
        paint: { 'line-color': T.accent, 'line-width': 4, 'line-opacity': on } });
    }
    ids[c.id].push(hov);
    if (K) addClusters(c);
    // HTML labels (no glyph server needed)
    if (c.label) {
      const lab = data.features.filter((f) => f.properties[c.label] != null);
      if (lab.length > 600) lab.sort((a, b) => emprise(b.geometry) - emprise(a.geometry));
      markers[c.id] = lab.slice(0, 600).map((f) => {
        const isPoint = f.geometry.type === 'Point' || f.geometry.type === 'MultiPoint';
        const pt = f.properties._lab || (f.geometry.type === 'Point' ? f.geometry.coordinates : null);
        if (!pt) return null;
        const el = document.createElement('div');
        el.className = 'pm-etiquette';
        el.textContent = f.properties[c.label];
        // a point's label sits beside its symbol, as in QGIS; an area's label sits at its centre
        const p = f.properties, dia = c.diagram && p._d;   // with a diagram, the label goes under it
        const at = dia ? { anchor: 'top', offset: [0, (c.diagram.geo || c.diagram.beside ? 4 : p._dh / 2) + 4] }
          : isPoint ? { anchor: 'left', offset: [8, 0] } : { anchor: 'center', offset: [0, 0] };
        const m = new maplibregl.Marker({ element: el, ...at }).setLngLat(pt);
        m._at = at;
        m._p = p;
        m._i = f.id;
        m._rang = emprise(f.geometry);   // large features first
        if (c.visible) m.addTo(map);
        return m;
      }).filter(Boolean).sort((a, b) => b._rang - a._rang);
    }
  });

  // Diagrams above every layer, as in QGIS (the first layer of the list on top)
  [...cfg.layers].reverse().forEach((c) => { if (c.diagram) addDiagrams(c, datas[cfg.layers.indexOf(c)]); });

  // Outline of the area of interest, above everything
  if (terr) {
    map.addSource('pm-territoire', { type: 'geojson', data: terr });
    add({ id: 'pm-territoire-halo', type: 'line', source: 'pm-territoire',
      paint: { 'line-color': T.dark ? '#000' : '#fff', 'line-width': cfg.territory.width + 3, 'line-opacity': 0.85 } });
    add({ id: 'pm-territoire', type: 'line', source: 'pm-territoire',
      paint: { 'line-color': cfg.territory.outline, 'line-width': cfg.territory.width } });
  }

  buildToggles();
  buildFilters();
  buildLegend();
  buildStory();
  bindInteractions();
  if (search) bindSearch(datas);
  if (V.restrict && V.bounds) { lockView(); window.addEventListener('resize', lockView); }
  map.on('moveend', declutter);
  map.on('zoomend', markZoom);
  if (Object.keys(CLUSTERS).length) map.on('idle', declutter);   // the groups change as tiles load
  map.once('idle', () => { declutter(); window.pubmapPret = true; });  // "map drawn" signal (tests, captures)
  markZoom();
});

// Approximate area of a geometry's extent (to rank labels)
function emprise(g) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const walk = (a) => { if (typeof a[0] === 'number') { x0 = Math.min(x0, a[0]); x1 = Math.max(x1, a[0]); y0 = Math.min(y0, a[1]); y1 = Math.max(y1, a[1]); } else a.forEach(walk); };
  if (g && g.coordinates) walk(g.coordinates);
  return isFinite(x0) ? (x1 - x0) * (y1 - y0) : 0;
}

// Labels without overlap: place the most important ones, hide those that collide
function declutter() {
  const placed = [];
  const z = map.getZoom();
  const groups = Object.keys(CLUSTERS).filter((l) => map.getLayer(l));   // numbered circles keep their place
  if (groups.length) map.queryRenderedFeatures({ layers: groups }).forEach((f) => { const p = map.project(f.geometry.coordinates); placed.push([p.x - 16, p.y - 16, p.x + 16, p.y + 16]); });
  for (const id of Object.keys(markers)) {
    if (!visible[id] || !inZoom(byId[id], z)) {
      if (visible[id]) markers[id].forEach((m) => { m.getElement().style.visibility = 'hidden'; });
      continue;
    }
    const parts = byId[id].cluster ? ids[id].filter((l) => interactive.includes(l)) : null;   // grouped points lose their label
    const seen = parts?.length ? new Set(map.queryRenderedFeatures({ layers: parts }).map((f) => f.id)) : null;
    for (const m of markers[id]) {
      const el = m.getElement();
      if (m._off || (seen && !seen.has(m._i))) { el.style.visibility = 'hidden'; continue; }
      const p = map.project(m.getLngLat());
      const w = el.offsetWidth + 6, h = el.offsetHeight + 4;
      const { anchor, offset } = m._at;
      const x = p.x + offset[0] + (anchor === 'left' ? w / 2 : 0), y = p.y + offset[1] + (anchor === 'top' ? h / 2 : 0);
      const box = [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
      const hit = placed.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1]);
      el.style.visibility = hit ? 'hidden' : 'visible';
      if (!hit) placed.push(box);
    }
  }
}

// The visitor cannot leave the area: the initial view, widened to hold every chapter, plus a margin
function lockView() {
  const all = [V.bounds, ...cfg.story.chapters.map((c) => c.bounds).filter(Boolean)];
  const bb = [0, 1].map((i) => Math.min(...all.map((b) => b[i]))).concat([2, 3].map((i) => Math.max(...all.map((b) => b[i]))));
  map.setMaxBounds(null);
  const cam = map.cameraForBounds(bb, { padding: padding() });
  if (!cam) return;
  const { width, height } = map.getContainer().getBoundingClientRect(), world = 512 * 2 ** cam.zoom, pad = 1.12;
  const c = maplibregl.MercatorCoordinate.fromLngLat(cam.center), dx = (width * pad) / world / 2, dy = (height * pad) / world / 2;
  const at = (x, y) => new maplibregl.MercatorCoordinate(x, Math.min(1, Math.max(0, y))).toLngLat();
  map.setMaxBounds([at(c.x - dx, c.y + dy), at(c.x + dx, c.y - dy)]);
}

// Raster layers: tiles of a web service, or an image drawn by QGIS
function addRaster(c) {
  const r = c.raster, lid = `${c.id}-image`;
  map.addSource(srcOf(c), r.url ? { type: 'image', url: r.url, coordinates: r.coordinates }
    : { type: 'raster', tiles: r.tiles, tileSize: r.tileSize, ...(r.scheme ? { scheme: r.scheme } : {}), ...(r.attribution ? { attribution: r.attribution } : {}),
      ...(r.minzoom != null ? { minzoom: r.minzoom } : {}), ...(r.maxzoom != null ? { maxzoom: r.maxzoom } : {}) });
  add({ id: lid, type: 'raster', source: srcOf(c), ...zoomRange(c), layout: { visibility: c.visible ? 'visible' : 'none' },
    paint: fade('raster', { 'raster-fade-duration': r.url ? 0 : 200, ...(r.paint || {}) }, c.opacity) });
  ids[c.id].push(lid);
}

function setVisible(id, on) {
  visible[id] = on;
  (ids[id] || []).forEach((l) => map.setLayoutProperty(l, 'visibility', on ? 'visible' : 'none'));
  (markers[id] || []).forEach((m) => (on ? m.addTo(map) : m.remove()));
  if (markers[id]) requestAnimationFrame(declutter);
  const cb = document.querySelector(`${LISTE} input[data-id="${id}"]`);
  if (cb) cb.checked = on;
}

// ---------------------------------------------------------------- interface: layers, legend
// "toggles": switches in their own list ("separe") or beside each legend entry ("legende")
function buildBases() {
  if (BASES.length < 2) return;
  const el = document.createElement('div');
  el.id = 'pm-fonds';
  el.innerHTML = `<h3>${t('Fond de carte')}</h3><div class="pm-fonds-liste">${BASES.map((b) =>
    `<button type="button" data-b="${esc(b.id)}" class="${b === B ? 'actif' : ''}">${esc(b.name)}</button>`).join('')}</div>`;
  $('#pm-filtres').after(el);
  el.addEventListener('click', (e) => {
    const bt = e.target.closest('button');
    if (!bt) return;
    switchBase(bt.dataset.b);
    el.querySelectorAll('button').forEach((x) => x.classList.toggle('actif', x === bt));
  });
}

// Layer tree: QGIS groups (exclusive, foldable) or plain list
const byId = Object.fromEntries(cfg.layers.map((c) => [c.id, c]));
const TREE = (cfg.tree && cfg.tree.length ? cfg.tree : cfg.layers.map((c) => c.id));
const GROUPS = [];        // numbered groups
const PARENT = new Map(); // node -> parent group
const idsOf = (n) => (typeof n === 'string' ? [n] : n.children.flatMap(idsOf));
const anyOn = (n) => idsOf(n).some((id) => visible[id]);

function setNode(n, on) {
  if (typeof n === 'string') { setVisible(n, on); return; }
  if (!on) { n.children.forEach((ch) => setNode(ch, false)); return; }
  if (n.exclusive) {
    const keep = n.children.find(anyOn) || n.children[0];
    n.children.forEach((ch) => setNode(ch, ch === keep));
  } else n.children.forEach((ch) => setNode(ch, true));
}
// Maps that hide one another (same areas, opaque colours): the one just switched on replaces the others
const SINGLE = cfg.single || [];
const singleOf = (id) => SINGLE.find((s) => s.includes(id));
function oneMap(wanted) {
  SINGLE.forEach((s) => {
    const keep = s.find((id) => wanted.includes(id) && visible[id]);
    if (keep) s.forEach((id) => { if (id !== keep && visible[id]) setVisible(id, false); });
  });
}
// Switching a node on turns its siblings off in "one at a time" groups
function turnOn(n) {
  setNode(n, true);
  let cur = n, p = PARENT.get(n);
  while (p) {
    if (p.exclusive) p.children.forEach((ch) => { if (ch !== cur) setNode(ch, false); });
    cur = p;
    p = PARENT.get(p);
  }
  oneMap(idsOf(n));
}
function enforceExclusive(nodes) {
  nodes.forEach((n) => {
    if (typeof n === 'string') return;
    if (n.exclusive) {
      const on = n.children.filter(anyOn);
      on.slice(1).forEach((ch) => setNode(ch, false));
    }
    enforceExclusive(n.children);
  });
}
function syncGroups() {
  GROUPS.forEach((g, k) => {
    const cb = document.querySelector(`${LISTE} input[data-g="${k}"]`);
    if (!cb) return;
    const ids = idsOf(g), n = ids.filter((id) => visible[id]).length;
    cb.checked = n > 0;
    cb.indeterminate = !g.exclusive && n > 0 && n < ids.length;
  });
}

function buildToggles() {
  buildBases();
  const render = (n, parent) => {
    if (parent) PARENT.set(n, parent);
    if (typeof n === 'string') {
      const c = byId[n];
      if (!c || !(c.toggle || (COMBO && hasLegend(c)))) return '';
      const dl = c.download ? `<a class="pm-dl" href="${c.file}" download="${c.id}.geojson" title="${t('Télécharger les données (GeoJSON)')}" aria-label="${t('Télécharger')} ${esc(c.name)}">↓</a>` : '';
      const zm = `<button type="button" class="pm-zoomer" data-z="${c.id}" title="${t('Zoomer sur la couche')}" aria-label="${t('Zoomer sur')} ${esc(c.name)}"></button>`;
      const sole = COMBO && hasLegend(c) && soleItem(c);   // a single symbol sits on the same line as the name
      const name = `${sole ? swatch(sole) : ''}<span>${esc(c.name)}</span>`;
      const row = `<div class="pm-calque" data-row="${c.id}">${c.toggle
        ? `<label class="pm-interrupteur${singleOf(c.id) ? ' pm-choix' : ''}"${singleOf(c.id) ? ` title="${t('Un seul élément affiché à la fois')}"` : ''}><input type="checkbox" data-id="${c.id}" ${visible[c.id] ? 'checked' : ''}><i></i>${name}</label>` : `<div class="pm-interrupteur pm-fixe">${name}</div>`}${zm}${dl}</div>`;
      return COMBO ? `<div class="pm-leg-couche" data-bloc="${c.id}">${row}${hasLegend(c) && (!sole || diaItems(c).length) ? `<div class="pm-leg-corps">${legendBody(c, sole ? diaItems(c) : null)}</div>` : ''}</div>` : row;
    }
    const k = GROUPS.push(n) - 1;
    const inner = n.children.map((ch) => render(ch, n)).join('');
    if (!inner) return '';
    return `<div class="pm-dossier${n.collapsed ? ' replie' : ''}"><div class="pm-dossier-tete">` +
      `<button type="button" class="pm-plier" aria-expanded="${!n.collapsed}" aria-label="${t('Déplier ou replier')} ${esc(n.group)}"></button>` +
      `<label class="pm-interrupteur"><input type="checkbox" data-g="${k}"><i></i><span>${esc(n.group)}</span></label>` +
      `${n.exclusive ? `<small title="${t('Un seul élément affiché à la fois')}">${t('1 à la fois')}</small>` : ''}</div><div class="pm-dossier-corps">${inner}</div></div>`;
  };
  enforceExclusive(TREE);
  const html = TREE.map((n) => render(n, null)).join('');
  if (!html) return;
  const box = $(LISTE);
  if (COMBO) document.body.classList.add('couches-legende');
  box.innerHTML = `<h3 class="pm-liste-titre">${t(COMBO ? 'Légende' : 'Couches')}</h3>${html}`;
  syncGroups();
  box.addEventListener('click', (e) => {
    const z = e.target.closest('.pm-zoomer');
    if (z) {
      const data = DATAS?.[cfg.layers.indexOf(byId[z.dataset.z])];
      const bb = byId[z.dataset.z].bounds || data && bbox({ coordinates: data.features.map((f) => f.geometry?.coordinates).filter(Boolean) });
      if (bb) { turnOn(z.dataset.z); syncGroups(); buildLegend(); map.fitBounds(bb, { padding: padding(), maxZoom: 17, duration: REDUIT ? 0 : 900 }); }
      return;
    }
    const b = e.target.closest('.pm-plier');
    if (!b) return;
    const d = b.closest('.pm-dossier');
    d.classList.toggle('replie');
    b.setAttribute('aria-expanded', !d.classList.contains('replie'));
  });
  box.addEventListener('change', (e) => {
    const t = e.target;
    if (t.dataset.id) {
      if (t.checked) turnOn(t.dataset.id); else setVisible(t.dataset.id, false);
    } else if (t.dataset.g) {
      const g = GROUPS[+t.dataset.g];
      if (t.checked) turnOn(g); else setNode(g, false);
    } else return;
    syncGroups();
    buildLegend();
  });
}

// Layers outside their zoom range: greyed in the list
function markZoom() {
  const z = map.getZoom();
  document.querySelectorAll('.pm-calque').forEach((row) => {
    const c = byId[row.dataset.row];
    const out = c && !inZoom(c, z);
    row.classList.toggle('hors-zoom', !!out);
    row.title = out ? t(c.minzoom != null && z < c.minzoom ? 'Zoomez pour afficher cette couche' : 'Dézoomez pour afficher cette couche') : '';
  });
}

function swatch(it) {
  const s = 18;
  const im = cfg.images?.[it.image || it.pattern];
  if (it.image && im && !(it.line && it.stroke)) {
    const w = Math.min(im.w / im.ratio, it.line ? 34 : 24), h = Math.min(im.h / im.ratio, 22);
    return `<span class="pm-ico"><img src="${im.url}" alt="" style="max-width:${w}px;max-height:${h}px"></span>`;
  }
  if (it.pattern && im) {
    return `<span class="pm-motif" style="background-image:url(${im.url});background-size:${im.w / im.ratio}px ${im.h / im.ratio}px;${it.stroke ? `border:${Math.min(it.width || 1, 2)}px solid ${it.stroke}` : ''}"></span>`;
  }
  if (it.kind === 'line') {
    const under = it.casing ? `<line x1="2" y1="${s / 2}" x2="${s + 6}" y2="${s / 2}" stroke="${it.casing}" stroke-width="${Math.min(it.casingWidth || 3, 8)}" stroke-linecap="round"/>` : '';
    return `<svg width="${s + 8}" height="${s}">${under}<line x1="2" y1="${s / 2}" x2="${s + 6}" y2="${s / 2}" stroke="${it.stroke || it.fill}" stroke-width="${Math.min(it.width || 2, 6)}" ${it.dash ? 'stroke-dasharray="4 3"' : ''} stroke-linecap="round"/></svg>`;
  }
  if (it.kind === 'circle') {
    const r = Math.max(3, Math.min(it.radius || 5, 8));
    return `<svg width="${s + 8}" height="${s}"><circle cx="${(s + 8) / 2}" cy="${s / 2}" r="${r}" fill="${it.fill}" stroke="${it.stroke || 'none'}" stroke-width="${Math.min(it.width || 0, 2)}"/></svg>`;
  }
  const sw = it.stroke ? Math.min(it.width || 1, 3) : 0;
  return `<svg width="${s + 8}" height="${s}"><rect x="${1 + sw / 2}" y="${1 + sw / 2}" width="${s + 6 - sw}" height="${s - 2 - sw}" rx="2" fill="${it.fill || 'none'}" stroke="${it.stroke || 'none'}" stroke-width="${sw}" ${it.dash ? 'stroke-dasharray="3 2"' : ''}/></svg>`;
}

function circlesLegend(lg) {
  const rs = lg.values.map((v) => lg.rmax * Math.sqrt(v / lg.vmax));
  const R = Math.max(...rs, 4), w = R * 2 + 90, h = R * 2 + 12;
  const circles = lg.values.map((v, i) => {
    const r = rs[i], cy = h - 2 - r;
    return `<circle cx="${R + 2}" cy="${cy}" r="${r}" fill="${lg.color}" fill-opacity=".25" stroke="${lg.color}" stroke-width="1.2"/>` +
      `<line x1="${R + 2}" y1="${h - 2 - 2 * r}" x2="${2 * R + 12}" y2="${h - 2 - 2 * r}" stroke="currentColor" stroke-opacity=".35"/>` +
      `<text x="${2 * R + 16}" y="${h - 2 - 2 * r + 3.5}">${fmt.format(v)}</text>`;
  }).join('');
  return `<div class="pm-leg-cercles"><svg width="${w}" height="${h}" style="color:var(--muted)">${circles}</svg></div>`;
}

const diaItems = (c) => (c.diagram?.legend || []).map((it) => ({ ...it, kind: 'fill', stroke: c.diagram.stroke, width: 0.8 }));
const hasLegend = (c) => c.inLegend && (c.legend.type === 'circles' || c.legend.items.length > 0 || diaItems(c).length > 0 || c.legend.images?.length > 0);
const soleItem = (c) => (c.legend.type !== 'circles' && c.legend.items.length === 1 && c.legend.items[0].label === c.name ? c.legend.items[0] : null);
// Long legends: the first classes, the rest on demand
const unfolded = new Set();
function legendLines(c, items) {
  const line = (it) => `<div class="pm-leg-ligne">${swatch(it)}<span>${esc(it.label)}</span></div>`;
  if (items.length <= 14) return items.map(line).join('');
  return items.slice(0, 10).map(line).join('') + `<details class="pm-leg-suite" data-c="${c.id}"${unfolded.has(c.id) ? ' open' : ''}>` +
    `<summary><span>${t('Afficher les')} ${items.length - 10} ${t('autres')}</span><span>${t('Réduire la légende')}</span></summary>${items.slice(10).map(line).join('')}</details>`;
}
document.addEventListener('toggle', (e) => {
  const d = e.target;
  if (d.classList?.contains('pm-leg-suite') && !d._print) unfolded[d.open ? 'add' : 'delete'](d.dataset.c);
}, true);
window.addEventListener('beforeprint', () => document.querySelectorAll('.pm-leg-suite:not([open])').forEach((d) => { d._print = true; d.open = true; }));
window.addEventListener('afterprint', () => document.querySelectorAll('.pm-leg-suite').forEach((d) => { if (d._print) { d.open = false; setTimeout(() => { d._print = false; }, 100); } }));
const legendBody = (c, only = null) => (c.legend.type === 'circles' ? circlesLegend(c.legend) : '') +
  legendLines(c, only || [...(c.legend.items || []), ...diaItems(c)]) +
  (c.legend.images || []).map((u) => `<img class="pm-leg-img" src="${esc(u)}" alt="" onerror="const b=this.closest('.pm-leg-bloc');this.remove();if(b&&!b.querySelector('.pm-leg-ligne,.pm-leg-img'))b.remove()">`).join('');

function buildLegend() {
  if (COMBO) {   // the legend is drawn once with its switches: only fold what is off
    document.querySelectorAll('.pm-leg-couche').forEach((el) => el.classList.toggle('eteinte', !visible[el.dataset.bloc]));
    return;
  }
  $('#pm-legende').innerHTML = cfg.layers.filter((c) => visible[c.id] && hasLegend(c)).map((c) => {
    const n = (c.legend.items || []).length + diaItems(c).length;
    const titre = c.legend.type === 'circles' || n !== 1 ? `<h3>${esc(c.name)}</h3>` : '';
    return `<div class="pm-leg-bloc">${titre}${legendBody(c)}</div>`;
  }).join('');
}

// ---------------------------------------------------------------- popups, hover, search
// Field value: link, image, number (no separator for years and codes), text
const IMG_RE = /^https?:\/\/\S+\.(jpe?g|png|gif|webp|avif|svg)(\?\S*)?$/i;
function cellHTML(v, code = false) {
  if (v == null || v === '') return '–';
  if (typeof v === 'number') return esc(code || Number.isInteger(v) && Math.abs(v) < 100000 ? String(v) : fmt.format(v));
  if (typeof v === 'boolean') return t(v ? 'oui' : 'non');
  const s = String(v).trim();
  if (IMG_RE.test(s)) return `<a href="${esc(s)}" target="_blank" rel="noopener"><img class="pm-pop-img" src="${esc(s)}" alt="" loading="lazy"></a>`;
  if (/^https?:\/\/\S+$/.test(s)) return `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(s.replace(/^https?:\/\/(www\.)?/, '').slice(0, 40))}${s.length > 48 ? '…' : ''}</a>`;
  if (/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(s)) return `<a href="mailto:${esc(s)}">${esc(s)}</a>`;
  return esc(s);
}
const titleOf = (c, p) => (c.popup.title && p[c.popup.title] != null ? p[c.popup.title] : c.label && p[c.label] != null ? p[c.label] : c.name);
function popupHTML(c, p) {
  const title = c.popup.title && p[c.popup.title] != null ? p[c.popup.title] : c.name;
  const long = (v) => typeof v === 'string' && v.length > 34;
  const rows = c.popup.fields.filter((x) => x.name !== c.popup.title).map((x) =>
    `<tr${long(p[x.name]) ? ' class="long"' : ''}><td>${esc(x.label)}</td><td>${cellHTML(p[x.name], x.code)}</td></tr>`).join('');
  return `<div class="pm-pop">${title !== c.name ? `<div class="pm-pop-couche">${esc(c.name)}</div>` : ''}` +
    `<div class="pm-pop-titre">${esc(title)}</div>${rows ? `<table>${rows}</table>` : ''}</div>`;
}
let popup = null, selected = null;
const select = (f) => {
  if (selected && map.getSource(selected.source)) map.setFeatureState(selected, { sel: false });
  selected = f && f.id !== undefined ? { source: f.source, id: f.id } : null;
  if (selected) map.setFeatureState(selected, { sel: true });
};
// list: [{ c, props, f }] or [{ html }] — several features under the click: page through them.
// Returns a function that adds a page to the open popup (answers of WMS servers arrive later).
const openPopup = (c, props, lngLat, list = null) => {
  if (popup) popup.remove();
  const items = list && list.length ? list : [{ c, props }];
  let k = 0;
  const mine = popup = new maplibregl.Popup({ maxWidth: 'min(340px, calc(100vw - 40px))' }).setLngLat(lngLat).addTo(map);
  const show = () => {
    const it = items[k];
    select(it.f);
    const nav = items.length > 1 ? `<div class="pm-pop-nav"><button type="button" data-d="-1" aria-label="${t('Précédente')}">‹</button>` +
      `<span>${k + 1} / ${items.length}</span><button type="button" data-d="1" aria-label="${t('Suivante')}">›</button></div>` : '';
    mine.setHTML(nav + (it.html || popupHTML(it.c, it.props)));
    // a long sheet scrolls inside the popup instead of running out of the map
    const body = mine.getElement().querySelector('.pm-pop');
    if (body) body.style.maxHeight = `${Math.max(120, Math.min(420, map.getContainer().clientHeight * 0.55))}px`;
    mine.setLngLat(lngLat);
    mine.getElement().querySelectorAll('.pm-pop-nav button').forEach((b) => {
      b.onclick = () => { k = (k + +b.dataset.d + items.length) % items.length; show(); };
    });
  };
  show();
  mine.on('close', () => { if (popup === mine) select(null); });
  return (item, instead = false) => {
    if (!mine.isOpen()) return;
    if (instead) items.splice(0, items.length, item); else items.push(item);
    show();
  };
};

// WMS layers: asks the server what lies under the click (GetFeatureInfo)
async function wmsInfo(c, lngLat) {
  const res = 40075016.686 / (512 * 2 ** map.getZoom()), half = 50.5 * res;
  const x = lngLat.lng * 111319.490793, y = Math.log(Math.tan(Math.PI / 4 + lngLat.lat * Math.PI / 360)) * 6378137;
  for (const format of ['application/json', 'text/plain', 'text/html']) {
    try {
      const r = await fetch(c.raster.info.replace('{bbox}', [x - half, y - half, x + half, y + half].join(',')).replace('{format}', encodeURIComponent(format)));
      const txt = (await r.text()).trim();
      if (!r.ok || !txt || /ServiceException|ExceptionReport/.test(txt)) continue;
      const head = `<div class="pm-pop"><div class="pm-pop-titre">${esc(c.name)}</div>`;
      if (format === 'application/json') {
        const feats = JSON.parse(txt).features || [];
        if (!feats.length) return [];
        return feats.slice(0, 6).map((f) => ({ html: `${head}<table>${Object.entries(f.properties || {}).filter(([, v]) => v != null && v !== '' && typeof v !== 'object').slice(0, 14)
          .map(([k, v]) => `<tr${String(v).length > 34 ? ' class="long"' : ''}><td>${esc(k)}</td><td>${cellHTML(v)}</td></tr>`).join('')}</table></div>` }));
      }
      const plain = (format === 'text/html' ? new DOMParser().parseFromString(txt, 'text/html').body.textContent : txt).replace(/[ \t]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
      if (!plain || /no features|no results|aucun/i.test(plain.slice(0, 80))) return [];
      const pairs = format === 'text/plain' ? [...plain.matchAll(/^ *([^=\n]{1,60}?) *= *'?(.*?)'? *$/gm)].filter((m) => m[2] !== '' && m[2] !== 'null').slice(0, 14) : [];
      if (pairs.length) return [{ html: `${head}<table>${pairs.map(([, k, v]) => `<tr${v.length > 34 ? ' class="long"' : ''}><td>${esc(k)}</td><td>${cellHTML(v)}</td></tr>`).join('')}</table></div>` }];
      return [{ html: `${head}<div class="pm-pop-brut">${esc(plain.slice(0, 900))}</div></div>` }];
    } catch { /* format refused: try the next one */ }
  }
  return [];
}

function bindInteractions() {
  const byLayer = {};
  cfg.layers.forEach((c) => ids[c.id].forEach((l) => { byLayer[l] = c; }));
  let hovered = null, asked = 0;
  const bulle = TL.hover ? new maplibregl.Popup({ closeButton: false, closeOnClick: false, className: 'pm-bulle', offset: 14, maxWidth: '260px' }) : null;
  map.on('mousemove', (e) => {
    const f = under(e.point)[0];
    if (hovered && (!f || f.id !== hovered.id || f.source !== hovered.source)) {
      map.setFeatureState(hovered, { hover: false });
      hovered = null;
    }
    if (f && f.id !== undefined) {
      hovered = { source: f.source, id: f.id };
      map.setFeatureState(hovered, { hover: true });
    }
    const group = f ? null : clusterAt(e.point);
    map.getCanvas().style.cursor = measure.active ? 'crosshair' : f || group ? 'pointer' : '';
    if (bulle) {
      if (f && !measure.active) bulle.setLngLat(e.lngLat).setText(String(titleOf(byLayer[f.layer.id], f.properties))).addTo(map);
      else if (group && !measure.active) bulle.setLngLat(e.lngLat).setText(`${fmt.format(group.f.properties.point_count)} ${t('entités regroupées : cliquez pour zoomer')}`).addTo(map);
      else bulle.remove();
    }
  });
  map.getCanvas().addEventListener('mouseleave', () => bulle && bulle.remove());
  map.on('click', (e) => {
    if (measure.active) return;
    const all = under(e.point);
    const group = clusterAt(e.point);
    if (group) { openCluster(group, e.lngLat); return; }
    const wms = cfg.layers.filter((c) => c.raster?.info && visible[c.id] && inZoom(c));
    if (!all.length && !wms.length) return;
    if (bulle) bulle.remove();
    const seen = new Set(), list = [];
    for (const f of all) {
      const key = `${byLayer[f.layer.id].id}:${f.id}`;
      if (seen.has(key) || list.length >= 12) continue;
      seen.add(key);
      list.push({ c: byLayer[f.layer.id], props: f.properties, f });
    }
    let more = list.length ? openPopup(list[0].c, list[0].props, e.lngLat, list) : null;
    const turn = ++asked;
    wms.forEach((c) => wmsInfo(c, e.lngLat).then((pages) => {
      if (turn !== asked) return;   // another click since
      pages.forEach((pg) => { if (more) more(pg); else more = openPopup(null, null, e.lngLat, [pg]); });
    }));
  });
}

const norm = (t) => String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/œ/g, 'oe').replace(/æ/g, 'ae');
function bbox(g) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const walk = (a) => { if (typeof a[0] === 'number') { x0 = Math.min(x0, a[0]); x1 = Math.max(x1, a[0]); y0 = Math.min(y0, a[1]); y1 = Math.max(y1, a[1]); } else a.forEach(walk); };
  if (g && g.coordinates) walk(g.coordinates);
  return isFinite(x0) ? [x0, y0, x1, y1] : null;
}
// Address lookup. France: IGN geocoding service (BAN), while typing. World: Nominatim, whose rules
// forbid queries on every keystroke, hence a request only when the visitor asks for it.
const geocode = {
  async ban(q) {
    const c = map.getCenter();
    const r = await fetch(`https://data.geopf.fr/geocodage/search?index=address&limit=5&lon=${c.lng.toFixed(3)}&lat=${c.lat.toFixed(3)}&q=${encodeURIComponent(q)}`);
    if (!r.ok) throw new Error(r.status);
    const Z = { housenumber: 17.5, street: 16, locality: 15, municipality: 12 };
    return (await r.json()).features.map((f) => ({ t: f.properties.label, sub: f.properties.context, at: f.geometry.coordinates, zoom: Z[f.properties.type] || 15 }));
  },
  async osm(q) {
    const r = await fetch(`https://nominatim.openstreetmap.org/search?format=jsonv2&limit=5&accept-language=${LANG}&q=${encodeURIComponent(q)}`);
    if (!r.ok) throw new Error(r.status);
    return (await r.json()).map((x) => { const b = x.boundingbox.map(Number); const [a, ...rest] = x.display_name.split(', ');
      return { t: a, sub: rest.join(', '), at: [+x.lon, +x.lat], bounds: [b[2], b[0], b[3], b[1]] }; });
  },
};
const GEO_SOURCE = { ban: '© BAN · IGN', osm: '© OpenStreetMap' };
let place = null;
function showPlace(h) {
  const lim = map.getMaxBounds?.();
  if (lim && !lim.contains(h.at)) { notice(t('Ce lieu est hors de la zone de la carte')); return; }
  place?.remove();
  const pop = new maplibregl.Popup({ offset: 34, closeOnClick: false, focusAfterOpen: false, maxWidth: 'min(300px, calc(100vw - 40px))' })
    .setHTML(`<div class="pm-pop"><div class="pm-pop-titre">${esc(h.t)}</div><div class="pm-pop-brut">${esc(h.sub || '')}</div></div>`);
  const m = place = new maplibregl.Marker({ color: T.accent }).setLngLat(h.at).setPopup(pop).addTo(map);
  m.togglePopup();
  pop.on('close', () => m.remove());
  const big = h.bounds && Math.max(h.bounds[2] - h.bounds[0], h.bounds[3] - h.bounds[1]) > 0.004;
  if (big) map.fitBounds(h.bounds, { padding: padding(), maxZoom: 17 });
  else map.flyTo({ center: h.at, zoom: h.zoom || 17, padding: padding() });
}
function bindSearch(datas) {
  const index = [], seen = new Map();   // a place present in several layers of the same file is listed once
  if (TL.search) cfg.layers.forEach((c, i) => {
    const field = c.popup.title || c.label;
    if (!field) return;
    for (const f of datas[i].features) {
      const v = f.properties[field];
      if (v == null || v === '' || index.length > 30000) continue;
      const key = `${c.file}|${f.id}|${v}`, twin = seen.get(key);
      if (twin) { twin.cs.push(c); continue; }
      const entry = { t: String(v), n: norm(v), c, cs: [c], f };
      seen.set(key, entry);
      index.push(entry);
    }
  });
  const el = search.el, input = el.querySelector('input'), ul = el.querySelector('ul');
  if (!index.length && !GEOCODER) { el.remove(); return; }
  if (GEOCODER) input.placeholder = t(index.length ? 'Rechercher ou saisir une adresse…' : 'Rechercher une adresse…');
  let found = [], places = [], info = '', sel = -1, turn = 0, wait = null;
  const hits = () => [...found, ...places];
  const show = () => {
    const all = hits();
    ul.innerHTML = all.map((h, i) => `<li role="option" data-i="${i}" class="${i === sel ? 'sel' : ''}"><b>${esc(h.t)}</b><span>${esc(h.c ? h.c.name : h.sub || '')}</span></li>`).join('') +
      (info ? `<li class="pm-info">${esc(info)}</li>` : '') + (places.some((h) => h.at) ? `<li class="pm-info">${GEO_SOURCE[GEOCODER]}</li>` : '');
    el.classList.toggle('ouverte', all.length > 0 || !!info);
  };
  const reset = () => { found = []; places = []; info = ''; sel = -1; turn++; clearTimeout(wait); show(); };
  const ask = async (q) => {
    const mine = ++turn;
    try {
      const res = await geocode[GEOCODER](q);
      if (mine !== turn) return;
      places = res; info = res.length || found.length ? '' : t('Aucune adresse trouvée');
    } catch {
      if (mine !== turn) return;
      places = []; info = t('Service d’adresses indisponible');
    }
    if (sel < 0 && hits().length) sel = 0;
    show();
  };
  const go = (h) => {
    if (!h) return;
    if (h.ask) { ask(h.ask); return; }
    if (h.at) showPlace(h); else zoomTo(h.c, h.f);
    input.value = h.t;
    reset();
    input.blur();
  };
  input.addEventListener('input', () => {
    const raw = input.value.trim(), q = norm(raw);
    turn++; clearTimeout(wait); info = ''; places = [];
    found = q.length < 2 ? [] : index.filter((x) => x.n.includes(q) && x.cs.some((c) => passes(c, x.f.properties)))
      .sort((a, b) => (a.n.startsWith(q) ? 0 : 1) - (b.n.startsWith(q) ? 0 : 1) || a.t.length - b.t.length).slice(0, GEOCODER ? 5 : 8);
    found.forEach((x) => { const ok = x.cs.filter((c) => passes(c, x.f.properties)); x.c = ok.find((c) => visible[c.id]) || ok[0]; });   // the map being read first
    if (GEOCODER === 'osm' && q.length > 2) places = [{ ask: raw, t: `${t('Chercher cette adresse')} : ${raw}`, sub: t('Entrée pour lancer la recherche') }];
    if (GEOCODER === 'ban' && q.length > 2) wait = setTimeout(() => ask(raw), 300);
    sel = hits().length ? 0 : -1;
    show();
  });
  input.addEventListener('keydown', (e) => {
    const all = hits();
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (all.length) { sel = (sel + (e.key === 'ArrowDown' ? 1 : all.length - 1)) % all.length; show(); }
    } else if (e.key === 'Enter') { e.preventDefault(); go(all[sel]); }   // else the same key press closes the popup just opened
    else if (e.key === 'Escape') reset();
  });
  ul.addEventListener('mousedown', (e) => { e.preventDefault(); const li = e.target.closest('li[data-i]'); if (li) go(hits()[+li.dataset.i]); });
  input.addEventListener('blur', () => setTimeout(reset, 150));
}

// ---------------------------------------------------------------- story
let keepView = !!VUE;   // a shared view wins over the extent of the first chapter
function applyChapter(ch, animate = true) {
  if (ch.layers) cfg.layers.forEach((c) => setVisible(c.id, ch.layers.includes(c.id)));
  syncGroups();
  buildLegend();
  if (keepView) { keepView = false; } else if (ch.bounds) map.fitBounds(ch.bounds, { padding: padding(), duration: animate && !REDUIT ? 1400 : 0 });
  history.replaceState(null, '', location.pathname + location.search + '#' + ch.id);
}

function buildStory() {
  const S = cfg.story;
  if (S.mode === 'aucun' || !S.chapters.length) return;
  const start = Math.max(0, S.chapters.findIndex((c) => '#' + c.id === location.hash));
  if (S.mode === 'onglets') {
    const nav = $('#pm-onglets');
    nav.innerHTML = S.chapters.map((c, i) => `<button type="button" data-i="${i}">${i + 1}. ${esc(c.title)}</button>`).join('');
    const show = (i, anim) => {
      nav.querySelectorAll('button').forEach((b) => b.classList.toggle('actif', +b.dataset.i === i));
      const ch = S.chapters[i];
      $('#pm-recit').innerHTML = `<div class="pm-texte">${md(ch.text)}</div>`;
      applyChapter(ch, anim);
    };
    nav.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) show(+b.dataset.i, true); });
    show(start, false);
  } else {
    $('#pm-recit').innerHTML = S.chapters.map((c, i) =>
      `<section class="pm-chapitre" data-i="${i}"><div class="pm-chap-corps"><h2>${esc(c.title)}</h2><div class="pm-texte">${md(c.text)}</div></div></section>`).join('');
    // Reading line: the active chapter is the last one whose top has passed 35% of the visible area
    let current = -1, pending = false;
    const box = $('#pm-contenu');
    const sections = [...document.querySelectorAll('.pm-chapitre')];
    const pick = () => {
      pending = false;
      const r = box.getBoundingClientRect();
      const top = Math.max(r.top, 0), bottom = Math.min(r.bottom, window.innerHeight);
      const line = top + (bottom - top) * 0.35;
      let i = 0;
      sections.forEach((sec, k) => { if (sec.getBoundingClientRect().top <= line) i = k; });
      if (i === current) return;
      current = i;
      sections.forEach((sec, k) => sec.classList.toggle('actif', k === i));
      applyChapter(S.chapters[i], true);
    };
    const onScroll = () => { if (!pending) { pending = true; requestAnimationFrame(pick); } };
    box.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    if (start > 0) sections[start].scrollIntoView();
    requestAnimationFrame(pick);
  }
}

// ---------------------------------------------------------------- distance and area measurement
const R_TERRE = 6371008.8;
const rad = (d) => (d * Math.PI) / 180;
function haversine(a, b) {
  const dφ = rad(b[1] - a[1]), dλ = rad(b[0] - a[0]);
  const h = Math.sin(dφ / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dλ / 2) ** 2;
  return 2 * R_TERRE * Math.asin(Math.sqrt(h));
}
function ringArea(pts) {   // spherical area of a ring (m²)
  let s = 0;
  for (let i = 0; i < pts.length; i++) {
    const [p1, p2] = [pts[i], pts[(i + 1) % pts.length]];
    s += rad(p2[0] - p1[0]) * (2 + Math.sin(rad(p1[1])) + Math.sin(rad(p2[1])));
  }
  return Math.abs((s * R_TERRE * R_TERRE) / 2);
}
const fmtDist = (m) => (m < 1000 ? `${fmt.format(Math.round(m))} m` : `${fmt.format(+(m / 1000).toFixed(m < 1e4 ? 2 : 1))} km`);
const fmtArea = (a) => (a < 1e4 ? `${fmt.format(Math.round(a))} m²` : a < 1e6 ? `${fmt.format(+(a / 1e4).toFixed(2))} ha` : `${fmt.format(+(a / 1e6).toFixed(2))} km²`);
// A finished shape stays on the map with its measurement, until its cross is clicked
function measured(mode, pts) {
  if (mode === 'line') {
    let d = 0;
    for (let i = 1; i < pts.length; i++) d += haversine(pts[i - 1], pts[i]);
    return `<b>${fmtDist(d)}</b>`;
  }
  let per = 0;
  for (let i = 0; i < pts.length; i++) per += haversine(pts[i], pts[(i + 1) % pts.length]);
  return `<b>${fmtArea(ringArea(pts))}</b><span>${t('périmètre')} ${fmtDist(per)}</span>`;
}
const measure = {
  active: null, pts: [], hover: null, btn: null, box: null, shapes: [],
  enough(pts = this.pts) { return pts.length >= (this.active === 'line' ? 2 : 3); },
  toggle(mode, btn) {
    const same = this.active === mode;
    this.pause();
    if (same) return;
    this.active = mode; this.btn = btn; btn.classList.add('actif');
    if (!this.box) {
      this.box = document.createElement('div');
      this.box.className = 'pm-mesure';
      this.box.innerHTML = `<div class="pm-mesure-txt" role="status"></div><button type="button" class="pm-mesure-fin">${t('Terminer')}</button>` +
        `<button type="button" class="pm-mesure-x" title="${t('Effacer les mesures et fermer')}" aria-label="${t('Effacer les mesures et fermer')}">×</button>`;
      this.box.querySelector('.pm-mesure-fin').onclick = () => this.finish();
      this.box.querySelector('.pm-mesure-x').onclick = () => this.clear();
      document.getElementById('pm-carte').append(this.box);
    }
    this.box.hidden = false;
    map.doubleClickZoom.disable();
    this.render();
  },
  ensure() {
    if (map.getSource('pm-mesure')) return;
    map.addSource('pm-mesure', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
    add({ id: 'pm-mesure-surface', type: 'fill', source: 'pm-mesure', filter: ['==', ['geometry-type'], 'Polygon'], paint: { 'fill-color': T.accent, 'fill-opacity': 0.14 } });
    add({ id: 'pm-mesure-trait', type: 'line', source: 'pm-mesure', filter: ['all', ['!=', ['geometry-type'], 'Point'], ['!', ['has', 'fini']]], paint: { 'line-color': T.accent, 'line-width': 2.4, 'line-dasharray': [2, 1.2] } });
    add({ id: 'pm-mesure-fini', type: 'line', source: 'pm-mesure', filter: ['all', ['!=', ['geometry-type'], 'Point'], ['has', 'fini']], paint: { 'line-color': T.accent, 'line-width': 2.6 } });
    add({ id: 'pm-mesure-points', type: 'circle', source: 'pm-mesure', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 4.5, 'circle-color': '#fff', 'circle-stroke-color': T.accent, 'circle-stroke-width': 2 } });
  },
  /** Puts the tool away; the finished shapes stay. */
  pause() {
    if (this.btn) this.btn.classList.remove('actif');
    this.active = null; this.pts = []; this.hover = null; this.btn = null;
    if (this.box) this.box.hidden = true;
    map.doubleClickZoom.enable();
    this.render();
  },
  /** Right click, double click, Enter or "Finish": the current shape is kept with its measurement. */
  finish() {
    const px = this.pts.map((p) => map.project(p));   // a double click places the same point twice
    const pts = this.pts.filter((_, i) => !i || Math.hypot(px[i].x - px[i - 1].x, px[i].y - px[i - 1].y) > 5);
    if (this.active && this.enough(pts)) {
      const shape = { mode: this.active, pts };
      const el = document.createElement('div');
      el.className = 'pm-mesure-lab';
      el.innerHTML = `<div>${measured(shape.mode, pts)}</div><button type="button" title="${t('Effacer cette mesure')}" aria-label="${t('Effacer cette mesure')}">×</button>`;
      ['mousedown', 'click', 'dblclick', 'touchstart', 'contextmenu'].forEach((n) => el.addEventListener(n, (e) => e.stopPropagation()));
      el.querySelector('button').onclick = () => { shape.marker.remove(); this.shapes = this.shapes.filter((x) => x !== shape); this.render(); };
      const n = pts.length;
      const at = shape.mode === 'line' ? pts[n - 1] : [pts.reduce((a, p) => a + p[0], 0) / n, pts.reduce((a, p) => a + p[1], 0) / n];
      shape.marker = new maplibregl.Marker({ element: el, ...(shape.mode === 'line' ? { anchor: 'bottom', offset: [0, -10] } : {}) }).setLngLat(at).addTo(map);
      this.shapes.push(shape);
    }
    this.pts = []; this.hover = null;
    this.render();
  },
  /** The cross: shapes and measurements disappear. */
  clear() {
    this.shapes.forEach((x) => x.marker.remove());
    this.shapes = [];
    this.pause();
  },
  render() {
    if (!this.active && !this.shapes.length && !map.getSource('pm-mesure')) return;
    this.ensure();
    const feats = [];
    const draw = (mode, pts, fini) => {
      const properties = fini ? { fini: 1 } : {};
      const geometry = mode === 'area' && pts.length > 2 ? { type: 'Polygon', coordinates: [[...pts, pts[0]]] } : pts.length > 1 ? { type: 'LineString', coordinates: pts } : null;
      if (geometry) feats.push({ type: 'Feature', properties, geometry });
      pts.forEach((p) => feats.push({ type: 'Feature', properties, geometry: { type: 'Point', coordinates: p } }));
    };
    this.shapes.forEach((x) => draw(x.mode, x.pts, true));
    const pts = this.hover ? [...this.pts, this.hover] : this.pts;
    if (this.active) draw(this.active, pts, false);
    map.getSource('pm-mesure').setData({ type: 'FeatureCollection', features: feats });
    if (!this.active) return;
    const help = this.pts.length ? t('Clic droit ou double-clic pour terminer.') : t(this.active === 'line' ? 'Cliquez pour placer les points.' : 'Cliquez les sommets de la surface.');
    this.box.querySelector('.pm-mesure-txt').innerHTML = this.pts.length && this.enough(pts) ? `${measured(this.active, pts)}<span>${help}</span>` : help;
    this.box.querySelector('.pm-mesure-fin').hidden = !this.enough();
  },
};
map.on('click', (e) => {
  if (!measure.active) return;
  measure.pts.push([e.lngLat.lng, e.lngLat.lat]);
  measure.render();
});
map.on('dblclick', (e) => { if (measure.active) { e.preventDefault(); measure.finish(); } });
map.on('contextmenu', (e) => { if (measure.active) { e.originalEvent?.preventDefault(); measure.finish(); } });
map.on('mousemove', (e) => { if (measure.active && measure.pts.length) { measure.hover = [e.lngLat.lng, e.lngLat.lat]; measure.render(); } });
document.addEventListener('keydown', (e) => {
  if (!measure.active || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) return;
  if (e.key === 'Enter' && document.activeElement?.tagName !== 'BUTTON') measure.finish();
  else if (e.key === 'Escape') { if (measure.pts.length) { measure.pts = []; measure.hover = null; measure.render(); } else measure.pause(); }
});

// ---------------------------------------------------------------- sharing, embedding, image, printing
function viewURL() {
  const c = map.getCenter(), z = map.getZoom().toFixed(2), b = Math.round(map.getBearing());
  const u = new URL(location.href);
  u.searchParams.set('vue', `${z}/${c.lat.toFixed(5)}/${c.lng.toFixed(5)}${b ? '/' + b : ''}`);
  return u.toString();
}
function openShare(btn) {
  let pane = document.querySelector('.pm-partage');
  if (pane) { pane.remove(); btn.classList.remove('actif'); return; }
  btn.classList.add('actif');
  pane = document.createElement('div');
  pane.className = `pm-partage pm-flottant-${cote}`;
  const url = viewURL(), clean = url.split('?')[0].split('#')[0];
  const iframe = `<iframe src="${clean}" width="100%" height="560" style="border:0" loading="lazy" allowfullscreen title="${esc(M.title || t('Carte'))}"></iframe>`;
  pane.innerHTML = `<button type="button" class="pm-fermer" aria-label="${t('Fermer')}">×</button>
    <h3>${t('Partager cette vue')}</h3><div class="pm-copie"><input readonly value="${esc(url)}"><button type="button">${t('Copier')}</button></div>
    <h3>${t('Intégrer dans une page')}</h3><div class="pm-copie"><textarea readonly rows="3">${esc(iframe)}</textarea><button type="button">${t('Copier')}</button></div>
    ${navigator.share ? `<button type="button" class="pm-natif">${t('Partager…')}</button>` : ''}`;
  document.getElementById('pm-carte').append(pane);
  pane.querySelector('.pm-fermer').onclick = () => { pane.remove(); btn.classList.remove('actif'); };
  pane.querySelectorAll('.pm-copie button').forEach((b) => b.addEventListener('click', async () => {
    const f = b.previousElementSibling;
    f.select();
    try { await navigator.clipboard.writeText(f.value); } catch { document.execCommand('copy'); }
    b.textContent = t('Copié ✓');
    setTimeout(() => { b.textContent = t('Copier'); }, 1600);
  }));
  pane.querySelector('.pm-natif')?.addEventListener('click', () => navigator.share({ title: M.title || document.title, url: viewURL() }).catch(() => {}));
}
const slugify = (s) => norm(s || 'carte').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'carte';
function exportPNG() {
  map.once('render', () => {
    const src = map.getCanvas(), k = src.width / src.clientWidth;
    const pad = Math.round(14 * k), head = M.title ? Math.round(46 * k) : 0, foot = Math.round(26 * k);
    const c = document.createElement('canvas');
    c.width = src.width; c.height = src.height + head + foot;
    const g = c.getContext('2d');
    const css = getComputedStyle(document.documentElement);
    g.fillStyle = T.panelBg; g.fillRect(0, 0, c.width, c.height);
    g.drawImage(src, 0, head);
    // HTML labels: drawn again on the image
    g.font = `600 ${Math.round(12 * k)}px ${css.getPropertyValue('--font-body')}`;
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
    document.querySelectorAll('.pm-etiquette, .pm-mesure-lab b').forEach((el) => {
      if (el.style.visibility === 'hidden' || !el.isConnected) return;
      const r = el.getBoundingClientRect(), m = src.getBoundingClientRect();
      const x = (r.left + r.width / 2 - m.left) * k, y = (r.top + r.height / 2 - m.top) * k + head;
      if (x < 0 || y < head || x > c.width || y > head + src.height) return;
      g.lineWidth = 3 * k; g.strokeStyle = 'rgba(255,255,255,.9)'; g.strokeText(el.textContent, x, y);
      g.fillStyle = '#1d2321'; g.fillText(el.textContent, x, y);
    });
    g.textAlign = 'left';
    if (head) {
      g.fillStyle = T.text; g.textBaseline = 'middle';
      g.font = `700 ${Math.round(20 * k)}px ${css.getPropertyValue('--font-title')}`;
      g.fillText(M.title, pad, head / 2, c.width - 2 * pad);
    }
    const attrib = [...document.querySelectorAll('.maplibregl-ctrl-attrib-inner')].map((x) => x.textContent).join(' ').trim();
    g.fillStyle = T.muted; g.font = `${Math.round(11 * k)}px ${css.getPropertyValue('--font-body')}`;
    g.fillText(`${attrib} · ${cfg.generator}`.slice(0, 220), pad, head + src.height + foot / 2, c.width - 2 * pad);
    c.toBlob((blob) => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${slugify(M.title)}.png`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    }, 'image/png');
  });
  map.triggerRepaint();
}
function printMap() {
  // The map image is frozen while printing (the WebGL canvas does not print everywhere)
  map.once('render', () => {
    const img = document.createElement('img');
    img.id = 'pm-impression';
    img.src = map.getCanvas().toDataURL('image/png');
    document.getElementById('pm-carte').append(img);
    const done = () => { img.remove(); window.removeEventListener('afterprint', done); };
    window.addEventListener('afterprint', done);
    setTimeout(() => window.print(), 60);
  });
  map.triggerRepaint();
}

// ---------------------------------------------------------------- attribute table (with filter and zoom)
let DATAS = null;   // loaded data, by layer index
function openTable() {
  let pane = document.querySelector('.pm-table');
  if (pane) { pane.remove(); return; }
  const rows = cfg.layers.map((c, i) => [c, i]).filter(([c]) => c.popup.fields.length && DATAS?.[cfg.layers.indexOf(c)]);
  if (!rows.length) return;
  pane = document.createElement('div');
  pane.className = 'pm-table';
  pane.innerHTML = `<div class="pm-table-tete"><select aria-label="${t('Couche')}">${rows.map(([c, i]) => `<option value="${i}">${esc(c.name)}</option>`).join('')}</select>
    <input type="search" placeholder="${t('Filtrer les lignes…')}" aria-label="${t('Filtrer les lignes')}">
    <label class="pm-table-vue"><input type="checkbox"> ${t('Seulement la vue')}</label>
    <span class="pm-table-n"></span><button type="button" class="pm-table-csv">CSV</button>
    <button type="button" class="pm-fermer" aria-label="${t('Fermer')}">×</button></div><div class="pm-table-corps"></div>`;
  document.getElementById('pm-carte').append(pane);
  const sel = pane.querySelector('select'), q = pane.querySelector('input[type=search]'), vue = pane.querySelector('.pm-table-vue input');
  const body = pane.querySelector('.pm-table-corps'), count = pane.querySelector('.pm-table-n');
  let sortKey = null, sortDir = 1, shown = [];
  const draw = () => {
    const c = cfg.layers[+sel.value], data = DATAS[+sel.value];
    const fields = c.popup.fields;
    const needle = norm(q.value.trim());
    const bb = map.getBounds();
    shown = data.features.filter((f) => {
      if (!passes(c, f.properties)) return false;
      if (needle && !fields.some((x) => f.properties[x.name] != null && norm(f.properties[x.name]).includes(needle))) return false;
      if (vue.checked) { const b = bbox(f.geometry); if (!b || b[2] < bb.getWest() || b[0] > bb.getEast() || b[3] < bb.getSouth() || b[1] > bb.getNorth()) return false; }
      return true;
    });
    if (sortKey) shown.sort((a, b) => { const x = a.properties[sortKey], y = b.properties[sortKey]; return (x == null) - (y == null) || (typeof x === 'string' && typeof y === 'string' ? x.localeCompare(y, LANG, { numeric: true }) : x > y ? 1 : x < y ? -1 : 0) * sortDir; });
    count.textContent = `${fmt.format(shown.length)} / ${fmt.format(data.features.length)}`;
    const head = fields.map((x) => `<th data-k="${esc(x.name)}" class="${sortKey === x.name ? (sortDir > 0 ? 'asc' : 'desc') : ''}">${esc(x.label)}</th>`).join('');
    const lines = shown.slice(0, 500).map((f, i) => `<tr data-i="${i}">${fields.map((x) => {
      const v = f.properties[x.name];
      return `<td>${v == null || v === '' ? '–' : esc(typeof v === 'number' && !x.code ? fmt.format(v) : v)}</td>`;
    }).join('')}</tr>`).join('');
    body.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${lines}</tbody></table>` +
      (shown.length > 500 ? `<p class="pm-table-plus">${t('500 premières lignes affichées : filtrez pour affiner.')}</p>` : '');
  };
  body.addEventListener('click', (e) => {
    const th = e.target.closest('th');
    if (th) { sortDir = sortKey === th.dataset.k ? -sortDir : 1; sortKey = th.dataset.k; draw(); return; }
    const tr = e.target.closest('tr[data-i]');
    if (!tr) return;
    const f = shown[+tr.dataset.i], c = cfg.layers[+sel.value];
    body.querySelectorAll('tr.sel').forEach((x) => x.classList.remove('sel'));
    tr.classList.add('sel');
    zoomTo(c, f);
  });
  sel.onchange = () => { sortKey = null; draw(); };
  q.oninput = draw;
  vue.onchange = draw;
  map.on('moveend', () => { if (vue.checked && pane.isConnected) draw(); });
  const again = () => { if (pane.isConnected) draw(); else window.removeEventListener('pm-filtre', again); };
  window.addEventListener('pm-filtre', again);
  pane.querySelector('.pm-fermer').onclick = () => pane.remove();
  pane.querySelector('.pm-table-csv').onclick = () => {
    const c = cfg.layers[+sel.value], fields = c.popup.fields;
    const cell = (v) => (v == null ? '' : /[";\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
    const csv = [fields.map((x) => cell(x.label)).join(';'), ...shown.map((f) => fields.map((x) => cell(f.properties[x.name])).join(';'))].join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }));
    a.download = `${slugify(c.name)}.csv`;
    a.click();
  };
  draw();
}
function zoomTo(c, f) {
  turnOn(c.id);
  syncGroups();
  buildLegend();
  const b = bbox(f.geometry);
  if (!b) return;
  const center = f.properties._lab || [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
  if (b[0] === b[2] && b[1] === b[3]) map.flyTo({ center, zoom: Math.max(map.getZoom(), 17), padding: padding() });
  else map.fitBounds(b, { padding: padding(), maxZoom: 18 });
  map.once('moveend', () => openPopup(c, f.properties, center));
}
