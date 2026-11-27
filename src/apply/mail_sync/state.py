"""Idempotency state: processed Gmail message IDs, last sync time. Never committed."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from apply import config

ET = ZoneInfo("America/New_York")
DEFAULT_PATH = config.path("mail_state")


def load(path: Path = DEFAULT_PATH) -> dict:
    if not path.exists():
        return {"last_sync": None, "processed_message_ids": [], "by_account": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("processed_message_ids", [])
    data.setdefault("by_account", {})
    return data


def is_processed(state: dict, message_id: str, account: str = "") -> bool:
    mid = message_id or ""
    if mid in state.get("processed_message_ids", []):
        return True
    if account:
        ids = (state.get("by_account") or {}).get(account, {}).get("processed_message_ids") or []
        return mid in ids
    return False


def mark(state: dict, message_ids: list[str], account: str = "") -> dict:
    all_ids = list(state.get("processed_message_ids") or [])
    seen = set(all_ids)
    for mid in message_ids:
        if mid and mid not in seen:
            all_ids.append(mid)
            seen.add(mid)
    state["processed_message_ids"] = all_ids
    if account:
        acct = (state.setdefault("by_account", {})).setdefault(account, {"processed_message_ids": []})
        local = list(acct.get("processed_message_ids") or [])
        have = set(local)
        for mid in message_ids:
            if mid and mid not in have:
                local.append(mid)
                have.add(mid)
        acct["processed_message_ids"] = local
    return state


def save(state: dict, path: Path = DEFAULT_PATH, last_sync: bool = True) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if last_sync:
        state["last_sync"] = datetime.now(ET).strftime("%Y-%m-%dT%H:%M:%S%z")
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
