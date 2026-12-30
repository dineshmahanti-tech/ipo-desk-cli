import pytest
from src.utils import parse_inr_number, parse_cr_number, parse_gmp_pct

def test_parse_inr_number():
    assert parse_inr_number("₹14,946") == 14946
    assert parse_inr_number("15000") == 15000
    assert parse_inr_number("₹ 1,200/lot") == 1200
    assert parse_inr_number("") == 0
    assert parse_inr_number(None) == 0

def test_parse_cr_number():
    assert parse_cr_number("₹435 Cr") == 435.0
    assert parse_cr_number("150.5") == 150.5
    assert parse_cr_number("Size: 1000") == 1000.0
    assert parse_cr_number("no numbers") == 0.0

def test_parse_gmp_pct():
    assert parse_gmp_pct("₹2 (+1.9%)") == 1.9
    assert parse_gmp_pct("₹45 (+15.5%)") == 15.5
    assert parse_gmp_pct("₹-10 (-5.0%)") == -5.0
    assert parse_gmp_pct("₹0 (0%)") == 0.0
    assert parse_gmp_pct("No percentage here") == 0.0
