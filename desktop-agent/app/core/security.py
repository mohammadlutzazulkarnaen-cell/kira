"""Security helpers: token check, origin check, path guard, logging."""
from __future__ import annotations

import hmac
import logging
from pathlib import Path
from urllib.parse import urlparse

from app import config

logger = logging.getLogger("kira.security")


def token_ok(candidate: str | None) -> bool:
    if not candidate:
        return False
    return hmac.compare_digest(candidate.strip(), config.AUTH_TOKEN)


def origin_ok(origin: str | None) -> bool:
    """Allow the local frontend origins, and requests with no Origin header.

    No Origin header happens for non browser clients (curl, tests) and for
    pages opened from the local file system. The auth token is still required.
    """
    if not origin or origin == "null":
        return True
    normalized = origin.rstrip("/")
    return normalized in [o.rstrip("/") for o in config.ALLOWED_ORIGINS]


class PathRejected(Exception):
    pass


def resolve_path(raw: str, *, must_exist: bool = True, kind: str | None = None) -> Path:
    """Resolve a user path and refuse anything outside the allowed roots."""
    if not raw or not isinstance(raw, str):
        raise PathRejected("Path kosong.")
    cleaned = raw.strip().strip('"').strip("'")
    roots = config.allowed_dirs()
    expanded_raw = Path(cleaned).expanduser()
    candidates: list[Path] = []
    if expanded_raw.is_absolute():
        candidates.append(expanded_raw)
    else:
        for root in roots or [Path.home()]:
            candidates.append(root / cleaned)
            candidates.append(root / cleaned.lower())
            candidates.append(root / cleaned.title())

    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except Exception:
            continue
        if must_exist and not resolved.exists():
            continue
        if not _inside_roots(resolved, roots):
            continue
        if kind == "dir" and not resolved.is_dir():
            continue
        if kind == "file" and not resolved.is_file():
            continue
        return resolved
    raise PathRejected(f"Path tidak diizinkan atau tidak ditemukan: {raw}")


def _inside_roots(path: Path, roots: list[Path]) -> bool:
    if not roots:
        return False
    for root in roots:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def is_inside_allowed(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except Exception:
        return False
    return _inside_roots(resolved, config.allowed_dirs())


def safe_url(raw: str) -> str:
    """Only http(s) URLs are opened by the browser actions."""
    value = (raw or "").strip()
    if not value:
        raise ValueError("URL kosong.")
    if "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Hanya URL http/https yang diizinkan.")
    if not parsed.netloc or " " in value:
        raise ValueError("URL tidak valid.")
    return value
