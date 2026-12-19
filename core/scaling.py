
"""Module 12 - Infrastructure Scaling Analysis."""

from core.scenarios import HOURS_PER_MONTH

def compare_scaling(
    fixed_instances,
    required_instances,
    hourly_price,
    min_instances=2,
    max_instances=8,
    load_balancer_cost=20.0
):
    if min_instances < 1 or max_instances < min_instances:
        raise ValueError("Invalid scaling limits.")

    if hourly_price < 0 or load_balancer_cost < 0:
        raise ValueError("Costs cannot be negative.")

    scaled_instances = max(
        min_instances,
        required_instances
    )

    if scaled_instances > max_instances:
        raise ValueError(
            "Maximum scaling capacity is insufficient."
        )

    if fixed_instances < required_instances:
        raise ValueError(
            "Fixed infrastructure has insufficient capacity."
        )

    fixed_cost = (
        fixed_instances
        * hourly_price
        * HOURS_PER_MONTH
        + load_balancer_cost
    )

    scaled_cost = (
        scaled_instances
        * hourly_price
        * HOURS_PER_MONTH
        + load_balancer_cost
    )

    savings = fixed_cost - scaled_cost

    percentage = (
        savings / fixed_cost * 100
        if fixed_cost else 0
    )

    return {
        "fixed_instances": fixed_instances,
        "scaled_instances": scaled_instances,
        "fixed_cost": round(fixed_cost, 2),
        "scaled_cost": round(scaled_cost, 2),
        "savings": round(savings, 2),
        "savings_percentage": round(percentage, 2)
    }