import pytest

from dapra.classify import LEVELS, level_for, levels_payload, who_status


@pytest.mark.parametrize(
    ("pm25", "code"),
    [
        (0, 0),
        (15, 0),
        (15.1, 1),
        (25, 1),
        (25.1, 2),
        (37, 2),
        (37.1, 3),
        (50, 3),
        (50.1, 4),
        (400, 4),
    ],
)
def test_conama_506_boundaries(pm25, code):
    assert level_for(pm25).code == code


def test_who_status():
    assert who_status(10).startswith("dentro da diretriz")
    assert "IT-4" in who_status(20)
    assert "IT-3" in who_status(30)
    assert "IT-2" in who_status(45)
    assert "IT-1" in who_status(60)
    assert who_status(120).startswith("acima de todas")


def test_every_level_has_advice():
    assert [lv.code for lv in LEVELS] == [0, 1, 2, 3, 4]
    assert all(lv.everyone and lv.sensitive and lv.answer for lv in LEVELS)


def test_payload_thresholds_match_standard():
    assert [p["max"] for p in levels_payload()] == [15, 25, 37, 50, None]
