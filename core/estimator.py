"""Module 4 - Cloud Infrastructure Cost Estimator.

Takes a Module 3 scenario, looks up each resource's price (Module 1 price store first,
then documented assumptions) and returns one line item per billable component:

    monthly_cost = quantity x unit_price
    hourly  (average) = monthly / 730
    daily   (average) = monthly x 24 / 730
    annual            = monthly x 12

Every line item records its price source, SKU and any assumption used, so the
dashboard and reports can show exactly where each number came from.

Module 5 can call estimate_scenario(..., pricing_model="Reserved") to re-price the
same scenario with commitment-based prices.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

import pandas as pd

import config
from core import pricing, storage
from core.scenarios import HOURS_PER_MONTH, SERVICE_SCHEMAS

DAYS_PER_MONTH = HOURS_PER_MONTH / 24          # 30.42
MONTHS_PER_YEAR = 12
SOURCE_MISSING = "No price found"

S3_CLASS_ATTRS = {
    "Standard": {"storageClass": "General Purpose"},
    "Standard-IA": {"storageClass": "Infrequent Access"},
    "Glacier Flexible Retrieval": {"storageClass": "Archive"},
}

# Assumptions listed on every estimate (component-specific ones are added per line)
GENERAL_ASSUMPTIONS = [
    f"A month is {HOURS_PER_MONTH} hours (24 x 365 / 12), the AWS billing convention.",
    "Daily cost = monthly cost / 30.42 days; annual cost = monthly cost x 12.",
    "Hourly cost shown for totals is an average (monthly / 730).",
    "Excluded: data transfer out, taxes, support plans, free tier, volume discounts and "
    "credits, so a real bill can differ.",
    "Prices are us-east-1 USD list prices from Floci where available, otherwise documented "
    "assumptions (approximate AWS public prices).",
]


@dataclass
class LineItem:
    scenario: str
    resource: str
    service: str
    component: str
    quantity: float
    unit: str
    unit_price: float
    monthly_cost: float
    price_source: str
    pricing_model: str
    sku: str = ""
    note: str = ""
    hourly_rate: float | None = None   # running rate for hour-billed components

    @property
    def hourly_cost(self) -> float:
        return self.monthly_cost / HOURS_PER_MONTH

    @property
    def daily_cost(self) -> float:
        return self.monthly_cost / DAYS_PER_MONTH

    @property
    def annual_cost(self) -> float:
        return self.monthly_cost * MONTHS_PER_YEAR


@dataclass
class Estimate:
    scenario_id: str
    scenario_name: str
    region: str
    pricing_model: str
    items: list[LineItem] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    @property
    def monthly(self) -> float:
        return sum(i.monthly_cost for i in self.items)

    @property
    def annual(self) -> float:
        return self.monthly * MONTHS_PER_YEAR

    @property
    def daily(self) -> float:
        return self.monthly / DAYS_PER_MONTH

    @property
    def hourly(self) -> float:
        return self.monthly / HOURS_PER_MONTH

    @property
    def missing(self) -> list[LineItem]:
        return [i for i in self.items if i.price_source == SOURCE_MISSING]

    def to_frame(self) -> pd.DataFrame:
        rows = []
        for i in self.items:
            d = asdict(i)
            d.update(hourly_cost=i.hourly_cost, daily_cost=i.daily_cost, annual_cost=i.annual_cost)
            rows.append(d)
        cols = ["scenario", "resource", "service", "component", "quantity", "unit", "unit_price",
                "hourly_rate", "hourly_cost", "daily_cost", "monthly_cost", "annual_cost",
                "pricing_model", "price_source", "sku", "note"]
        return pd.DataFrame(rows, columns=cols)

    def by_service(self) -> pd.DataFrame:
        df = self.to_frame()
        if df.empty:
            return pd.DataFrame(columns=["service", "monthly_cost", "annual_cost", "share"])
        out = (df.groupby("service", as_index=False)[["monthly_cost", "annual_cost"]].sum()
               .sort_values("monthly_cost", ascending=False))
        total = out["monthly_cost"].sum()
        out["share"] = out["monthly_cost"] / total if total else 0.0
        return out.reset_index(drop=True)

    def by_resource(self) -> pd.DataFrame:
        df = self.to_frame()
        if df.empty:
            return pd.DataFrame(columns=["resource", "service", "monthly_cost", "annual_cost"])
        return (df.groupby(["resource", "service"], as_index=False)[["monthly_cost", "annual_cost"]]
                .sum().sort_values("monthly_cost", ascending=False).reset_index(drop=True))


# ---------------------------------------------------------------------------
# Price book: saved Module 1 prices + documented assumptions
# ---------------------------------------------------------------------------
SOURCE_RANK = {config.SOURCE_FLOCI: 0, config.SOURCE_ASSUMPTION: 1}


def load_price_book() -> pd.DataFrame:
    """All known prices with decoded attributes; Floci rows rank ahead of assumptions."""
    df = pd.concat([storage.load_saved_prices(), pricing.load_fallback_prices()], ignore_index=True)
    if df.empty:
        return df
    df = df.fillna("")
    df["attrs"] = df["attributes"].map(lambda a: json.loads(a) if a else {})
    df["_rank"] = df["source"].map(SOURCE_RANK).fillna(9)
    return df.sort_values(["_rank"]).reset_index(drop=True)


@dataclass
class PriceMatch:
    price: float
    source: str
    sku: str
    model: str
    note: str = ""


def find_price(book: pd.DataFrame, service: str, region: str, unit: str, attrs: dict,
               pricing_model: str = "OnDemand") -> PriceMatch | None:
    """Best price row whose attributes include `attrs`. Falls back to On-Demand when a
    Reserved price is asked for but not known, and to us-east-1 for other regions."""
    if book.empty:
        return None

    def search(model: str, reg: str):
        rows = book[(book["service_code"] == service) & (book["unit"] == unit)
                    & (book["pricing_model"] == model) & (book["region"] == reg)]
        for _, r in rows.iterrows():
            if all(r["attrs"].get(k) == v for k, v in attrs.items()):
                return r
        return None

    notes = []
    models = [pricing_model] if pricing_model == "OnDemand" else [pricing_model, "OnDemand"]
    for reg in dict.fromkeys([region, "us-east-1"]):
        for model in models:
            row = search(model, reg)
            if row is not None:
                if reg != region:
                    notes.append(f"No {region} price; us-east-1 price used as a proxy.")
                if model != pricing_model:
                    notes.append(f"No {pricing_model} price; On-Demand price used.")
                return PriceMatch(float(row["price_per_unit_usd"]), row["source"], row["sku"],
                                  model, " ".join(notes))
    return None


# ---------------------------------------------------------------------------
# Per-service cost rules
# ---------------------------------------------------------------------------
def _line(ctx, resource, component, quantity, unit, match: PriceMatch | None, note="",
          multiplier=1.0, hourly_units=None):
    """Build a line item; `multiplier` scales the unit price (e.g. Multi-AZ = 2x)."""
    if match is None:
        return LineItem(ctx["name"], resource["name"], resource["service"], component, quantity,
                        unit, 0.0, 0.0, SOURCE_MISSING, ctx["model"], "",
                        (note + " Add this price in Module 1 to include it.").strip())
    unit_price = match.price * multiplier
    hourly = unit_price * hourly_units if hourly_units is not None else None
    return LineItem(ctx["name"], resource["name"], resource["service"], component, quantity, unit,
                    unit_price, quantity * unit_price, match.source, match.model, match.sku,
                    " ".join(x for x in [match.note, note] if x).strip(), hourly)


def _ec2(ctx, r, book):
    c = r["config"]
    items = []
    m = find_price(book, "AmazonEC2", ctx["region"], "Hrs",
                   {"instanceType": c["instanceType"], "operatingSystem": c["operatingSystem"]},
                   ctx["model"])
    items.append(_line(ctx, r, f"Compute ({c['instanceType']} {c['operatingSystem']})",
                       c["count"] * c["hoursPerMonth"], "instance-hours", m,
                       hourly_units=c["count"]))
    if c.get("ebsGB"):
        m = find_price(book, "AmazonEBS", ctx["region"], "GB-Mo", {"volumeApiName": c["ebsVolumeType"]})
        items.append(_line(ctx, r, f"EBS {c['ebsVolumeType']} storage", c["count"] * c["ebsGB"],
                           "GB-month", m, "Storage billed for the full month even if instances stop."))
    return items


def _s3(ctx, r, book):
    c = r["config"]
    cls = S3_CLASS_ATTRS[c["storageClass"]]
    items = [_line(ctx, r, f"S3 {c['storageClass']} storage", c["storageGB"], "GB-month",
                   find_price(book, "AmazonS3", ctx["region"], "GB-Mo", cls))]
    if c.get("putRequests"):
        items.append(_line(ctx, r, "PUT/COPY/POST/LIST requests", c["putRequests"], "requests",
                           find_price(book, "AmazonS3", ctx["region"], "Requests",
                                      {"group": "S3-API-Tier1"}),
                           "Standard-class request price used for all classes."))
    if c.get("getRequests"):
        items.append(_line(ctx, r, "GET requests", c["getRequests"], "requests",
                           find_price(book, "AmazonS3", ctx["region"], "Requests",
                                      {"group": "S3-API-Tier2"}),
                           "Standard-class request price used for all classes."))
    return items


def _lambda(ctx, r, book):
    c = r["config"]
    gb_seconds = c["invocations"] * (c["avgDurationMs"] / 1000) * (c["memoryMB"] / 1024)
    return [
        _line(ctx, r, "Requests", c["invocations"], "requests",
              find_price(book, "AWSLambda", ctx["region"], "Requests", {"group": "AWS-Lambda-Requests"}),
              "Free tier (1M requests/month) not applied."),
        _line(ctx, r, f"Compute duration ({c['memoryMB']} MB x {c['avgDurationMs']} ms)",
              round(gb_seconds, 2), "GB-seconds",
              find_price(book, "AWSLambda", ctx["region"], "Lambda-GB-Second",
                         {"group": "AWS-Lambda-Duration"}),
              "GB-seconds = invocations x duration (s) x memory (GB); x86, free tier not applied."),
    ]


def _dynamodb(ctx, r, book):
    c = r["config"]
    note = "On-demand mode; assumes 1 request unit per request (items up to 4 KB read / 1 KB write)."
    return [
        _line(ctx, r, "Read request units", c["readRequests"], "read units",
              find_price(book, "AmazonDynamoDB", ctx["region"], "ReadRequestUnits",
                         {"group": "DDB-ReadUnits"}), note),
        _line(ctx, r, "Write request units", c["writeRequests"], "write units",
              find_price(book, "AmazonDynamoDB", ctx["region"], "WriteRequestUnits",
                         {"group": "DDB-WriteUnits"}), note),
        _line(ctx, r, "Table storage", c["storageGB"], "GB-month",
              find_price(book, "AmazonDynamoDB", ctx["region"], "GB-Mo", {"group": "DDB-Storage"})),
    ]


def _rds(ctx, r, book):
    c = r["config"]
    multi = c["deploymentOption"] == "Multi-AZ"
    attrs = {"instanceType": c["instanceType"], "databaseEngine": c["databaseEngine"],
             "deploymentOption": c["deploymentOption"]}
    m, notes, mult = find_price(book, "AmazonRDS", ctx["region"], "Hrs", attrs, ctx["model"]), [], 1.0
    if m is None and multi:  # derive Multi-AZ from Single-AZ
        m = find_price(book, "AmazonRDS", ctx["region"], "Hrs",
                       {**attrs, "deploymentOption": "Single-AZ"}, ctx["model"])
        if m:
            mult, notes = 2.0, notes + ["Multi-AZ assumed to cost 2x Single-AZ (standby replica)."]
    if m is None and c["databaseEngine"] != "MySQL":  # engine proxy
        m = find_price(book, "AmazonRDS", ctx["region"], "Hrs",
                       {**attrs, "databaseEngine": "MySQL", "deploymentOption": "Single-AZ"},
                       ctx["model"])
        if m:
            mult = 2.0 if multi else 1.0
            notes.append(f"No {c['databaseEngine']} price; MySQL price used as a proxy"
                         + (" (x2 for Multi-AZ)." if multi else "."))
    items = [_line(ctx, r, f"DB instance ({c['instanceType']} {c['databaseEngine']} "
                           f"{c['deploymentOption']})",
                   c["count"] * c["hoursPerMonth"], "instance-hours", m, " ".join(notes), mult,
                   hourly_units=c["count"])]
    sm = find_price(book, "AmazonRDS", ctx["region"], "GB-Mo", {"group": "RDS-Storage"})
    items.append(_line(ctx, r, "DB storage (gp2)", c["count"] * c["storageGB"], "GB-month", sm,
                       "Multi-AZ stores a second copy, so storage is doubled." if multi else "",
                       2.0 if multi else 1.0))
    return items


def _elb(ctx, r, book):
    c = r["config"]
    return [
        _line(ctx, r, "Load balancer hours", c["count"] * c["hoursPerMonth"], "LB-hours",
              find_price(book, "AWSELB", ctx["region"], "Hrs",
                         {"productFamily": "Load Balancer-Application"}),
              hourly_units=c["count"]),
        _line(ctx, r, "Load balancer capacity units", round(c["count"] * c["hoursPerMonth"]
                                                            * c["lcuPerHour"], 2), "LCU-hours",
              find_price(book, "AWSELB", ctx["region"], "LCU-Hrs", {"group": "ELB:Balancer-LCU"}),
              "LCU usage depends on connections and traffic; the scenario's average is used."),
    ]


RULES = {"AmazonEC2": _ec2, "AmazonS3": _s3, "AWSLambda": _lambda,
         "AmazonDynamoDB": _dynamodb, "AmazonRDS": _rds, "AWSELB": _elb}


def estimate_scenario(scenario: dict, book: pd.DataFrame | None = None,
                      pricing_model: str = "OnDemand") -> Estimate:
    book = load_price_book() if book is None else book
    ctx = {"name": scenario.get("name", ""), "region": scenario.get("region", "us-east-1"),
           "model": pricing_model}
    est = Estimate(scenario.get("id", ""), ctx["name"], ctx["region"], pricing_model,
                   assumptions=list(GENERAL_ASSUMPTIONS))
    if pricing_model != "OnDemand":
        est.assumptions.append(f"{pricing_model} prices used for EC2 and RDS instance hours where "
                               "known (1-year, No Upfront); everything else On-Demand.")
    for r in scenario.get("resources", []):
        rule = RULES.get(r["service"])
        if rule:
            est.items.extend(rule(ctx, r, book))
    return est


def compare_scenarios(scenario_list: list[dict], pricing_model: str = "OnDemand") -> pd.DataFrame:
    book = load_price_book()
    rows = []
    for s in scenario_list:
        e = estimate_scenario(s, book, pricing_model)
        priced = [i for i in e.items if i.price_source != SOURCE_MISSING]
        floci = sum(i.monthly_cost for i in priced if i.price_source == config.SOURCE_FLOCI)
        rows.append({"Scenario": e.scenario_name, "Department": s.get("department", ""),
                     "Region": e.region, "Monthly (USD)": e.monthly, "Annual (USD)": e.annual,
                     "Daily (USD)": e.daily, "Line items": len(e.items),
                     "Unpriced items": len(e.missing),
                     "From Floci (%)": (floci / e.monthly * 100) if e.monthly else 0.0})
    return pd.DataFrame(rows).sort_values("Monthly (USD)", ascending=False).reset_index(drop=True)


def service_label(code: str) -> str:
    return SERVICE_SCHEMAS.get(code, {}).get("label", code).split(" (")[0]
