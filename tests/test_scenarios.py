"""Tests for Module 3 scenario logic.  Run:  pytest -q"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import scenarios as sc  # noqa: E402


@pytest.fixture(autouse=True)
def temp_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(sc, "SCENARIOS_DIR", tmp_path)


def brief_example():
    s = sc.new_scenario("Brief example")
    s["resources"] = [sc.new_resource("AmazonEC2", "Web", {"instanceType": "t3.small", "count": 3}),
                      sc.new_resource("AmazonS3", "Files", {"storageGB": 500})]
    return s


def test_save_and_load_round_trip():
    saved = sc.save_scenario(brief_example())
    assert saved["id"] == "brief-example" and saved["created_at"]
    loaded = sc.load_scenario("brief-example")
    assert loaded["resources"][0]["config"]["count"] == 3
    assert loaded["resources"][0]["config"]["hoursPerMonth"] == 730  # default filled in


def test_ids_stay_unique():
    a, b = sc.save_scenario(brief_example()), sc.save_scenario(brief_example())
    assert {a["id"], b["id"]} == {"brief-example", "brief-example-2"}


def test_validation_catches_bad_values():
    s = brief_example()
    s["resources"][0]["config"]["count"] = 0
    s["resources"][0]["config"]["operatingSystem"] = "BeOS"
    errors = sc.validate_scenario(s)
    assert any("Number of instances" in e for e in errors)
    assert any("BeOS" in e for e in errors)
    with pytest.raises(ValueError):
        sc.save_scenario(s)


def test_empty_scenario_is_rejected():
    assert "Add at least one resource" in sc.validate_scenario(sc.new_scenario("Empty"))
    assert "Scenario name is required" in sc.validate_scenario(sc.new_scenario(""))


def test_duplicate_and_delete():
    orig = sc.save_scenario(brief_example())
    copy = sc.duplicate_scenario(orig["id"])
    assert copy["name"] == "Brief example (copy)" and copy["id"] != orig["id"]
    assert copy["resources"][0]["id"] != orig["resources"][0]["id"]
    sc.delete_scenario(orig["id"])
    assert [s["id"] for s in sc.list_scenarios()] == [copy["id"]]


def test_import_fills_missing_fields():
    data = {"name": "Imported", "region": "us-east-1",
            "resources": [{"service": "AWSLambda", "config": {"invocations": 5}}]}
    saved = sc.import_scenario(json.dumps(data))
    cfg = saved["resources"][0]["config"]
    assert cfg["invocations"] == 5 and cfg["memoryMB"] == 512


def test_summary_and_description():
    s = brief_example()
    s["resources"][0]["config"]["ebsGB"] = 100
    summary = sc.scenario_summary(s)
    assert summary["EC2 instances"] == 3 and summary["Block storage (GB)"] == 300
    assert summary["Object storage (GB)"] == 500
    assert sc.describe_resource(s["resources"][0]).startswith("3 x t3.small Linux")


def test_samples_seed_once_and_are_valid():
    assert sc.seed_samples_if_empty() == 3
    assert sc.seed_samples_if_empty() == 0
    for s in sc.list_scenarios():
        assert sc.validate_scenario(s) == []
