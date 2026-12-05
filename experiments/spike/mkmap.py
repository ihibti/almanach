import csv, gzip, json, random, sys
from shapely.geometry import shape, Point
from shapely.prepared import prep

grid_path, regions_path, latest_path, out_cells, out_sample = sys.argv[1:6]
regions = [(f["properties"]["nom"], prep(shape(f["geometry"]))) for f in json.load(open(regions_path, encoding="utf-8"))["features"]]
present = set()
with gzip.open(latest_path, "rt", newline="") as f:
    rd = csv.reader(f, delimiter=";")
    next(rd)
    for r in rd:
        present.add((r[0].strip(), r[1].strip()))
rows = []
with open(grid_path, newline="", encoding="utf-8-sig") as fh:
    rd = csv.reader(fh, delimiter=";")
    next(rd)
    for x, y, lat, lon in rd:
        key = (x.strip(), y.strip())
        if key not in present:
            continue
        lat = float(lat.replace(",", "."))
        lon = float(lon.replace(",", "."))
        p = Point(lon, lat)
        reg = next((n for n, g in regions if g.contains(p)), "")
        rows.append((key[0], key[1], lat, lon, reg))
with open(out_cells, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["lambx", "lamby", "lat", "lon", "region"])
    w.writerows(rows)
inside = [r for r in rows if r[4]]
sample = random.Random(7).sample(inside, 300)
with open(out_sample, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["idx", "lambx", "lamby", "lat", "lon", "region"])
    for i, r in enumerate(sample):
        w.writerow([i, *r])
import collections
print("grid cells present in data:", len(rows), "| with a region:", len(inside), "| data cells:", len(present))
print("cells per region:", dict(collections.Counter(r[4] for r in inside).most_common()))
