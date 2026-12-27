"""Unit tests for the reproducible synthetic spoilage dataset generator."""

import pytest

from ml.dataset_generator import generate_synthetic_spoilage_dataset
from ml.schema import FEATURE_NAMES, PRODUCT_PROFILES


def test_dataset_is_deterministic_and_complete() -> None:
    df1 = generate_synthetic_spoilage_dataset(n_samples=200, seed=11)
    df2 = generate_synthetic_spoilage_dataset(n_samples=200, seed=11)

    assert df1.equals(df2)
    assert len(df1) == 200
    assert not df1.isna().any().any()
    assert set(FEATURE_NAMES).issubset(set(df1.columns))
    assert df1["target_risk_score"].between(0.0, 100.0).all()
    assert set(df1["product_code"].unique()) == {
        float(profile.code) for profile in PRODUCT_PROFILES.values()
    }


def test_dataset_rejects_too_few_samples() -> None:
    with pytest.raises(ValueError):
        generate_synthetic_spoilage_dataset(n_samples=10)
