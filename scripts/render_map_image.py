"""
render_map_image.py
Renders GOLF_COURSE_IRR_WEB.dxf to a georeferenced PNG using ezdxf + matplotlib.
Outputs:
  course_map.png       — the rendered image
  course_map_bounds.json — the lat/lng bounds for Leaflet imageOverlay
"""

import json, os, sys
import numpy as np

try:
    import ezdxf
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    import matplotlib
    matplotlib.use('Agg')  # non-interactive backend
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    from pyproj import Transformer
except ImportError as e:
    print(f"Missing: {e}")
    sys.exit(1)

DXF_FILE  = r"C:\Users\Mason\OneDrive\Desktop\GC\GOLF_COURSE_IRR_WEB.dxf"
OUT_PNG   = r"C:\Users\Mason\OneDrive\Desktop\GC\course_map.png"
OUT_BOUNDS= r"C:\Users\Mason\OneDrive\Desktop\GC\course_map_bounds.json"

transformer = Transformer.from_crs("EPSG:32610", "EPSG:4326", always_xy=True)

print("Loading DXF...")
doc = ezdxf.readfile(DXF_FILE)
msp = doc.modelspace()

# --- Compute actual extents (exclude 0,0 dummy points) ---
xs, ys = [], []
for e in msp.query("INSERT POINT"):
    try:
        if e.dxftype() == "INSERT":
            x, y = e.dxf.insert.x, e.dxf.insert.y
        else:
            x, y = e.dxf.location.x, e.dxf.location.y
        if x > 1000 and y > 1000:  # skip origin placeholders
            xs.append(x); ys.append(y)
    except: pass

for e in msp.query("POLYLINE LWPOLYLINE"):
    try:
        if e.dxftype() == "LWPOLYLINE":
            for p in e.get_points():
                if p[0] > 1000 and p[1] > 1000:
                    xs.append(p[0]); ys.append(p[1])
        else:
            for v in e.vertices:
                x, y = v.dxf.location.x, v.dxf.location.y
                if x > 1000 and y > 1000:
                    xs.append(x); ys.append(y)
    except: pass

min_x, max_x = min(xs), max(xs)
min_y, max_y = min(ys), max(ys)
pad = 50  # 50m padding around course

min_x -= pad; max_x += pad
min_y -= pad; max_y += pad

width_m  = max_x - min_x
height_m = max_y - min_y
print(f"Course extents: {width_m:.0f}m x {height_m:.0f}m")

# --- Convert corners to lat/lng ---
sw_lon, sw_lat = transformer.transform(min_x, min_y)
ne_lon, ne_lat = transformer.transform(max_x, max_y)
nw_lon, nw_lat = transformer.transform(min_x, max_y)
se_lon, se_lat = transformer.transform(max_x, min_y)

print(f"SW corner: {sw_lat:.6f}, {sw_lon:.6f}")
print(f"NE corner: {ne_lat:.6f}, {ne_lon:.6f}")

# --- Render DXF ---
# Target output: ~4000px on the longer axis
dpi = 150
aspect = width_m / height_m
if aspect > 1:
    fig_w = min(30, width_m / 50)
    fig_h = fig_w / aspect
else:
    fig_h = min(30, height_m / 50)
    fig_w = fig_h * aspect

fig_w = max(fig_w, 15)
fig_h = max(fig_h, 10)

print(f"Figure size: {fig_w:.1f} x {fig_h:.1f} inches @ {dpi} dpi")
print(f"Output resolution: {int(fig_w*dpi)} x {int(fig_h*dpi)} px")

fig = plt.figure(figsize=(fig_w, fig_h), facecolor='#f0ede6')
ax  = fig.add_axes([0, 0, 1, 1])
ax.set_facecolor('#f0ede6')  # light beige background (rough/OOB)

print("Rendering DXF with colored layers...")
if False:  # skip ezdxf gray renderer, go straight to colored manual renderer
    pass
