"""Read-only Gmail listing and body fetch. Never send, label, trash, or modify mail."""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Optional

from apply.email_codes import _body_text, _get, access_token as _default_access_token
from apply.mail_sync.accounts import primary, token_path

log = logging.getLogger(__name__)
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
PROFILE = "https://gmail.googleapis.com/gmail/v1/users/me/profile"
DEFAULT_SINCE = date(2026, 10, 27)
# Gmail `after:YYYY/MM/DD` is midnight on that date; use the day before so 10-27 is included.
_QUERY = "after:{since} -in:sent -in:drafts -in:trash"


def _token_for(account: str) -> str:
    """Mint an access token from the account's authorized-user file. Never logs the token."""
    path = token_path(account)
    import json, os, urllib.parse, urllib.request
    data = json.loads(path.read_text(encoding="utf-8"))
    body = urllib.parse.urlencode({
        "client_id": data["client_id"],
        "client_secret": data["client_secret"],
        "refresh_token": data["refresh_token"],
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(data.get("token_uri", "https://oauth2.googleapis.com/token"), data=body, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())["access_token"]


def access_token(account: str | None = None) -> str:
    account = account or primary()
    if account == primary() and token_path(account) == token_path(primary()):
        # reuse email_codes default when the primary mailbox token is the standard file
        try:
            from apply.email_codes import DEFAULT_TOKEN_FILE
            if str(token_path(account)) == DEFAULT_TOKEN_FILE or str(token_path(account)) == os_default():
                return _default_access_token()
        except Exception:
            pass
    return _token_for(account)


def os_default() -> str:
    import os
    from apply.email_codes import DEFAULT_TOKEN_FILE
    return os.environ.get("APPLY_GMAIL_TOKEN_FILE", DEFAULT_TOKEN_FILE)


def profile(account: str | None = None, token: Optional[str] = None) -> dict:
    account = account or primary()
    tok = token or access_token(account)
    import json, urllib.request
    req = urllib.request.Request(PROFILE, headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    return {"emailAddress": data.get("emailAddress"), "messagesTotal": data.get("messagesTotal"),
            "threadsTotal": data.get("threadsTotal")}


def _headers(msg: dict) -> dict:
    payload = msg.get("payload") or {}
    out = {}
    for h in payload.get("headers") or []:
        name = (h.get("name") or "").lower()
        if name in ("from", "to", "subject", "date"):
            out[name] = h.get("value") or ""
    return out


def _parse_date(msg: dict, raw_date: str) -> Optional[datetime]:
    if msg.get("internalDate"):
        try:
            return datetime.fromtimestamp(int(msg["internalDate"]) / 1000, tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            pass
    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError, IndexError):
            return None
    return None


def _folder(label_ids: list[str]) -> str:
    labels = set(label_ids or [])
    if "SPAM" in labels:
        return "spam"
    if "TRASH" in labels:
        return "trash"
    if "INBOX" in labels:
        return "inbox"
    return "archived"


def _envelope(msg: dict) -> dict:
    h = _headers(msg)
    dt = _parse_date(msg, h.get("date", ""))
    labels = msg.get("labelIds") or []
    return {
        "id": msg["id"],
        "thread_id": msg.get("threadId") or "",
        "from": h.get("from", ""),
        "to": h.get("to", ""),
        "subject": h.get("subject", ""),
        "date": dt.isoformat() if dt else "",
        "date_dt": dt,
        "snippet": msg.get("snippet") or "",
        "labels": labels,
        "folder": _folder(labels),
        "body": "",
    }


def list_message_ids(token: str, since: date = DEFAULT_SINCE, query: Optional[str] = None) -> list[str]:
    """Page through message IDs. Includes spam. Excludes sent, drafts, and trash."""
    from datetime import timedelta
    after = (since - timedelta(days=1)).strftime("%Y/%m/%d")
    q = query or _QUERY.format(since=after)
    ids, token_page = [], None
    while True:
        params = {"q": q, "maxResults": 500, "includeSpamTrash": "true"}
        if token_page:
            params["pageToken"] = token_page
        listing = _get(API, token, params)
        for item in listing.get("messages") or []:
            if item.get("id"):
                ids.append(item["id"])
        token_page = listing.get("nextPageToken")
        if not token_page:
            break
    return ids


def get_metadata(token: str, message_id: str) -> dict:
    msg = _get(f"{API}/{message_id}", token, {
        "format": "metadata",
        "metadataHeaders": ["From", "To", "Subject", "Date"],
    })
    return _envelope(msg)


def get_body(token: str, message_id: str, existing: Optional[dict] = None) -> dict:
    msg = _get(f"{API}/{message_id}", token, {"format": "full"})
    env = _envelope(msg)
    if existing:
        env = {**existing, **{k: v for k, v in env.items() if v}}
        env["id"] = message_id
    env["body"] = _body_text(msg.get("payload") or {})
    return env


def fetch_metadata_many(token: str, ids: list[str], workers: int = 3, pause_s: float = 0.05,
                        progress: Optional[Callable[[int, int], None]] = None) -> list[dict]:
    """Fetch envelopes concurrently. Failed IDs are skipped (logged), not retried forever."""
    out, done, n = [], 0, len(ids)
    if not ids:
        return out

    def one(mid: str):
        last = None
        for attempt in range(7):
            try:
                return get_metadata(token, mid)
            except Exception as e:
                last = e
                msg = str(e)
                wait = 20 if "403" in msg or "429" in msg else min(12, 1.8 ** attempt)
                time.sleep(wait)
        log.warning("metadata fetch failed for %s: %s", mid, str(last)[:200])
        return None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(one, mid): mid for mid in ids}
        for fut in as_completed(futs):
            done += 1
            rec = fut.result()
            if rec:
                out.append(rec)
            if progress and (done % 50 == 0 or done == n):
                progress(done, n)
            if pause_s:
                time.sleep(pause_s)
    out.sort(key=lambda r: r.get("date") or "", reverse=True)
    return out


def fetch_bodies(token: str, messages: list[dict], workers: int = 3,
                 progress: Optional[Callable[[int, int], None]] = None) -> list[dict]:
    out, n, done = [], len(messages), 0
    if not messages:
        return out

    def one(rec: dict):
        last = None
        for attempt in range(7):
            try:
                return get_body(token, rec["id"], rec)
            except Exception as e:
                last = e
                msg = str(e)
                wait = 20 if "403" in msg or "429" in msg else min(12, 1.8 ** attempt)
                time.sleep(wait)
        log.warning("body fetch failed for %s: %s", rec.get("id"), str(last)[:200])
        return {**rec, "body": rec.get("snippet") or ""}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(one, rec) for rec in messages]
        for fut in as_completed(futs):
            done += 1
            out.append(fut.result())
            if progress and (done % 20 == 0 or done == n):
                progress(done, n)
    out.sort(key=lambda r: r.get("date") or "", reverse=True)
    return out
