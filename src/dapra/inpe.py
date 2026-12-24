"""Focos de calor do INPE (CSV diário do BDQueimadas) e contagem por raio."""

import csv
import io
import math
from datetime import UTC, datetime, timedelta

import requests

from . import UA

BASE = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/diario/Brasil/"
STATE = "RONDÔNIA"
RADIUS_KM = 50


def url_for(day: datetime) -> str:
    return f"{BASE}focos_diario_br_{day:%Y%m%d}.csv"


def parse_csv(text: str) -> list[dict]:
    """Focos de Rondônia: [{lat, lon, time (datetime UTC), satelite}]."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        if row["estado"].strip().upper() != STATE:
            continue
        out.append(
            {
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
                "time": datetime.strptime(row["data_hora_gmt"], "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=UTC
                ),
                "satelite": row["satelite"],
            }
        )
    return out


def fetch_last_24h(now: datetime | None = None) -> list[dict]:
    """Baixa os arquivos diários (UTC) de hoje e ontem e filtra as últimas 24 h."""
    now = now or datetime.now(UTC)
    fires: list[dict] = []
    ok = 0
    for back in (1, 0):
        day = now - timedelta(days=back)
        r = requests.get(url_for(day), headers={"User-Agent": UA}, timeout=120)
        if r.status_code == 404:  # arquivo do dia ainda não publicado
            continue
        r.raise_for_status()
        fires += parse_csv(r.content.decode("utf-8"))
        ok += 1
    if ok == 0:
        raise RuntimeError("nenhum arquivo diário do INPE disponível")
    return within_hours(fires, now, 24)


def within_hours(fires: list[dict], now: datetime, hours: int) -> list[dict]:
    start = now - timedelta(hours=hours)
    return [f for f in fires if start < f["time"] <= now]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def count_near(fires: list[dict], lat: float, lon: float, radius_km: float = RADIUS_KM) -> int:
    return sum(haversine_km(lat, lon, f["lat"], f["lon"]) <= radius_km for f in fires)
