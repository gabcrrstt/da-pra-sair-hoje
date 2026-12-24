import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dapra import build

FIX = Path(__file__).parent / "fixtures"
MUNIS = [
    {"code": "1100205", "name": "Porto Velho", "lat": -8.7619, "lon": -63.9039},
    {"code": "1100304", "name": "Vilhena", "lat": -12.7406, "lon": -60.1458},
]


def series():
    payload = json.loads((FIX / "openmeteo_2coords.json").read_text())
    from dapra import openmeteo

    return openmeteo.parse_batch(payload, 2)


def synthetic(n_days=7, pm=10.0):
    times, vals = [], []
    for d in range(n_days):
        for h in range(24):
            times.append(f"2026-12-{20 + d:02d}T{h:02d}:00")
            vals.append(pm + (30 if (d == 4 and h == 15) else 0))
    return {"time": times, "pm2_5": vals, "pm10": [v * 1.5 for v in vals]}


NOW = datetime(2026, 12, 24, 13, 26, tzinfo=UTC)  # 09:26 em Porto Velho


def test_city_air_today_and_days():
    r = build.city_air(synthetic(), NOW)
    assert r["now"] == {"time": "2026-12-24T09:00", "pm25": 10.0, "pm10": 15.0}
    assert r["today"]["date"] == "2026-12-24"
    assert r["today"]["mean"] == round((23 * 10 + 40) / 24, 1)
    assert r["today"]["peak"] == 40.0 and r["today"]["peak_hour"] == "15:00"
    assert r["level"] == r["today"]["level"] == 0  # 12,5 µg/m³: dentro da diretriz da OMS
    assert [d["date"] for d in r["days"]] == ["2026-12-24", "2026-12-25", "2026-12-26"]
    assert sorted(r["past_means"]) == ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"]
    assert len(r["hourly"]["pm25"]) == 72


def test_city_air_with_real_fixture():
    s = series()[0]
    now = datetime.fromisoformat(s["time"][30] + ":00-04:00")
    r = build.city_air(s, now)
    assert r["today"]["date"] == s["time"][30][:10]
    assert r["level"] in range(5)
    assert r["now"]["time"] == s["time"][30]


def test_assemble_fallback_keeps_previous_air():
    prev = build.assemble(MUNIS, [synthetic(), synthetic(pm=30)], [], None, NOW)
    later = datetime(2026, 12, 24, 16, 26, tzinfo=UTC)
    out = build.assemble(MUNIS, None, [], prev, later)
    assert out["air_updated_at"] == prev["air_updated_at"] == "2026-12-24T13:26Z"
    assert out["fires_updated_at"] == "2026-12-24T16:26Z"
    assert out["cities"][1]["level"] == prev["cities"][1]["level"] == 2


def test_assemble_fires_fallback():
    prev = build.assemble(MUNIS, [synthetic(), synthetic()], [], None, NOW)
    out = build.assemble(MUNIS, [synthetic(), synthetic()], None, prev, NOW)
    assert out["cities"][0]["fires_24h"] == 0
    assert out["fires_updated_at"] == prev["fires_updated_at"]


def test_assemble_without_any_data_fails():
    with pytest.raises(RuntimeError):
        build.assemble(MUNIS, None, [], None, NOW)


def test_merge_history_accumulates_and_overrides(tmp_path):
    p = tmp_path / "h.csv"
    build.merge_history(p, {"1": {"2026-12-01": 10.0, "2026-12-02": 11.0}})
    h = build.merge_history(p, {"1": {"2026-12-02": 12.0, "2026-12-03": 13.0}})
    assert h["1"] == {"2026-12-01": 10.0, "2026-12-02": 12.0, "2026-12-03": 13.0}
    assert p.read_text().splitlines()[0] == "date,codigo,pm25_mean"


def test_municipios_csv_is_complete_and_inside_rondonia():
    munis = build.load_municipios()
    assert len(munis) == 52 and len({m["code"] for m in munis}) == 52
    assert all(-13.8 < m["lat"] < -7.9 and -66.9 < m["lon"] < -59.7 for m in munis)
    pv = next(m for m in munis if m["name"] == "Porto Velho")
    assert abs(pv["lat"] + 8.76) < 0.1
