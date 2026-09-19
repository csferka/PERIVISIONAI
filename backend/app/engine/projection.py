"""Trend projection (design §7 stage 4, D10).

Ordinary least squares on (gestational week, value) per metric, projected to
`current_week + horizon_weeks`, with a prediction interval that widens away from the data:

    se(x) = sigma * sqrt(1 + 1/n + (x - x_mean)^2 / Sxx),   band = yhat ± z * se(x)

sigma is the fit's residual standard error, floored at a per-metric measurement noise
(rules.yaml) — a perfect fit through three points must not produce a zero-width band.

Deliberately simple and explainable ("a linear fit is honest and takes an hour"). The
result is informational: it never changes a zone.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.engine.config import Rules, load_rules
from app.engine.types import Zone


@dataclass(frozen=True)
class MeasuredPoint:
    week: float
    value: float


@dataclass(frozen=True)
class ProjectedPoint:
    week: float
    value: float
    low: float
    high: float
    zone: Zone | None  # zone of the point estimate under the clinical thresholds, if any


@dataclass(frozen=True)
class Crossing:
    zone: Zone
    threshold: float
    threshold_label: str
    week: float  # when the fitted line reaches the threshold


@dataclass(frozen=True)
class ThresholdLine:
    zone: Zone
    value: float
    label: str


@dataclass(frozen=True)
class SeriesProjection:
    metric: str
    label_uz: str
    unit: str
    measured: tuple[MeasuredPoint, ...]
    projectable: bool
    reason: str | None = None
    slope_per_week: float | None = None
    sigma: float | None = None
    projection: tuple[ProjectedPoint, ...] = field(default_factory=tuple)
    crossings: tuple[Crossing, ...] = field(default_factory=tuple)
    thresholds: tuple[ThresholdLine, ...] = field(default_factory=tuple)  # for chart guides


def _fit(points: Sequence[MeasuredPoint]) -> tuple[float, float, float, float, float]:
    """(slope, intercept, residual_se, x_mean, sxx)."""
    n = len(points)
    xs, ys = [p.week for p in points], [p.value for p in points]
    x_mean, y_mean = sum(xs) / n, sum(ys) / n
    sxx = sum((x - x_mean) ** 2 for x in xs)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys, strict=True)) / sxx
    intercept = y_mean - slope * x_mean
    sse = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys, strict=True))
    residual_se = math.sqrt(sse / (n - 2)) if n > 2 else 0.0
    return slope, intercept, residual_se, x_mean, sxx


def _zone_of(metric: str, value: float, rules: Rules) -> Zone | None:
    measure = rules.clinical_thresholds.get(metric)
    if measure is None:
        return None
    for zone, band in ((Zone.RED, measure.red), (Zone.YELLOW, measure.yellow)):
        if band is not None and band.matches(round(value, 1)):
            return zone
    return Zone.GREEN


def _numeric_bounds(metric: str, rules: Rules) -> list[tuple[Zone, float, bool, str]]:
    """(zone, threshold, rising, band label) for each numeric band condition of the metric."""
    measure = rules.clinical_thresholds.get(metric)
    if measure is None:
        return []
    out = []
    for zone, band in ((Zone.RED, measure.red), (Zone.YELLOW, measure.yellow)):
        if band is None:
            continue
        for cond in band.any_of:
            if cond.gte is not None or cond.gt is not None:
                out.append(
                    (zone, float(cond.gte if cond.gte is not None else cond.gt), True, band.label)
                )
            elif cond.lt is not None or cond.lte is not None:
                out.append(
                    (zone, float(cond.lt if cond.lt is not None else cond.lte), False, band.label)
                )
            # categorical ("in") conditions have no line to draw or cross
    return out


def _crossings(
    metric: str, slope: float, intercept: float, last_week: float, end_week: float, rules: Rules
) -> list[Crossing]:
    """First week in (last_week, end_week] at which the fitted line enters each zone band."""
    if slope == 0:
        return []
    first: dict[Zone, tuple[float, float, str]] = {}
    for zone, threshold, rising, label in _numeric_bounds(metric, rules):
        if (slope > 0) != rising:
            continue
        week = (threshold - intercept) / slope
        if last_week < week <= end_week and (zone not in first or week < first[zone][0]):
            first[zone] = (week, threshold, label)
    return [
        Crossing(zone, threshold, label, round(week, 2))
        for zone, (week, threshold, label) in sorted(first.items(), key=lambda kv: -kv[0].rank)
    ]


def project_metric(
    metric: str,
    points: Sequence[MeasuredPoint],
    current_week: float,
    rules: Rules | None = None,
) -> SeriesProjection:
    rules = rules or load_rules()
    cfg = rules.projection
    meta = cfg.metrics[metric]
    points = tuple(sorted(points, key=lambda p: p.week))
    base = {
        "metric": metric,
        "label_uz": meta.label_uz,
        "unit": meta.unit,
        "measured": points,
        "thresholds": tuple(
            ThresholdLine(zone, value, label)
            for zone, value, _, label in _numeric_bounds(metric, rules)
        ),
    }

    if len(points) < cfg.min_points:
        return SeriesProjection(**base, projectable=False, reason="not_enough_measurements")
    if points[-1].week - points[0].week < float(cfg.min_span_weeks):
        return SeriesProjection(**base, projectable=False, reason="measurements_too_close")

    slope, intercept, residual_se, x_mean, sxx = _fit(points)
    sigma = max(residual_se, float(meta.min_sigma))
    z, n = float(cfg.confidence_z), len(points)
    last_week = points[-1].week
    end_week = max(current_week, last_week) + cfg.horizon_weeks

    # Anchor at the last measurement, then one point per whole week to the horizon.
    weeks = [last_week] + [
        float(w) for w in range(math.floor(last_week) + 1, math.floor(end_week) + 1)
    ]
    projection = []
    for w in weeks:
        value = intercept + slope * w
        half = z * sigma * math.sqrt(1 + 1 / n + (w - x_mean) ** 2 / sxx)
        projection.append(
            ProjectedPoint(
                week=round(w, 2),
                value=round(value, 1),
                low=round(value - half, 1),
                high=round(value + half, 1),
                zone=_zone_of(metric, value, rules),
            )
        )
    return SeriesProjection(
        **base,
        projectable=True,
        slope_per_week=round(slope, 3),
        sigma=round(sigma, 2),
        projection=tuple(projection),
        crossings=tuple(_crossings(metric, slope, intercept, last_week, end_week, rules)),
    )


def project(
    series: dict[str, Sequence[MeasuredPoint]], current_week: float, rules: Rules | None = None
) -> list[SeriesProjection]:
    """One projection per configured metric, in rules.yaml order."""
    rules = rules or load_rules()
    return [
        project_metric(metric, series.get(metric, ()), current_week, rules)
        for metric in rules.projection.metrics
    ]
