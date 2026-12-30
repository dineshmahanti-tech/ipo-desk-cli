import json
from pathlib import Path
from src.ingest import validate_dashboard_schema, fetch_live_ipo_telemetry


def test_validate_dashboard_schema_valid():
    fixture_path = Path("tests/fixtures/sample_ipo.json")
    if fixture_path.exists():
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        assert validate_dashboard_schema(data) is True


def test_validate_dashboard_schema_invalid():
    assert validate_dashboard_schema(None) is False
    assert validate_dashboard_schema({}) is False
    assert validate_dashboard_schema({"ipos": "not-a-list"}) is False
    assert validate_dashboard_schema({"ipos": [{"not-name": 123}]}) is False


def test_fetch_live_ipo_telemetry_structure():
    telemetry = fetch_live_ipo_telemetry()
    assert isinstance(telemetry, dict)
    assert "last_updated_ist" in telemetry
    assert "fetch_status" in telemetry
    assert telemetry["fetch_status"] in ["ok", "partial", "failed"]
