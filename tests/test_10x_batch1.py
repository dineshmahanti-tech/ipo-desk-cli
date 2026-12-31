from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.calibration import compute_calibration_analytics
from src.velocity import compute_velocity_metrics

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent


def test_compute_velocity_metrics_detects_late_surge():
    t0 = datetime(2026, 12, 31, 13, 0, tzinfo=IST)
    t1 = datetime(2026, 12, 31, 15, 0, tzinfo=IST)
    history = [
        {"timestamp_ist": t0.isoformat(), "ipos": [{"name": "Alpha IPO", "qib": 2.0}]},
    ]
    res = compute_velocity_metrics("Alpha IPO", current_qib=10.0, history=history, now_ist=t1)
    assert res["qib_velocity_per_hr"] == 4.0
    assert res["is_late_surge"] is True

    # Flat demand -> no surge
    flat = compute_velocity_metrics("Alpha IPO", current_qib=2.5, history=history, now_ist=t1)
    assert flat["is_late_surge"] is False


def test_compute_calibration_analytics_accuracy_and_gmp_error():
    records = [
        {"name": "Win Co", "verdict": "STRONG APPLY", "gmp_day3_pct": 30.0, "actual_listing_pct": 40.0, "hit": True},
        {"name": "Skip Co", "verdict": "SKIP", "gmp_day3_pct": 2.0, "actual_listing_pct": -1.0, "hit": True},
        {"name": "Miss Co", "verdict": "APPLY", "gmp_day3_pct": 25.0, "actual_listing_pct": 5.0, "hit": False},
    ]
    stats = compute_calibration_analytics(records, now_ist=datetime(2026, 12, 31, 12, 0, tzinfo=IST))
    assert stats["total_evaluated"] == 3
    assert stats["hits"] == 2
    assert stats["hit_rate_pct"] == 66.7
    assert stats["apply_hit_rate_pct"] == 50.0
    assert stats["skip_saved_count"] == 1
    assert stats["avg_gmp_error_pct"] == round((10.0 + 3.0 + 20.0) / 3, 1)
    assert stats["best_call"]["name"] == "Win Co"
    assert stats["worst_call"]["name"] == "Skip Co"


def test_index_html_has_10x_edge_strip_and_surge_pill():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "analytics.json" in html
    assert "Late QIB Surge" in html
    assert "GMP Error" in html
