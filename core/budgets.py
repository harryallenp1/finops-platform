
from pathlib import Path
import pandas as pd
from core.billing import load_billing_data

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_budgets():
    return pd.read_csv(
        DATA_DIR / "departmental_budgets.csv"
    )


def get_budget_status(utilization):
    if utilization > 100:
        return "Exceeded"
    elif utilization == 100:
        return "Reached"
    elif utilization >= 80:
        return "Warning"
    else:
        return "Normal"


def analyze_budgets(month, budgets=None):

    if budgets is None:
        budgets = load_budgets()

    billing = load_billing_data()

    billing = billing[
        billing["month"] == month
    ]

    spending = billing.groupby(
        "department", as_index=False
    )["cost"].sum()

    result = budgets.merge(
        spending,
        on="department",
        how="left"
    )

    result["cost"] = result["cost"].fillna(0)

    result["remaining"] = (
        result["budget"] - result["cost"]
    ).round(2)

    result["utilization"] = (
        result["cost"] / result["budget"] * 100
    )

    result["status"] = result[
        "utilization"
    ].apply(get_budget_status)

    return result


def analyze_organization_budget(month, budget=5000):

    billing = load_billing_data()

    monthly = billing[
        billing["month"] == month
    ]

    actual_cost = round(monthly["cost"].sum(), 2)

    remaining = round(budget - actual_cost, 2)

    utilization = actual_cost / budget * 100

    return {
        "budget": budget,
        "actual_cost": actual_cost,
        "remaining": remaining,
        "utilization": utilization,
        "status": get_budget_status(utilization)
    }
