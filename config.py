"""Shared settings for the Cloud FinOps platform.

Values can be overridden with environment variables (or a .env file).
"""
import os
from pathlib import Path

try:  # optional: load a .env file if python-dotenv is installed
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Floci (local AWS emulator) connection
FLOCI_ENDPOINT = os.getenv("FLOCI_ENDPOINT", "http://localhost:4566")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")  # Pricing API lives in us-east-1
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "test")  # Floci accepts dummy keys
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "test")

# Files shared between modules
PRICES_FILE = DATA_DIR / "prices.csv"            # Module 1 output -> read by Modules 4 and 5
FALLBACK_PRICES_FILE = DATA_DIR / "fallback_prices.csv"  # documented assumptions

# Data source labels (the brief requires actual vs. assumed data to be clearly labelled)
SOURCE_FLOCI = "Floci Pricing API"
SOURCE_ASSUMPTION = "Documented assumption"

# Services offered in the explorer (ServiceCode -> friendly name)
SUPPORTED_SERVICES = {
    "AmazonEC2": "EC2 (Compute)",
    "AWSLambda": "Lambda (Compute)",
    "AmazonS3": "S3 (Storage)",
    "AmazonEBS": "EBS (Storage)",
    "AmazonRDS": "RDS (Database)",
    "AmazonDynamoDB": "DynamoDB (Database)",
    "AWSELB": "Elastic Load Balancing (Networking)",
    "AmazonCloudFront": "CloudFront (Networking)",
    "AWSBackup": "AWS Backup",
}

# Filters shown per service (Pricing API attribute names)
SERVICE_FILTERS = {
    "AmazonEC2": ["instanceType", "operatingSystem", "tenancy"],
    "AmazonS3": ["storageClass", "volumeType"],
    "AWSLambda": ["group"],
    "AmazonRDS": ["instanceType", "databaseEngine", "deploymentOption"],
    "AmazonDynamoDB": ["group"],
    "AmazonEBS": ["volumeApiName"],
}
