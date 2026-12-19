
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_billing_data():
    df = pd.read_csv(DATA_DIR / "billing_records.csv")
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df


def get_total_cost(df):
    return round(df["cost"].sum(), 2)


def get_service_cost(df):
    return (
        df.groupby("service", as_index=False)["cost"]
        .sum()
        .sort_values("cost", ascending=False)
    )


def get_department_cost(df):
    return (
        df.groupby("department", as_index=False)["cost"]
        .sum()
        .sort_values("cost", ascending=False)
    )


def get_region_cost(df):
    return (
        df.groupby("region", as_index=False)["cost"]
        .sum()
        .sort_values("cost", ascending=False)
    )


def get_daily_cost(df):
    return df.groupby("date", as_index=False)["cost"].sum()


def get_monthly_cost(df):
    return df.groupby("month", as_index=False)["cost"].sum()
