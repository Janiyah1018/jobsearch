"""Resume mother templates: the one definition is ``$JOBAPPLY_HOME/me/templates.toml``.

P2 needs each template's text; it is extracted from the PDF with pypdf and cached under
paths.template_text_cache keyed by the PDF's SHA-256 (rebuildable, not tracked).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import config

try:
    import tomllib as _toml
except ModuleNotFoundError:  # pragma: no cover
    import tomli as _toml  # type: ignore


@dataclass(frozen=True)
class Template:
    key: str              # manifest key, e.g. "SWE-2029"
    p2_key: str           # key P2's selector returns, e.g. "SWE_2029"
    direction: str        # selector direction, e.g. "SWE"
    role_category: str    # P1 --role-category: SWE | AI | DATA
    archive_category: str
    tailored_family: str
    graduation: str
    pdf: Path
    docx: Path | None

    @property
    def grad_year(self) -> int:
        return int(str(self.graduation)[:4])

    @property
    def tailored_dir(self) -> Path:
        return config.path("tailored_dir") / self.tailored_family


def _manifest_path() -> Path:
    return config.path("templates_manifest")


@lru_cache(maxsize=4)
def _load(manifest: str, data_root: str) -> tuple[dict, dict[str, Template]]:
    text = Path(manifest).read_text(encoding="utf-8")
    d = _toml.loads(text) if str(manifest).endswith(".toml") else json.loads(text)
    base = Path(data_root)
    out = {}
    for k, t in d["templates"].items():
        out[k] = Template(key=k, p2_key=t["p2_key"], direction=t["direction"], role_category=t["role_category"],
                          archive_category=t.get("archive_category", ""), tailored_family=t.get("tailored_family", k),
                          graduation=t.get("graduation", "2028"), pdf=base / t["pdf"],
                          docx=(base / t["docx"]) if t.get("docx") else None)
    return d, out


def manifest() -> dict:
    return _load(str(_manifest_path()), str(config.data_root()))[0]


def all_templates() -> dict[str, Template]:
    return _load(str(_manifest_path()), str(config.data_root()))[1]


def by_p2_key(p2_key: str) -> Template | None:
    return next((t for t in all_templates().values() if t.p2_key == p2_key), None)


def for_direction(direction: str, grad_year: int | None = None) -> Template:
    m = manifest()
    if direction == "SWE" and grad_year and str(grad_year) in (m.get("swe_by_grad_year") or {}):
        return all_templates()[m["swe_by_grad_year"][str(grad_year)]]
    return all_templates()[m["default_for_direction"][direction]]


def for_pdf(path: str | Path) -> Template | None:
    """Template whose PDF is this file (exact path, or same templates/<key>/<name> tail)."""
    if not path:
        return None
    s = str(path).replace("\\", "/").lower()
    for t in all_templates().values():
        tail = "/".join(t.pdf.parts[-2:]).lower()
        if s == str(t.pdf).replace("\\", "/").lower() or s.endswith("/" + tail):
            return t
    return None


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def template_text(t: Template, cache_dir: Path | None = None) -> Path:
    """Text file for this template's PDF (extracted once per PDF content)."""
    cache_dir = Path(cache_dir or config.path("template_text_cache"))
    out = cache_dir / f"{t.key}-{_sha(t.pdf)[:12]}.txt"
    if not out.exists():
        from pypdf import PdfReader
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(t.pdf)).pages)
        cache_dir.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return out


def p2_resume_text_json(out: Path, cache_dir: Path | None = None) -> Path:
    """Write P2's --resume-text JSON {p2_key: text file} for every template whose PDF exists."""
    m = {t.p2_key: str(template_text(t, cache_dir)) for t in all_templates().values() if t.pdf.exists()}
    if "SWE_2028" in m:
        m.setdefault("SWE", m["SWE_2028"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
