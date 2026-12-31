---
name: ipo-scoring-audit
description: Audit src/analyzer.py and rules.yaml for flat/clamped Apply Scores, tiny QIB bucket traps, Fresh vs OFS balance, cash-flow/debt flags, and <=250 Cr 5% circuit risk.
---

# IPO Scoring Audit Playbook

## Triggers
- Multiple IPOs showing identical/flat scores
- High score on small-cap Mainboard (`< ₹250 Cr`) or `100% OFS` / negative GMP issue
- Suspiciously inflated QIB score on a tiny QIB bucket

## Checklist
1. Inspect thresholds in `rules.yaml` (`scoring:` block) and logic in `src/analyzer.py`.
2. Confirm `None` / missing GMP is handled gracefully (never silently coerced into a misleading positive boost).
3. Verify **tiny QIB bucket dampening** (`tiny_qib_bucket_cr`), **negative GMP penalty**, and **Fresh vs OFS** (`fresh_pct + ofs_pct == 100`).
4. Verify Mainboard issues `< ₹250 Cr` keep `is_sme: false` and carry `5% Circuit` warning.
5. Run `python -m pytest tests/test_scoring.py tests/test_iteration2.py -v` and `python -m src.cli doctor`.

## Expected Output
- Score variance table across active IPOs, any clamping/threshold fixes, and passing test confirmation.
