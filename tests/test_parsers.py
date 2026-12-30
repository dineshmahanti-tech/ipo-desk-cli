from src.utils import (
    normalize_ipo_name,
    parse_cr_number,
    parse_gmp_amount,
    parse_gmp_pct,
    parse_inr_number,
    parse_multiplier,
)


def test_parse_inr_number():
    assert parse_inr_number("₹14,946") == 14946
    assert parse_inr_number("15000") == 15000
    assert parse_inr_number("₹ 1,200/lot") == 1200
    assert parse_inr_number("") == 0
    assert parse_inr_number(None) == 0


def test_parse_cr_number():
    assert parse_cr_number("₹435 Cr") == 435.0
    assert parse_cr_number("150.5") == 150.5
    assert parse_cr_number("Size: 1,000") == 1000.0
    assert parse_cr_number("no numbers") == 0.0


def test_parse_gmp_pct():
    assert parse_gmp_pct("₹2 (+1.9%)") == 1.9
    assert parse_gmp_pct("₹45 (+15.5%)") == 15.5
    assert parse_gmp_pct("₹-10 (-5.0%)") == -5.0
    assert parse_gmp_pct("₹0 (0%)") == 0.0
    assert parse_gmp_pct("No percentage here") == 0.0


def test_parse_gmp_amount():
    assert parse_gmp_amount("₹45 (+28.1%)") == 45.0
    assert parse_gmp_amount("₹-10 (-5.0%)") == -10.0
    assert parse_gmp_amount("₹1,250 (+20%)") == 1250.0
    assert parse_gmp_amount("TBD") == 0.0


def test_parse_multiplier():
    assert parse_multiplier("28.5x") == 28.5
    assert parse_multiplier("1,234.5x") == 1234.5
    assert parse_multiplier("-") == 0.0
    assert parse_multiplier("N/A") == 0.0


def test_normalize_ipo_name():
    assert normalize_ipo_name("Oswal Cables Limited IPO") == "oswal cables"
    assert normalize_ipo_name("Oswal Cables") == "oswal cables"
    assert normalize_ipo_name("Shriram Food Industry SME Ltd.") == "shriram food industry"
