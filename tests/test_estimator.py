"""Tests for Module 4 cost estimation.  Run:  pytest -q"""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from core import estimator as e, pricing, scenarios as sc  # noqa: E402


def book_with(*rows):
    """Price book = documented assumptions plus any extra rows given."""
    base = pricing.load_fallback_prices()
    extra = pd.DataFrame([{**{c: "" for c in pricing.PRICE_COLUMNS}, **r} for r in rows])
    df = pd.concat([extra, base], ignore_index=True).fillna("")
    df["attrs"] = df["attributes"].map(lambda a: json.loads(a) if a else {})
    df["_rank"] = df["source"].map(e.SOURCE_RANK).fillna(9)
    return df.sort_values("_rank").reset_index(drop=True)


def scenario(*resources, region="us-east-1"):
    s = sc.new_scenario("Test", region=region)
    s["resources"] = list(resources)
    return s


def test_brief_worked_example():
    """Brief: 3 EC2 instances x $0.05/h x 730 h = $109.50/month."""
    book = book_with({"service_code": "AmazonEC2", "region": "us-east-1", "unit": "Hrs",
                      "pricing_model": "OnDemand", "price_per_unit_usd": 0.05,
                      "source": config.SOURCE_FLOCI, "sku": "TEST",
                      "attributes": json.dumps({"instanceType": "x1.test",
                                                "operatingSystem": "Linux"})})
    ec2 = sc.new_resource("AmazonEC2", "Web", {"instanceType": "x1.test", "count": 3, "ebsGB": 0})
    est = e.estimate_scenario(scenario(ec2), book)
    assert est.monthly == pytest.approx(109.50)
    assert est.annual == pytest.approx(1314.00)
    assert est.items[0].hourly_rate == pytest.approx(0.15)        # 3 x $0.05 while running
    assert est.daily == pytest.approx(109.50 / (730 / 24))


def test_floci_price_preferred_over_assumption():
    book = book_with({"service_code": "AmazonEC2", "region": "us-east-1", "unit": "Hrs",
                      "pricing_model": "OnDemand", "price_per_unit_usd": 0.0104,
                      "source": config.SOURCE_FLOCI,
                      "attributes": json.dumps({"instanceType": "t3.micro",
                                                "operatingSystem": "Linux"})})
    ec2 = sc.new_resource("AmazonEC2", "Web", {"instanceType": "t3.micro", "count": 1, "ebsGB": 0})
    item = e.estimate_scenario(scenario(ec2), book).items[0]
    assert item.price_source == config.SOURCE_FLOCI


def test_lambda_gb_seconds():
    lam = sc.new_resource("AWSLambda", "Jobs", {"invocations": 2_000_000, "avgDurationMs": 200,
                                                "memoryMB": 512})
    items = e.estimate_scenario(scenario(lam), book_with()).items
    duration = [i for i in items if i.unit == "GB-seconds"][0]
    assert duration.quantity == pytest.approx(200_000)            # 2M x 0.2 s x 0.5 GB
    assert items[0].monthly_cost == pytest.approx(0.40)           # 2M x $0.20 per million


def test_rds_multi_az_doubles_single_az():
    single = sc.new_resource("AmazonRDS", "DB", {"instanceType": "db.t3.medium"})
    multi = sc.new_resource("AmazonRDS", "DB", {"instanceType": "db.t3.medium",
                                                "deploymentOption": "Multi-AZ"})
    a = e.estimate_scenario(scenario(single), book_with())
    b = e.estimate_scenario(scenario(multi), book_with())
    assert b.monthly == pytest.approx(2 * a.monthly)
    assert "2x Single-AZ" in b.items[0].note


def test_reserved_cheaper_than_on_demand_for_ec2():
    ec2 = sc.new_resource("AmazonEC2", "Web", {"instanceType": "t3.small", "count": 3, "ebsGB": 0})
    od = e.estimate_scenario(scenario(ec2), book_with(), "OnDemand")
    ri = e.estimate_scenario(scenario(ec2), book_with(), "Reserved")
    assert ri.monthly < od.monthly and ri.items[0].pricing_model == "Reserved"


def test_missing_price_is_flagged_not_hidden():
    win = sc.new_resource("AmazonEC2", "Win", {"operatingSystem": "Windows", "ebsGB": 0})
    est = e.estimate_scenario(scenario(win), book_with())
    assert len(est.missing) == 1 and est.missing[0].monthly_cost == 0


def test_other_region_uses_proxy_with_note():
    s3 = sc.new_resource("AmazonS3", "Files", {"storageGB": 100, "putRequests": 0, "getRequests": 0})
    item = e.estimate_scenario(scenario(s3, region="ca-central-1"), book_with()).items[0]
    assert item.monthly_cost == pytest.approx(2.30) and "proxy" in item.note


def test_samples_fully_priced_and_breakdowns_add_up():
    for s in sc.sample_scenarios():
        est = e.estimate_scenario(s, book_with())
        assert est.missing == []
        assert est.by_service()["monthly_cost"].sum() == pytest.approx(est.monthly)
        assert est.by_resource()["monthly_cost"].sum() == pytest.approx(est.monthly)
