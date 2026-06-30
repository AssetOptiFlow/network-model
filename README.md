# network-model

Synthetic NZ electricity distribution-network reliability simulator — **V2**: a
conceptual planning tool on a *realistic* network. Customers placed on real LINZ
parcels → roads **generated** to connect them → electrical network follows the roads.
Plausible-not-predictive. Personal tool, no external users. One network for now.

Design authority: `v2_charter.md` (kept alongside this repo). NZ English, metric throughout.

> **Relationship to V1:** V1 (`restoration-saidi`, tagged `v1-complete`) was a design
> spike. Its logic and discipline carry forward; its data, schema, and crude parameters
> do not. This is a fresh build, not an extension.

---

## Tooling decision record (locked)

Settled in the tooling-first chat, before any design or build, to de-risk the GIS
learning curve early (charter §5). Each decision carries its *why* so it isn't
re-litigated cold.

**D1 — GIS stack: `geopandas + shapely + pyproj + pyogrio`, via `uv`/pip.**
The old "GDAL is Windows hell" era is over: GDAL/GEOS/PROJ now ship *inside* the
binary wheels (pyogrio bundles GDAL and is geopandas' default I/O engine; shapely
bundles GEOS; pyproj bundles PROJ). No system libraries, no conda, no OSGeo4W.
Windows cp313 wheels confirmed present. *Excluded:* `fiona` (pyogrio replaces it),
`rtree` (shapely 2.x has native STRtree), `osmnx` (OSM-shaped, wrong fit), `igraph`
(C-speed we don't need at one-network scale).
*Residual risk:* if pip ever falls back to a **source build** (hangs compiling C /
missing `gdal-config`), that's a wheel gap — pin to a version that has one, don't
hand-install GDAL.

**D2 — Data: LINZ NZ Primary Parcels, GeoPackage, EPSG:2193 (NZTM2000).**
Primary parcels = the clean "base jigsaw" of land (avoids historic/non-primary junk
in the full *NZ Parcels* layer). GeoPackage over shapefile (lossy, 10-char columns,
multi-file) and over GeoJSON (WGS84-by-spec → invites the CRS trap). NZTM2000 is the
standard projected CRS for metric NZ work (validated accurate to 0.0065% vs geodesic).
**The trap:** reproject to 2193 *immediately on load*, before any `.length`/`.distance`
— a distance in degrees won't error, it's just ~111,000× wrong. Defence: assert
`crs.to_epsg() == 2193` before measuring (see smoke test). The 180 MB file is handled
by **clip-on-read** (`gpd.read_file(path, bbox=...)`) — never fully loaded.
*GeoJSON reserved for hand-typed test fixtures only.*

**D3 — Road graph + routing: `networkx` (carried from V1). No new package.**
Road graph = intersections (nodes) + segments (edges, length-weighted); routing =
shortest path. networkx does this in one call. Pure-Python "slowness" only bites at
hundreds of thousands of nodes; one town + hinterland is milliseconds. *Upgrade path
if multi-network ever lands:* igraph is the drop-in.

**D4 — Generator→engine seam: JSON node-link contract + derived GeoPackage view.**
The seam is a *graph*, not a *map* — nodes/edges/relationships, with geometry as
attributes. networkx round-trips to JSON in one call; JSON stays human-readable and
diffable (same discipline as V1's `l2.v1`). The engine *also* dumps a derived
GeoPackage **view** for QGIS eyeballing (§3.3) and the future UI — one-way, regenerated
from the JSON, never read back. *Contract vs view stays split.* Full schema (and whether
road linestring geometry rides in the contract or stays in the view) is a later pin.

**D5 — Visualisation: matplotlib + printed tables now; interactive UI deferred.**
QGIS shows the map (off the D4 view); matplotlib + tables show the stats
(per-feeder SAIDI/SAIFI, rural/town split). The interactive "tweak a lever, watch it
move" UI (charter function 4 — notebook vs web map) is deferred to its own decision,
once the model and math are proven. **The one binding rule that keeps all UI doors open:
the engine RETURNS data structures, never prints.** Presentation is a thin layer on top.
Business logic must not leak into the presentation layer.

**D6 — Repo: `network-model` under `AssetOptiFlow`. `src/` layout, this skeleton.**

### Pending charter ratification (decided this chat, not yet written into `v2_charter.md`)
> **Roads are generated, not imported.** Real LINZ *parcels* → customer locations;
> roads *generated* to connect them, with realistic *character* (highway/arterial/local
> hierarchy, dense urban / sparse rural) but **not** tracing real road paths. This makes
> independence structural rather than a judgement call — generated roads don't correspond
> to the source area because they were never drawn from it. **Retires charter §7.3**
> ("how much modification is enough"). Adds a new structural pin: **the road-layout
> model** (its own chat). The density gradient that places customers (§7.1) is the same
> driver that sets road density — one driver feeds both.

---

## Layout

```
network-model/
├── src/netmodel/
│   ├── generator/   # parcels→customers→roads→electrical network (later)
│   ├── engine/      # reliability calc — RETURNS DATA, never prints (D5)
│   └── io/          # JSON contract read/write + GeoPackage view dump (D4)
├── fixtures/        # hand-typed test feeders (charter §6) — committed, source of truth
├── data/            # raw LINZ gpkg — GITIGNORED (regenerable)
├── output/          # generated JSON contracts + gpkg views — GITIGNORED
├── tests/smoke/     # stack smoke test
└── scripts/         # one-off runners
```

`generator/` and `engine/` may split into separate repos later (the way V1 split
L1/L2/L3) — but not before there's a frozen contract to split on. One repo for now.

---

## Setup (Windows / PowerShell)

```powershell
# from the repo root, with uv installed
uv sync                                  # creates .venv, installs the locked stack
uv run python tests/smoke/test_stack.py  # prove the stack works end to end
```

The smoke test passes immediately using a synthetic two-point check. To exercise the
**real** path, drop a LINZ Primary Parcels GeoPackage at
`data/south_island_parcels.gpkg` and adjust the bbox in the test to your data extent.

---

## Working discipline (carried from V1, holds)

- One piece at a time; structural pin settled and signed off **before** any build prompt.
- Hand-typed fixture first, then scale readout. Reduction anchors + invariants replace
  hand-tracing (charter §6).
- Commit only after anchors pass and they've been eyeballed. Branch → `--no-ff` merge →
  push. Solo private repo, no PR.
- Reasoning lives in the docs (charter + this record), not in a fresh chat's memory.
- Label assumptions and chosen rough edges in code and output.
