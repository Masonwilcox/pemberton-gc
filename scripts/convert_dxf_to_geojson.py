"""
convert_dxf_to_geojson.py
Reads GOLF_COURSE_IRR_WEB.dxf (UTM Zone 10N / EPSG:32610)
Converts all irrigation + course features to WGS84 GeoJSON files.

Outputs (all in GC folder):
  sprinkler_heads.geojson   - SH layer points
  iso_valves.geojson        - ISO_VALVE layer points
  sat_boxes.geojson         - SAT_BOX layer points
  spigots.geojson           - SPIGGOT layer points
  all_points.geojson        - every surveyed point with layer/type info
  course_outlines.geojson   - polyline boundaries (fairways, greens, etc.)
  sprinkler_radii.geojson   - circle entities (coverage rings)
"""

import json, sys, os
from collections import defaultdict

try:
    import ezdxf
    from pyproj import Transformer
except ImportError as e:
    print(f"Missing library: {e}")
    sys.exit(1)

DXF_FILE  = r"C:\Users\Mason\OneDrive\Desktop\GC\GOLF_COURSE_IRR_WEB.dxf"
OUT_DIR   = r"C:\Users\Mason\OneDrive\Desktop\GC"

# UTM Zone 10N (EPSG:32610) → WGS84 (EPSG:4326)
transformer = Transformer.from_crs("EPSG:32610", "EPSG:4326", always_xy=True)

def to_latlon(x, y):
    """Convert UTM Zone 10N easting/northing to (lon, lat)."""
    lon, lat = transformer.transform(x, y)
    return lon, lat

def make_feature(geom, props):
    return {"type": "Feature", "geometry": geom, "properties": props}

def make_point_geom(x, y):
    lon, lat = to_latlon(x, y)
    return {"type": "Point", "coordinates": [lon, lat]}

def save_geojson(features, filename):
    path = os.path.join(OUT_DIR, filename)
    fc = {"type": "FeatureCollection", "features": features}
    with open(path, "w") as f:
        json.dump(fc, f, indent=2)
    print(f"  Saved {len(features):5d} features -> {filename}")
    return path

# --- Categorize layers ---
SPRINKLER_LAYERS = {"SH", "COLOUR_SH"}
VALVE_LAYERS     = {"ISO_VALVE"}
SATBOX_LAYERS    = {"SAT_BOX"}
SPIGOT_LAYERS    = {"SPIGGOT"}
COURSE_BOUNDARY_LAYERS = {
    "FAIRWAY", "GREEN", "ROUGH", "SANDPIT", "PATHS", "PAVMENT_1",
    "POND", "POND_FLLER", "PG", "BETWEEN_T", "COLOUR_FAIRWAY",
    "COLOUR_GREEN", "COLOUR_ROUGH", "COLOUR_PATHS", "COLOUR_SNADTRAP",
    "COLOUR_TEES", "COLOUR_TEESAPRON", "COLOUR_GREENAPRON",
    "COLOUR_POUND", "COLOUR_PAVMENT", "COLOUR_OUTOFBOUDS",
}
TEE_LAYERS = {"BLACK_T", "RED_T", "WHITE_T", "MARKERS"}
MAINTENANCE_LAYERS = {"MAINNACE"}
ALL_FEATURE_LAYERS = (
    SPRINKLER_LAYERS | VALVE_LAYERS | SATBOX_LAYERS | SPIGOT_LAYERS |
    COURSE_BOUNDARY_LAYERS | TEE_LAYERS | MAINTENANCE_LAYERS
)

def layer_type(layer):
    l = layer.upper()
    base = l.replace("_CODE_ATTRIBUTES","").replace("_EN_ATTRIBUTES","") \
             .replace("_HEIGHT_ATTRIBUTES","").replace("_HEIGHT_ATTRIBUTE","") \
             .replace("_POINTID_ATTRIBUTES","").replace("_POINTID_ATTRIBUT","") \
             .replace("_FLLER","").strip()
    if base in SPRINKLER_LAYERS or base == "SH":
        return "sprinkler_head"
    if base in VALVE_LAYERS:
        return "iso_valve"
    if base in SATBOX_LAYERS:
        return "sat_box"
    if base in SPIGOT_LAYERS:
        return "spigot"
    if base in TEE_LAYERS:
        return "tee_" + base.lower()
    if base in MAINTENANCE_LAYERS:
        return "maintenance"
    if base in COURSE_BOUNDARY_LAYERS or "COLOUR_" in base:
        return "boundary"
    return "other"

print(f"Reading DXF: {DXF_FILE}")
doc = ezdxf.readfile(DXF_FILE)
msp = doc.modelspace()
print(f"DXF version: {doc.dxfversion}")

# Collections
buckets = defaultdict(list)  # type -> [features]
all_points = []
outlines   = []
radii      = []

# --- Collect attribute values from INSERT block attributes ---
def get_insert_attrs(entity):
    attrs = {}
    try:
        for attrib in entity.attribs:
            tag  = attrib.dxf.tag.strip().upper()
            val  = attrib.dxf.text.strip()
            attrs[tag] = val
    except Exception:
        pass
    return attrs

