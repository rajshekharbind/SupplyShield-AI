"""Inference wrapper with trained-artifact loading and safe heuristic fallback."""

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ml.heuristic import SAFETY_NOTICE, compute_heuristic_risk
from ml.schema import FEATURE_NAMES, score_to_risk_level
from ml.train import DEFAULT_MODEL_PATH

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _load_bundle(model_path_str: str) -> dict[str, Any] | None:
    """Log once per failed load, caching both successful and fallback results."""
    try:
        bundle = joblib.load(Path(model_path_str))
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
    else:
        if isinstance(bundle, dict) and "model" in bundle:
            return bundle
        reason = "Invalid artifact: expected a dictionary with a model key"

    logger.warning(
        "Using heuristic spoilage risk for %s: %s",
        model_path_str,
        reason,
        extra={"model_path": model_path_str, "load_error": reason, "fallback_used": True},
    )
    return None


def get_active_model_info(*, model_path: Path | None = None) -> dict[str, Any]:
    """Return metadata for the active spoilage-risk model or heuristic fallback."""
    resolved_path = DEFAULT_MODEL_PATH if model_path is None else model_path
    bundle = _load_bundle(str(resolved_path))
    if bundle is None:
        return {
            "model_version": "heuristic-v0.1",
            "dataset_type": "synthetic_demo",
            "is_fallback": True,
            "is_safety_guarantee": False,
            "feature_names": list(FEATURE_NAMES),
            "disclaimer": SAFETY_NOTICE,
        }

    raw_features = bundle.get("feature_names")
    feature_names = (
        [str(name) for name in raw_features]
        if isinstance(raw_features, (list, tuple))
        else list(FEATURE_NAMES)
    )
    return {
        "model_version": str(bundle.get("model_version", "ml-v0.1")),
        "dataset_type": str(bundle.get("data_source", "synthetic_demo")),
        "is_fallback": False,
        "is_safety_guarantee": False,
        "feature_names": feature_names,
        "disclaimer": SAFETY_NOTICE,
    }


def predict_spoilage_risk(
    features: dict[str, float],
    *,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Score relative spoilage risk using trained artifact or heuristic fallback."""
    missing_features = []
    for feature_name in FEATURE_NAMES:
        if feature_name not in features:
            missing_features.append(feature_name)
    if missing_features:
        raise ValueError(f"Missing features: {', '.join(missing_features)}")

    heuristic_out = compute_heuristic_risk(features)
    bundle = _load_bundle(str(model_path))
    if bundle is None:
        return {**heuristic_out, "fallback_used": True}

    model = bundle["model"]
    ordered = np.array([[float(features[name]) for name in FEATURE_NAMES]], dtype=float)
    pred = float(np.clip(model.predict(ordered)[0], 0.0, 100.0))
    risk_score = round(pred, 2)

    return {
        "risk_score": risk_score,
        "fallback_used": False,
        "risk_level": score_to_risk_level(risk_score),
        "estimated_window_hours": heuristic_out["estimated_window_hours"],
        "model_version": str(bundle.get("model_version", "ml-v0.1")),
        "feature_contributions": heuristic_out["feature_contributions"],
        "is_safety_guarantee": False,
        "disclaimer": SAFETY_NOTICE,
    }
