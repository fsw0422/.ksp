# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["geopandas==0.14.4", "fiona<1.10", "numpy<2", "pandas<2.3"]
# ///
"""Make charts/world_map.json, the small world map on the Insight tab. Run it only to change the map, such as when a
country joins the EU:

    uv run build_world_map.py

The shapes are Natural Earth's (public domain, naturalearthdata.com), in the copy that this geopandas version brings along.
The map is in the Equal Earth projection, without Antarctica. Each area is one
path without the borders inside it, and so is the rest of the land. Points are whole numbers, each counted from the one before.
"""

import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
import warnings

OUTPUT = Path(__file__).parent / "charts" / "world_map.json"
WIDTH = 1000
SOUTH, NORTH = -56, 84
EU = {"Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany",
      "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Netherlands", "Poland", "Portugal",
      "Romania", "Slovakia", "Slovenia", "Spain", "Sweden"}  # Malta is too small for this map
US = {"United States of America"}
LABELS = {"us": (-146, 33), "eu": (-27, 47)}  # each area's button, in the sea to its west: longitude, latitude


def project(longitude, latitude):
    """Equal Earth (Savric, Patterson and Jenny, 2018)."""
    t = asin(sqrt(3) / 2 * sin(radians(latitude)))
    x = 2 * sqrt(3) * radians(longitude) * cos(t) / (3 * (9 * 0.003796 * t**8 + 7 * 0.000893 * t**6 - 3 * 0.081106 * t**2 + 1.340264))
    return x, 0.003796 * t**9 + 0.000893 * t**7 - 0.081106 * t**3 + 1.340264 * t


LEFT, TOP = project(-180, 0)[0], project(0, NORTH)[1]
SCALE = WIDTH / (-2 * LEFT)


def place(longitude, latitude):
    x, y = project(longitude, latitude)
    return round((x - LEFT) * SCALE), round((TOP - y) * SCALE)


def path(shape):
    """One SVG path. Points that fall together at this size are left out, and so are shapes too small to see."""
    parts = []
    for polygon in shape.geoms:
        for ring in (polygon.exterior, *polygon.interiors):
            points = [place(*point[:2]) for point in ring.coords]
            points = [point for index, point in enumerate(points) if index == 0 or point != points[index - 1]]
            if len(points) > 3:
                steps = [(x - before_x, y - before_y) for (before_x, before_y), (x, y) in zip(points, points[1:-1])]
                parts.append(f"M{points[0][0]} {points[0][1]}l" + " ".join(f"{x} {y}" for x, y in steps) + "z")
    return "".join(parts)


def area_of(name, polygon):
    if name in US:
        return "us"
    return "eu" if name in EU and polygon.centroid.x > -30 else "land"  # French Guiana stays with the rest of the land


def main():
    warnings.simplefilter("ignore")
    import geopandas
    from shapely import MultiPolygon
    from shapely.ops import unary_union
    countries = geopandas.read_file(geopandas.datasets.get_path("naturalearth_lowres"))
    missing = (EU | US) - set(countries["name"])
    assert not missing, f"not on the map: {sorted(missing)}"
    shapes = {"land": [], **{area: [] for area in LABELS}}
    for name, shape in zip(countries["name"], countries.geometry):
        if name != "Antarctica":
            for polygon in getattr(shape, "geoms", [shape]):
                shapes[area_of(name, polygon)].append(polygon)
    paths = {}
    for area, polygons in shapes.items():
        merged = unary_union(polygons)
        paths[area] = path(merged if isinstance(merged, MultiPolygon) else MultiPolygon([merged]))
    height = round(place(0, SOUTH)[1])
    label = lambda point: {"x": round(100 * point[0] / WIDTH, 1), "y": round(100 * point[1] / height, 1)}
    OUTPUT.write_text(json.dumps({
        "source": "Natural Earth, public domain", "width": WIDTH, "height": height, "land": paths["land"],
        "areas": {area: {"path": paths[area], "label": label(place(*LABELS[area]))} for area in LABELS},
    }, indent=1) + "\n", encoding="utf-8")
    print(f"{OUTPUT}: {OUTPUT.stat().st_size:,} bytes, {WIDTH} x {height}")


if __name__ == "__main__":
    main()
