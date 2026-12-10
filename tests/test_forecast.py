from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsmodels")
pytest.importorskip("xgboost")

from croptally.forecast import daily_series, evaluate, features, fold


def test_missing_target_remains_missing_and_future_input_is_excluded():
    start = date(2024, 1, 1)
    reports = {start + timedelta(days=i): 1100 + i for i in range(70) if i != 35}
    beginning, actual, forward, indices = daily_series(reports, start + timedelta(days=60))
    assert len(actual) == 61
    assert np.isnan(actual[35])
    assert forward[35] == actual[34]
    assert features(forward, indices, beginning)[35, 0] == actual[34]


def test_gates_sparse_and_stale_series():
    cutoff = date(2025, 12, 15)
    assert evaluate({cutoff: 1200}, cutoff) == []
    assert evaluate({cutoff - timedelta(days=10): 1200}, cutoff) == []


def test_fold_targets_do_not_cross_the_end_of_the_fold():
    start = date(2024, 1, 1)
    actual = np.arange(500, dtype=float) + 1000 + np.random.default_rng(42).normal(size=500)
    indices = np.arange(500)
    targets, models = fold(actual, actual, indices, features(actual, indices, start.toordinal()), 7, 300, 370)
    assert targets[-1] == actual[369]
    assert len(models["Last observation"]) == len(targets)
