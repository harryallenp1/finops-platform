
from pathlib import Path
import pandas as pd
import numpy as np

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(exist_ok=True)

rng = np.random.default_rng(42)

departments = {
    "Development": 1000,
    "E-commerce": 3000,
    "Analytics": 1500,
    "Customer Services": 800,
    "IT Operations": 700
}

services = {
    "EC2": 0.40,
    "S3": 0.15,
    "RDS": 0.25,
    "Lambda": 0.05,
    "EBS": 0.15
}

regions = [
    "us-east-1",
    "us-west-2",
    "ca-central-1"
]

months = pd.period_range(
    end=pd.Timestamp.today().to_period("M") - 1,
    periods=3,
    freq="M"
)

records = []
resources = []

for index, department in enumerate(departments):
    for service in services:
        resources.append({
            "resource_id": f"{service.lower()}-{index + 1:03}",
            "service": service,
            "region": str(rng.choice(regions)),
            "department": department,
            "project": f"Project-{index + 1}",
            "environment": "Production",
            "owner": f"Team-{index + 1}"
        })

# Deliberately introduce incomplete tags
resources[2]["owner"] = ""
resources[8]["project"] = ""
resources[15]["department"] = ""

for month in months:
    dates = pd.date_range(
        month.start_time,
        month.end_time.normalize(),
        freq="D"
    )

    for date in dates:
        for resource in resources:
            index = int(
                resource["resource_id"].split("-")[-1]
            ) - 1

            department = list(departments)[index]
            service = resource["service"]

            daily_cost = (
                departments[department]
                * services[service]
                / len(dates)
            )

            cost = daily_cost * rng.uniform(0.45, 0.95)

            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "resource_id": resource["resource_id"],
                "service": service,
                "region": resource["region"],
                "department": department,
                "project": f"Project-{index + 1}",
                "cost": round(cost, 2),
                "currency": "USD",
                "source": "Synthetic"
            })

billing = pd.DataFrame(records)

budgets = pd.DataFrame([
    {"department": department, "budget": budget}
    for department, budget in departments.items()
])

billing.to_csv(
    DATA_DIR / "billing_records.csv", index=False
)

budgets.to_csv(
    DATA_DIR / "departmental_budgets.csv", index=False
)

pd.DataFrame(resources).to_csv(
    DATA_DIR / "resource_tags.csv", index=False
)

print("Billing dataset generated successfully!")
print("Total records:", len(billing))
print("Total resources:", len(resources))
print("Total cost:", round(billing["cost"].sum(), 2))
