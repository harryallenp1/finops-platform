"""Tests for Module 1 using botocore's Stubber (no Floci needed).

Run:  pytest -q
"""
import json
import sys
from pathlib import Path

import pytest
from botocore.stub import ANY, Stubber

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from core import pricing, storage  # noqa: E402

EC2_PRODUCT = {
    "serviceCode": "AmazonEC2",
    "product": {
        "sku": "ABC123",
        "productFamily": "Compute Instance",
        "attributes": {"instanceType": "t3.micro", "regionCode": "us-east-1",
                       "operatingSystem": "Linux", "tenancy": "Shared"},
    },
    "terms": {
        "OnDemand": {"ABC123.T1": {"termAttributes": {}, "priceDimensions": {
            "ABC123.T1.D1": {"description": "$0.0104 per On Demand Linux t3.micro Instance Hour",
                             "unit": "Hrs", "pricePerUnit": {"USD": "0.0104000000"},
                             "beginRange": "0", "endRange": "Inf"}}}},
        "Reserved": {"ABC123.R1": {"termAttributes": {"LeaseContractLength": "1yr",
                                                      "PurchaseOption": "No Upfront"},
                                   "priceDimensions": {"ABC123.R1.D1": {
                                       "description": "Reserved t3.micro", "unit": "Hrs",
                                       "pricePerUnit": {"USD": "0.0065"}}}}},
    },
}


@pytest.fixture
def stubbed():
    client = pricing.get_pricing_client("http://localhost:4566")
    with Stubber(client) as stub:
        yield client, stub


@pytest.fixture(autouse=True)
def temp_store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PRICES_FILE", tmp_path / "prices.csv")


def test_flatten_reads_ondemand_and_reserved():
    df = pricing.flatten_products([EC2_PRODUCT])
    assert len(df) == 2
    od = df[df.pricing_model == "OnDemand"].iloc[0]
    assert od.price_per_unit_usd == pytest.approx(0.0104)
    assert od.unit == "Hrs" and od.region == "us-east-1"
    assert od.source == config.SOURCE_FLOCI
    ri = df[df.pricing_model == "Reserved"].iloc[0]
    assert ri.lease_term == "1yr" and ri.purchase_option == "No Upfront"


def test_get_products_decodes_json_strings_and_paginates(stubbed):
    client, stub = stubbed
    page = {"FormatVersion": "aws_v1", "PriceList": [json.dumps(EC2_PRODUCT)]}
    stub.add_response("get_products", {**page, "NextToken": "t2"},
                      {"ServiceCode": "AmazonEC2", "Filters": ANY, "FormatVersion": "aws_v1",
                       "MaxResults": 100})
    stub.add_response("get_products", page,
                      {"ServiceCode": "AmazonEC2", "Filters": ANY, "FormatVersion": "aws_v1",
                       "MaxResults": 100, "NextToken": "t2"})
    products = pricing.get_products(client, "AmazonEC2", {"instanceType": "t3.micro"})
    assert len(products) == 2 and products[0]["product"]["sku"] == "ABC123"


def test_attribute_values(stubbed):
    client, stub = stubbed
    stub.add_response("get_attribute_values",
                      {"AttributeValues": [{"Value": "t3.micro"}, {"Value": "m5.large"}]},
                      {"ServiceCode": "AmazonEC2", "AttributeName": "instanceType", "MaxResults": 100})
    assert pricing.get_attribute_values(client, "AmazonEC2", "instanceType") == ["m5.large", "t3.micro"]


def test_explore_falls_back_when_floci_has_no_data(stubbed):
    client, stub = stubbed
    stub.add_response("get_products", {"FormatVersion": "aws_v1", "PriceList": []}, None)
    df, warn = pricing.explore_prices(client, "AmazonRDS", "us-east-1",
                                      {"instanceType": "db.t3.medium"})
    assert warn and "documented assumptions" in warn
    assert len(df) == 1 and df.iloc[0].price_per_unit_usd == pytest.approx(0.068)
    assert (df.source == config.SOURCE_ASSUMPTION).all()


def test_explore_falls_back_when_floci_errors(stubbed):
    client, stub = stubbed
    stub.add_client_error("get_products", "InvalidParameterException")
    df, warn = pricing.explore_prices(client, "AmazonEC2", "us-east-1", {"instanceType": "t3.small"})
    assert "does not include" in warn and set(df.pricing_model) == {"OnDemand", "Reserved"}


def test_save_and_dedupe():
    df = pricing.flatten_products([EC2_PRODUCT])
    assert storage.save_prices(df) == 2
    assert storage.save_prices(df) == 2  # same rows again -> no duplicates
    assert storage.save_prices(pricing.load_fallback_prices("AWSLambda")) == 4
    assert set(storage.load_saved_prices().source) == {config.SOURCE_FLOCI, config.SOURCE_ASSUMPTION}
