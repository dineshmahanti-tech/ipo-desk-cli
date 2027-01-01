import json
from pathlib import Path
from unittest.mock import patch

from src.analyzer import IPOMetrics, evaluate_ipo
from update_data import (
    DashboardPayload,
    IpoEntry,
    _update_feed_provenance,
    atomic_write_json,
    append_history,
    compute_verdict,
    merge_live_ipos,
    sync_track_record,
)


def test_small_cap_below_250cr_flagged():
    rules = {"scoring": {"small_cap_circuit_cr": 250.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 150.0, "gmp_pct": 5.3, "ofs_pct": 20, "sub_qib": 15.2}, rules)
    assert verdict == "SKIP / SMALL CAP"
    assert color == "amber"


def test_full_ofs_low_gmp_skipped():
    rules = {"scoring": {"small_cap_circuit_cr": 250.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 429.0, "gmp_pct": 1.5, "ofs_pct": 100, "sub_qib": 0.79}, rules)
    assert verdict == "SKIP FOR NOW"
    assert color == "red"


def test_strong_apply_threshold():
    rules = {"scoring": {"min_qib_strong_apply": 10.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 800.0, "gmp_pct": 22.0, "ofs_pct": 10, "sub_qib": 14.0}, rules)
    assert verdict == "STRONG APPLY"
    assert color == "green"


def test_analyzer_scoring_breakdown_and_differentiation():
    strong = IPOMetrics(
        name="Test Strong IPO",
        board="mainboard",
        issue_price=100.0,
        gmp=30.0,
        gmp_pct=30.0,
        qib_subscription=15.0,
        nii_subscription=12.0,
        retail_subscription=4.0,
        lot_size=100,
        ofs_pct=10,
        issue_size_cr=800.0,
        sentiment_mood="Bullish",
    )
    weak = IPOMetrics(
        name="Test Weak IPO",
        board="mainboard",
        issue_price=265.0,
        gmp=4.0,
        gmp_pct=1.5,
        qib_subscription=0.79,
        nii_subscription=9.12,
        retail_subscription=2.24,
        lot_size=56,
        ofs_pct=100,
        issue_size_cr=429.0,
        sentiment_mood="Mixed",
    )
    res_strong = evaluate_ipo(strong)
    res_weak = evaluate_ipo(weak)
    assert res_strong["score_num"] >= 4.0
    assert res_weak["score_num"] < res_strong["score_num"]
    assert res_strong["score_num"] != res_weak["score_num"]
    assert abs(sum(res_strong["breakdown"].values()) - res_strong["score_num"]) <= 0.1
    assert abs(sum(res_weak["breakdown"].values()) - res_weak["score_num"]) <= 0.1
    assert res_strong["verdict"] == "STRONG APPLY"
    assert res_weak["verdict"] == "SKIP FOR NOW"


def test_analyzer_no_data_fallback_consistent():
    empty = IPOMetrics(name="Empty IPO")
    res = evaluate_ipo(empty)
    assert res["score_num"] == 0.0
    assert sum(res["breakdown"].values()) == 0.0
    assert res["verdict"] == "WAIT / NO DATA"


def test_dashboard_payload_preserves_ui_fields():
    ipo = IpoEntry(
        name="Test IPO",
        verdict="WATCH TILL 4 PM",
        badge_color="amber",
        plain_reason="Sample check",
        issue_size="₹500 Cr",
        fresh_pct=70,
        ofs_pct=30,
        price_band="₹100 - ₹110",
        cutoff_price="₹110",
        lot_cost="₹14,960",
        max_day1_move="20% Max Move",
        close_date="30 Dec",
        countdown_target="2026-12-30T17:00:00+05:30",
        upi_deadline="Today, 5:00 PM IST",
        upi_status="Active",
        registrar="KFin Technologies",
        allotment_status="Pending",
        rhp_url="https://www.sebi.gov.in/",
        listing_date="04 Jan",
        sub_total="2.0x",
        score_num=3.2,
    )
    payload = DashboardPayload(
        last_updated_ist="30 Dec 2026, 10:30 AM IST",
        market_mood="NEUTRAL",
        market_mood_plain="Steady tape",
        ipos=[ipo],
    )
    dumped = payload.model_dump()
    assert dumped["ipos"][0]["registrar"] == "KFin Technologies"
    assert dumped["ipos"][0]["allotment_status"] == "Pending"
    assert dumped["ipos"][0]["countdown_target"] == "2026-12-30T17:00:00+05:30"
    assert dumped["ipos"][0]["upi_deadline"] == "Today, 5:00 PM IST"
    assert dumped["ipos"][0]["score_num"] == 3.2


