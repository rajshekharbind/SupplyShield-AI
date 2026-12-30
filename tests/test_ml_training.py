"""Tests for spoilage ML training, evaluation metrics, and safe inference fallback."""
import logging
from pathlib import Path

import joblib
import numpy as np
import pytest

import ml.train as train_module
from ml.predictor import _load_bundle, predict_spoilage_risk
from ml.schema import FEATURE_NAMES
from ml.train import train_and_evaluate


def test_train_evaluate_and_predict_roundtrip(tmp_path: Path) -> None:
    report = train_and_evaluate(n_samples=400, seed=42, output_dir=tmp_path)
    assert report["dataset_type"] == "synthetic_demo"
    assert "ridge_baseline" in report["models"]
    assert "xgboost_regressor" in report["models"]
    assert report["models"]["xgboost_regressor"]["r2"] > 0.75
    assert report["models"]["xgboost_regressor"]["high_risk_auroc"] > 0.85

    model_path = tmp_path / "spoilage_model.joblib"
    assert model_path.exists()
    assert (tmp_path / "spoilage_metrics.json").exists()

    low_feat = {
        "product_code": 0.0,
        "temp_mean_c": 11.2,
        "temp_max_c": 12.0,
        "temp_excess_deg_hrs": 0.0,
        "humidity_mean_pct": 90.0,
        "humidity_deviation_pct": 0.0,
        "travel_hours": 4.0,
        "delay_hours": 0.0,
        "harvest_age_hours": 6.0,
        "reefer_fault": 0.0,
        "initial_grade_score": 1.0,
    }
    high_feat = {
        **low_feat,
        "temp_mean_c": 22.0,
        "temp_max_c": 25.0,
        "temp_excess_deg_hrs": 140.0,
        "humidity_mean_pct": 60.0,
        "humidity_deviation_pct": 25.0,
        "delay_hours": 10.0,
        "reefer_fault": 1.0,
    }

    low_pred = predict_spoilage_risk(low_feat, model_path=model_path)
    high_pred = predict_spoilage_risk(high_feat, model_path=model_path)

    assert high_pred["risk_score"] > low_pred["risk_score"] + 40.0
    assert low_pred["fallback_used"] is False
    assert low_pred["is_safety_guarantee"] is False
    assert high_pred["is_safety_guarantee"] is False

    # Missing model path must gracefully fall back to heuristic scorer
    fallback = predict_spoilage_risk(high_feat, model_path=tmp_path / "missing.joblib")
    assert fallback["model_version"] == "heuristic-v0.1"
    assert fallback["is_safety_guarantee"] is False


@pytest.mark.parametrize("case", ["missing", "corrupt", "invalid_bundle"])
def test_fallback_warns_once_per_load(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    path = tmp_path / "spoilage_model.joblib"
    if case == "corrupt":
        path.write_bytes(b"not a joblib file")
    elif case == "invalid_bundle":
        joblib.dump({}, path)

    features = dict.fromkeys(FEATURE_NAMES, 0.0)
    caplog.set_level(logging.WARNING, logger="ml.predictor")
    for _ in range(2):
        result = predict_spoilage_risk(features, model_path=path)
        assert result["fallback_used"] is True
        assert result["model_version"] == "heuristic-v0.1"

    records = [r for r in caplog.records if r.name == "ml.predictor"]
    assert len(records) == 1
    warning = records[0]
    assert warning.levelno == logging.WARNING
    assert warning.model_path == str(path)
    assert warning.fallback_used is True
    assert warning.load_error
    if case == "missing":
        assert "FileNotFoundError" in warning.load_error

    caplog.clear()
    _load_bundle.cache_clear()
    predict_spoilage_risk(features, model_path=path)
    assert sum(r.name == "ml.predictor" for r in caplog.records) == 1


def test_predict_missing_features() -> None:
    #Verify that missing features raise a ValueError
    features = {
        "product_code": 0.0,
        "temp_mean_c": 12.0,
        "delay_hours": 5.0,
    }
    expected_missing = [
            "temp_max_c",
            "temp_excess_deg_hrs",
            "humidity_mean_pct",
            "humidity_deviation_pct",
            "travel_hours",
            "harvest_age_hours",
            "reefer_fault",
            "initial_grade_score",
        ]
    with pytest.raises(ValueError) as exc_info:
        predict_spoilage_risk(features)
    error_message = str(exc_info.value)
    for feature_name in expected_missing:
        assert feature_name in error_message

def test_catboost_marked_unavailable_when_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(train_module, "CatBoostRegressor", None)
    report = train_and_evaluate(n_samples=400, seed=42, output_dir=tmp_path)
    assert report["models"]["catboost_regressor"] == {"available": False}
    assert "fit_runtime_seconds" in report["models"]["ridge_baseline"]
    assert "fit_runtime_seconds" in report["models"]["xgboost_regressor"]


def test_catboost_comparison_with_fake_estimator(tmp_path: Path, monkeypatch) -> None:
    class FakeCatBoost:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def fit(self, X, y):
            self.mean_ = float(np.mean(y))
            return self

        def predict(self, X):
            return np.full(len(X), self.mean_)

    monkeypatch.setattr(train_module, "CatBoostRegressor", FakeCatBoost)
    report = train_and_evaluate(n_samples=400, seed=42, output_dir=tmp_path)
    catboost = report["models"]["catboost_regressor"]
    assert catboost["available"] is True
    assert "rmse" in catboost
    assert "fit_runtime_seconds" in catboost
    assert report["selected_model"] in {"xgb-synthetic-v0.1", "ridge-synthetic-v0.1"}