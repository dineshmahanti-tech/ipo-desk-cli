import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from src.validators import validate_ipo_invariants

DATA_PATH = Path("docs/data.json")
BRIEFING_PATH = Path("docs/briefing.json")
JSON_FILES = [
    Path("docs/data.json"),
    Path("docs/history.json"),
    Path("docs/track_record.json"),
    Path("docs/meta.json"),
    Path("docs/briefing.json"),
    Path("docs/manifest.json"),
]


def _load_data(path: Path = DATA_PATH) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_status(data: Dict[str, Any]) -> int:
    print(f"WeLoveIPO Status | Sync: {data.get('last_updated_ist', 'N/A')} | Mood: {data.get('market_mood', 'N/A')}")
    print("-" * 104)
    print(f"{'Name':<24} {'Board':<9} {'Verdict':<18} {'Score':<6} {'QIB':<7} {'GMP':<14} {'EV/PAN':<9} {'Conf':<6}")
    print("-" * 104)
    for ipo in data.get("ipos", []):
        board = "SME" if ipo.get("is_sme") else "Mainboard"
        print(
            f"{str(ipo.get('name', ''))[:23]:<24} "
            f"{board:<9} "
            f"{str(ipo.get('verdict', ''))[:17]:<18} "
            f"{str(ipo.get('score_out_of_5', '')):<6} "
            f"{float(ipo.get('sub_qib') or 0):>5.2f}x "
            f"{str(ipo.get('gmp_text', ''))[:13]:<14} "
            f"₹{float(ipo.get('ev_per_pan') or 0):>7,.0f} "
            f"{str(ipo.get('data_confidence', 'med')):<6}"
        )
    return 0


def cmd_ev(data: Dict[str, Any], budget: int, pans: int) -> int:
    ipos = sorted(
        data.get("ipos", []),
        key=lambda x: float(x.get("ev_per_pan") or 0.0),
        reverse=True,
    )
    print(f"Capital Optimizer | Budget: ₹{budget:,} | PANs: {pans}")
    print("-" * 78)
    for ipo in ipos:
        lot_cost = max(1, int(ipo.get("lot_cost_num") or 15000))
        affordable = budget // lot_cost
        rec = min(pans, affordable)
        ev_each = float(ipo.get("ev_per_pan") or 0.0)
        total_ev = rec * ev_each
        print(
            f"{str(ipo.get('name', '')):<26} Lot ₹{lot_cost:>7,} | "
            f"Rec: {rec} lot(s) | EV/PAN ₹{ev_each:>6,.0f} | Total EV ₹{total_ev:>7,.0f}"
        )
    return 0


def cmd_compare(data: Dict[str, Any], names: List[str]) -> int:
    """Print a side-by-side comparison table for 2 or more matching IPO names."""
    targets = []
    for n in names:
        q = n.strip().lower()
        found = next((i for i in data.get("ipos", []) if q in str(i.get("name", "")).lower()), None)
        if found:
            targets.append(found)
    if len(targets) < 2:
        print("Provide at least 2 matching IPO names to compare.")
        return 1
    fields = [
        ("Board", lambda i: "SME" if i.get("is_sme") else "Mainboard"),
        ("Verdict", lambda i: i.get("verdict")),
        ("Score", lambda i: i.get("score_out_of_5")),
        ("Issue Size", lambda i: i.get("issue_size")),
        ("Circuit", lambda i: i.get("max_day1_move")),
        ("Lot Cost", lambda i: i.get("lot_cost")),
        ("QIB / NII / Retail", lambda i: f"{i.get('sub_qib')}x / {i.get('sub_nii')}x / {i.get('sub_retail')}x"),
        ("GMP", lambda i: i.get("gmp_text")),
        ("EV / PAN", lambda i: f"₹{float(i.get('ev_per_pan') or 0):,.0f}"),
    ]
    print(f"{'Metric':<20}" + "".join(f"{t.get('name', '')[:24]:<26}" for t in targets))
    print("-" * (20 + 26 * len(targets)))
    for label, fn in fields:
        print(f"{label:<20}" + "".join(f"{str(fn(t))[:24]:<26}" for t in targets))
    return 0


