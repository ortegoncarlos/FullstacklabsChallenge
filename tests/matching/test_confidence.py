import pytest

from ridgeline.matching.matcher import DESCRIPTION_CAP, description_confidence


def test_clear_winner_gets_capped_score():
    assert description_confidence(1.0, 0.6) == pytest.approx(DESCRIPTION_CAP)


def test_close_runner_up_lowers_confidence():
    assert description_confidence(1.0, 0.97) < description_confidence(1.0, 0.93) < description_confidence(1.0, 0.6)


def test_tie_halves_confidence():
    assert description_confidence(0.9, 0.9) == pytest.approx(DESCRIPTION_CAP * 0.9 * 0.5)


def test_confidence_stays_in_range():
    for best, second in [(0.0, 0.0), (1.08, 1.0), (0.6, 0.0)]:
        assert 0.0 <= description_confidence(best, second) <= 1.0