def test_append_history_deduplicates_same_timestamp(tmp_path: Path):
    hist = tmp_path / "history.json"
    ipo = IpoEntry(
        name="Test IPO",
        verdict="WATCH TILL 4 PM",
        badge_color="amber",
        plain_reason="Sample check",
        issue_size="₹500 Cr",
        fresh_pct=70,
        ofs_pct=30,
        price_band="₹100 - ₹110",
        cutoff_price="₹110",
        lot_cost="₹14,960",
        max_day1_move="20% Max Move",
        close_date="30 Dec",
        listing_date="04 Jan",
        sub_total="2.0x",
    )
    payload = DashboardPayload(
        last_updated_ist="30 Dec 2026, 11:53 AM IST",
        market_mood="NEUTRAL",
        market_mood_plain="Steady",
        ipos=[ipo],
    )
    append_history(payload, history_path=hist)
    append_history(payload, history_path=hist)
    loaded = json.loads(hist.read_text(encoding="utf-8"))
    assert len(loaded) == 1


def test_merge_live_ipos_updates_existing_and_adds_new():
    existing = [{"name": "Oswal Cables", "sub_qib": 0.46, "sub_nii": 1.0, "sub_retail": 1.0, "sub_total": "1.0x", "pros": ["Keep"]}]
    live = [
        {"name": "Oswal Cables Limited", "is_sme": False, "sub_qib": 5.2, "sub_nii": 3.4, "sub_retail": 2.1, "sub_total": "3.80x"},
        {"name": "Fresh SME IPO", "is_sme": True, "sub_qib": 1.0, "sub_nii": 2.0, "sub_retail": 3.0, "sub_total": "2.10x", "issue_size_cr": 30.0},
    ]
    merged = merge_live_ipos(existing, live)
    assert len(merged) == 2
    assert merged[0]["sub_qib"] == 5.2
    assert merged[0]["pros"] == ["Keep"]
    assert merged[1]["is_sme"] is True


def test_sync_track_record_matches_recent_listings(tmp_path: Path):
    track = tmp_path / "track_record.json"
    recent = [
        {
            "name": "Anjali Labtech",
            "date": "28 Dec",
            "issue_price": "₹120",
            "listing_price": "₹180",
            "current_price": "₹185.50",
            "trend": [35.0, 38.0, 50.0],
            "previous_verdict": "STRONG APPLY",
            "good": True,
        }
    ]
    records = sync_track_record(recent, track_path=track)
    assert len(records) == 1
    assert records[0]["actual_listing_pct"] == 50.0
    assert records[0]["current_gain_pct"] == 54.6
    assert track.exists()


def test_sync_track_record_uses_atomic_json_writer(tmp_path: Path):
    track = tmp_path / "track_record.json"
    with patch("update_data.atomic_write_json", wraps=atomic_write_json) as writer:
        sync_track_record([{"name": "IPO", "issue_price": "₹100", "listing_price": "₹110"}], track_path=track)
    writer.assert_called_once()
    assert json.loads(track.read_text(encoding="utf-8"))[0]["name"] == "IPO"


def test_failed_telemetry_does_not_refresh_feed_timestamp():
    payload = {"last_updated_ist": "31 Dec 2026, 10:00 AM IST"}
    telemetry = {
        "fetch_status": "failed",
        "status": "stale",
        "source_url": "https://example.test/data",
        "error_message": "offline",
        "last_updated_ist": "01 Jan 2027, 10:00 AM IST",
    }

    _update_feed_provenance(payload, telemetry, "01 Jan 2027, 11:00 AM IST")

    assert payload["last_updated_ist"] == "31 Dec 2026, 10:00 AM IST"
    assert payload["generated_at_ist"] == "01 Jan 2027, 11:00 AM IST"
    assert payload["fetch_status"] == "failed"


def test_successful_telemetry_updates_feed_timestamp():
    payload = {"last_updated_ist": "31 Dec 2026, 10:00 AM IST"}
    telemetry = {
        "fetch_status": "ok",
        "status": "live",
        "source_url": "https://example.test/data",
        "error_message": None,
        "last_updated_ist": "01 Jan 2027, 10:00 AM IST",
    }

    _update_feed_provenance(payload, telemetry, "01 Jan 2027, 11:00 AM IST")

    assert payload["last_updated_ist"] == "01 Jan 2027, 10:00 AM IST"
    assert payload["generated_at_ist"] == "01 Jan 2027, 11:00 AM IST"