print("Processing entities...")

insert_count = 0
for e in msp.query("INSERT"):
    layer = e.dxf.layer.upper()
    x, y  = e.dxf.insert.x, e.dxf.insert.y
    if x == 0.0 and y == 0.0:
        continue  # skip origin placeholders

    attrs = get_insert_attrs(e)
    ftype = layer_type(layer)

    props = {
        "id":         attrs.get("POINTID", attrs.get("ID", "")),
        "type":       ftype,
        "layer":      layer,
        "block":      e.dxf.name,
        "code":       attrs.get("CODE", ""),
        "elevation":  attrs.get("HEIGHT", attrs.get("ELEVATION", "")),
        "notes":      "",
    }
    # For sprinkler heads, try to pull head model/zone from EN attribute
    if "EN" in attrs:
        props["description"] = attrs["EN"]

    geom    = make_point_geom(x, y)
    feature = make_feature(geom, props)
    buckets[ftype].append(feature)
    all_points.append(feature)
    insert_count += 1

print(f"  Processed {insert_count} INSERT entities")

# --- POINT entities (bare survey dots) ---
point_count = 0
for e in msp.query("POINT"):
    layer = e.dxf.layer.upper()
    x, y  = e.dxf.location.x, e.dxf.location.y
    if x == 0.0 and y == 0.0:
        continue
    ftype = layer_type(layer)
    props = {"type": ftype, "layer": layer, "id": "", "code": "", "elevation": "", "notes": ""}
    feature = make_feature(make_point_geom(x, y), props)
    # Only add to all_points if not already represented by an INSERT
    buckets[ftype].append(feature)
    point_count += 1

print(f"  Processed {point_count} POINT entities")

# --- POLYLINE/LWPOLYLINE entities (course outlines) ---
poly_count = 0
for e in msp.query("POLYLINE LWPOLYLINE"):
    layer = e.dxftype()
    layer_name = e.dxf.layer.upper()
    try:
        if e.dxftype() == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points()]
        else:
            pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]

        if len(pts) < 2:
            continue

        coords = [list(to_latlon(x, y)) for x, y in pts]
        # Close polygon if near-closed
        if len(pts) > 2:
            geom = {"type": "Polygon", "coordinates": [coords + [coords[0]]]}
        else:
            geom = {"type": "LineString", "coordinates": coords}

        props = {"layer": layer_name, "type": layer_type(layer_name)}
        outlines.append(make_feature(geom, props))
        poly_count += 1
    except Exception as ex:
        pass

print(f"  Processed {poly_count} POLYLINE entities")

# --- CIRCLE entities (sprinkler radius coverage) ---
circle_count = 0
for e in msp.query("CIRCLE"):
    layer = e.dxf.layer.upper()
    cx, cy = e.dxf.center.x, e.dxf.center.y
    r = e.dxf.radius  # radius in UTM meters
    if cx == 0.0 and cy == 0.0:
        continue
    lon, lat = to_latlon(cx, cy)
    props = {
        "layer":          layer,
        "type":           "sprinkler_radius",
        "radius_meters":  round(r, 2),
        "center_lon":     round(lon, 7),
        "center_lat":     round(lat, 7),
    }
    geom = {"type": "Point", "coordinates": [lon, lat]}  # center point; radius in props
    radii.append(make_feature(geom, props))
    circle_count += 1

print(f"  Processed {circle_count} CIRCLE (radius) entities")

# --- Save outputs ---
print("\nSaving GeoJSON files...")

save_geojson(buckets.get("sprinkler_head", []), "sprinkler_heads.geojson")
save_geojson(buckets.get("iso_valve",      []), "iso_valves.geojson")
save_geojson(buckets.get("sat_box",        []), "sat_boxes.geojson")
save_geojson(buckets.get("spigot",         []), "spigots.geojson")
save_geojson(buckets.get("tee_black_t",    []) +
             buckets.get("tee_red_t",      []) +
             buckets.get("tee_white_t",    []) +
             buckets.get("tee_markers",    []), "tees_and_markers.geojson")
save_geojson(all_points,                        "all_points.geojson")
save_geojson(outlines,                          "course_outlines.geojson")
save_geojson(radii,                             "sprinkler_radii.geojson")

# --- Summary ---
print("\n=== SUMMARY ===")
for t, feats in sorted(buckets.items(), key=lambda x: -len(x[1])):
    print(f"  {t:25s} {len(feats):5d}")

print(f"\n  Total points:    {len(all_points)}")
print(f"  Course outlines: {len(outlines)}")
print(f"  Radius circles:  {len(radii)}")

# --- Sanity check: print first sprinkler lat/lng ---
sh = buckets.get("sprinkler_head", [])
if sh:
    c = sh[0]["geometry"]["coordinates"]
    print(f"\nFirst sprinkler head: lat={c[1]:.6f}, lon={c[0]:.6f}")
    print("Paste into Google Maps to verify location.")
else:
    print("\nNo sprinkler heads found on SH layer.")
    print("Sprinkler heads may be on a different layer — check all_points.geojson")
