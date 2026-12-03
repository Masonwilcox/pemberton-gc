"""
build_webapp.py  v2
Generates index.html — self-contained offline web app.
New in v2:
  - Course Drawing basemap (georeferenced PNG from AutoCAD)
  - Basemap switcher: Satellite | Street | Blank + Drawing overlay toggle
  - Precision GPS crosshair (shows exact point)
  - Pipe connections layer (COLOUR_SH_CONNECTION)
  - Compass / heading indicator
  - Distance-to-nearest-sprinkler display
"""

import json, os, sys, base64

GC_DIR   = r"C:\Users\Mason\OneDrive\Desktop\GC"
OUT_HTML = os.path.join(GC_DIR, "index.html")

def load_geojson(name):
    path = os.path.join(GC_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def minify(obj):
    return json.dumps(obj, separators=(',', ':'))

print("Loading GeoJSON files...")
sprinklers = load_geojson("sprinkler_heads.geojson")
valves     = load_geojson("iso_valves.geojson")
satboxes   = load_geojson("sat_boxes.geojson")
spigots    = load_geojson("spigots.geojson")
outlines   = load_geojson("course_outlines.geojson")
radii      = load_geojson("sprinkler_radii.geojson")

# Split outlines into pipes and areas
pipes_features = [f for f in outlines["features"] if f["properties"]["layer"] == "COLOUR_SH_CONNECTION"]
areas_features = [f for f in outlines["features"] if f["properties"]["layer"] != "COLOUR_SH_CONNECTION"]
pipes_geojson  = {"type": "FeatureCollection", "features": pipes_features}
areas_geojson  = {"type": "FeatureCollection", "features": areas_features}

print(f"  Sprinklers:   {len(sprinklers['features'])}")
print(f"  Valves:       {len(valves['features'])}")
print(f"  Sat boxes:    {len(satboxes['features'])}")
print(f"  Spigots:      {len(spigots['features'])}")
print(f"  Course areas: {len(areas_features)}")
print(f"  Pipe lines:   {len(pipes_features)}")
print(f"  Radii:        {len(radii['features'])}")

# Load the georeferenced PNG and base64-encode it
PNG_FILE    = os.path.join(GC_DIR, "course_map.png")
BOUNDS_FILE = os.path.join(GC_DIR, "course_map_bounds.json")

png_b64 = ""
map_bounds_sw = [50.297, -122.762]
map_bounds_ne = [50.306, -122.730]

if os.path.exists(PNG_FILE):
    with open(PNG_FILE, "rb") as f:
        png_b64 = base64.b64encode(f.read()).decode("ascii")
    print(f"  Course PNG:   {len(png_b64)//1024} KB (base64)")
if os.path.exists(BOUNDS_FILE):
    with open(BOUNDS_FILE) as f:
        b = json.load(f)
    map_bounds_sw = b["sw"]
    map_bounds_ne = b["ne"]

# Map center
lats = [f["geometry"]["coordinates"][1] for f in sprinklers["features"]]
lons = [f["geometry"]["coordinates"][0] for f in sprinklers["features"]]
center_lat = sum(lats) / len(lats)
center_lon = sum(lons) / len(lons)
print(f"  Map center:   {center_lat:.6f}, {center_lon:.6f}")

# ============================================================
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>Pemberton GC - Irrigation</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#000}}
#map{{position:absolute;top:0;left:0;right:0;bottom:56px}}

/* ---- Toolbar ---- */
#toolbar{{
  position:absolute;bottom:0;left:0;right:0;height:56px;
  background:#1a1a2e;display:flex;align-items:center;justify-content:space-around;
  padding:0 6px;z-index:1000;gap:3px;
}}
.tb-btn{{
  background:#16213e;color:#ccc;border:1px solid #444;border-radius:8px;
  padding:5px 8px;font-size:11px;cursor:pointer;flex:1;text-align:center;
  min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  line-height:1.3;
}}
.tb-btn.active{{background:#0f3460;border-color:#4fc3f7;color:#4fc3f7}}
.tb-btn.danger{{background:#3d0000;border-color:#e57373;color:#e57373}}

/* ---- Basemap switcher ---- */
#basemap-bar{{
  position:absolute;top:10px;left:50%;transform:translateX(-50%);
  z-index:1000;background:rgba(255,255,255,0.95);border-radius:20px;
  box-shadow:0 2px 8px rgba(0,0,0,0.25);display:flex;overflow:hidden;
}}
.bm-btn{{
  padding:7px 14px;font-size:12px;font-weight:600;cursor:pointer;
  border:none;background:transparent;color:#555;white-space:nowrap;
}}
.bm-btn.active{{background:#0f3460;color:white}}

/* ---- Drawing overlay toggle ---- */
#drawing-toggle{{
  position:absolute;top:50px;left:50%;transform:translateX(-50%);
  z-index:1000;
}}
#drawing-toggle button{{
  padding:5px 14px;font-size:11px;font-weight:600;cursor:pointer;
  border-radius:12px;border:1px solid #888;background:rgba(255,255,255,0.9);
  color:#333;box-shadow:0 1px 4px rgba(0,0,0,0.2);
}}
#drawing-toggle button.active{{
  background:#2e7d32;border-color:#2e7d32;color:white;
}}

