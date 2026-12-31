from pathlib import Path

from src.analyzer import IPOMetrics, evaluate_ipo
from src.cli import cmd_briefing, cmd_export_csv
from src.history_ops import compact_history


def test_compact_history_collapses_plateaus():
    snaps = [
        {"timestamp_ist": "1", "ipos": [{"name": "A", "qib": 1.0, "nii": 1.0, "retail": 1.0, "gmp_pct": 5.0, "verdict": "WATCH"}]},
        {"timestamp_ist": "2", "ipos": [{"name": "A", "qib": 1.0, "nii": 1.0, "retail": 1.0, "gmp_pct": 5.0, "verdict": "WATCH"}]},
        {"timestamp_ist": "3", "ipos": [{"name": "A", "qib": 1.0, "nii": 1.0, "retail": 1.0, "gmp_pct": 5.0, "verdict": "WATCH"}]},
        {"timestamp_ist": "4", "ipos": [{"name": "A", "qib": 2.5, "nii": 1.0, "retail": 1.0, "gmp_pct": 5.0, "verdict": "WATCH"}]},
    ]
    compacted = compact_history(snaps)
    assert len(compacted) == 3
    assert [s["timestamp_ist"] for s in compacted] == ["1", "3", "4"]


def test_analyzer_confidence_reason():
    ipo = IPOMetrics(
        name="Small Co",
        board="mainboard",
        issue_price=100.0,
        gmp=0.0,
        gmp_pct=0.0,
        qib_subscription=15.0,
        nii_subscription=10.0,
        retail_subscription=2.0,
        issue_size_cr=150.0,
    )
    res = evaluate_ipo(ipo)
    assert "Strong QIB" in res["confidence_reason"]
    assert "flat GMP" in res["confidence_reason"]
    assert "5% circuit" in res["confidence_reason"]


def test_cli_briefing_and_export_csv(tmp_path: Path):
    assert cmd_briefing() == 0
    out_csv = tmp_path / "export.csv"
    data = {"ipos": [{"name": "Test IPO", "is_sme": False, "verdict": "WATCH", "lot_cost_num": 14800}]}
    assert cmd_export_csv(data, out_csv) == 0
    text = out_csv.read_text(encoding="utf-8")
    assert "Test IPO" in text
    assert "14800" in text
