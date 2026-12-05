from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass

import httpx
from shapely.geometry import shape

RPG_URL = "https://apicarto.ign.fr/api/rpg/v2"
MAIZE_CODE = "MIS"
EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class Parcel:
    plot_id: str
    area_ha: float
    crop_code: str
    rpg_year: int
    lat: float
    lon: float


def parse_parcels(collection: dict, year: int) -> list[Parcel]:
    parcels = []
    for feature in collection.get("features", []):
        properties = feature["properties"]
        centroid = shape(feature["geometry"]).centroid
        parcels.append(
            Parcel(
                plot_id=f"{year}-{properties['id_parcel']}",
                area_ha=float(properties["surf_parc"]),
                crop_code=str(properties["code_cultu"]),
                rpg_year=year,
                lat=centroid.y,
                lon=centroid.x,
            )
        )
    return sorted(parcels, key=lambda parcel: parcel.plot_id)


def fetch_maize_parcels(polygon: dict, year: int = 2023) -> list[Parcel]:
    response = httpx.get(RPG_URL, params={"annee": year, "code_cultu": MAIZE_CODE, "geom": json.dumps(polygon)}, timeout=30.0)
    response.raise_for_status()
    return parse_parcels(response.json(), year)


def distance_km(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    phi_a, phi_b = math.radians(lat_a), math.radians(lat_b)
    half_dphi = (phi_b - phi_a) / 2
    half_dlambda = math.radians(lon_b - lon_a) / 2
    h = math.sin(half_dphi) ** 2 + math.cos(phi_a) * math.cos(phi_b) * math.sin(half_dlambda) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def nearest_cell(lat: float, lon: float, cells: Sequence[dict], max_km: float = 12.0) -> int:
    best_id, best_km = None, math.inf
    for cell in cells:
        km = distance_km(lat, lon, cell["lat"], cell["lon"])
        if km < best_km:
            best_id, best_km = cell["cell_id"], km
    if best_id is None or best_km > max_km:
        raise ValueError(f"no SIM2 cell within {max_km} km of ({lat:.4f}, {lon:.4f}); nearest is {best_km:.1f} km away")
    return int(best_id)
