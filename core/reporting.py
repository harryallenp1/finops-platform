
from io import BytesIO
import pandas as pd

from core.billing import (
    load_billing_data,
    get_service_cost,
    get_department_cost,
    get_region_cost,
    get_daily_cost,
    get_monthly_cost
)

from core.budgets import (
    analyze_budgets,
    analyze_organization_budget
)

from core.tagging import (
    analyze_tag_compliance,
    get_tag_summary,
    get_cost_by_tag
)


def generate_monthly_report(month, budget=5000):

    billing = load_billing_data()

    monthly = billing[
        billing["month"] == month
    ].copy()

    previous_month = str(
        pd.Period(month, freq="M") - 1
    )

    previous = billing[
        billing["month"] == previous_month
    ]

    total_cost = round(
        monthly["cost"].sum(), 2
    )

    previous_cost = round(
        previous["cost"].sum(), 2
    )

    change = (
        (total_cost - previous_cost)
        / previous_cost * 100
        if previous_cost > 0 else None
    )

    organization = analyze_organization_budget(
        month, budget
    )

    tags = get_tag_summary()

    summary = {
        "month": month,
        "total_cost": total_cost,
        "previous_cost": previous_cost,
        "monthly_change": change,
        "budget": budget,
        "remaining_budget": organization["remaining"],
        "budget_utilization": organization["utilization"],
        "budget_status": organization["status"],
        "total_resources": monthly["resource_id"].nunique(),
        "tag_compliance": tags["compliance_percentage"]
    }

    return {
        "summary": summary,
        "service_cost": get_service_cost(monthly),
        "department_cost": get_department_cost(monthly),
        "region_cost": get_region_cost(monthly),
        "daily_cost": get_daily_cost(monthly),
        "monthly_cost": get_monthly_cost(billing),
        "budget_report": analyze_budgets(month),
        "tag_report": analyze_tag_compliance(),
        "allocation_report": get_cost_by_tag(
            month, "department"
        ),
        "billing_records": monthly
    }


def generate_recommendations(report):

    recommendations = []

    summary = report["summary"]

    if summary["budget_utilization"] >= 100:

        recommendations.append(
            "The organization has reached or exceeded "
            "its monthly budget. Review high-cost services."
        )

    elif summary["budget_utilization"] >= 80:

        recommendations.append(
            "Budget utilization is above 80%. "
            "Monitor expenditure closely."
        )

    else:

        recommendations.append(
            "Organization spending is within "
            "the configured budget threshold."
        )

    if summary["tag_compliance"] < 100:

        recommendations.append(
            "Complete missing resource tags to "
            "improve cost allocation and accountability."
        )

    services = report["service_cost"]

    if not services.empty:

        highest = services.iloc[0]

        recommendations.append(
            f'{highest["service"]} is the highest-cost '
            f'service at ${highest["cost"]:,.2f}. '
            "Review its utilization and configuration."
        )

    change = summary["monthly_change"]

    if change is not None and change > 0:

        recommendations.append(
            f"Monthly expenditure increased by "
            f"{change:.2f}%. Investigate the cost drivers."
        )

    departments = report["budget_report"]

    for _, row in departments.iterrows():

        if row["utilization"] >= 80:

            recommendations.append(
                f'{row["department"]} has utilized '
                f'{row["utilization"]:.2f}% of its budget.'
            )

    return recommendations


def export_excel_report(report):

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        pd.DataFrame(
            [report["summary"]]
        ).to_excel(
            writer,
            sheet_name="Executive Summary",
            index=False
        )

        sheets = {
            "service_cost": "Service Costs",
            "department_cost": "Department Costs",
            "region_cost": "Region Costs",
            "daily_cost": "Daily Costs",
            "monthly_cost": "Monthly Trends",
            "budget_report": "Budget Analysis",
            "tag_report": "Tag Compliance",
            "allocation_report": "Cost Allocation",
            "billing_records": "Billing Records"
        }

        for key, sheet_name in sheets.items():

            report[key].to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

        pd.DataFrame({
            "Recommendations":
                generate_recommendations(report)
        }).to_excel(
            writer,
            sheet_name="Recommendations",
            index=False
        )

        for worksheet in writer.sheets.values():

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column in worksheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column
                )

                worksheet.column_dimensions[
                    column[0].column_letter
                ].width = min(max_length + 3, 60)

    return output.getvalue()
