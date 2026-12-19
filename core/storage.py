"""Save and load retrieved prices so Modules 4 and 5 can reuse them."""
from __future__ import annotations

import pandas as pd

import config
from core.pricing import PRICE_COLUMNS

DEDUPE_KEYS = ["service_code", "region", "sku", "configuration", "description",
               "pricing_model", "lease_term", "purchase_option", "unit", "source"]


def load_saved_prices() -> pd.DataFrame:
    if not config.PRICES_FILE.exists():
        return pd.DataFrame(columns=PRICE_COLUMNS)
    df = pd.read_csv(config.PRICES_FILE, dtype=str).fillna("")
    df["price_per_unit_usd"] = df["price_per_unit_usd"].astype(float)
    return df


def save_prices(new_rows: pd.DataFrame) -> int:
    """Merge new rows into data/prices.csv (newest wins). Returns total rows stored."""
    combined = pd.concat([load_saved_prices(), new_rows.astype({"price_per_unit_usd": float})],
                         ignore_index=True)
    combined = combined.fillna("").astype({c: str for c in DEDUPE_KEYS})
    combined = combined.drop_duplicates(subset=DEDUPE_KEYS, keep="last")
    combined[PRICE_COLUMNS].to_csv(config.PRICES_FILE, index=False)
    return len(combined)


def clear_saved_prices() -> None:
    if config.PRICES_FILE.exists():
        config.PRICES_FILE.unlink()
