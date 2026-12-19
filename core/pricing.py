"""Module 1 - Cloud Service Pricing Explorer: Floci Pricing API helpers.

Flow:  connect -> describe_services -> get_attribute_values -> get_products -> flatten
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import boto3
import pandas as pd
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

import config

PRICE_COLUMNS = [
    "service_code", "region", "sku", "configuration", "description",
    "pricing_model", "lease_term", "purchase_option", "unit",
    "price_per_unit_usd", "begin_range", "end_range", "attributes",
    "source", "retrieved_at",
]


# ---------- 1. Connect ----------
def get_pricing_client(endpoint_url: str | None = None):
    """Boto3 Pricing client pointed at Floci instead of real AWS."""
    return boto3.client(
        "pricing",
        endpoint_url=endpoint_url or config.FLOCI_ENDPOINT,
        region_name=config.AWS_REGION,
        aws_access_key_id=config.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
        config=Config(connect_timeout=3, read_timeout=15, retries={"max_attempts": 1}),
    )


def check_connection(client) -> tuple[bool, str]:
    """Return (ok, message) so the UI can show whether Floci is reachable."""
    try:
        client.describe_services(MaxResults=1)
        return True, "Connected to Floci Pricing API"
    except (BotoCoreError, ClientError) as exc:
        return False, f"Could not reach Floci: {exc}"


# ---------- 2. Discover ----------
def list_services(client) -> list[dict]:
    """All services Floci knows about, with their filterable attribute names."""
    services, token = [], None
    while True:
        kwargs = {"FormatVersion": "aws_v1", "MaxResults": 100}
        if token:
            kwargs["NextToken"] = token
        resp = client.describe_services(**kwargs)
        services.extend(resp.get("Services", []))
        token = resp.get("NextToken")
        if not token:
            return services


def get_attribute_values(client, service_code: str, attribute: str) -> list[str]:
    """Possible values for one attribute, e.g. every instanceType for AmazonEC2."""
    values, token = [], None
    while True:
        kwargs = {"ServiceCode": service_code, "AttributeName": attribute, "MaxResults": 100}
        if token:
            kwargs["NextToken"] = token
        resp = client.get_attribute_values(**kwargs)
        values.extend(v["Value"] for v in resp.get("AttributeValues", []))
        token = resp.get("NextToken")
        if not token:
            return sorted(set(values))


# ---------- 3. Retrieve ----------
def get_products(client, service_code: str, filters: dict[str, str] | None = None,
                 max_items: int = 200) -> list[dict]:
    """Raw product records (PriceList items are JSON strings, so we decode them)."""
    api_filters = [
        {"Type": "TERM_MATCH", "Field": field, "Value": value}
        for field, value in (filters or {}).items() if value
    ]
    products, token = [], None
    while len(products) < max_items:
        kwargs = {"ServiceCode": service_code, "Filters": api_filters,
                  "FormatVersion": "aws_v1", "MaxResults": 100}
        if token:
            kwargs["NextToken"] = token
        resp = client.get_products(**kwargs)
        for item in resp.get("PriceList", []):
            products.append(json.loads(item) if isinstance(item, str) else item)
        token = resp.get("NextToken")
        if not token:
            break
    return products[:max_items]


# ---------- 4. Flatten into a table ----------
def _configuration_label(attrs: dict) -> str:
    keys = ["instanceType", "operatingSystem", "storageClass", "volumeApiName",
            "databaseEngine", "group", "usagetype"]
    parts = [attrs[k] for k in keys if attrs.get(k)]
    return " / ".join(parts[:3]) or attrs.get("productFamily", "")


def flatten_products(products: list[dict], region: str | None = None) -> pd.DataFrame:
    """One row per price dimension, for both On-Demand and Reserved terms."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for product in products:
        prod = product.get("product", {})
        attrs = prod.get("attributes", {})
        service_code = product.get("serviceCode") or attrs.get("servicecode", "")
        for model, terms in product.get("terms", {}).items():  # "OnDemand" / "Reserved"
            for term in terms.values():
                term_attrs = term.get("termAttributes", {})
                for dim in term.get("priceDimensions", {}).values():
                    rows.append({
                        "service_code": service_code,
                        "region": attrs.get("regionCode") or region or "",
                        "sku": prod.get("sku", ""),
                        "configuration": _configuration_label(attrs),
                        "description": dim.get("description", ""),
                        "pricing_model": model,
                        "lease_term": term_attrs.get("LeaseContractLength", ""),
                        "purchase_option": term_attrs.get("PurchaseOption", ""),
                        "unit": dim.get("unit", ""),
                        "price_per_unit_usd": float(dim.get("pricePerUnit", {}).get("USD", 0) or 0),
                        "begin_range": dim.get("beginRange", ""),
                        "end_range": dim.get("endRange", ""),
                        "attributes": json.dumps(attrs, sort_keys=True),
                        "source": config.SOURCE_FLOCI,
                        "retrieved_at": now,
                    })
    return pd.DataFrame(rows, columns=PRICE_COLUMNS)


# ---------- 5. Fallback (documented assumptions) ----------
def load_fallback_prices(service_code: str | None = None, region: str | None = None) -> pd.DataFrame:
    df = pd.read_csv(config.FALLBACK_PRICES_FILE, dtype=str).fillna("")
    df["price_per_unit_usd"] = df["price_per_unit_usd"].astype(float)
    if service_code:
        df = df[df["service_code"] == service_code]
    if region:
        df = df[df["region"] == region]
    for col in PRICE_COLUMNS:  # make sure the shape matches Floci rows
        if col not in df.columns:
            df[col] = ""
    df["source"] = config.SOURCE_ASSUMPTION
    return df[PRICE_COLUMNS].reset_index(drop=True)


def explore_prices(client, service_code: str, region: str,
                   filters: dict[str, str] | None = None,
                   include_fallback: bool = True) -> tuple[pd.DataFrame, str | None]:
    """Floci prices first; documented assumptions fill gaps. Returns (table, warning)."""
    warning = None
    all_filters = {"regionCode": region, **(filters or {})}
    try:
        live = flatten_products(get_products(client, service_code, all_filters), region)
    except (BotoCoreError, ClientError) as exc:
        live = pd.DataFrame(columns=PRICE_COLUMNS)
        warning = ("Floci's pricing snapshot does not include this service or filter "
                   f"({exc.__class__.__name__}). Showing documented assumptions only.")

    if live.empty and warning is None:
        warning = ("Floci returned no prices for this selection (its bundled snapshot is small). "
                   "Showing documented assumptions instead.")

    if include_fallback and live.empty:
        fb = load_fallback_prices(service_code, region)
        for field, value in (filters or {}).items():
            if value:
                fb = fb[fb["attributes"].str.contains(f'"{field}": "{value}"', regex=False)]
        return fb.reset_index(drop=True), warning
    return live, warning
