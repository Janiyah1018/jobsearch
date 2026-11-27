"""Gmail accounts for mail sync. Token files are never logged or printed."""
from __future__ import annotations

import os
from pathlib import Path

from apply import config

# Andrew is the current apply mailbox (Python Gmail API).
# zhouryan63@gmail.com is the retired mailbox; a token file can be added later.
# Until then, one-off scans go through the already-connected MCP namespace.
DEFAULT_TOKEN_DIR = config.secrets_dir()

ANDREW = "ryanzhou@andrew.cmu.edu"
ZHOURYAN = "zhouryan63@gmail.com"

_TOKEN_FILES = {
    ANDREW: config.secret_file("gmail_token_file", "gmail-token.json"),
    ZHOURYAN: config.secret_file("gmail_token_file_zhouryan63", "gmail-token-zhouryan63.json"),
}


def token_path(account: str) -> Path:
    """Return the OAuth authorized-user JSON for this account.

    Override with APPLY_GMAIL_TOKEN_FILE (single account) or
    APPLY_GMAIL_TOKEN_FILE_<local-part> (e.g. APPLY_GMAIL_TOKEN_FILE_ZHOURYAN63).
    """
    account = (account or "").strip().lower()
    env_all = os.environ.get("APPLY_GMAIL_TOKEN_FILE")
    local = account.split("@")[0].replace(".", "_").replace("-", "_").upper()
    env_one = os.environ.get(f"APPLY_GMAIL_TOKEN_FILE_{local}")
    if env_one:
        return Path(env_one)
    if env_all and account in (ANDREW, ""):
        return Path(env_all)
    if account in _TOKEN_FILES:
        return _TOKEN_FILES[account]
    raise FileNotFoundError(f"no token mapping for Gmail account {account!r}")


def has_token(account: str) -> bool:
    try:
        return token_path(account).is_file()
    except FileNotFoundError:
        return False
