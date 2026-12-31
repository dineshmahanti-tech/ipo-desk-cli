from scripts.generate_badge import render_accuracy_badge_svg
from src.sources.common import is_host_open, reset_circuit_breaker, trip_host


def test_http_circuit_breaker_trips_and_resets():
    reset_circuit_breaker()
    url = "https://example.invalid/ipo-gmp"
    assert is_host_open(url, now_ts=1000.0) is False
    trip_host(url, cooldown_seconds=60, now_ts=1000.0)
    assert is_host_open(url, now_ts=1030.0) is True
    assert is_host_open(url, now_ts=1061.0) is False
    reset_circuit_breaker()
    assert is_host_open(url, now_ts=1030.0) is False


def test_accuracy_badge_svg_renders_hit_rate():
    svg = render_accuracy_badge_svg([{"hit": True}, {"hit": True}, {"hit": False}, {"hit": True}])
    assert "75% (3/4)" in svg
    assert "#10b981" in svg
    empty_svg = render_accuracy_badge_svg([])
    assert "N/A" in empty_svg
