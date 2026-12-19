"""Build data/fallback_prices.csv: documented price assumptions used when Floci's
small bundled snapshot has no price for a selection.

These are APPROXIMATE AWS public list prices for us-east-1 (USD), taken as
assumptions for coursework. Verify against the AWS pricing pages before
quoting them, and keep them labelled "Documented assumption" in the app.

Run:  python scripts/build_fallback_prices.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

R = "us-east-1"
NOTE = "Approx. AWS public list price (assumption, verify)"

# (service_code, attributes, description, pricing_model, lease_term, purchase_option, unit, price)
ROWS = [
    # EC2 - Linux, shared tenancy, On-Demand
    *[("AmazonEC2", {"instanceType": t, "operatingSystem": "Linux", "tenancy": "Shared"},
       f"{t} Linux On-Demand", "OnDemand", "", "", "Hrs", p)
      for t, p in [("t3.micro", 0.0104), ("t3.small", 0.0208), ("t3.medium", 0.0416),
                   ("t3.large", 0.0832), ("m5.large", 0.096), ("c5.large", 0.085)]],
    # EC2 - Reserved 1yr No Upfront (for Module 5 comparison)
    *[("AmazonEC2", {"instanceType": t, "operatingSystem": "Linux", "tenancy": "Shared"},
       f"{t} Linux Reserved 1yr No Upfront", "Reserved", "1yr", "No Upfront", "Hrs", p)
      for t, p in [("t3.micro", 0.0065), ("t3.small", 0.013), ("t3.medium", 0.026),
                   ("t3.large", 0.052), ("m5.large", 0.060), ("c5.large", 0.054)]],
    # S3 storage classes (first 50 TB tier for Standard)
    ("AmazonS3", {"storageClass": "General Purpose", "volumeType": "Standard"},
     "S3 Standard storage, first 50 TB", "OnDemand", "", "", "GB-Mo", 0.023),
    ("AmazonS3", {"storageClass": "Infrequent Access", "volumeType": "Standard - Infrequent Access"},
     "S3 Standard-IA storage", "OnDemand", "", "", "GB-Mo", 0.0125),
    ("AmazonS3", {"storageClass": "Archive", "volumeType": "Amazon Glacier"},
     "S3 Glacier Flexible Retrieval storage", "OnDemand", "", "", "GB-Mo", 0.0036),
    ("AmazonS3", {"storageClass": "General Purpose", "group": "S3-API-Tier1"},
     "S3 PUT/COPY/POST/LIST requests", "OnDemand", "", "", "Requests", 0.000005),
    ("AmazonS3", {"storageClass": "General Purpose", "group": "S3-API-Tier2"},
     "S3 GET and other requests", "OnDemand", "", "", "Requests", 0.0000004),
    # Lambda
    ("AWSLambda", {"group": "AWS-Lambda-Requests"},
     "Lambda requests", "OnDemand", "", "", "Requests", 0.0000002),
    ("AWSLambda", {"group": "AWS-Lambda-Duration"},
     "Lambda compute duration (x86)", "OnDemand", "", "", "Lambda-GB-Second", 0.0000166667),
    # EBS
    ("AmazonEBS", {"volumeApiName": "gp3"}, "EBS gp3 storage", "OnDemand", "", "", "GB-Mo", 0.08),
    ("AmazonEBS", {"volumeApiName": "gp2"}, "EBS gp2 storage", "OnDemand", "", "", "GB-Mo", 0.10),
    # RDS (MySQL, Single-AZ)
    *[("AmazonRDS", {"instanceType": t, "databaseEngine": "MySQL", "deploymentOption": "Single-AZ"},
       f"RDS {t} MySQL Single-AZ", "OnDemand", "", "", "Hrs", p)
      for t, p in [("db.t3.micro", 0.017), ("db.t3.small", 0.034), ("db.t3.medium", 0.068)]],
    ("AmazonRDS", {"group": "RDS-Storage", "volumeType": "General Purpose"},
     "RDS gp2 storage", "OnDemand", "", "", "GB-Mo", 0.115),
    # DynamoDB on-demand
    ("AmazonDynamoDB", {"group": "DDB-ReadUnits"},
     "DynamoDB on-demand read request units", "OnDemand", "", "", "ReadRequestUnits", 0.000000125),
    ("AmazonDynamoDB", {"group": "DDB-WriteUnits"},
     "DynamoDB on-demand write request units", "OnDemand", "", "", "WriteRequestUnits", 0.000000625),
    ("AmazonDynamoDB", {"group": "DDB-Storage"},
     "DynamoDB storage", "OnDemand", "", "", "GB-Mo", 0.25),
    # Load balancing / networking / backup
    ("AWSELB", {"productFamily": "Load Balancer-Application"},
     "Application Load Balancer hours", "OnDemand", "", "", "Hrs", 0.0225),
    ("AWSELB", {"productFamily": "Load Balancer-Application", "group": "ELB:Balancer-LCU"},
     "Application Load Balancer LCU-hours", "OnDemand", "", "", "LCU-Hrs", 0.008),
    ("AmazonCloudFront", {"group": "CloudFront-DataTransfer-Out"},
     "CloudFront data transfer out, first 10 TB (North America)", "OnDemand", "", "", "GB", 0.085),
    ("AWSBackup", {"group": "EBS-Backup-Storage"},
     "AWS Backup warm storage (EBS snapshots)", "OnDemand", "", "", "GB-Mo", 0.05),
]


def main():
    rows = []
    for i, (svc, attrs, desc, model, lease, option, unit, price) in enumerate(ROWS, 1):
        rows.append({
            "service_code": svc, "region": R, "sku": f"ASSUMED-{i:03d}",
            "configuration": " / ".join(list(attrs.values())[:3]), "description": desc,
            "pricing_model": model, "lease_term": lease, "purchase_option": option,
            "unit": unit, "price_per_unit_usd": price, "begin_range": "", "end_range": "",
            "attributes": json.dumps({"regionCode": R, **attrs}, sort_keys=True),
            "source": config.SOURCE_ASSUMPTION, "retrieved_at": NOTE,
        })
    pd.DataFrame(rows).to_csv(config.FALLBACK_PRICES_FILE, index=False)
    print(f"Wrote {len(rows)} rows to {config.FALLBACK_PRICES_FILE}")


if __name__ == "__main__":
    main()
