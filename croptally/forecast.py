import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from psycopg.types.json import Jsonb
from statsmodels.tsa.ar_model import AutoReg
from xgboost import XGBRegressor

from croptally.db import connect

HORIZONS = (1, 3, 7)
DEMO_DATE = date(2025, 10, 15)
VERSION = "ct-2026.1"
MODELS = ("Last observation", "Seasonal naive", "Autoregression", "XGBoost")
INTERVAL_LEVEL = 0.80


def daily_series(reports, cutoff):
    """Forward-fill lag inputs only. A target exists only on a real reporting day."""
    end = cutoff.toordinal()
    start = max(min(day.toordinal() for day in reports), end - 1095)
    actual = np.full(end - start + 1, np.nan)
    for day, price in reports.items():
        position = day.toordinal() - start
        if 0 <= position < len(actual):
            actual[position] = float(price)
    finite = np.isfinite(actual)
    indices = np.maximum.accumulate(np.where(finite, np.arange(len(actual)), -1))
    forward = np.where(indices < 0, np.nan, actual[np.maximum(indices, 0)])
    return start, actual, forward, indices


def features(forward, indices, start):
    rows = []
    for origin in range(len(forward)):
        if origin < 30 or not np.isfinite(forward[origin - 30]):
            rows.append([np.nan] * 11)
            continue
        calendar = date.fromordinal(start + origin)
        recent = forward[origin - 6:origin + 1]
        month = forward[origin - 29:origin + 1]
        rows.append([forward[origin], forward[origin - 1], forward[origin - 7],
                     forward[origin - 14], forward[origin - 30], recent.mean(), month.mean(),
                     month.std(), calendar.weekday(), calendar.month, origin - indices[origin]])
    return np.asarray(rows)


def fit_models(actual, forward, design, horizon, cutoff):
    history = forward[:cutoff + 1]
    try:
        stat = AutoReg(history[np.isfinite(history)], lags=[1, 7, 14], trend="c").fit().params
    except (ValueError, np.linalg.LinAlgError):
        stat = None
    if cutoff < horizon:
        return stat, None
    origins = np.arange(cutoff - horizon + 1)
    target = actual[origins + horizon]
    usable = np.isfinite(target) & np.isfinite(design[origins, 0])
    tree = None
    if usable.sum() >= 120:
        tree = XGBRegressor(n_estimators=72, max_depth=3, learning_rate=0.055, n_jobs=1,
                            random_state=42, objective="reg:squarederror")
        tree.fit(design[origins][usable], target[usable])
    return stat, tree


def predictions(fit, forward, design, origins, horizon):
    stat, tree = fit
    naive = forward[origins]
    seasonal = forward[origins + horizon - 7]
    forecasts = {"Last observation": naive, "Seasonal naive": seasonal}
    if stat is not None and np.all(np.isfinite(stat)):
        window = np.array([forward[origins - lag] for lag in range(13, -1, -1)]).T
        for _ in range(horizon):
            value = (stat[0] + stat[1] * window[:, -1] + stat[2] * window[:, -7]
                     + stat[3] * window[:, -14])
            window = np.column_stack((window[:, 1:], value))
        forecasts["Autoregression"] = window[:, -1]
    if tree is not None:
        forecasts["XGBoost"] = tree.predict(design[origins])
    return {model: np.maximum(values, 0) for model, values in forecasts.items()}


def score(actual, predictions):
    errors = np.abs(actual - predictions)
    return {"mae": round(float(errors.mean()), 2), "rmse": round(float(np.sqrt((errors ** 2).mean())), 2),
            "smape": round(float((200 * errors / (actual + np.abs(predictions))).mean()), 2),
            "n": len(actual)}


def fold(actual, forward, indices, design, h, start, stop):
    origins = np.arange(max(30, start), min(stop - h, len(actual) - h))
    origins = origins[np.isfinite(actual[origins + h]) & np.isfinite(design[origins, 0])
                      & (origins - indices[origins] <= 7)]
    if len(origins) < 20:
        return np.array([]), {}
    fit = fit_models(actual, forward, design, h, max(0, start - 1))
    return actual[origins + h], predictions(fit, forward, design, origins, h)


