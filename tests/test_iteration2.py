from src.analyzer import IPOMetrics, evaluate_ipo


def test_tiny_qib_bucket_trap_dampened():
    rules = {"scoring": {"tiny_qib_bucket_cr": 60.0, "sme_min_qib_strong_apply": 20.0}}
    tiny = IPOMetrics(
        name="Tiny SME",
        board="sme",
        issue_price=81.0,
        gmp=0.0,
        gmp_pct=0.0,
        qib_subscription=239.0,
        nii_subscription=100.0,
        retail_subscription=50.0,
        issue_size_cr=21.07,
    )
    large = IPOMetrics(
        name="Large Mainboard",
        board="mainboard",
        issue_price=500.0,
        gmp=120.0,
        gmp_pct=24.0,
        qib_subscription=40.0,
        nii_subscription=25.0,
        retail_subscription=4.0,
        issue_size_cr=1500.0,
        sentiment_mood="Bullish",
    )
    r_tiny = evaluate_ipo(tiny, rules=rules)
    r_large = evaluate_ipo(large, rules=rules)
    assert r_tiny["breakdown"]["qib"] == 0.7
    assert any("Tiny QIB bucket" in r for r in r_tiny["reasons"])
    assert r_large["score_num"] > r_tiny["score_num"]


def test_negative_gmp_penalized_and_flagged():
    neg = IPOMetrics(
        name="Discount Risk IPO",
        board="mainboard",
        issue_price=200.0,
        gmp=-14.0,
        gmp_pct=-7.0,
        qib_subscription=1.2,
        nii_subscription=2.0,
        retail_subscription=1.5,
        issue_size_cr=600.0,
        sentiment_mood="Mixed",
    )
    res = evaluate_ipo(neg)
    assert res["breakdown"]["gmp"] == 0.0
    assert res["breakdown"]["sentiment"] < 0.5
    assert any("Negative GMP" in r for r in res["reasons"])


def test_score_variance_across_distinct_profiles():
    strong = evaluate_ipo(IPOMetrics(name="A", issue_price=100, gmp=35, gmp_pct=35, qib_subscription=25, nii_subscription=20, retail_subscription=4, issue_size_cr=900, sentiment_mood="Bullish"))
    mid = evaluate_ipo(IPOMetrics(name="B", issue_price=100, gmp=10, gmp_pct=10, qib_subscription=4, nii_subscription=5, retail_subscription=3, issue_size_cr=500, sentiment_mood="Mixed"))
    weak = evaluate_ipo(IPOMetrics(name="C", issue_price=100, gmp=-5, gmp_pct=-5, qib_subscription=0.2, nii_subscription=0.5, retail_subscription=0.8, ofs_pct=100, issue_size_cr=400, sentiment_mood="Cautious"))
    na = evaluate_ipo(IPOMetrics(name="D"))
    assert len({strong["score_num"], mid["score_num"], weak["score_num"], na["score_num"]}) == 4
    assert strong["score_num"] > mid["score_num"] > weak["score_num"] > na["score_num"]
