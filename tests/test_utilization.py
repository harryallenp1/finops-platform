
import pandas as pd

from core.utilization import (
    classify_resource,
    summarize_utilization,
    analyze_utilization
)

import config


def test_underutilized_resource():

    resource = {
        "AvgCPU": 15,
        "AvgMemory": 25,
        "MaxPeakCPU": 35,
        "MaxNetwork": 20,
        "MaxDisk": 25,
        "Observations": 5
    }

    assert classify_resource(resource) == (
        "Potentially Underutilized"
    )


def test_high_utilization():

    resource = {
        "AvgCPU": 85,
        "AvgMemory": 80,
        "MaxPeakCPU": 98,
        "MaxNetwork": 72,
        "MaxDisk": 68,
        "Observations": 5
    }

    assert classify_resource(resource) == (
        "High Utilization"
    )


def test_memory_prevents_downsizing():

    resource = {
        "AvgCPU": 15,
        "AvgMemory": 75,
        "MaxPeakCPU": 35,
        "MaxNetwork": 20,
        "MaxDisk": 25,
        "Observations": 5
    }

    assert classify_resource(resource) == "Normal"


def test_insufficient_observations():

    resource = {
        "AvgCPU": 15,
        "AvgMemory": 25,
        "MaxPeakCPU": 35,
        "MaxNetwork": 20,
        "MaxDisk": 25,
        "Observations": 1
    }

    assert classify_resource(resource) == "Normal"


def test_utilization_summary():

    df = pd.read_csv(
        config.DATA_DIR / "utilization_data.csv"
    )

    summary = summarize_utilization(df)

    assert len(summary) == 4

    ec2 = summary[
        summary["Instance"] == "EC2-01"
    ].iloc[0]

    assert ec2["AvgCPU"] == 15
    assert ec2["Observations"] == 5


def test_utilization_analysis():

    df = pd.read_csv(
        config.DATA_DIR / "utilization_data.csv"
    )

    analysis = analyze_utilization(df)

    candidates = analysis[
        analysis["Status"] ==
        "Potentially Underutilized"
    ]

    assert len(candidates) == 2

    assert (
        analysis["MonthlySavings"] >= 0
    ).all()
