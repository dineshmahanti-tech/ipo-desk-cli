from pathlib import Path

from src.allocation import (
    compute_listing_exit_math,
    multi_pan_win_probability,
    solve_capital_split,
)

ROOT = Path(__file__).resolve().parent.parent


def test_multi_pan_win_probability():
    assert multi_pan_win_probability(0.25, 1) == 0.25
    assert multi_pan_win_probability(0.25, 3) == round(1 - (0.75 ** 3), 4)
    assert multi_pan_win_probability(1.0, 4) == 1.0
    assert multi_pan_win_probability(0.0, 5) == 0.0


def test_solve_capital_split_greedy_ev_per_rupee():
    ipos = [
        {"name": "High Ratio", "lot_cost_num": 15000, "ev_per_pan": 900},
        {"name": "Low Ratio", "lot_cost_num": 15000, "ev_per_pan": 300},
        {"name": "Negative EV", "lot_cost_num": 15000, "ev_per_pan": -100},
    ]
    res = solve_capital_split(ipos, budget_rs=30000, max_pans=2)
    assert res["allocations"] == [
        {"name": "High Ratio", "lots": 2, "capital_used": 30000.0, "est_ev": 1800.0}
    ]
    assert res["remaining_cash"] == 0.0
    assert res["total_est_ev"] == 1800.0


def test_compute_listing_exit_math_with_charges_and_stcg():
    res = compute_listing_exit_math(
        issue_price=100.0,
        listing_price=150.0,
        shares=100,
        trailing_sl_pct=5.0,
        dp_and_statutory_rs=40.0,
        apply_stcg_tax=True,
    )
    assert res["stop_loss_price"] == 142.5
    assert res["gross_gain"] == 5000.0
    assert res["net_before_tax"] == 4960.0
    assert res["stcg_tax"] == 992.0
    assert res["net_after_tax"] == 3968.0


def test_index_html_has_batch_b_features():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "chance of ≥1 lot" in html
    assert "★ Best" in html
    assert "exportBackupJson" in html
    assert "importBackupJson" in html
