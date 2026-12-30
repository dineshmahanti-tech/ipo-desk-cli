---
name: ipo-desk-qa
description: Maintain, verify, and debug the dynamic Mainboard & SME IPO pipeline, invariants, multi-source scrapers, optional AI analyst, and alerts in ipo-desk-cli without hardcoding data or leaking secrets.
---

# IPO Desk Dynamic Maintenance & QA Skill

Always follow these guardrails when working in `ipo-desk-cli`:

1. **Zero Hardcoding:** Never hardcode IPO names, fixed dates, or static verdicts in Python or HTML. New IPOs must flow through `src/sources/*`, `src/lifecycle.py`, and `update_data.py`.
2. **Financial Invariants First:** Before accepting any data change, verify:
   - `lot_cost_num == round(shares * cutoff_price)` (using decimal-safe `parse_cr_number`).
   - `fresh_pct + ofs_pct == 100`.
   - Mainboard issues `< ₹250 Cr` keep `is_sme: false` and `max_day1_move: "5% Circuit"`.
3. **Never Let AI Mutate Numbers:** `src/ai_analyst.py` may only output qualitative fields (`ai_summary`, `ai_risk_flags`, `ai_exit_plan`, `ai_confidence`, `top_pick`) and must read keys from environment secrets (`GEMINI_API_KEY` / `GROQ_API_KEY`), never hardcoded or placed in URL query strings.
4. **Rollback Safety:** Always write dashboard JSON via `src/rollback.py` (`save_backup` + `atomic_write_text`/`atomic_write_json` + `should_reject_wipe`).
5. **Required Verification Before Pushing:**
   - `python -m py_compile update_data.py src/*.py src/sources/*.py`
   - `python -m src.cli doctor`
   - `python -m pytest -v` (all tests must stay offline-safe and pass)
