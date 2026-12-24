from urllib.parse import urlsplit

import httpx

from app.broker.schemas import BrokerCredentials
from app.core.exceptions import ExternalServiceError


_ALLOWED_HOSTS = {"paper-api.alpaca.markets", "api.alpaca.markets"}


class AlpacaClient:
    """Thin REST client for Alpaca's trading API (paper or live)."""

    def __init__(self, credentials: BrokerCredentials, timeout: float = 10.0) -> None:
        self.credentials = credentials
        self.timeout = timeout
        parsed = urlsplit(credentials.base_url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in _ALLOWED_HOSTS
            or parsed.port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ExternalServiceError("Broker base_url must be an approved Alpaca HTTPS API endpoint")

    def _headers(self) -> dict[str, str]:
        return {
            "APCA-API-KEY-ID": self.credentials.api_key,
            "APCA-API-SECRET-KEY": self.credentials.api_secret,
        }

    def get_positions(self) -> list[dict]:
        return self._get("/v2/positions")

    def get_orders(self, status: str = "closed", limit: int = 100) -> list[dict]:
        return self._get("/v2/orders", params={"status": status, "limit": limit})

    def _get(self, path: str, params: dict | None = None) -> list[dict]:
        url = f"{self.credentials.base_url.rstrip('/')}{path}"
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                response = client.get(url, headers=self._headers(), params=params)
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"Broker request to {path} failed: {exc}") from exc
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "unknown")
            raise ExternalServiceError(f"Broker rate limit hit on {path}; retry after {retry_after}s")
        if response.status_code == 401:
            raise ExternalServiceError("Broker rejected credentials (401 Unauthorized)")
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ExternalServiceError(f"Broker request to {path} failed: {exc}") from exc
        payload = response.json()
        if not isinstance(payload, list):
            raise ExternalServiceError("Broker returned an unexpected response shape")
        return payload
