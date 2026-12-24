"""Pipeline: baixa as fontes, calcula e grava os JSONs que o site lê.

    python -m dapra.build

Se uma fonte falhar, mantém o último dado bom dela (de latest.json) e o campo
`*_updated_at` continua com a data antiga, para o site mostrar "atualizado em ..." de verdade.
"""

import csv
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import classify, inpe, openmeteo

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("DAPRA_OUT_DIR", ROOT / "docs" / "data"))
MUNICIPIOS = ROOT / "data" / "municipios.csv"
HISTORY = ROOT / "data" / "history.csv"
TZ = ZoneInfo(openmeteo.TZ)
HISTORY_DAYS_PUBLISHED = 30
FIRES_MAP_LIMIT = 3000


def load_municipios(path: Path = MUNICIPIOS) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [
            {"code": r["codigo"], "name": r["nome"], "lat": float(r["lat"]), "lon": float(r["lon"])}
            for r in csv.DictReader(fh)
        ]


def _round(v: float | None) -> float | None:
    return None if v is None else round(v, 1)


def city_air(series: dict, now: datetime) -> dict:
    """Resumo de um município a partir da série horária (hora local) da Open-Meteo.

    O nível usa a média de 24 h do dia local (parte já observada/modelada + previsão),
    que é a forma do padrão CONAMA. `days` traz hoje + 3 dias seguintes.
    """
    times, pm25, pm10 = series["time"], series["pm2_5"], series["pm10"]
    local = now.astimezone(TZ)
    today = local.strftime("%Y-%m-%d")
    hour_key = local.strftime("%Y-%m-%dT%H:00")
    means = openmeteo.daily_means(times, pm25)

    idx = {t: i for i, t in enumerate(times)}
    i_now = idx.get(hour_key)
    current = None
    if i_now is not None and pm25[i_now] is not None:
        current = {"time": hour_key, "pm25": _round(pm25[i_now]), "pm10": _round(pm10[i_now])}

    days = []
    for d in sorted(k for k in means if k >= today)[:4]:
        vals = [(t, v) for t, v in zip(times, pm25, strict=True) if t[:10] == d and v is not None]
        peak_t, peak_v = max(vals, key=lambda tv: tv[1])
        lv = classify.level_for(means[d])
        days.append(
            {
                "date": d,
                "mean": means[d],
                "level": lv.code,
                "peak": _round(peak_v),
                "peak_hour": peak_t[11:16],
            }
        )

    start = f"{today}T00:00"
    i0 = idx.get(start, 0)
    hourly = {
        "start": times[i0],
        "pm25": [_round(v) for v in pm25[i0 : i0 + 96]],
        "pm10": [_round(v) for v in pm10[i0 : i0 + 96]],
    }
    today_info = days[0] if days and days[0]["date"] == today else None
    return {
        "now": current,
        "today": today_info,
        "level": today_info["level"] if today_info else None,
        "who": classify.who_status(today_info["mean"]) if today_info else None,
        "days": days,
        "hourly": hourly,
        "past_means": {d: m for d, m in means.items() if d < today},
    }


def merge_history(path: Path, new: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """history.csv (date,codigo,pm25_mean): acumula dias completos; o dado novo vence."""
    hist: dict[str, dict[str, float]] = {}
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                hist.setdefault(r["codigo"], {})[r["date"]] = float(r["pm25_mean"])
    for code, days in new.items():
        hist.setdefault(code, {}).update(days)
    rows = sorted((d, c, v) for c, days in hist.items() for d, v in days.items())
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "codigo", "pm25_mean"])
        w.writerows(rows)
    return hist


def load_prev(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def assemble(
    munis: list[dict],
    air: list[dict] | None,
    fires: list[dict] | None,
    prev: dict | None,
    now: datetime,
) -> dict:
    """Monta latest.json. `air`/`fires` None = fonte indisponível: reaproveita `prev`."""
    stamp = now.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")
    prev_cities = {c["code"]: c for c in (prev or {}).get("cities", [])}
    if air is None and not prev_cities:
        raise RuntimeError("Open-Meteo indisponível e não há dado anterior")

    cities = []
    for i, m in enumerate(munis):
        old = prev_cities.get(m["code"], {})
        c = {"code": m["code"], "name": m["name"], "lat": m["lat"], "lon": m["lon"]}
        if air is not None:
            c.update(city_air(air[i], now))
        else:
            c.update({k: old.get(k) for k in ("now", "today", "level", "who", "days", "hourly")})
            c["past_means"] = old.get("past_means", {})
        if fires is not None:
            c["fires_24h"] = inpe.count_near(fires, m["lat"], m["lon"])
        else:
            c["fires_24h"] = old.get("fires_24h")
        cities.append(c)

    return {
        "generated_at": stamp,
        "air_updated_at": stamp if air is not None else (prev or {}).get("air_updated_at"),
        "fires_updated_at": stamp if fires is not None else (prev or {}).get("fires_updated_at"),
        "radius_km": inpe.RADIUS_KM,
        "levels": classify.levels_payload(),
        "cities": cities,
    }


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main() -> int:
    now = datetime.now(UTC)
    munis = load_municipios()
    prev = load_prev(OUT / "latest.json")

    air = fires = None
    try:
        air = openmeteo.fetch([(m["lat"], m["lon"]) for m in munis])
    except Exception as e:  # fonte fora do ar: segue com o dado anterior
        print(f"AVISO Open-Meteo falhou: {e}", file=sys.stderr)
    try:
        fires = inpe.fetch_last_24h(now)
    except Exception as e:
        print(f"AVISO INPE falhou: {e}", file=sys.stderr)

    data = assemble(munis, air, fires, prev, now)
    write_json(OUT / "latest.json", data)

    if air is not None:
        hist = merge_history(HISTORY, {c["code"]: c["past_means"] for c in data["cities"]})
        cutoff = sorted({d for days in hist.values() for d in days})[-HISTORY_DAYS_PUBLISHED:][0]
        write_json(
            OUT / "history.json",
            {c: {d: v for d, v in days.items() if d >= cutoff} for c, days in hist.items()},
        )
    if fires is not None:
        write_json(
            OUT / "fires.json",
            {
                "updated_at": data["fires_updated_at"],
                "points": [
                    [round(f["lat"], 3), round(f["lon"], 3), f["time"].strftime("%H:%MZ")]
                    for f in fires[:FIRES_MAP_LIMIT]
                ],
            },
        )

    n = len(data["cities"])
    lv = [c["level"] for c in data["cities"] if c["level"] is not None]
    print(
        f"{n} municípios; ar={'ok' if air else 'anterior'}; focos={'ok' if fires else 'anterior'}"
    )
    print("níveis hoje:", {k: lv.count(k) for k in sorted(set(lv))})
    return 0


if __name__ == "__main__":
    sys.exit(main())