else:
    print("Using manual colored layer renderer...")

    # Manual fallback: draw COLOUR_ polylines as filled shapes
    LAYER_COLORS = {
        'COLOUR_FAIRWAY':    ('#4caf50', 0.7),
        'COLOUR_GREEN':      ('#1b5e20', 0.85),
        'COLOUR_GREENAPRON': ('#66bb6a', 0.6),
        'COLOUR_ROUGH':      ('#8bc34a', 0.5),
        'COLOUR_TEES':       ('#a5d6a7', 0.7),
        'COLOUR_TEESAPRON':  ('#c8e6c9', 0.5),
        'COLOUR_SNADTRAP':   ('#fff59d', 0.85),
        'COLOUR_PATHS':      ('#bcaaa4', 0.7),
        'COLOUR_PAVMENT':    ('#90a4ae', 0.7),
        'COLOUR_POUND':      ('#1565c0', 0.6),
        'COLOUR_PG':         ('#2e7d32', 0.8),
        'COLOUR_OUTOFBOUDS': ('#ef9a9a', 0.3),
        'COLOUR_MAINTNACE':  ('#ffa726', 0.5),
        'COLOUR_BATHROOM':   ('#b0bec5', 0.6),
        'COLOUR_CLUBHOUSE':  ('#78909c', 0.6),
        'COLOUR_SH_CONNECTION': ('#00bcd4', 0.5),
    }

    from matplotlib.patches import Polygon as MplPolygon
    from matplotlib.collections import PatchCollection, LineCollection

    # Draw filled polygons
    for layer_name, (color, alpha) in LAYER_COLORS.items():
        polys = []
        lines = []
        for e in msp.query("POLYLINE LWPOLYLINE"):
            if e.dxf.layer.upper() != layer_name:
                continue
            try:
                if e.dxftype() == "LWPOLYLINE":
                    pts = [(p[0], p[1]) for p in e.get_points()]
                else:
                    pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
                if len(pts) < 2: continue
                pts_arr = np.array(pts)
                if len(pts) > 2:
                    polys.append(MplPolygon(pts_arr, closed=True))
                else:
                    lines.append(pts_arr)
            except: pass

        if polys:
            pc = PatchCollection(polys, alpha=alpha, facecolor=color, edgecolor='none')
            ax.add_collection(pc)
        if lines:
            lc = LineCollection(lines, colors=color, linewidths=1.5, alpha=min(alpha+0.2, 1))
            ax.add_collection(lc)

    ax.set_xlim(min_x, max_x)
    ax.set_ylim(min_y, max_y)

# Force correct extent for the image bounds calculation
ax.set_xlim(min_x, max_x)
ax.set_ylim(min_y, max_y)
ax.axis('off')

print(f"Saving PNG: {OUT_PNG}")
fig.savefig(OUT_PNG, dpi=dpi, bbox_inches=None, pad_inches=0,
            format='png', transparent=False, facecolor=fig.get_facecolor())
plt.close(fig)

img_size = os.path.getsize(OUT_PNG) / 1024
print(f"PNG saved: {img_size:.0f} KB")

# --- Save bounds ---
bounds = {
    "sw": [sw_lat, sw_lon],
    "ne": [ne_lat, ne_lon],
    "corners": {
        "sw": [sw_lat, sw_lon],
        "ne": [ne_lat, ne_lon],
        "nw": [nw_lat, nw_lon],
        "se": [se_lat, se_lon],
    },
    "utm_extents": {
        "min_x": min_x, "max_x": max_x,
        "min_y": min_y, "max_y": max_y,
    }
}
with open(OUT_BOUNDS, "w") as f:
    json.dump(bounds, f, indent=2)
print(f"Bounds saved: {OUT_BOUNDS}")
print(f"\nDone! Image corners:")
print(f"  SW: {sw_lat:.6f}, {sw_lon:.6f}")
print(f"  NE: {ne_lat:.6f}, {ne_lon:.6f}")