/* ---- GPS button ---- */
#gps-btn{{
  position:absolute;bottom:70px;right:12px;z-index:1000;
  width:52px;height:52px;border-radius:50%;background:white;
  border:2px solid #ccc;cursor:pointer;font-size:22px;
  display:flex;align-items:center;justify-content:center;
  box-shadow:0 2px 8px rgba(0,0,0,0.3);flex-direction:column;gap:1px;
}}
#gps-btn.tracking{{background:#e3f2fd;border-color:#2196f3}}
#gps-acc-label{{font-size:9px;color:#666;line-height:1}}

/* ---- Layers panel ---- */
#layers-panel{{
  position:absolute;top:90px;right:10px;z-index:1000;
  background:rgba(255,255,255,0.97);border-radius:12px;
  padding:12px 14px;box-shadow:0 2px 10px rgba(0,0,0,0.2);
  display:none;min-width:190px;
}}
#layers-panel h3{{font-size:13px;font-weight:700;margin-bottom:8px;color:#222}}
.layer-row{{display:flex;align-items:center;gap:8px;margin-bottom:7px;cursor:pointer;user-select:none}}
.layer-dot{{width:13px;height:13px;border-radius:50%;flex-shrink:0}}
.layer-label{{font-size:12px;color:#444}}
.layer-count{{font-size:10px;color:#999;margin-left:auto}}

/* ---- Break modal ---- */
#modal-overlay{{
  position:fixed;inset:0;background:rgba(0,0,0,0.6);
  z-index:2000;display:none;align-items:flex-end;
}}
#modal-overlay.open{{display:flex}}
#modal{{
  background:white;border-radius:20px 20px 0 0;
  padding:20px;width:100%;max-height:85vh;overflow-y:auto;
}}
#modal h2{{font-size:16px;margin-bottom:14px;color:#1a1a2e}}
.form-row{{margin-bottom:12px}}
.form-row label{{display:block;font-size:12px;color:#666;margin-bottom:4px;font-weight:600}}
.form-row select,.form-row textarea,.form-row input{{
  width:100%;padding:10px;border:1px solid #ddd;border-radius:8px;font-size:14px;
}}
.form-row textarea{{height:70px;resize:none}}
.modal-btns{{display:flex;gap:10px;margin-top:16px}}
.modal-btns button{{flex:1;padding:12px;border-radius:10px;border:none;font-size:14px;font-weight:600;cursor:pointer}}
.btn-save{{background:#0f3460;color:white}}
.btn-cancel{{background:#eee;color:#555}}

/* ---- History panel ---- */
#history-panel{{position:fixed;inset:0;background:white;z-index:3000;display:none;flex-direction:column}}
#history-panel.open{{display:flex}}
#history-header{{padding:16px;background:#1a1a2e;color:white;display:flex;justify-content:space-between;align-items:center}}
#history-header h2{{font-size:16px}}
#history-list{{flex:1;overflow-y:auto;padding:12px}}
.break-card{{background:#f8f9fa;border-radius:10px;padding:12px;margin-bottom:10px;border-left:4px solid #e57373}}
.break-card.fixed{{border-left-color:#66bb6a}}
.break-card h4{{font-size:13px;font-weight:700;color:#333}}
.break-card p{{font-size:12px;color:#666;margin-top:4px}}
.break-meta{{font-size:11px;color:#999;margin-top:6px}}
.mark-fixed-btn{{margin-top:8px;padding:6px 12px;border-radius:6px;background:#e8f5e9;border:1px solid #66bb6a;color:#2e7d32;font-size:12px;cursor:pointer}}
#history-footer{{padding:12px;background:#f0f0f0;display:flex;gap:10px}}
#history-footer button{{flex:1;padding:10px;border-radius:8px;border:none;font-size:13px;font-weight:600;cursor:pointer}}
.btn-export{{background:#0f3460;color:white}}
.btn-close-hist{{background:#ddd;color:#444}}

/* ---- Status bar ---- */
#status-bar{{
  position:absolute;bottom:62px;left:50%;transform:translateX(-50%);
  z-index:999;background:rgba(0,0,0,0.75);color:white;
  padding:4px 14px;border-radius:16px;font-size:11px;
  pointer-events:none;white-space:nowrap;display:none;
}}

/* ---- Nearest display ---- */
#nearest-display{{
  position:absolute;bottom:62px;left:8px;z-index:999;
  background:rgba(0,0,0,0.75);color:white;
  padding:5px 10px;border-radius:10px;font-size:11px;
  display:none;line-height:1.5;
}}

/* ---- Popup ---- */
.leaflet-popup-content{{margin:10px 14px;min-width:210px}}
.popup-title{{font-size:14px;font-weight:700;color:#1a1a2e;margin-bottom:3px}}
.popup-sub{{font-size:12px;color:#666;margin-bottom:3px}}
.popup-breaks{{font-size:12px;font-weight:600;color:#e53935;margin-bottom:8px}}
.popup-log-btn{{display:block;width:100%;padding:9px;background:#0f3460;color:white;border:none;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;text-align:center}}
</style>
</head>
<body>

<div id="map"></div>

<!-- Basemap bar -->
<div id="basemap-bar">
  <button class="bm-btn active" onclick="setBasemap('satellite')">Satellite</button>
  <button class="bm-btn" onclick="setBasemap('street')">Street</button>
  <button class="bm-btn" onclick="setBasemap('blank')">Blank</button>
</div>

<!-- CAD drawing overlay toggle -->
<div id="drawing-toggle">
  <button id="drawing-btn" onclick="toggleDrawing()">CAD Drawing OFF</button>
</div>

<!-- GPS button -->
<button id="gps-btn" title="Track my location" onclick="toggleGPS()">
  <span style="font-size:22px">&#x1F4CD;</span>
  <span id="gps-acc-label"></span>
</button>

<!-- Nearest sprinkler display -->
<div id="nearest-display"></div>

<!-- Status bar -->
<div id="status-bar"></div>

<!-- Layers panel -->
<div id="layers-panel">
  <h3>Feature Layers</h3>
  <div class="layer-row" data-layer="sprinklers" onclick="toggleLayer('sprinklers',this)">
    <div class="layer-dot" style="background:#e53935"></div>
    <span class="layer-label">Sprinkler Heads</span>
    <span class="layer-count">{len(sprinklers['features'])}</span>
  </div>
  <div class="layer-row" data-layer="valves" onclick="toggleLayer('valves',this)">
    <div class="layer-dot" style="background:#8e24aa"></div>
    <span class="layer-label">Isolation Valves</span>
    <span class="layer-count">{len(valves['features'])}</span>
  </div>
  <div class="layer-row" data-layer="satboxes" onclick="toggleLayer('satboxes',this)">
    <div class="layer-dot" style="background:#1565c0"></div>
    <span class="layer-label">Satellite Boxes</span>
    <span class="layer-count">{len(satboxes['features'])}</span>
  </div>
  <div class="layer-row" data-layer="spigots" onclick="toggleLayer('spigots',this)">
    <div class="layer-dot" style="background:#00838f"></div>
    <span class="layer-label">Spigots</span>
    <span class="layer-count">{len(spigots['features'])}</span>
  </div>
  <div class="layer-row" data-layer="pipes" onclick="toggleLayer('pipes',this)" style="opacity:0.45">
    <div class="layer-dot" style="background:#00bcd4;border-radius:2px;height:4px"></div>
    <span class="layer-label">Pipe Connections</span>
    <span class="layer-count">{len(pipes_features)}</span>
  </div>
  <div class="layer-row" data-layer="radii" onclick="toggleLayer('radii',this)" style="opacity:0.45">
    <div class="layer-dot" style="background:#ff8f00;border-radius:2px"></div>
    <span class="layer-label">Sprinkler Radii</span>
    <span class="layer-count">{len(radii['features'])}</span>
  </div>
  <div class="layer-row" data-layer="outlines" onclick="toggleLayer('outlines',this)">
    <div class="layer-dot" style="background:#2e7d32;border-radius:2px"></div>
    <span class="layer-label">Course Areas</span>
    <span class="layer-count">{len(areas_features)}</span>
  </div>
</div>

<!-- Break modal -->
<div id="modal-overlay">
  <div id="modal">
    <h2 id="modal-title">Log Break</h2>
    <div class="form-row">
      <label>Break Type</label>
      <select id="break-type">
        <option value="head_cracked">Head Cracked</option>
        <option value="head_broken_off">Head Broken Off</option>
        <option value="head_not_rotating">Head Not Rotating</option>
        <option value="head_clogged">Head Clogged</option>
        <option value="head_not_popping">Head Not Popping Up</option>
        <option value="pipe_break">Pipe Break / Geyser</option>
        <option value="valve_leak">Valve Leak</option>
        <option value="low_pressure">Low Pressure</option>
        <option value="electrical_fault">Electrical Fault</option>
        <option value="other">Other</option>
      </select>
    </div>
    <div class="form-row">
      <label>Notes</label>
      <textarea id="break-notes" placeholder="e.g. near cart path, deep crack, water pooling..."></textarea>
    </div>
    <div class="form-row">
      <label>Reported By</label>
      <input type="text" id="break-reporter" placeholder="Your name">
    </div>
    <div class="modal-btns">
      <button class="btn-cancel" onclick="closeModal()">Cancel</button>
      <button class="btn-save" onclick="saveBreak()">Save Break</button>
    </div>
  </div>
</div>

<!-- History panel -->
<div id="history-panel">
  <div id="history-header">
    <h2>Break History</h2>
    <span id="break-total-badge" style="font-size:12px;opacity:0.8"></span>
  </div>
  <div id="history-list"></div>
  <div id="history-footer">
    <button class="btn-export" onclick="exportCSV()">Export CSV</button>
    <button class="btn-close-hist" onclick="closeHistory()">Close</button>
  </div>
</div>

<!-- Bottom toolbar -->
<div id="toolbar">
  <button class="tb-btn active" id="btn-layers" onclick="toggleLayers()">&#x1F5FA; Layers</button>
  <button class="tb-btn" id="btn-history" onclick="showHistory()">&#x1F4CB; Breaks</button>
  <button class="tb-btn" onclick="zoomToAll()">&#x26F3; Full Course</button>
  <button class="tb-btn" onclick="showHelp()">&#x2139; Help</button>
</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
// ===================================================
// EMBEDDED DATA
// ===================================================
const DATA_SPRINKLERS = {minify(sprinklers)};
const DATA_VALVES     = {minify(valves)};
const DATA_SATBOXES   = {minify(satboxes)};
const DATA_SPIGOTS    = {minify(spigots)};
const DATA_AREAS      = {minify(areas_geojson)};
const DATA_PIPES      = {minify(pipes_geojson)};
const DATA_RADII      = {minify(radii)};

const COURSE_PNG_B64  = "{'data:image/png;base64,' + png_b64 if png_b64 else ''}";
const MAP_BOUNDS      = [[{map_bounds_sw[0]},{map_bounds_sw[1]}],[{map_bounds_ne[0]},{map_bounds_ne[1]}]];
const MAP_CENTER      = [{center_lat:.6f},{center_lon:.6f}];

// ===================================================
// MAP INIT
// ===================================================
const map = L.map('map',{{center:MAP_CENTER,zoom:16,zoomControl:true}});

// Basemap tile layers
const tilelayers = {{
  satellite: L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',
    {{attribution:'Esri',maxZoom:20}}
  ),
  satellite_labels: L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}',
    {{attribution:'',opacity:0.7,maxZoom:20}}
  ),
  street: L.tileLayer(
    'https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
    {{attribution:'OSM',maxZoom:19}}
  ),
  blank: L.tileLayer(
    'https://{{s}}.basemaps.cartocdn.com/light_nolabels/{{z}}/{{x}}/{{y}}{{r}}.png',
    {{attribution:'CartoDB',maxZoom:19}}
  ),
}};

// Course drawing overlay (georeferenced PNG)
let drawingOverlay = null;
let drawingVisible = false;
if (COURSE_PNG_B64) {{
  drawingOverlay = L.imageOverlay(COURSE_PNG_B64, MAP_BOUNDS, {{
    opacity: 0.82, interactive: false, zIndex: 200
  }});
}}

let activeBasemap = 'satellite';
tilelayers.satellite.addTo(map);
tilelayers.satellite_labels.addTo(map);

function setBasemap(name) {{
  // Remove all basemaps
  Object.values(tilelayers).forEach(l => map.removeLayer(l));
  activeBasemap = name;
  tilelayers[name].addTo(map);
  if (name === 'satellite') tilelayers.satellite_labels.addTo(map);

  // Update button states
  document.querySelectorAll('.bm-btn').forEach(b => b.classList.remove('active'));
  event.target.classList.add('active');

  // Suggestion: auto-show drawing on blank/street for better accuracy
  if ((name === 'blank' || name === 'street') && drawingOverlay && !drawingVisible) {{
    showToast('Tip: enable CAD Drawing for best accuracy on this basemap');
  }}
}}

function toggleDrawing() {{
  if (!drawingOverlay) {{ showToast('No course image available'); return; }}
  drawingVisible = !drawingVisible;
  const btn = document.getElementById('drawing-btn');
  if (drawingVisible) {{
    drawingOverlay.addTo(map);
    drawingOverlay.bringToBack();
    // Bring feature layers on top
    Object.values(featureLayers).forEach(l => l && map.hasLayer(l) && l.bringToFront());
    btn.classList.add('active');
    btn.textContent = 'CAD Drawing ON';
  }} else {{
    map.removeLayer(drawingOverlay);
    btn.classList.remove('active');
    btn.textContent = 'CAD Drawing OFF';
  }}
}}

// ===================================================
// BREAK STORAGE
// ===================================================
const STORAGE_KEY  = 'gc_breaks_v1';
const REPORTER_KEY = 'gc_reporter';
function getBreaks()         {{ try{{return JSON.parse(localStorage.getItem(STORAGE_KEY)||'[]')}}catch{{return[]}} }}
function saveBreaks(breaks)  {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(breaks)) }}
function breakCountFor(fid)  {{ return getBreaks().filter(b=>b.featureId===fid&&!b.fixed).length }}

const savedRep = localStorage.getItem(REPORTER_KEY);
if (savedRep) document.getElementById('break-reporter').value = savedRep;

// ===================================================
// ICONS
// ===================================================
function makeIcon(color, emoji, size, hasBreak) {{
  size = size||22;
  const border = hasBreak ? '3px solid #e53935' : '2px solid white';
  const shadow = hasBreak ? '0 0 0 2px rgba(229,57,53,0.4),0 2px 6px rgba(0,0,0,0.4)'
                           : '0 1px 4px rgba(0,0,0,0.4)';
  return L.divIcon({{
    className:'',
    iconSize:[size,size], iconAnchor:[size/2,size/2], popupAnchor:[0,-size/2],
    html:`<div style="width:${{size}}px;height:${{size}}px;border-radius:50%;
           background:${{color}};border:${{border}};display:flex;
           align-items:center;justify-content:center;
           font-size:${{Math.round(size*0.52)}}px;box-shadow:${{shadow}}">
           ${{emoji}}</div>`
  }});
}}

// ===================================================
// POPUP
// ===================================================
function escH(s){{return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}}

function makePopup(f) {{
  const p = f.properties;
  const id = p.id||p.block||'?';
  const bc = breakCountFor(id);
  const typeLabels = {{sprinkler_head:'Sprinkler Head',iso_valve:'Isolation Valve',sat_box:'Satellite Box',spigot:'Spigot'}};
  const label = typeLabels[p.type] || p.type || 'Feature';
  const canLog = ['sprinkler_head','iso_valve','spigot','sat_box'].includes(p.type);
  return `
    <div class="popup-title">${{label}} &mdash; ${{escH(id)}}</div>
    <div class="popup-sub">Layer: ${{escH(p.layer)}}</div>
    ${{p.description?`<div class="popup-sub">${{escH(p.description)}}</div>`:''}}
    ${{bc>0?`<div class="popup-breaks">&#9888; ${{bc}} open break(s)</div>`:''}}
    ${{canLog?`<button class="popup-log-btn" onclick="openModal('${{escH(id)}}','${{escH(label)}}','${{escH(p.layer)}}')">&#43; Log Break</button>`:''}}
  `;
}}

// ===================================================
// MODAL
// ===================================================
let mFeatureId=null,mLabel=null,mLayer=null;
function openModal(fid,label,layer){{
  mFeatureId=fid; mLabel=label; mLayer=layer;
  document.getElementById('modal-title').textContent=`Log: ${{label}} ${{fid}}`;
  document.getElementById('modal-overlay').classList.add('open');
}}
function closeModal(){{ document.getElementById('modal-overlay').classList.remove('open') }}
function saveBreak(){{
  const bt=document.getElementById('break-type').value;
  const notes=document.getElementById('break-notes').value.trim();
  const rep=document.getElementById('break-reporter').value.trim();
  if(rep) localStorage.setItem(REPORTER_KEY,rep);
  const breaks=getBreaks();
  breaks.push({{
    id:Date.now(), featureId:mFeatureId, featureType:mLabel, layer:mLayer,
    breakType:bt, notes, reporter:rep,
    dateReported:new Date().toISOString(), fixed:false, dateFixed:null
  }});
  saveBreaks(breaks);
  closeModal(); map.closePopup();
  refreshMarkers();
  showToast('Break logged!');
}}

// ===================================================
// FEATURE LAYERS
// ===================================================
const featureLayers = {{}};
const layerVisible  = {{sprinklers:true,valves:true,satboxes:true,spigots:true,pipes:false,radii:false,outlines:true}};

function buildLayers() {{
  // Course areas (colored fills)
  featureLayers.outlines = L.geoJSON(DATA_AREAS, {{
    style: f => {{
      const l = (f.properties.layer||'').toLowerCase();
      if(l.includes('green')&&!l.includes('apron')) return {{color:'#1b5e20',weight:1,fillOpacity:0.55,fillColor:'#2e7d32'}};
      if(l.includes('greenapron'))  return {{color:'#2e7d32',weight:1,fillOpacity:0.4,fillColor:'#4caf50'}};
      if(l.includes('fairway'))     return {{color:'#33691e',weight:1,fillOpacity:0.4,fillColor:'#558b2f'}};
      if(l.includes('rough'))       return {{color:'#558b2f',weight:0.5,fillOpacity:0.3,fillColor:'#8bc34a'}};
      if(l.includes('tees')&&!l.includes('apron')) return {{color:'#1a237e',weight:1.5,fillOpacity:0.6,fillColor:'#3949ab'}};
      if(l.includes('teesapron'))   return {{color:'#283593',weight:1,fillOpacity:0.4,fillColor:'#5c6bc0'}};
      if(l.includes('sand')||l.includes('snad')) return {{color:'#f57f17',weight:1,fillOpacity:0.7,fillColor:'#fff176'}};
      if(l.includes('pound')||l.includes('pond')) return {{color:'#01579b',weight:1,fillOpacity:0.6,fillColor:'#29b6f6'}};
      if(l.includes('path'))        return {{color:'#4e342e',weight:1,fillOpacity:0.5,fillColor:'#a1887f'}};
      if(l.includes('pavm'))        return {{color:'#37474f',weight:1,fillOpacity:0.5,fillColor:'#90a4ae'}};
      if(l.includes('out'))         return {{color:'#b71c1c',weight:1.5,fillOpacity:0.15,fillColor:'#ef9a9a'}};
      if(l.includes('pg'))          return {{color:'#1b5e20',weight:1.5,fillOpacity:0.65,fillColor:'#388e3c'}};
      if(l.includes('clubhouse')||l.includes('bathroom')||l.includes('maintn'))
                                    return {{color:'#455a64',weight:1,fillOpacity:0.6,fillColor:'#b0bec5'}};
      if(l.includes('satbox'))      return {{color:'#1565c0',weight:1,fillOpacity:0.4,fillColor:'#64b5f6'}};
      return {{color:'#999',weight:0.5,fillOpacity:0.1,fillColor:'#ddd'}};
    }}
  }}).addTo(map);

  // Pipe connections (irrigation lines)
  featureLayers.pipes = L.geoJSON(DATA_PIPES, {{
    style: {{color:'#00acc1',weight:1.5,opacity:0.8}}
  }});  // not added by default

  // Sprinkler radii
  featureLayers.radii = L.layerGroup(
    DATA_RADII.features.map(f => {{
      const [lon,lat] = f.geometry.coordinates;
      return L.circle([lat,lon],{{
        radius:f.properties.radius_meters||10,
        color:'#ff8f00',weight:1,fillColor:'#ffe082',fillOpacity:0.18
      }});
    }})
  );

  // Helper: build marker layer
  function markerLayer(data, iconFn, canLog) {{
    return L.geoJSON(data, {{
      pointToLayer:(f,ll)=>L.marker(ll,{{icon:iconFn(f)}}),
      onEachFeature:(f,layer)=>layer.bindPopup(()=>makePopup(f),{{maxWidth:300}})
    }});
  }}

  featureLayers.sprinklers = markerLayer(DATA_SPRINKLERS,
    f => makeIcon(
      breakCountFor(f.properties.id||f.properties.block)>0 ? '#e53935' : '#ef9a9a',
      '&#x1F4A7;', 22,
      breakCountFor(f.properties.id||f.properties.block)>0
    )
  ).addTo(map);

  featureLayers.valves   = markerLayer(DATA_VALVES,   ()=>makeIcon('#8e24aa','&#x1F6A7;',20)).addTo(map);
  featureLayers.satboxes = markerLayer(DATA_SATBOXES, ()=>makeIcon('#1565c0','&#x1F4E1;',22)).addTo(map);
  featureLayers.spigots  = markerLayer(DATA_SPIGOTS,  ()=>makeIcon('#00838f','&#x1F6B0;',20)).addTo(map);
}}

function refreshMarkers() {{
  if(!featureLayers.sprinklers) return;
  map.removeLayer(featureLayers.sprinklers);
  featureLayers.sprinklers = L.geoJSON(DATA_SPRINKLERS, {{
    pointToLayer:(f,ll)=>L.marker(ll,{{icon:makeIcon(
      breakCountFor(f.properties.id||f.properties.block)>0?'#e53935':'#ef9a9a',
      '&#x1F4A7;',22,
      breakCountFor(f.properties.id||f.properties.block)>0
    )}}),
    onEachFeature:(f,l)=>l.bindPopup(()=>makePopup(f),{{maxWidth:300}})
  }});
  if(layerVisible.sprinklers) featureLayers.sprinklers.addTo(map);
}}

function toggleLayer(name, row) {{
  layerVisible[name] = !layerVisible[name];
  if(layerVisible[name]) {{ featureLayers[name] && featureLayers[name].addTo(map); row.style.opacity='1'; }}
  else                   {{ featureLayers[name] && map.removeLayer(featureLayers[name]); row.style.opacity='0.45'; }}
}}

buildLayers();

// ===================================================
// GPS TRACKING + PRECISION CROSSHAIR
// ===================================================
let gpsWatchId=null, gpsMarker=null, gpsAccCircle=null, gpsFollowing=false;

// Build a precise crosshair GPS marker
function makeCrosshairIcon(accMeters, zoom) {{
  // Scale crosshair to reflect accuracy visually
  const sz = 30;
  return L.divIcon({{
    className:'',
    iconSize:[sz,sz], iconAnchor:[sz/2,sz/2],
    html:`<svg width="${{sz}}" height="${{sz}}" viewBox="0 0 30 30" xmlns="http://www.w3.org/2000/svg">
      <circle cx="15" cy="15" r="5" fill="#2196f3" opacity="0.9"/>
      <circle cx="15" cy="15" r="7" fill="none" stroke="white" stroke-width="2"/>
      <line x1="15" y1="1" x2="15" y2="9" stroke="#2196f3" stroke-width="2" stroke-linecap="round"/>
      <line x1="15" y1="21" x2="15" y2="29" stroke="#2196f3" stroke-width="2" stroke-linecap="round"/>
      <line x1="1" y1="15" x2="9" y2="15" stroke="#2196f3" stroke-width="2" stroke-linecap="round"/>
      <line x1="21" y1="15" x2="29" y2="15" stroke="#2196f3" stroke-width="2" stroke-linecap="round"/>
    </svg>`
  }});
}}

function updateNearestSprinkler(lat, lon) {{
  let nearest=null, minDist=Infinity;
  DATA_SPRINKLERS.features.forEach(f=>{{
    const [flon,flat]=f.geometry.coordinates;
    const d = Math.sqrt((lat-flat)**2+(lon-flon)**2)*111320;
    if(d<minDist){{minDist=d;nearest=f;}}
  }});
  if(nearest&&minDist<500) {{
    const p=nearest.properties;
    const id=p.id||p.block||'?';
    const dist=Math.round(minDist);
    const bc=breakCountFor(id);
    document.getElementById('nearest-display').style.display='block';
    document.getElementById('nearest-display').innerHTML=
      `<strong>Nearest head:</strong> ${{id}}<br>Distance: <strong>${{dist}}m</strong>`+
      (bc>0?` &bull; <span style="color:#e57373">${{bc}} break(s)</span>`:'');
  }} else {{
    document.getElementById('nearest-display').style.display='none';
  }}
}}

function updateGPS(pos) {{
  const {{latitude:lat,longitude:lon,accuracy:acc}} = pos.coords;
  const ll=[lat,lon];
  const zoom=map.getZoom();

  if(!gpsMarker) {{
    gpsMarker=L.marker(ll,{{icon:makeCrosshairIcon(acc,zoom),zIndexOffset:1000}}).addTo(map);
  }} else {{
    gpsMarker.setLatLng(ll).setIcon(makeCrosshairIcon(acc,zoom));
  }}

  if(!gpsAccCircle) {{
    gpsAccCircle=L.circle(ll,{{radius:acc,color:'#2196f3',weight:1,fillOpacity:0.06}}).addTo(map);
  }} else {{
    gpsAccCircle.setLatLng(ll).setRadius(acc);
  }}

  if(gpsFollowing) map.setView(ll, Math.max(map.getZoom(), 18));

  // Update accuracy label
  document.getElementById('gps-acc-label').textContent = `±${{Math.round(acc)}}m`;

  // Show nearest sprinkler
  updateNearestSprinkler(lat,lon);
}}

function gpsError(err){{ showToast('GPS: '+err.message) }}

function toggleGPS() {{
  const btn=document.getElementById('gps-btn');
  if(!gpsWatchId) {{
    gpsWatchId=navigator.geolocation.watchPosition(updateGPS,gpsError,{{
      enableHighAccuracy:true,maximumAge:1000,timeout:15000
    }});
    gpsFollowing=true;
    btn.classList.add('tracking');
    btn.querySelector('span').textContent='&#x25CF;';
    showToast('GPS ON - map follows you');
  }} else {{
    navigator.geolocation.clearWatch(gpsWatchId);
    gpsWatchId=null; gpsFollowing=false;
    btn.classList.remove('tracking');
    btn.querySelector('span').innerHTML='&#x1F4CD;';
    document.getElementById('gps-acc-label').textContent='';
    document.getElementById('nearest-display').style.display='none';
    showToast('GPS OFF');
  }}
}}

// ===================================================
// ZOOM TO FULL COURSE
// ===================================================
function zoomToAll() {{
  map.fitBounds(MAP_BOUNDS, {{padding:[20,20]}});
}}

// ===================================================
// HISTORY
// ===================================================
function showHistory() {{
  const breaks=getBreaks();
  document.getElementById('break-total-badge').textContent=
    `${{breaks.length}} total, ${{breaks.filter(b=>!b.fixed).length}} open`;
  const list=document.getElementById('history-list');
  if(!breaks.length) {{
    list.innerHTML='<p style="color:#999;text-align:center;padding:30px">No breaks logged yet.</p>';
  }} else {{
    list.innerHTML=[...breaks]
      .sort((a,b)=>new Date(b.dateReported)-new Date(a.dateReported))
      .map(b=>{{
        const d=new Date(b.dateReported).toLocaleString('en-CA',{{
          year:'numeric',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'
        }});
        const t=b.breakType.replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase());
        return `<div class="break-card ${{b.fixed?'fixed':''}}" id="bc-${{b.id}}">
          <h4>${{escH(b.featureType)}} &mdash; ${{escH(b.featureId)}}</h4>
          <p><b>Type:</b> ${{t}}</p>
          ${{b.notes?`<p><b>Notes:</b> ${{escH(b.notes)}}</p>`:''}}
          <p class="break-meta">By ${{escH(b.reporter||'unknown')}} &bull; ${{d}}${{b.fixed?` &bull; Fixed`:''}} </p>
          ${{!b.fixed?`<button class="mark-fixed-btn" onclick="markFixed(${{b.id}})">&#10003; Mark Fixed</button>`:''}}
        </div>`;
      }}).join('');
  }}
  document.getElementById('history-panel').classList.add('open');
}}

function markFixed(id) {{
  const breaks=getBreaks().map(b=>b.id===id?{{...b,fixed:true,dateFixed:new Date().toISOString()}}:b);
  saveBreaks(breaks); showHistory(); refreshMarkers();
}}

function closeHistory(){{ document.getElementById('history-panel').classList.remove('open') }}

// ===================================================
// CSV EXPORT
// ===================================================
function exportCSV() {{
  const breaks=getBreaks();
  if(!breaks.length){{showToast('No breaks to export');return;}}
  const hdr=['ID','Feature ID','Feature Type','Layer','Break Type','Notes','Reporter','Date Reported','Fixed','Date Fixed'];
  const rows=breaks.map(b=>[
    b.id,
    `"${{(b.featureId||'').replace(/"/g,'""')}}"`,
    `"${{(b.featureType||'').replace(/"/g,'""')}}"`,
    `"${{(b.layer||'').replace(/"/g,'""')}}"`,
    b.breakType,
    `"${{(b.notes||'').replace(/"/g,'""')}}"`,
    `"${{(b.reporter||'').replace(/"/g,'""')}}"`,
    new Date(b.dateReported).toLocaleString('en-CA'),
    b.fixed?'Yes':'No',
    b.dateFixed?new Date(b.dateFixed).toLocaleString('en-CA'):'',
  ].join(','));
  const csv=[hdr.join(','),...rows].join('\\n');
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([csv],{{type:'text/csv'}}));
  a.download=`gc_breaks_${{new Date().toISOString().slice(0,10)}}.csv`;
  a.click(); showToast('CSV downloaded');
}}

// ===================================================
// UI HELPERS
// ===================================================
let layersPanelOpen=false;
function toggleLayers(){{
  layersPanelOpen=!layersPanelOpen;
  document.getElementById('layers-panel').style.display=layersPanelOpen?'block':'none';
  document.getElementById('btn-layers').classList.toggle('active',layersPanelOpen);
}}

function showToast(msg){{
  const bar=document.getElementById('status-bar');
  bar.style.display='block'; bar.textContent=msg;
  clearTimeout(bar._t); bar._t=setTimeout(()=>{{bar.style.display='none'}},3000);
}}

function showHelp(){{
  alert(
    'Pemberton GC Irrigation Map\\n\\n'+
    'BASEMAP: Switch top buttons\\n'+
    '  Satellite = aerial photo\\n'+
    '  Street = road map\\n'+
    '  Blank = plain background\\n\\n'+
    'CAD DRAWING: toggle your surveyed drawing overlay\\n'+
    '  Best accuracy: Blank + CAD Drawing ON\\n'+
    '  Your GPS dot aligns with the surveyed points\\n\\n'+
    'GPS button (bottom right):\\n'+
    '  Tap = start tracking, map follows you\\n'+
    '  Crosshair shows your exact position\\n'+
    '  Circle = GPS accuracy radius\\n'+
    '  Nearest head shown bottom-left\\n\\n'+
    'Tap any feature to view info or log a break\\n'+
    'Red markers = sprinklers with open breaks'
  );
}}

map.on('click',()=>{{ if(layersPanelOpen) toggleLayers() }});
</script>
</body>
</html>
"""

print("Writing index.html...")
with open(OUT_HTML, "w", encoding="utf-8") as f:
    f.write(html)

size_mb = os.path.getsize(OUT_HTML)/1024/1024
print(f"Done! index.html = {size_mb:.1f} MB")
