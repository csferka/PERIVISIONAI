import pytest

from app.engine import Zone, load_rules
from app.engine.projection import MeasuredPoint as P
from app.engine.projection import project, project_metric

NILUFAR = [P(23, 118), P(27, 126), P(31, 134)]


def test_nilufar_crosses_red_at_week_34() -> None:
    """Design §14 money slide: 118 → 126 → 134 crosses 140 at week 34."""
    r = project_metric("bp_systolic", NILUFAR, current_week=31.3)

    assert r.projectable and r.slope_per_week == 2.0
    [crossing] = r.crossings  # already Yellow at the last point, so only Red is ahead
    assert (crossing.zone, crossing.threshold, crossing.week) == (Zone.RED, 140.0, 34.0)
    by_week = {p.week: p for p in r.projection}
    assert by_week[34.0].value == 140.0 and by_week[34.0].zone is Zone.RED
    assert by_week[33.0].zone is Zone.YELLOW


def test_projection_starts_at_last_measurement_and_covers_horizon() -> None:
    r = project_metric("bp_systolic", NILUFAR, current_week=31.3)
    weeks = [p.week for p in r.projection]

    assert weeks[0] == 31 and r.projection[0].value == 134.0
    assert weeks[-1] == 35  # floor(31.3 + 4)
    assert weeks == sorted(weeks)


def test_band_widens_and_never_collapses_on_a_perfect_fit() -> None:
    r = project_metric("bp_systolic", NILUFAR, current_week=31.3)
    widths = [p.high - p.low for p in r.projection]

    assert r.sigma == 4.0  # residuals are 0: the measurement-noise floor applies
    assert all(w > 0 for w in widths)
    assert widths == sorted(widths) and widths[-1] > widths[0]
    for p in r.projection:
        assert p.low < p.value < p.high


def test_noisy_series_uses_its_own_residual_error() -> None:
    noisy = [P(20, 110), P(22, 124), P(24, 112), P(26, 128), P(28, 116)]
    r = project_metric("bp_systolic", noisy, current_week=28)
    assert r.sigma > 4.0


def test_falling_hemoglobin_crosses_downward_thresholds() -> None:
    r = project_metric("hemoglobin", [P(20, 120), P(24, 114), P(28, 108)], current_week=28)

    zones = {x.zone: x.week for x in r.crossings}
    assert Zone.RED not in zones  # 90 is not reached within 4 weeks
    assert Zone.YELLOW not in zones  # already below 110 at week 28
    r2 = project_metric("hemoglobin", [P(20, 126), P(24, 120), P(28, 114)], current_week=28)
    assert [x.zone for x in r2.crossings] == [Zone.YELLOW]
    assert r2.crossings[0].week == pytest.approx(30.67, abs=0.01)


def test_flat_or_improving_trend_has_no_crossings() -> None:
    flat = project_metric("bp_systolic", [P(20, 120), P(24, 120), P(28, 120)], current_week=28)
    falling = project_metric("bp_systolic", [P(20, 138), P(24, 130), P(28, 122)], 28)
    assert flat.crossings == () and falling.crossings == ()


@pytest.mark.parametrize(
    ("points", "reason"),
    [
        ([], "not_enough_measurements"),
        ([P(30, 130)], "not_enough_measurements"),
        ([P(30, 130), P(31, 132)], "measurements_too_close"),
    ],
)
def test_too_little_data_is_not_projected(points: list[P], reason: str) -> None:
    r = project_metric("bp_systolic", points, current_week=31)
    assert not r.projectable and r.reason == reason and r.projection == ()


def test_weight_is_projected_without_zone_bands() -> None:
    r = project_metric("weight_kg", [P(23, 63.5), P(27, 65.9), P(31, 68.4)], current_week=31)
    assert r.projectable and r.crossings == ()
    assert all(p.zone is None for p in r.projection)  # thresholds apply to weekly gain only


def test_project_returns_every_configured_metric_in_order() -> None:
    results = project({"bp_systolic": NILUFAR}, current_week=31)
    assert [r.metric for r in results] == list(load_rules().projection.metrics)
    assert [r.projectable for r in results] == [True, False, False, False]


def test_projection_is_deterministic() -> None:
    assert project_metric("bp_systolic", NILUFAR, 31.3) == project_metric(
        "bp_systolic", list(reversed(NILUFAR)), 31.3
    )
