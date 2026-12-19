"""Module 3 - Infrastructure Configuration Builder: scenario model and storage.

A scenario is a hypothetical cloud environment saved as data/scenarios/<id>.json:

{
  "id": "brief-example", "name": "...", "description": "...",
  "region": "us-east-1", "department": "E-commerce", "environment": "Production",
  "created_at": "...", "updated_at": "...",
  "resources": [
    {"id": "a1b2c3", "service": "AmazonEC2", "name": "Web servers",
     "config": {"instanceType": "t3.small", "operatingSystem": "Linux",
                "count": 3, "hoursPerMonth": 730, "ebsVolumeType": "gp3", "ebsGB": 100}},
    ...
  ]
}

Module 4 (Cost Estimator) reads these files and multiplies each resource's usage
by the matching price in data/prices.csv. Module 5 (Pricing Comparison) re-prices
the same resources under other pricing models.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

import config

SCENARIOS_DIR = config.DATA_DIR / "scenarios"
SCENARIOS_DIR.mkdir(exist_ok=True)

HOURS_PER_MONTH = 730  # AWS convention: 24 x 365 / 12

DEPARTMENTS = ["Development", "E-commerce", "Analytics", "Customer Services", "IT Operations"]
ENVIRONMENTS = ["Production", "Staging", "Development", "Test"]

# ---------------------------------------------------------------------------
# Resource schemas: which fields the form shows for each service.
# kind: "select" (options list or a key resolved at runtime), "int", "float"
# ---------------------------------------------------------------------------
SERVICE_SCHEMAS: dict[str, dict] = {
    "AmazonEC2": {
        "label": "EC2 (virtual servers)",
        "fields": [
            ("instanceType", "Instance type", "select", "ec2_types", "t3.small"),
            ("operatingSystem", "Operating system", "select", ["Linux", "Windows"], "Linux"),
            ("count", "Number of instances", "int", (1, 500), 3),
            ("hoursPerMonth", "Hours running per month", "int", (1, HOURS_PER_MONTH), HOURS_PER_MONTH),
            ("ebsVolumeType", "EBS volume type", "select", ["gp3", "gp2"], "gp3"),
            ("ebsGB", "EBS storage per instance (GB)", "int", (0, 16000), 100),
        ],
    },
    "AmazonS3": {
        "label": "S3 (object storage)",
        "fields": [
            ("storageClass", "Storage class", "select",
             ["Standard", "Standard-IA", "Glacier Flexible Retrieval"], "Standard"),
            ("storageGB", "Storage (GB-month)", "int", (0, 10_000_000), 500),
            ("putRequests", "PUT/COPY/POST/LIST requests per month", "int", (0, 10**11), 100_000),
            ("getRequests", "GET requests per month", "int", (0, 10**11), 1_000_000),
        ],
    },
    "AWSLambda": {
        "label": "Lambda (serverless functions)",
        "fields": [
            ("invocations", "Invocations per month", "int", (0, 10**11), 2_000_000),
            ("avgDurationMs", "Average duration (ms)", "int", (1, 900_000), 200),
            ("memoryMB", "Memory (MB)", "select", [128, 256, 512, 1024, 2048], 512),
        ],
    },
    "AmazonDynamoDB": {
        "label": "DynamoDB (NoSQL database, on-demand)",
        "fields": [
            ("readRequests", "Read requests per month", "int", (0, 10**12), 1_000_000),
            ("writeRequests", "Write requests per month", "int", (0, 10**12), 200_000),
            ("storageGB", "Storage (GB)", "int", (0, 1_000_000), 25),
        ],
    },
    "AmazonRDS": {
        "label": "RDS (relational database)",
        "fields": [
            ("instanceType", "DB instance class", "select", "rds_types", "db.t3.medium"),
            ("databaseEngine", "Engine", "select", ["MySQL", "PostgreSQL"], "MySQL"),
            ("deploymentOption", "Deployment", "select", ["Single-AZ", "Multi-AZ"], "Single-AZ"),
            ("count", "Number of instances", "int", (1, 50), 1),
            ("hoursPerMonth", "Hours running per month", "int", (1, HOURS_PER_MONTH), HOURS_PER_MONTH),
            ("storageGB", "Storage (GB)", "int", (20, 65_536), 100),
        ],
    },
    "AWSELB": {
        "label": "Application Load Balancer",
        "fields": [
            ("count", "Number of load balancers", "int", (1, 50), 1),
            ("hoursPerMonth", "Hours running per month", "int", (1, HOURS_PER_MONTH), HOURS_PER_MONTH),
            ("lcuPerHour", "Average LCUs per hour", "float", (0.0, 1000.0), 1.0),
        ],
    },
}

FALLBACK_OPTIONS = {
    "ec2_types": ["t3.micro", "t3.small", "t3.medium", "t3.large", "m5.large", "c5.large"],
    "rds_types": ["db.t3.micro", "db.t3.small", "db.t3.medium"],
}


def resolve_options(spec, known_prices=None) -> list:
    """Turn a schema option key ("ec2_types") into a list, adding any priced types."""
    if isinstance(spec, list):
        return spec
    options = list(FALLBACK_OPTIONS.get(spec, []))
    if known_prices is not None and not known_prices.empty:
        svc = {"ec2_types": "AmazonEC2", "rds_types": "AmazonRDS"}.get(spec)
        for attrs in known_prices.loc[known_prices["service_code"] == svc, "attributes"]:
            try:
                t = json.loads(attrs).get("instanceType")
            except (TypeError, ValueError):
                t = None
            if t and t not in options:
                options.append(t)
    return sorted(options)


def default_config(service: str) -> dict:
    return {key: default for key, _l, _k, _o, default in SERVICE_SCHEMAS[service]["fields"]}


def describe_resource(resource: dict) -> str:
    """One-line human summary, e.g. '3 x t3.small Linux, 730 h/mo, 100 GB gp3'."""
    c, s = resource["config"], resource["service"]
    if s == "AmazonEC2":
        ebs = f", {c['ebsGB']} GB {c['ebsVolumeType']} each" if c.get("ebsGB") else ""
        return f"{c['count']} x {c['instanceType']} {c['operatingSystem']}, {c['hoursPerMonth']} h/mo{ebs}"
    if s == "AmazonS3":
        return (f"{c['storageGB']:,} GB {c['storageClass']}, {c['putRequests']:,} PUT + "
                f"{c['getRequests']:,} GET requests/mo")
    if s == "AWSLambda":
        return f"{c['invocations']:,} invocations/mo, {c['avgDurationMs']} ms, {c['memoryMB']} MB"
    if s == "AmazonDynamoDB":
        return (f"{c['readRequests']:,} reads + {c['writeRequests']:,} writes/mo, "
                f"{c['storageGB']} GB")
    if s == "AmazonRDS":
        return (f"{c['count']} x {c['instanceType']} {c['databaseEngine']} {c['deploymentOption']}, "
                f"{c['hoursPerMonth']} h/mo, {c['storageGB']} GB")
    if s == "AWSELB":
        return f"{c['count']} x ALB, {c['hoursPerMonth']} h/mo, {c['lcuPerHour']} LCU/h"
    return json.dumps(c)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_resource(resource: dict) -> list[str]:
    errors = []
    service = resource.get("service")
    if service not in SERVICE_SCHEMAS:
        return [f"Unknown service: {service}"]
    cfg = resource.get("config", {})
    for key, label, kind, opts, _default in SERVICE_SCHEMAS[service]["fields"]:
        if key not in cfg:
            errors.append(f"{label} is missing")
            continue
        value = cfg[key]
        if kind in ("int", "float"):
            lo, hi = opts
            if not isinstance(value, (int, float)) or not lo <= value <= hi:
                errors.append(f"{label} must be between {lo:,} and {hi:,}")
        elif kind == "select" and isinstance(opts, list) and value not in opts:
            errors.append(f"{label} '{value}' is not a valid option")
    return errors


def validate_scenario(scenario: dict) -> list[str]:
    errors = []
    if not str(scenario.get("name", "")).strip():
        errors.append("Scenario name is required")
    if not scenario.get("region"):
        errors.append("Region is required")
    if not scenario.get("resources"):
        errors.append("Add at least one resource")
    for i, r in enumerate(scenario.get("resources", []), 1):
        errors += [f"Resource {i} ({r.get('name') or r.get('service')}): {e}"
                   for e in validate_resource(r)]
    return errors


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "scenario"


def new_resource(service: str, name: str = "", cfg: dict | None = None) -> dict:
    return {"id": uuid.uuid4().hex[:6], "service": service,
            "name": name or SERVICE_SCHEMAS[service]["label"].split(" (")[0],
            "config": {**default_config(service), **(cfg or {})}}


def new_scenario(name: str = "", region: str = "us-east-1", **meta) -> dict:
    return {"id": "", "name": name, "description": meta.get("description", ""),
            "region": region, "department": meta.get("department", DEPARTMENTS[0]),
            "environment": meta.get("environment", ENVIRONMENTS[0]),
            "created_at": "", "updated_at": "", "resources": []}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
def _path(scenario_id: str):
    return SCENARIOS_DIR / f"{scenario_id}.json"


def list_scenarios() -> list[dict]:
    out = []
    for p in sorted(SCENARIOS_DIR.glob("*.json")):
        try:
            out.append(json.loads(p.read_text()))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda s: s.get("name", "").lower())


def load_scenario(scenario_id: str) -> dict | None:
    p = _path(scenario_id)
    return json.loads(p.read_text()) if p.exists() else None


def save_scenario(scenario: dict) -> dict:
    """Validate and write. A new scenario gets an id from its name (kept unique)."""
    errors = validate_scenario(scenario)
    if errors:
        raise ValueError("; ".join(errors))
    s = json.loads(json.dumps(scenario))  # deep copy
    if not s.get("id"):
        base, n = slugify(s["name"]), 2
        s["id"] = base
        while _path(s["id"]).exists():
            s["id"], n = f"{base}-{n}", n + 1
        s["created_at"] = _now()
    s["updated_at"] = _now()
    _path(s["id"]).write_text(json.dumps(s, indent=2))
    return s


def delete_scenario(scenario_id: str) -> None:
    p = _path(scenario_id)
    if p.exists():
        p.unlink()


def duplicate_scenario(scenario_id: str, new_name: str | None = None) -> dict:
    src = load_scenario(scenario_id)
    if src is None:
        raise ValueError(f"No scenario '{scenario_id}'")
    copy = {**json.loads(json.dumps(src)), "id": "", "name": new_name or f"{src['name']} (copy)"}
    for r in copy["resources"]:
        r["id"] = uuid.uuid4().hex[:6]
    return save_scenario(copy)


def import_scenario(text: str) -> dict:
    data = json.loads(text)
    data["id"] = ""  # always saved as a new scenario
    for r in data.get("resources", []):
        r.setdefault("id", uuid.uuid4().hex[:6])
        if r.get("service") in SERVICE_SCHEMAS:
            r["config"] = {**default_config(r["service"]), **r.get("config", {})}
    return save_scenario(data)


def scenario_summary(scenario: dict) -> dict:
    """Totals used by the comparison table and later by Module 4."""
    res = scenario.get("resources", [])
    ec2 = [r for r in res if r["service"] == "AmazonEC2"]
    return {
        "Scenario": scenario.get("name", ""),
        "Department": scenario.get("department", ""),
        "Environment": scenario.get("environment", ""),
        "Region": scenario.get("region", ""),
        "Resources": len(res),
        "Services": ", ".join(sorted({SERVICE_SCHEMAS[r["service"]]["label"].split(" (")[0]
                                      for r in res if r["service"] in SERVICE_SCHEMAS})),
        "EC2 instances": sum(r["config"].get("count", 0) for r in ec2),
        "Block storage (GB)": sum(r["config"].get("count", 0) * r["config"].get("ebsGB", 0) for r in ec2)
        + sum(r["config"].get("storageGB", 0) for r in res if r["service"] == "AmazonRDS"),
        "Object storage (GB)": sum(r["config"].get("storageGB", 0) for r in res if r["service"] == "AmazonS3"),
        "Updated": scenario.get("updated_at", "")[:16].replace("T", " "),
    }


# ---------------------------------------------------------------------------
# Sample scenarios (from the project brief) so the demo has data on first run
# ---------------------------------------------------------------------------
def sample_scenarios() -> list[dict]:
    brief = new_scenario("Brief example environment", department="Development",
                         environment="Development",
                         description="The example configuration from the project brief, Module 3.")
    brief["resources"] = [
        new_resource("AmazonEC2", "App servers", {"instanceType": "t3.small", "count": 3, "ebsGB": 100}),
        new_resource("AmazonS3", "File storage", {"storageGB": 500}),
        new_resource("AmazonDynamoDB", "Session table", {"readRequests": 1_000_000}),
        new_resource("AWSLambda", "Background jobs", {"invocations": 2_000_000}),
        new_resource("AmazonRDS", "Main database", {"instanceType": "db.t3.medium"}),
    ]
    shop = new_scenario("E-commerce production", department="E-commerce",
                        description="Online shopping platform: EC2, RDS, S3, ELB (from the brief's scenario).")
    shop["resources"] = [
        new_resource("AWSELB", "Public load balancer", {"lcuPerHour": 2.0}),
        new_resource("AmazonEC2", "Web tier", {"instanceType": "m5.large", "count": 4, "ebsGB": 50}),
        new_resource("AmazonRDS", "Orders database",
                     {"instanceType": "db.t3.medium", "deploymentOption": "Multi-AZ", "storageGB": 200}),
        new_resource("AmazonS3", "Product images", {"storageGB": 1_000, "getRequests": 20_000_000}),
    ]
    support = new_scenario("Customer Services serverless", department="Customer Services",
                           description="Customer support app: Lambda, DynamoDB, S3 (from the brief's scenario).")
    support["resources"] = [
        new_resource("AWSLambda", "Ticket API", {"invocations": 5_000_000, "avgDurationMs": 150,
                                                 "memoryMB": 256}),
        new_resource("AmazonDynamoDB", "Tickets table", {"readRequests": 10_000_000,
                                                         "writeRequests": 2_000_000, "storageGB": 40}),
        new_resource("AmazonS3", "Attachments", {"storageGB": 200}),
    ]
    return [brief, shop, support]


def seed_samples_if_empty() -> int:
    if any(SCENARIOS_DIR.glob("*.json")):
        return 0
    for s in sample_scenarios():
        save_scenario(s)
    return 3
