
import pytest

from core.scaling import compare_scaling

def test_scaling_savings():
    result = compare_scaling(
        8, 2, 0.0416
    )

    assert result["fixed_cost"] == 262.94
    assert result["scaled_cost"] == 80.74
    assert result["savings"] == 182.21

def test_peak_workload():
    result = compare_scaling(
        8, 8, 0.0416
    )

    assert result["savings"] == 0

def test_insufficient_capacity():
    with pytest.raises(ValueError):
        compare_scaling(
            8, 10, 0.0416
        )