def cmd_doctor(paths: List[Path] | None = None) -> int:
    """Validate required JSON outputs and financial/data invariants across docs/*.json."""
    errors: List[str] = []
    for p in paths or JSON_FILES:
        if not p.exists():
            errors.append(f"Missing required file: {p}")
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {p}: {exc}")

    if DATA_PATH.exists() and not any("docs/data.json" in e or "docs\\data.json" in e for e in errors):
        data = _load_data(DATA_PATH)
        for ipo in data.get("ipos", []):
            for w in validate_ipo_invariants(ipo):
                errors.append(f"Invariant warning: {w}")

    if errors:
        print("DOCTOR CHECK FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("DOCTOR CHECK PASSED: all JSON files valid and 0 invariant warnings.")
    return 0


def cmd_briefing(path: Path = BRIEFING_PATH) -> int:
    if not path.exists():
        print("No docs/briefing.json found yet.")
        return 1
    b = json.loads(path.read_text(encoding="utf-8"))
    print(f"{b.get('headline', 'IPO Briefing')} ({b.get('generated_at_ist', '')})")
    print("-" * 64)
    for bullet in b.get("bullets") or []:
        print(f"  • {bullet}")
    return 0


def cmd_export_csv(data: Dict[str, Any], out_path: Path) -> int:
    cols = [
        "name", "is_sme", "lifecycle_stage", "verdict", "score_out_of_5",
        "issue_size", "price_band", "lot_cost_num", "shares", "max_day1_move",
        "sub_total", "sub_qib", "sub_nii", "sub_retail", "gmp_text", "gmp_pct",
        "ev_per_pan", "allotment_date", "listing_date", "registrar", "data_confidence",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        for ipo in data.get("ipos", []):
            writer.writerow({c: ipo.get(c, "") for c in cols})
    print(f"Exported {len(data.get('ipos', []))} IPO(s) to {out_path}")
    return 0


def cmd_watch(data: Dict[str, Any]) -> int:
    """Print a compact read-only live watch dashboard."""
    print(f"WeLoveIPO Watch | Sync: {data.get('last_updated_ist', 'Unavailable')} | Mood: {data.get('market_mood', 'Unavailable')}")
    print("-" * 96)
    for ipo in data.get("ipos", []):
        if ipo.get("lifecycle_stage") not in ("open", "closing_today", "allotment_pending", "allotment_out"):
            continue
        qib = ipo.get("sub_qib")
        gmp = ipo.get("gmp_pct")
        print(
            f"{str(ipo.get('name', 'Unavailable'))[:24]:<24} "
            f"{str(ipo.get('lifecycle_stage', 'Unavailable')):<18} "
            f"QIB {str(qib if qib is not None else 'Unavailable'):>10}  "
            f"GMP {str(gmp if gmp is not None else 'Unavailable'):>8}%"
        )
    return 0


def cmd_odds(data: Dict[str, Any], pans: int) -> int:
    """Reuse the CLI EV/lot math to show a capped per-PAN application view."""
    pans = max(1, pans)
    print(f"WeLoveIPO Odds | PANs: {pans}")
    print("-" * 72)
    for ipo in data.get("ipos", []):
        lot_cost = ipo.get("lot_cost_num")
        retail_sub = ipo.get("sub_retail")
        if not isinstance(lot_cost, (int, float)) or lot_cost <= 0:
            continue
        if not isinstance(retail_sub, (int, float)) or retail_sub <= 0:
            print(f"{str(ipo.get('name', 'Unavailable'))[:30]:<30} Subscription: Unavailable")
            continue
        probability = max(0.0, 1.0 - (1.0 - 1.0 / retail_sub) ** pans)
        print(
            f"{str(ipo.get('name', 'Unavailable'))[:30]:<30} "
            f"Lot INR {int(lot_cost):,} | "
            f"~{probability * 100:.1f}% >= 1 lot"
        )
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI entrypoint for status, briefing, ev, compare, export, and doctor commands."""
    parser = argparse.ArgumentParser(prog="ipo-desk-cli", description="Indian Mainboard & SME IPO research CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show active IPO table")
    sub.add_parser("briefing", help="Show latest daily IPO briefing")
    ev_p = sub.add_parser("ev", help="Optimize lot allocation across budget & PANs")
    ev_p.add_argument("--budget", type=int, default=50000)
    ev_p.add_argument("--pans", type=int, default=1)
    cmp_p = sub.add_parser("compare", help="Compare 2+ IPOs side-by-side")
    cmp_p.add_argument("names", nargs="+")
    exp_p = sub.add_parser("export", help="Export IPOs to CSV")
    exp_p.add_argument("--csv", dest="csv_path", default="ipo_export.csv")
    sub.add_parser("watch", help="Show a compact read-only watch dashboard")
    odds_p = sub.add_parser("odds", help="Show deterministic retail odds across feed data")
    odds_p.add_argument("--pans", type=int, default=1)
    sub.add_parser("doctor", help="Validate JSON integrity & financial invariants")

    args = parser.parse_args(argv)
    if args.command == "doctor":
        return cmd_doctor()
    if args.command == "briefing":
        return cmd_briefing()
    data = _load_data()
    if args.command == "status":
        return cmd_status(data)
    if args.command == "ev":
        return cmd_ev(data, args.budget, args.pans)
    if args.command == "compare":
        return cmd_compare(data, args.names)
    if args.command == "export":
        return cmd_export_csv(data, Path(args.csv_path))
    if args.command == "watch":
        return cmd_watch(data)
    if args.command == "odds":
        return cmd_odds(data, args.pans)
    return 1


if __name__ == "__main__":
    sys.exit(main())
