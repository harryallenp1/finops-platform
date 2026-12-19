
"""Module 10 - Resource Utilization and Rightsizing."""

import pandas as pd

from core.workload import get_ec2_price
from core.estimator import load_price_book
from core.scenarios import HOURS_PER_MONTH


def summarize_utilization(df):
    """Summarize historical utilization by instance."""

    summary = df.groupby(
        [
            "Instance",
            "InstanceType",
            "Region",
            "AlternativeType"
        ],
        as_index=False
    ).agg(
        AvgCPU=("CPU", "mean"),
        AvgMemory=("Memory", "mean"),
        MaxPeakCPU=("PeakCPU", "max"),
        MaxNetwork=("Network", "max"),
        MaxDisk=("Disk", "max"),
        Observations=("CPU", "count")
    )

    return summary


def classify_resource(row):
    """Identify potential rightsizing opportunities."""

    if (
        row["AvgCPU"] <= 20
        and row["AvgMemory"] <= 35
        and row["MaxPeakCPU"] < 50
        and row["MaxNetwork"] <= 40
        and row["MaxDisk"] <= 40
        and row["Observations"] >= 5
    ):
        return "Potentially Underutilized"

    if (
        row["AvgCPU"] > 80
        or row["AvgMemory"] > 80
        or row["MaxPeakCPU"] >= 95
    ):
        return "High Utilization"

    return "Normal"


def analyze_utilization(df, book=None):
    """Analyze utilization and estimate savings."""

    if book is None:
        book = load_price_book()

    summary = summarize_utilization(df)

    results = []

    for _, row in summary.iterrows():

        current_price = get_ec2_price(
            row["InstanceType"],
            row["Region"],
            book
        )

        current_cost = (
            current_price.price * HOURS_PER_MONTH
        )

        status = classify_resource(row)

        optimized_cost = current_cost

        recommended_type = row["InstanceType"]

        recommendation = "Retain and monitor"

        pricing_source = current_price.source

        if status == "Potentially Underutilized":

            alternative_price = get_ec2_price(
                row["AlternativeType"],
                row["Region"],
                book
            )

            alternative_cost = (
                alternative_price.price
                * HOURS_PER_MONTH
            )

            if alternative_cost < current_cost:

                recommended_type = row["AlternativeType"]

                optimized_cost = alternative_cost

                recommendation = (
                    f"Investigate downsizing to "
                    f"{recommended_type}"
                )

                pricing_source = (
                    f"Current: {current_price.source}; "
                    f"Alternative: {alternative_price.source}"
                )

            else:
                recommendation = (
                    "Investigate alternative configuration"
                )

        elif status == "High Utilization":

            recommendation = (
                "Review capacity requirements"
            )

        savings = max(
            0, current_cost - optimized_cost
        )

        results.append({
            **row.to_dict(),
            "Status": status,
            "RecommendedType": recommended_type,
            "Recommendation": recommendation,
            "CurrentCost": round(current_cost, 2),
            "OptimizedCost": round(optimized_cost, 2),
            "MonthlySavings": round(savings, 2),
            "AnnualSavings": round(savings * 12, 2),
            "PricingSource": pricing_source
        })

    return pd.DataFrame(results)
