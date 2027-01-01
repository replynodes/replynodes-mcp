"""Small HTTP client for the ReplyNodes API (GET endpoints, Bearer auth)."""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import urlparse

import httpx

DEFAULT_BASE_URL = "https://api.replynodes.com"
API_KEY_ENV = "REPLYNODES_API_KEY"
DEFAULT_TIMEOUT = 60.0
USER_AGENT = "llama-index-tools-replynodes/0.1.0"


class ReplyNodesError(Exception):
    """Raised when the ReplyNodes API returns an error or cannot be reached."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        request_id: str | None = None,
    ) -> None:
        self.message = message
        self.status = status
        self.code = code
        self.request_id = request_id
        super().__init__(str(self))

    def __str__(self) -> str:
        parts = []
        if self.status is not None:
            parts.append(f"status={self.status}")
        if self.code:
            parts.append(f"code={self.code}")
        if self.request_id:
            parts.append(f"request_id={self.request_id}")
        suffix = f" ({', '.join(parts)})" if parts else ""
        return f"ReplyNodes API error: {self.message}{suffix}"


def resolve_api_key(api_key: str | None) -> str:
    """Return the explicit key or REPLYNODES_API_KEY (read at call time)."""
    key = (api_key or os.environ.get(API_KEY_ENV) or "").strip()
    if not key:
        raise ReplyNodesError(
            f"No API key found. Pass api_key or set the {API_KEY_ENV} environment variable. "
            "An API key is required; create a free key (500 credits) at "
            "https://platform.replynodes.com/api-keys."
        )
    return key


_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$"
)


def bare_domain(value: str) -> str:
    """Reduce 'https://user@www.Stripe.com:443/pricing?x=1' style input to 'www.stripe.com'.

    The API accepts a bare domain only. Raises ValueError if the result is not a valid domain.
    """
    value = value.strip()
    if "://" not in value:
        value = "//" + value
    try:
        host = urlparse(value).hostname or ""
    except ValueError as exc:
        raise ValueError("domain must be a bare domain such as 'stripe.com'.") from exc
    host = host.rstrip(".").lower()
    if not _DOMAIN_RE.match(host):
        raise ValueError("domain must be a bare domain such as 'stripe.com'.")
    return host


def _clean_params(params: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in params.items() if v is not None}


def _redact(text: str, key: str) -> str:
    return text.replace(key, "[redacted]") if key else text


def _parse(response: httpx.Response, key: str) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        body = None
    request_id = response.headers.get("x-request-id")
    if response.status_code >= 400 or not isinstance(body, dict) or "error" in body:
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            raise ReplyNodesError(
                _redact(str(err.get("message") or response.reason_phrase or "Request failed"), key),
                status=response.status_code,
                code=err.get("code"),
                request_id=err.get("request_id") or request_id,
            )
        raise ReplyNodesError(
            response.reason_phrase or "Unexpected response from the API",
            status=response.status_code,
            request_id=request_id,
        )
    return body


def _transport_error(exc: httpx.HTTPError) -> ReplyNodesError:
    if isinstance(exc, httpx.TimeoutException):
        return ReplyNodesError("Request timed out", code="timeout")
    return ReplyNodesError(f"Network error: {type(exc).__name__}", code="network_error")


def request(
    path: str,
    params: dict[str, Any],
    *,
    api_key: str | None,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Synchronous GET. Returns the parsed `{data, meta}` envelope."""
    key = resolve_api_key(api_key)
    try:
        with httpx.Client(base_url=base_url, timeout=timeout) as client:
            response = client.get(
                path,
                params=_clean_params(params),
                headers={"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT},
            )
    except httpx.HTTPError as exc:
        raise _transport_error(exc) from None
    return _parse(response, key)


async def arequest(
    path: str,
    params: dict[str, Any],
    *,
    api_key: str | None,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Asynchronous GET. Returns the parsed `{data, meta}` envelope."""
    key = resolve_api_key(api_key)
    try:
        async with httpx.AsyncClient(base_url=base_url, timeout=timeout) as client:
            response = await client.get(
                path,
                params=_clean_params(params),
                headers={"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT},
            )
    except httpx.HTTPError as exc:
        raise _transport_error(exc) from None
    return _parse(response, key)


def search_records(body: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Extract (records, meta) from a /v1/web/search envelope (body['data']['data'])."""
    payload = body.get("data")
    if isinstance(payload, dict):
        records = payload.get("data") or []
        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    else:
        records, meta = payload or [], {}
    return [r for r in records if isinstance(r, dict)], meta


def company_params(
    query: str,
    countries: str | list[str] | None = None,
    employees_min: int | None = None,
    employees_max: int | None = None,
) -> dict[str, Any]:
    if isinstance(countries, (list, tuple)):
        countries = ",".join(countries)
    return {
        "query": query,
        "countries": countries or None,
        "employees_min": employees_min,
        "employees_max": employees_max,
    }
