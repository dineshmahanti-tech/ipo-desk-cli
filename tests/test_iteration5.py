from src.investor_intel import detect_slot_collisions


def test_detect_slot_collisions_identifies_overlapping_allotment():
    ipos = [
        {"name": "Oswal Cables", "allotment_date": "31 Dec 2026", "lot_cost_num": 14946},
        {"name": "Transline Technologies", "allotment_date": "31 Dec 2026", "lot_cost_num": 14840},
        {"name": "Solo IPO", "allotment_date": "5 Jan 2027", "lot_cost_num": 14500},
    ]
    collisions = detect_slot_collisions(ipos)
    assert len(collisions) == 1
    assert collisions[0]["allotment_date"] == "31 Dec 2026"
    assert collisions[0]["count"] == 2
    assert collisions[0]["combined_one_lot_rs"] == 29786
