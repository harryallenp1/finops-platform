
from io import BytesIO

import pytest
from openpyxl import load_workbook

from core.billing import load_billing_data

from core.budgets import (
    analyze_budgets,
    analyze_organization_budget,
    get_budget_status
)

from core.tagging import (
    load_resource_tags,
    get_tag_summary,
    analyze_tag_compliance,
    get_cost_by_tag,
    REQUIRED_TAGS
)

from core.reporting import (
    generate_monthly_report,
    generate_recommendations,
    export_excel_report
)


@pytest.fixture
def billing():
    return load_billing_data()


@pytest.fixture
def month(billing):
    return sorted(billing["month"].unique())[-1]


# MODULE 2 - CLOUD COST EXPLORER

def test_billing_data_exists(billing):
    assert not billing.empty


def test_billing_required_columns(billing):
    required = {
        "date", "month", "service",
        "region", "department",
        "resource_id", "cost"
    }
    assert required.issubset(billing.columns)


def test_billing_cost_non_negative(billing):
    assert (billing["cost"] >= 0).all()


def test_service_cost_totals(billing):
    grouped = billing.groupby("service")["cost"].sum()
    assert grouped.sum() == pytest.approx(
        billing["cost"].sum()
    )


# MODULE 9 - BUDGET MANAGEMENT

def test_normal_budget():
    assert get_budget_status(50) == "Normal"


def test_warning_budget():
    assert get_budget_status(80) == "Warning"


def test_budget_reached():
    assert get_budget_status(100) == "Reached"


def test_budget_exceeded():
    assert get_budget_status(120) == "Exceeded"


def test_organization_budget(billing, month):
    result = analyze_organization_budget(month, 5000)

    expected = billing.loc[
        billing["month"] == month, "cost"
    ].sum()

    assert result["actual_cost"] == pytest.approx(
        expected, abs=0.01
    )

    assert result["remaining"] == pytest.approx(
        5000 - result["actual_cost"], abs=0.01
    )


def test_departmental_budgets(month):
    result = analyze_budgets(month)

    assert not result.empty
    assert (result["budget"] > 0).all()

    assert result["remaining"].sum() == pytest.approx(
        result["budget"].sum() - result["cost"].sum(),
        abs=0.05
    )


# MODULE 11 - RESOURCE TAGGING

def test_resource_tags_exist():
    tags = load_resource_tags()
    assert not tags.empty
    assert tags["resource_id"].is_unique


def test_tag_summary():
    summary = get_tag_summary()

    assert summary["total"] == (
        summary["compliant"] +
        summary["non_compliant"]
    )

    assert 0 <= summary["compliance_percentage"] <= 100


def test_missing_tag_detection():
    tags = load_resource_tags().copy()

    tags.loc[tags.index[0], "owner"] = ""

    result = analyze_tag_compliance(tags)

    assert result.iloc[0]["status"] == "Non-Compliant"
    assert "owner" in result.iloc[0]["missing_tags"]


def test_complete_tag_detection():
    tags = load_resource_tags().copy()

    for tag in REQUIRED_TAGS:
        tags[tag] = "Test Value"

    result = analyze_tag_compliance(tags)

    assert (result["status"] == "Compliant").all()


def test_cost_allocation(billing, month):
    allocated = get_cost_by_tag(month, "department")

    expected = billing.loc[
        billing["month"] == month, "cost"
    ].sum()

    assert allocated["cost"].sum() == pytest.approx(
        expected, abs=0.01
    )


# MODULE 8 - COST REPORTING

def test_monthly_report(billing, month):
    report = generate_monthly_report(month)

    expected = billing.loc[
        billing["month"] == month, "cost"
    ].sum()

    assert report["summary"]["total_cost"] == pytest.approx(
        expected, abs=0.01
    )


def test_report_recommendations(month):
    report = generate_monthly_report(month)
    recommendations = generate_recommendations(report)

    assert isinstance(recommendations, list)
    assert len(recommendations) > 0


def test_excel_report(month):
    report = generate_monthly_report(month)
    excel_data = export_excel_report(report)

    assert isinstance(excel_data, bytes)
    assert len(excel_data) > 0

    workbook = load_workbook(BytesIO(excel_data))

    assert len(workbook.sheetnames) == 11
    assert "Executive Summary" in workbook.sheetnames
    assert "Billing Records" in workbook.sheetnames
    assert "Recommendations" in workbook.sheetnames
