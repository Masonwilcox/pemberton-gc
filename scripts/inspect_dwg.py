"""
inspect_dwg.py — Reads GOLF_COURSE_IRR_WEB.dwg and reports:
  - All layers and entity counts
  - Block names (INSERT entities, e.g. sprinkler head symbols)
  - Coordinate bounding box so we can identify the CRS
  - Sample of point/insert coordinates
"""

import sys
import os

PYTHON = r"C:\Users\Mason\AppData\Local\Programs\Python\Python312\python.exe"
DWG_FILE = r"C:\Users\Mason\OneDrive\Desktop\GC\GOLF_COURSE_IRR_WEB.dxf"

try:
    import ezdxf
except ImportError:
    print("ERROR: ezdxf not installed. Run:")
    print(f'  "{PYTHON}" -m pip install ezdxf')
    sys.exit(1)

print(f"Opening: {DWG_FILE}")
print("-" * 60)

try:
    doc = ezdxf.readfile(DWG_FILE)
except Exception as e:
    # Try as DXF if DWG fails
    print(f"DWG read error: {e}")
    print("Trying alternate path...")
    sys.exit(1)

msp = doc.modelspace()

print(f"DXF Version: {doc.dxfversion}")
print(f"Header variables: INSUNITS={doc.header.get('$INSUNITS', 'not set')}")

# --- Coordinate Reference System hints ---
try:
    geo = doc.objects.query("GeoData")[0]
    print(f"\nGeoData CRS: {geo.dxf.coordinate_type}")
    print(f"Design point: {geo.dxf.design_point}")
    print(f"Reference point: {geo.dxf.reference_point}")
except:
    print("\nNo embedded GeoData found (will need manual CRS assignment)")

# --- Layers ---
print("\n=== LAYERS ===")
layers = doc.layers
for layer in sorted(layers, key=lambda l: l.dxf.name):
    print(f"  {layer.dxf.name}")

# --- Entity type counts ---
print("\n=== ENTITY COUNTS ===")
from collections import Counter
type_counts = Counter(e.dxftype() for e in msp)
for etype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
    print(f"  {etype:20s} {count:6d}")

# --- Block names used (INSERT entities = placed symbols) ---
print("\n=== BLOCK REFERENCES (INSERT) — likely sprinkler heads etc ===")
block_counts = Counter()
for e in msp.query("INSERT"):
    block_counts[e.dxf.name] += 1
for bname, count in sorted(block_counts.items(), key=lambda x: -x[1])[:30]:
    print(f"  {bname:30s} {count:6d}")

# --- Coordinate bounding box ---
print("\n=== COORDINATE SAMPLE (first 10 INSERT locations) ===")
xs, ys = [], []
sample_count = 0
for e in msp.query("INSERT"):
    x, y = e.dxf.insert.x, e.dxf.insert.y
    xs.append(x)
    ys.append(y)
    if sample_count < 10:
        print(f"  Block={e.dxf.name:25s}  X={x:15.4f}  Y={y:15.4f}  Layer={e.dxf.layer}")
        sample_count += 1

if xs:
    print(f"\n  X range: {min(xs):.4f} to {max(xs):.4f}")
    print(f"  Y range: {min(ys):.4f} to {max(ys):.4f}")
    print(f"\n  HINT: If X is ~-80 to -70 and Y is ~25 to 45 => already WGS84 lat/lng")
    print(f"  HINT: If X is ~100,000-900,000 => likely State Plane (feet)")
    print(f"  HINT: If X is ~100,000-900,000 (meters) => likely UTM")

# --- Also check POINT entities ---
print("\n=== COORDINATE SAMPLE (first 10 POINT entities) ===")
pt_count = 0
for e in msp.query("POINT"):
    x, y = e.dxf.location.x, e.dxf.location.y
    if pt_count < 10:
        print(f"  X={x:15.4f}  Y={y:15.4f}  Layer={e.dxf.layer}")
    pt_count += 1
if pt_count == 0:
    print("  (no POINT entities found)")

print("\nDone. Share this output so we can determine the coordinate system.")
