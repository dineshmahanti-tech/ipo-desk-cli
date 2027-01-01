import json
import logging
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def backup_path_for(target: Path) -> Path:
    return target.with_suffix(target.suffix + ".bak")


def save_backup(target: Path) -> None:
    """Create a last-known-good .bak copy of target before updating."""
    if not target.exists():
        return
    bak = backup_path_for(target)
    try:
        bak.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, bak)
    except OSError as exc:
        logger.warning("Could not create backup %s: %s", bak, exc)


def atomic_write_text(target: Path, content: str) -> None:
    """
    Write text safely via a unique sibling temp file, fsync, and atomic os.replace()
    so concurrent readers or sudden crashes never observe truncated files.
    """
    import tempfile

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_json(target: Path, data: Any, indent: int = 2) -> None:
    """Serialize data as valid UTF-8 JSON and swap atomically."""
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    # Re-parse check guarantees valid JSON before touching disk
    json.loads(text)
    atomic_write_text(target, text)


def rollback_from_backup(target: Path) -> bool:
    """Restore target from its .bak file if available. Returns True on success."""
    bak = backup_path_for(target)
    if not bak.exists():
        return False
    try:
        # Validate backup is parseable JSON before restoring
        json.loads(bak.read_text(encoding="utf-8"))
        shutil.copy2(bak, target)
        logger.warning("Rolled back %s from backup %s", target, bak)
        return True
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Rollback from %s failed: %s", bak, exc)
        return False


def should_reject_wipe(
    previous_ipos: List[Dict[str, Any]],
    new_ipos: List[Dict[str, Any]],
    graduated_count: int = 0,
) -> bool:
    """
    Safety guard: if we previously had active IPOs and the new list suddenly drops
    to 0 without any IPO graduating to 'listed', reject the wipe and roll back.
    """
    return len(previous_ipos) > 0 and len(new_ipos) == 0 and graduated_count == 0
