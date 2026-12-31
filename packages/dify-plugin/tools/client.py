"""Small HTTP client and input validators for the ReplyNodes API.

The API key is only ever placed in the Authorization header. It is never
logged, and it is scrubbed from every error message this module raises.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

import requests

BASE_URL = "https://api.replynodes.com"
USER_AGENT = "replynodes-dify-plugin/0.1.0"
DEFAULT_TIMEOUT = 30  # seconds
CRAWL_TIMEOUT = 100  # crawls fetch several pages; stays under main.py MAX_REQUEST_TIMEOUT (120)
MAX_URL_LENGTH = 2048

_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$"
)


class ReplyNodesError(Exception):
    """Error raised for invalid input or a failed API call. Never holds the API key."""


def _scrub(text: str, api_key: str) -> str:
    if api_key:
        text = text.replace(api_key, "[redacted]")
    return text


def validate_url(value: Any, name: str = "url") -> str:
    """Require an absolute http(s) URL with a host."""
    url = str(value or "").strip()
    if not url:
        raise ReplyNodesError(f"{name} is required.")
    if len(url) > MAX_URL_LENGTH:
        raise ReplyNodesError(f"{name} is too long (max {MAX_URL_LENGTH} characters).")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ReplyNodesError(f"{name} must be an absolute http:// or https:// URL.")
    return url


def validate_domain(value: Any, name: str = "domain") -> str:
    """Require a bare domain such as example.com (no scheme, path, port or credentials)."""
    domain = str(value or "").strip().lower()
    if not domain:
        raise ReplyNodesError(f"{name} is required.")
    if "://" in domain or "/" in domain or "@" in domain or ":" in domain or "?" in domain:
        raise ReplyNodesError(
            f"{name} must be a bare domain such as example.com (no scheme, path or port)."
        )
    if not _DOMAIN_RE.match(domain):
        raise ReplyNodesError(f"{name} is not a valid domain name.")
    return domain


def clamp_int(value: Any, name: str, lo: int, hi: int, default: int | None = None) -> int | None:
    """Parse an optional integer and require lo <= value <= hi."""
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ReplyNodesError(f"{name} must be a number.") from None
    if number != int(number):
        raise ReplyNodesError(f"{name} must be a whole number.")
    number = int(number)
    if number < lo or number > hi:
        raise ReplyNodesError(f"{name} must be between {lo} and {hi}.")
    return number


def request_json(
    api_key: str,
    path: str,
    params: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """GET {BASE_URL}{path} and return the parsed JSON body (raises ReplyNodesError)."""
    if not api_key or not str(api_key).strip():
        raise ReplyNodesError("ReplyNodes API key is not set. Add it in the plugin credentials.")
    api_key = str(api_key).strip()
    clean = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
    try:
        resp = requests.get(
            f"{BASE_URL}{path}",
            params=clean,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
            timeout=timeout,
            allow_redirects=False,
        )
    except requests.Timeout:
        raise ReplyNodesError(f"ReplyNodes request timed out after {int(timeout)}s.") from None
    except requests.RequestException as exc:
        # Report only the exception type: its text can echo request details.
        raise ReplyNodesError(f"Could not reach the ReplyNodes API ({type(exc).__name__}).") from None

    try:
        body = resp.json()
    except ValueError:
        body = None

    if resp.status_code >= 400:
        code = message = request_id = ""
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            err = body["error"]
            code = str(err.get("code") or "")
            message = str(err.get("message") or "")
            request_id = str(err.get("request_id") or "")
        if not message:
            message = "Request failed."
        if resp.status_code == 401:
            message = "Invalid or missing ReplyNodes API key. " + message
        elif resp.status_code == 429:
            message = "Rate limit or credit quota reached. " + message
        detail = f"ReplyNodes API error {resp.status_code}"
        if code:
            detail += f" ({code})"
        detail += f": {message}"
        if request_id:
            detail += f" [request_id={request_id}]"
        raise ReplyNodesError(_scrub(detail, api_key))

    if not isinstance(body, dict):
        raise ReplyNodesError(f"ReplyNodes API returned an unexpected response (status {resp.status_code}).")
    return body
