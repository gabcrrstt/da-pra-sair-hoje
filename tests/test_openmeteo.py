import json
from pathlib import Path

import pytest

from dapra import openmeteo

FIX = Path(__file__).parent / "fixtures"


def test_parse_batch_keeps_order():
    payload = json.loads((FIX / "openmeteo_2coords.json").read_text())
    out = openmeteo.parse_batch(payload, 2)
    assert len(out) == 2
    assert len(out[0]["time"]) == len(out[0]["pm2_5"]) == len(out[0]["pm10"]) == 72
    assert out[0]["time"][0].endswith("T00:00")


def test_parse_batch_wrong_size():
    payload = json.loads((FIX / "openmeteo_2coords.json").read_text())
    with pytest.raises(ValueError):
        openmeteo.parse_batch(payload, 3)


def test_parse_batch_single_location_dict():
    one = json.loads((FIX / "openmeteo_2coords.json").read_text())[0]
    assert len(openmeteo.parse_batch(one, 1)) == 1


def test_daily_means_drops_incomplete_days():
    times = [f"2026-01-01T{h:02d}:00" for h in range(24)] + ["2026-01-02T00:00"]
    values = [10.0] * 24 + [99.0]
    assert openmeteo.daily_means(times, values) == {"2026-01-01": 10.0}


def test_daily_means_ignores_none():
    times = [f"2026-01-01T{h:02d}:00" for h in range(24)]
    values = [None] * 6 + [20.0] * 18
    assert openmeteo.daily_means(times, values) == {"2026-01-01": 20.0}
