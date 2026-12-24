from datetime import UTC, datetime, timedelta
from pathlib import Path

from dapra import inpe

SAMPLE = (Path(__file__).parent / "fixtures" / "inpe_sample.csv").read_text(encoding="utf-8")


def test_parse_keeps_only_rondonia():
    fires = inpe.parse_csv(SAMPLE)
    assert len(fires) == 6
    assert fires[0]["time"].tzinfo is UTC
    assert fires[0]["lat"] == -9.55973


def test_haversine_known_distance():
    # Porto Velho -> Vilhena, ~ 600 km em linha reta
    d = inpe.haversine_km(-8.7619, -63.9039, -12.7406, -60.1458)
    assert 590 < d < 610
    assert inpe.haversine_km(-10, -60, -10, -60) == 0


def test_count_near_uses_radius():
    fires = inpe.parse_csv(SAMPLE)
    # três focos agrupados em ~(-11.94, -63.52); Porto Velho está longe de todos
    assert inpe.count_near(fires, -11.94, -63.52, 5) == 2
    assert inpe.count_near(fires, -11.94, -63.52, 50) >= 3
    assert inpe.count_near(fires, -8.7619, -63.9039, 50) == 0


def test_within_hours_window():
    now = datetime(2026, 12, 2, 0, 0, tzinfo=UTC)
    fires = [
        {"time": now - timedelta(hours=1)},
        {"time": now - timedelta(hours=24)},
        {"time": now - timedelta(hours=30)},
        {"time": now + timedelta(hours=1)},
    ]
    assert len(inpe.within_hours(fires, now, 24)) == 1
