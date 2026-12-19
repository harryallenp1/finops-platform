
from pathlib import Path
import pandas as pd

from core.billing import load_billing_data

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

REQUIRED_TAGS = [
    "department",
    "project",
    "environment",
    "owner"
]


def load_resource_tags():
    return pd.read_csv(
        DATA_DIR / "resource_tags.csv"
    ).fillna("")


def save_resource_tags(tags):
    tags.to_csv(
        DATA_DIR / "resource_tags.csv",
        index=False
    )


def analyze_tag_compliance(tags=None):

    if tags is None:
        tags = load_resource_tags()

    result = tags.copy()

    result["missing_tags"] = result.apply(
        lambda row: ", ".join(
            tag for tag in REQUIRED_TAGS
            if pd.isna(row[tag])
            or not str(row[tag]).strip()
        ),
        axis=1
    )

    result["status"] = result["missing_tags"].apply(
        lambda value: (
            "Compliant"
            if value == ""
            else "Non-Compliant"
        )
    )

    return result


def get_tag_summary(tags=None):

    result = analyze_tag_compliance(tags)

    total = len(result)

    compliant = int(
        (result["status"] == "Compliant").sum()
    )

    non_compliant = total - compliant

    percentage = (
        compliant / total * 100
        if total else 0
    )

    return {
        "total": total,
        "compliant": compliant,
        "non_compliant": non_compliant,
        "compliance_percentage": percentage
    }


def get_allocated_costs(month, tags=None):

    if tags is None:
        tags = load_resource_tags()

    billing = load_billing_data()

    billing = billing[
        billing["month"] == month
    ].copy()

    billing = billing.drop(
        columns=REQUIRED_TAGS,
        errors="ignore"
    )

    result = billing.merge(
        tags[["resource_id"] + REQUIRED_TAGS],
        on="resource_id",
        how="left",
        validate="many_to_one"
    )

    for tag in REQUIRED_TAGS:

        result[tag] = (
            result[tag]
            .fillna("")
            .astype(str)
            .str.strip()
            .replace("", "Unallocated")
        )

    return result


def get_cost_by_tag(month, tag, tags=None):

    if tag not in REQUIRED_TAGS:
        raise ValueError("Invalid allocation tag")

    result = get_allocated_costs(month, tags)

    return (
        result.groupby(tag, as_index=False)["cost"]
        .sum()
        .sort_values("cost", ascending=False)
    )


def get_untagged_cost(month, tags=None):

    result = get_allocated_costs(month, tags)

    missing = (
        result[REQUIRED_TAGS] == "Unallocated"
    ).any(axis=1)

    return round(
        result.loc[missing, "cost"].sum(),
        2
    )
