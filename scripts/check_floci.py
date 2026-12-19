"""Step 1 of the brief: test which Pricing operations your installed Floci supports.

Run (with Floci running):  python scripts/check_floci.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from core import pricing  # noqa: E402


def main():
    print(f"Floci endpoint: {config.FLOCI_ENDPOINT}\n")
    client = pricing.get_pricing_client()
    ok, msg = pricing.check_connection(client)
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        print("\nStart Floci first (see README), then re-run.")
        return

    services = pricing.list_services(client)
    print(f"OK   DescribeServices -> {len(services)} services")
    for s in services:
        attrs = s.get("AttributeNames", [])
        print(f"       {s['ServiceCode']}: {len(attrs)} attributes")

    for svc in [s["ServiceCode"] for s in services]:
        try:
            regions = pricing.get_attribute_values(client, svc, "regionCode")
            print(f"OK   GetAttributeValues {svc}.regionCode -> {regions[:10]}")
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL GetAttributeValues {svc}: {exc}")
        try:
            rows = pricing.flatten_products(pricing.get_products(client, svc, {"regionCode": "us-east-1"}))
            print(f"OK   GetProducts {svc} us-east-1 -> {len(rows)} price rows")
            if not rows.empty:
                print(rows[["configuration", "pricing_model", "unit", "price_per_unit_usd"]]
                      .head(5).to_string(index=False))
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL GetProducts {svc}: {exc}")
        print()


if __name__ == "__main__":
    main()
