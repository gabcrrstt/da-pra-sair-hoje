"""Builds data/municipios.csv and docs/rondonia_municipios.geojson once, from IBGE.

Names: IBGE localidades API. Outlines: IBGE malhas API v3 (qualidade mínima).
Coordinates: Wikidata (CC0), coordinate of each municipality by IBGE code (P1585), which is
the urban seat for almost all of them. The area-weighted centroid of the largest polygon is
only a fallback: Rondônia has huge municipalities (Porto Velho's centroid is ~60 km from town).

    python tools/build_municipios.py
"""

import csv
import json
import time
from pathlib import Path

import requests

UA = {"User-Agent": "da-pra-sair-hoje (https://github.com/gabcrrstt/da-pra-sair-hoje)"}
ROOT = Path(__file__).resolve().parents[1]
NAMES = "https://servicodados.ibge.gov.br/api/v1/localidades/estados/11/municipios"
WIKIDATA = "https://query.wikidata.org/sparql"
SPARQL = (
    "SELECT ?code ?coord WHERE { ?m wdt:P1585 ?code; wdt:P625 ?coord. "
    'FILTER(STRSTARTS(?code,"11")) }'
)
# Caixa aproximada de Rondônia, para descartar coordenadas absurdas
BBOX = (-13.8, -7.9, -66.9, -59.7)  # lat min, lat max, lon min, lon max
MESH = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/estados/11"
    "?intrarregiao=municipio&formato=application/vnd.geo+json&qualidade=minima"
)


def ring_centroid(ring: list[list[float]]) -> tuple[float, float, float]:
    """Shoelace centroid of one ring: returns (area, lon, lat). Planar, fine at municipal scale."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:], strict=False):
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if a == 0:
        return 0.0, ring[0][0], ring[0][1]
    return abs(a) / 2, cx / (3 * a), cy / (3 * a)


def centroid(geometry: dict) -> tuple[float, float]:
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    area, lon, lat = max((ring_centroid(p[0]) for p in polys), key=lambda t: t[0])
    return lon, lat


def seats() -> dict[str, tuple[float, float]]:
    """{codigo IBGE: (lon, lat)} vindo do Wikidata."""
    r = requests.get(
        WIKIDATA,
        params={"query": SPARQL},
        headers={**UA, "Accept": "application/sparql-results+json"},
        timeout=60,
    )
    r.raise_for_status()
    out = {}
    for b in r.json()["results"]["bindings"]:
        lon, lat = b["coord"]["value"].removeprefix("Point(").removesuffix(")").split()
        out[b["code"]["value"]] = (float(lon), float(lat))
    return out


def in_bbox(lon: float, lat: float) -> bool:
    return BBOX[0] <= lat <= BBOX[1] and BBOX[2] <= lon <= BBOX[3]


def main() -> None:
    names = requests.get(NAMES, headers=UA, timeout=60).json()
    time.sleep(1)
    mesh = requests.get(MESH, headers=UA, timeout=60).json()
    time.sleep(1)
    wd = seats()
    by_code = {str(n["id"]): n["nome"] for n in names}
    rows = []
    for f in mesh["features"]:
        code = f["properties"]["codarea"]
        lon, lat = wd.get(code, (None, None))
        if lon is None or not in_bbox(lon, lat):
            print("sem coordenada do Wikidata, usando centróide:", by_code[code])
            lon, lat = centroid(f["geometry"])
        f["properties"] = {"codigo": code, "nome": by_code[code]}
        rows.append((code, by_code[code], round(lat, 4), round(lon, 4)))
    rows.sort(key=lambda r: r[1])
    with open(ROOT / "data" / "municipios.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["codigo", "nome", "lat", "lon"])
        w.writerows(rows)
    with open(ROOT / "docs" / "rondonia_municipios.geojson", "w", encoding="utf-8") as fh:
        json.dump(mesh, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(rows), "municípios")


if __name__ == "__main__":
    main()
