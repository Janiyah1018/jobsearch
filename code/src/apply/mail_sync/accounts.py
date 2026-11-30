"""Gmail accounts for mail sync. Addresses come from me/mail.toml. Token files are never logged."""
from __future__ import annotations

import os
from pathlib import Path

from apply import config


def _mail():
    from apply.applicant import load
    return load().mail


def accounts() -> list[dict]:
    return list(_mail().get("accounts") or [])


def primary() -> str:
    for row in accounts():
        if row.get("primary"):
            return str(row["address"])
    rows = accounts()
    if not rows:
        from apply.applicant import ConfigError
        raise ConfigError("accounts", "K3", "mail.toml", "needs at least one mailbox")
    return str(rows[0]["address"])


def secondary() -> str:
    rows = accounts()
    for row in rows:
        if not row.get("primary"):
            return str(row["address"])
    return primary()


def addresses() -> tuple[str, ...]:
    return tuple(str(r["address"]) for r in accounts())


def token_path(account: str) -> Path:
    """OAuth authorized-user JSON for this account.

    Override with APPLY_GMAIL_TOKEN_FILE (the primary mailbox) or
    APPLY_GMAIL_TOKEN_FILE_<local-part>.
    """
    account = (account or "").strip().lower()
    env_all = os.environ.get("APPLY_GMAIL_TOKEN_FILE")
    local = account.split("@")[0].replace(".", "_").replace("-", "_").upper() if account else ""
    env_one = os.environ.get(f"APPLY_GMAIL_TOKEN_FILE_{local}") if local else None
    if env_one:
        return Path(env_one)
    if env_all and account in {primary().lower(), ""}:
        return Path(env_all)
    for row in accounts():
        if str(row.get("address") or "").lower() == account:
            name = str(row.get("token_file") or "gmail-token.json")
            p = Path(os.path.expanduser(name))
            return p if p.is_absolute() else config.secrets_dir() / p
    if not account:
        return config.secret_file("gmail_token_file", "gmail-token.json")
    raise FileNotFoundError(f"no token mapping for Gmail account {account!r} (add it to me/mail.toml)")


def has_token(account: str) -> bool:
    try:
        return token_path(account).is_file()
    except FileNotFoundError:
        return False


def __getattr__(name: str):
    # PRIMARY is me/mail.toml's apply mailbox. SECONDARY is the next account.
    if name == "PRIMARY":
        return primary()
    if name == "SECONDARY":
        return secondary()
    if name == "DEFAULT_TOKEN_DIR":
        return config.secrets_dir()
    raise AttributeError(name)
