"""
Stack smoke test — proves the locked GIS toolchain works end-to-end.

What it checks, in order:
  1. All locked packages import (geopandas / shapely / pyproj / pyogrio / networkx).
  2. A real LINZ Primary Parcels GeoPackage loads via pyogrio  -- IF you've put one
     at data/south_island_parcels.gpkg. Reads ONLY a small bbox (clip-on-read), so
     the 180 MB file never fully loads into memory.
  3. Reproject to NZTM2000 (EPSG:2193) and measure a distance in METRES.
  4. The NZTM guard: assert the CRS is 2193 before any measurement. This is the
     defence against the silent-degrees trap (a length in EPSG:4326/4167 degrees
     won't error -- it's just ~111,000x wrong).

If no real parcels file is present, it runs a synthetic two-point check instead,
cross-validating the NZTM planar distance against the true geodesic distance.
Either way, a PASS means the stack measures real metres correctly on your box.

Run:  uv run python tests/smoke/test_stack.py
"""

from pathlib import Path

NZTM = 2193  # EPSG code for NZGD2000 / New Zealand Transverse Mercator 2000
PARCELS = Path("data/south_island_parcels.gpkg")  # optional real LINZ file


def assert_nztm(gdf, where: str):
    """The one-line invariant that catches the whole degrees-vs-metres bug class."""
    epsg = gdf.crs.to_epsg() if gdf.crs else None
    assert epsg == NZTM, (
        f"[{where}] CRS is EPSG:{epsg}, expected {NZTM} (NZTM2000). "
        f"Measuring distance now would give silently-wrong units. Reproject first."
    )


def check_imports():
    import geopandas, shapely, pyproj, pyogrio, networkx  # noqa: F401
    print("imports OK:")
    print(f"  geopandas {geopandas.__version__} | shapely {shapely.__version__} "
          f"| pyproj {pyproj.__version__} | pyogrio {pyogrio.__version__} "
          f"| networkx {networkx.__version__}")


def check_real_parcels():
    import geopandas as gpd

    # A small bbox somewhere on the South Island, in WGS84 lon/lat, just to prove
    # clip-on-read. Adjust to wherever your data actually covers.
    # (minx, miny, maxx, maxy) — a ~2 km box near Dunedin.
    bbox_wgs84 = (170.45, -45.92, 170.52, -45.86)

    # pyogrio honours bbox at read time -> the 180 MB file is never fully loaded.
    gdf = gpd.read_file(PARCELS, bbox=bbox_wgs84)
    print(f"\nreal parcels: loaded {len(gdf)} features from {PARCELS.name} "
          f"(bbox clip), source CRS = EPSG:{gdf.crs.to_epsg()}")

    if len(gdf) < 2:
        print("  (bbox returned <2 features — adjust bbox_wgs84 to your data extent)")
        return

    nztm = gdf.to_crs(epsg=NZTM)
    assert_nztm(nztm, "real parcels")

    # Distance between the first two parcel centroids, in metres.
    c = nztm.geometry.centroid
    d = c.iloc[0].distance(c.iloc[1])
    print(f"  distance between first two parcel centroids: {d:,.1f} m (NZTM planar)")
    print("  PASS — real LINZ data reprojects and measures in metres.")


def check_synthetic():
    import geopandas as gpd
    from shapely.geometry import Point
    from pyproj import Geod

    # Two points near Dunedin, WGS84 lon/lat. ~4.4 km apart.
    a = Point(170.5028, -45.8742)
    b = Point(170.4853, -45.9117)
    gdf = gpd.GeoDataFrame({"name": ["A", "B"]}, geometry=[a, b], crs="EPSG:4326")

    nztm = gdf.to_crs(epsg=NZTM)
    assert_nztm(nztm, "synthetic")

    planar = nztm.geometry.iloc[0].distance(nztm.geometry.iloc[1])
    geod = Geod(ellps="GRS80")  # NZGD2000 ellipsoid
    _, _, geodesic = geod.inv(a.x, a.y, b.x, b.y)
    err_pct = abs(planar - geodesic) / geodesic * 100

    print(f"\nsynthetic check (no real file at {PARCELS}):")
    print(f"  NZTM planar:   {planar:,.2f} m")
    print(f"  geodesic:      {geodesic:,.2f} m")
    print(f"  difference:    {abs(planar - geodesic):.2f} m ({err_pct:.4f}%)")
    assert err_pct < 0.01, "NZTM planar distance diverges too far from geodesic"
    print("  PASS — NZTM measures metres correctly (matches geodesic).")


if __name__ == "__main__":
    check_imports()
    if PARCELS.exists():
        check_real_parcels()
    else:
        check_synthetic()
    print("\nSmoke test complete — stack works end to end.")
