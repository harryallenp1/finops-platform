
import pytest

from core.workload import simulate_workload

def test_low_workload():
    result = simulate_workload(
        1000000, 0.0416
    )

    assert result["instances"] == 2
    assert result["monthly_cost"] == 60.74

def test_medium_workload():
    result = simulate_workload(
        8000000, 0.0416
    )

    assert result["instances"] == 3

def test_high_workload():
    result = simulate_workload(
        25000000, 0.0416
    )

    assert result["instances"] == 8
    assert result["monthly_cost"] == 242.94

def test_invalid_workload():
    with pytest.raises(ValueError):
        simulate_workload(-100, 0.0416)