def evaluate(reports, cutoff):
    previous = {day: price for day, price in reports.items() if day <= cutoff}
    if not previous or (cutoff - max(previous)).days > 7:
        return []
    if sum(day > cutoff - timedelta(days=365) for day in previous) < 180:
        return []
    start, actual, forward, indices = daily_series(previous, cutoff)
    design = features(forward, indices, start)
    n = len(forward)
    if n < 395:
        return []
    result = []
    digest = hashlib.sha256(json.dumps(sorted((day.isoformat(), float(price)) for day, price in previous.items())).encode()).hexdigest()[:12]
    for h in HORIZONS:
        validation = [fold(actual, forward, indices, design, h, n - left, n - right)
                      for left, right in ((275, 215), (215, 155))]
        observed_cal, cal = fold(actual, forward, indices, design, h, n - 155, n - 85)
        observed_test, test = fold(actual, forward, indices, design, h, n - 85, n)
        if len(observed_cal) < 30 or len(observed_test) < 30:
            continue
        available = [model for model in MODELS if model in cal and model in test
                     and all(model in estimates for _, estimates in validation)]
        if "Last observation" not in available or "Seasonal naive" not in available:
            continue
        validation_mae = {model: [score(observed, estimates[model])["mae"]
                                  for observed, estimates in validation] for model in available}
        baseline = min(MODELS[:2], key=lambda model: np.mean(validation_mae[model]))
        expected = {model: score(observed_test, test[model]) for model in available}
        challengers = [model for model in available if model not in MODELS[:2]
                       and expected[model]["mae"] < expected[baseline]["mae"]
                       and sum(a < b for a, b in zip(validation_mae[model], validation_mae[baseline], strict=True))
                       > len(validation) / 2]
        selected = min(challengers, key=lambda model: np.mean(validation_mae[model]), default=baseline)
        residuals = np.sort(np.abs(observed_cal - cal[selected]))
        quantile_index = min(len(residuals) - 1, int(np.ceil((len(residuals) + 1) * INTERVAL_LEVEL)) - 1)
        radius = float(residuals[quantile_index])
        fresh = predictions(fit_models(actual, forward, design, h, n - 1), forward, design, np.array([n - 1]), h)
        if selected not in fresh:
            continue
        forecast = float(fresh[selected][0])
        metrics = {"selected": expected[selected], "models": expected, "baseline": baseline,
                   "validation_mae": validation_mae, "interval_target": INTERVAL_LEVEL,
                   "interval_coverage": round(float((np.abs(observed_test - test[selected]) <= radius).mean()), 4),
                   "calibration_count": len(observed_cal), "latest_observed": float(previous[max(previous)])}
        result.append((h, selected, f"{VERSION}-{digest}", max(previous), round(forecast, 2),
                       round(max(forecast - radius, 0), 2), round(forecast + radius, 2), metrics))
    return result


def publish(cutoff, retrospective=False):
    with connect() as conn:
        rows = conn.execute(
            """WITH eligible AS (
                   SELECT district, market, commodity, variety, grade FROM curated_prices
                   WHERE observed_on <= %s AND observed_on > %s
                   GROUP BY district, market, commodity, variety, grade
                   HAVING count(*) >= 180 AND max(observed_on) >= %s
                   AND (%s OR bool_or(source='official' AND observed_on >= %s))
               ) SELECT p.* FROM curated_prices p JOIN eligible e
                 USING (district, market, commodity, variety, grade)
               WHERE p.observed_on BETWEEN %s AND %s ORDER BY p.observed_on""",
            (cutoff, cutoff - timedelta(days=365), cutoff - timedelta(days=7), retrospective,
             cutoff - timedelta(days=7), cutoff - timedelta(days=1095),
             cutoff + timedelta(days=max(HORIZONS)) if retrospective else cutoff),
        ).fetchall()
    series = defaultdict(dict)
    for row in rows:
        key = tuple(row[field] for field in ("district", "market", "commodity", "variety", "grade"))
        series[key][row["observed_on"]] = row["modal"]
    forecasts = []
    for key, reports in series.items():
        for h, model, version, latest, price, low, high, metrics in evaluate(reports, cutoff):
            actual = reports.get(cutoff + timedelta(days=h)) if retrospective else None
            forecasts.append((*key, cutoff, h, model, version, latest, price, low, high,
                              actual, Jsonb(metrics)))
    with connect() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(77461303)")
        cursor.execute("DELETE FROM forecasts WHERE as_of=%s", (cutoff,))
        cursor.executemany(
            """INSERT INTO forecasts (district, market, commodity, variety, grade, as_of, horizon, model,
                      model_version, latest_input, price, lower_bound, upper_bound, holdout_actual, metrics)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", forecasts,
        )
    print(f"Published {len(forecasts)} horizons for {len(series)} candidate series on {cutoff}.")
