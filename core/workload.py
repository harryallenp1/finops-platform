
"""Module 6 - Cloud Workload Simulator."""

import math

from core.estimator import load_price_book, find_price
from core.scenarios import HOURS_PER_MONTH

def get_ec2_price(
    instance_type="t3.medium",
    region="us-east-1",
    book=None
):
    """Reuse Module 4 pricing lookup."""

    if book is None:
        book = load_price_book()

    match = find_price(
        book,
        "AmazonEC2",
        region,
        "Hrs",
        {
            "instanceType": instance_type,
            "operatingSystem": "Linux",
            "tenancy": "Shared"
        },
        "OnDemand"
    )

    if match is None:
        raise ValueError(
            f"No price found for {instance_type}"
        )

    return match

def simulate_workload(
    requests,
    hourly_price,
    capacity=3500000,
    min_instances=2,
    hours=HOURS_PER_MONTH
):
    """Calculate required infrastructure and cost."""

    if requests < 0 or hourly_price < 0:
        raise ValueError("Inputs cannot be negative.")

    if capacity <= 0 or min_instances < 1:
        raise ValueError("Invalid capacity settings.")

    if hours <= 0:
        raise ValueError("Hours must be positive.")

    required_instances = max(
        min_instances,
        math.ceil(requests / capacity)
    )

    monthly_cost = (
        required_instances * hourly_price * hours
    )

    return {
        "requests": requests,
        "instances": required_instances,
        "hourly_cost": round(
            required_instances * hourly_price, 4
        ),
        "monthly_cost": round(monthly_cost, 2),
        "annual_cost": round(monthly_cost * 12, 2)
    }