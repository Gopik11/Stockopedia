import httpx

from app.broker.schemas import BrokerCredentials
from app.core.exceptions import ExternalServiceError


class AlpacaClient:
    """Thin REST client for Alpaca's trading API (paper or live).

    Uses API key/secret auth — Alpaca's standard for direct integrations.
    OAuth is Alpaca Broker API territory: a multi-tenant flow needing a
    registered OAuth app and redirect URI, out of scope for this foundation.
    """

    def __init__(self, credentials: BrokerCredentials, timeout: float = 10.0) -> None:
        self.credentials = credentials
        self.timeout = timeout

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
            response = httpx.get(url, headers=self._headers(), params=params, timeout=self.timeout)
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

        return response.json()
