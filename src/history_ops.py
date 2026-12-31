from typing import Any, Dict, List


def _signature(snapshot: Dict[str, Any]) -> str:
    """Create a compact fingerprint of numeric IPO fields inside a history snapshot."""
    parts = []
    for i in sorted(snapshot.get("ipos") or [], key=lambda x: str(x.get("name") or "")):
        parts.append(
            f"{i.get('name')}|{i.get('qib')}|{i.get('nii')}|{i.get('retail')}|{i.get('gmp_pct')}|{i.get('verdict')}"
        )
    return ";".join(parts)


def compact_history(history: List[Dict[str, Any]], max_entries: int = 250) -> List[Dict[str, Any]]:
    """
    Compact history.json by collapsing middle consecutive identical snapshots
    while always preserving the first and latest timestamp of unchanged plateaus.
    """
    if len(history) <= 2:
        return history[-max_entries:]

    out: List[Dict[str, Any]] = [history[0]]
    for idx in range(1, len(history)):
        cur = history[idx]
        cur_sig = _signature(cur)
        prev_sig = _signature(out[-1])
        next_sig = _signature(history[idx + 1]) if idx + 1 < len(history) else None
        if cur_sig == prev_sig and next_sig == cur_sig:
            continue
        out.append(cur)

    return out[-max_entries:]
