"""Tests for spoilage ML training, evaluation metrics, and safe inference fallback."""

from pathlib import Path

import pytest

from ml.predictor import predict_spoilage_risk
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
    assert low_pred["is_safety_guarantee"] is False
    assert high_pred["is_safety_guarantee"] is False

    # Missing model path must gracefully fall back to heuristic scorer
    fallback = predict_spoilage_risk(high_feat, model_path=tmp_path / "missing.joblib")
    assert fallback["model_version"] == "heuristic-v0.1"
    assert fallback["is_safety_guarantee"] is False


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

