"""Cliente da Open-Meteo Air Quality API (CAMS), em lote."""

import time
from collections.abc import Sequence
from statistics import mean

import requests

from . import UA

URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
TZ = "America/Porto_Velho"
CHUNK = 13  # 52 municípios = 4 requisições
PAUSE = 2.0


def parse_batch(payload: dict | list, n: int) -> list[dict]:
    """A API devolve uma lista com 1 item por coordenada (ou um dict se for só 1)."""
    items = payload if isinstance(payload, list) else [payload]
    if len(items) != n:
        raise ValueError(f"esperava {n} locais, vieram {len(items)}")
    out = []
    for it in items:
        h = it["hourly"]
        out.append({"time": h["time"], "pm2_5": h["pm2_5"], "pm10": h["pm10"]})
    return out


def fetch(
    coords: Sequence[tuple[float, float]], past_days: int = 7, forecast_days: int = 4
) -> list[dict]:
    """Séries horárias (hora local) de PM2,5 e PM10 para cada coordenada, na mesma ordem."""
    out: list[dict] = []
    for i in range(0, len(coords), CHUNK):
        part = coords[i : i + CHUNK]
        params = {
            "latitude": ",".join(f"{la:.4f}" for la, _ in part),
            "longitude": ",".join(f"{lo:.4f}" for _, lo in part),
            "hourly": "pm2_5,pm10",
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": TZ,
        }
        r = requests.get(URL, params=params, headers={"User-Agent": UA}, timeout=60)
        r.raise_for_status()
        out.extend(parse_batch(r.json(), len(part)))
        if i + CHUNK < len(coords):
            time.sleep(PAUSE)
    return out


def daily_means(times: list[str], values: list[float | None], min_hours: int = 18) -> dict:
    """Média por dia local. Dias com menos de `min_hours` horas válidas são descartados."""
    by_day: dict[str, list[float]] = {}
    for t, v in zip(times, values, strict=True):
        if v is not None:
            by_day.setdefault(t[:10], []).append(v)
    return {d: round(mean(v), 1) for d, v in by_day.items() if len(v) >= min_hours}
