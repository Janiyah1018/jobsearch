"""One place that knows where everything is (code root, data root, secrets, LLM, browser).

Resolution order for every key (first hit wins):
  1. environment variable (legacy APPLY_* names keep working, see ENV_ALIASES; any key also as APPLY_<SECTION>_<KEY>)
  2. config/local.toml          (untracked, machine-specific; or the file named by $APPLY_CONFIG)
  3. config/settings.toml       (tracked defaults, relative paths only)

Data root is ``$JOBAPPLY_HOME`` (default ``~/Documents/jobapply``): ``me/``, ``resumes/``, ``tracking/``,
``applications/``, ``inbox_from_bot/``, ``logs/``, ``cover_letters/``, and program state in ``state/``.
The git checkout (this ``code/`` tree) may live at ``$JOBAPPLY_HOME/jobsearch`` or anywhere else.
``APPLY_DATA_ROOT`` and ``[paths].data_root`` in local.toml still override when ``JOBAPPLY_HOME`` is unset.

Relative paths in [paths] resolve against the data root, except CODE_KEYS (the scraper code), which resolve
against ``code/``. ``~`` expands. Secret file names resolve inside the secrets dir
(``$JOBAPPLY_SECRETS`` or ``[secrets].dir``, default ``~/.jobapply-secrets``). Secret values are never read here.

    from apply import config
    config.path("tracker")            # $JOBAPPLY_HOME/tracking/applications.xlsx
    config.get("llm", "backend")      # "deepseek"
    python -m apply config            # print the resolved table (no secret values)
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib as _toml
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 (e.g. macOS system python)
    import tomli as _toml  # type: ignore

CODE = Path(__file__).resolve().parents[2]       # <project>/code
REPO = CODE                                       # legacy name: the code root (src/, bin/, config/)
SETTINGS = CODE / "config" / "settings.toml"
LOCAL = CODE / "config" / "local.toml"

# [paths] keys anchored at code/ instead of the data root. The resume manifest lives in me/.
CODE_KEYS = {"scraper_root", "data_root"}
REPO_KEYS = CODE_KEYS                             # legacy name

# legacy / conventional env names -> (section, key)
ENV_ALIASES: dict[str, tuple[str, str]] = {
    "APPLY_DATA_ROOT": ("paths", "data_root"),
    "APPLY_ALL_INFO": ("paths", "all_info"),
    "APPLY_TRACKER": ("paths", "tracker"),
    "APPLY_LIVE_TRACKER": ("paths", "tracker"),
    "APPLY_ACCOUNTS": ("paths", "accounts"),
    "APPLY_TRACKER_SNAPSHOT": ("paths", "tracker_snapshot"),
    "APPLY_SCRAPER_ROOT": ("paths", "scraper_root"),
    "APPLY_TEMPLATES_MANIFEST": ("paths", "templates_manifest"),
    "APPLY_P4_RUN_ROOT": ("paths", "p4_runs"),
    "APPLY_MAIL_STATE": ("paths", "mail_state"),
    "APPLY_ATTEMPTS": ("paths", "attempts"),
    "APPLY_PROFILE_DIR": ("browser", "profile_dir"),
    "APPLY_DISPLAY": ("browser", "display"),
    "APPLY_BROWSER_CHANNEL": ("browser", "channel"),
    "APPLY_SECRETS_DIR": ("secrets", "dir"),
    "APPLY_WORKDAY_PASSWORD_FILE": ("secrets", "workday_password_file"),
    "APPLY_GMAIL_TOKEN_FILE": ("secrets", "gmail_token_file"),
    "APPLY_OPENAI_KEY_FILE": ("secrets", "openai_key_file"),
    "APPLY_DEEPSEEK_KEY_FILE": ("secrets", "deepseek_key_file"),
    "APPLY_LLM_BACKEND": ("llm", "backend"),
    "DEEPSEEK_MODEL": ("llm", "deepseek_model"),
    "DEEPSEEK_BASE_URL": ("llm", "deepseek_base_url"),
    "OPENAI_MODEL": ("llm", "openai_model"),
}
_REVERSE: dict[tuple[str, str], list[str]] = {}
for _e, _k in ENV_ALIASES.items():
    _REVERSE.setdefault(_k, []).append(_e)


def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _read(p: Path) -> dict:
    if not p.is_file():
        return {}
    with open(p, "rb") as fh:
        return _toml.load(fh)


@lru_cache(maxsize=1)
def _files() -> dict:
    local = Path(os.environ["APPLY_CONFIG"]).expanduser() if os.environ.get("APPLY_CONFIG") else LOCAL
    return _merge(_read(SETTINGS), _read(local))


def reload() -> None:
    """Forget cached files (tests, or after editing local.toml)."""
    _files.cache_clear()


def raw(section: str, key: str, default: Any = None) -> Any:
    """Value with env > local.toml > settings.toml precedence (unresolved)."""
    for env in _REVERSE.get((section, key), []) + [f"APPLY_{section}_{key}".upper()]:
        v = os.environ.get(env)
        if v not in (None, ""):
            return v
    v = (_files().get(section) or {}).get(key)
    return default if v is None else v


def get(section: str, key: str, default: Any = None) -> Any:
    return raw(section, key, default)


def flag(section: str, key: str, default: bool = False) -> bool:
    v = raw(section, key, default)
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes", "on"}
    return bool(v)


def _abs(value: str | os.PathLike, base: Path) -> Path:
    p = Path(os.path.expanduser(str(value)))
    return p if p.is_absolute() else (base / p)


def code_root() -> Path:
    """<project>/code: src/, bin/, config/, scraper/, tests/, docs/."""
    return CODE


def repo_root() -> Path:
    """Legacy name for code_root() (git commands work from here too: the git root is its parent)."""
    return CODE


def data_root() -> Path:
    """``$JOBAPPLY_HOME``: me/, resumes/, tracking/, applications/, state/, inbox_from_bot/.

    Order: ``JOBAPPLY_HOME``, then ``APPLY_DATA_ROOT``, then ``[paths].data_root`` when it is a real
    path (not ``.`` or ``..``), then ``~/Documents/jobapply``.
    """
    for env in ("JOBAPPLY_HOME", "APPLY_DATA_ROOT"):
        v = os.environ.get(env, "").strip()
        if v:
            return Path(os.path.expanduser(v)).resolve()
    v = (_files().get("paths") or {}).get("data_root")
    if v not in (None, "", ".", ".."):
        return _abs(str(v), Path.home()).resolve()
    return Path("~/Documents/jobapply").expanduser().resolve()


project_root = data_root


def path(key: str, default: str | None = None) -> Path:
    """A [paths] entry as an absolute Path."""
    v = raw("paths", key, default)
    if v in (None, ""):
        raise KeyError(f"config [paths].{key} is not set")
    if key == "data_root":
        return data_root()
    return _abs(v, CODE if key in CODE_KEYS else data_root())


def paths_list(key: str) -> list[Path]:
    v = raw("paths", key, []) or []
    if isinstance(v, str):
        v = [x for x in v.split(os.pathsep) if x]
    return [_abs(x, data_root()) for x in v]


def secrets_dir() -> Path:
    # APPLY_SECRETS_DIR is the per-process override (tests, local machines).
    # JOBAPPLY_SECRETS is the documented name. Settings are the fallback.
    for env in ("APPLY_SECRETS_DIR", "JOBAPPLY_SECRETS"):
        v = os.environ.get(env, "").strip()
        if v:
            return Path(os.path.expanduser(v)).resolve()
    return _abs(raw("secrets", "dir", "~/.jobapply-secrets"), CODE)


def secret_file(key: str, default: str | None = None) -> Path:
    """Path of a secret file (never its contents). Bare names live in secrets.dir."""
    v = raw("secrets", key, default)
    if v in (None, ""):
        raise KeyError(f"config [secrets].{key} is not set")
    p = Path(os.path.expanduser(str(v)))
    return p if p.is_absolute() else secrets_dir() / p


def summary() -> dict:
    """Resolved config for display. Contains locations only, never secret values."""
    f = _files()
    out: dict[str, dict] = {"paths": {"code_root": str(CODE), "project_root": str(data_root())}}
    for k in (f.get("paths") or {}):
        out["paths"][k] = str(paths_list(k)) if isinstance(f["paths"][k], list) else str(path(k))
    out["secrets"] = {"dir": str(secrets_dir())}
    for k in (f.get("secrets") or {}):
        if k != "dir":
            p = secret_file(k)
            out["secrets"][k] = f"{p} ({'present' if p.exists() else 'missing'})"
    for sec in ("llm", "browser", "tracking", "run"):
        out[sec] = {k: raw(sec, k) for k in (f.get(sec) or {})}
    return out
