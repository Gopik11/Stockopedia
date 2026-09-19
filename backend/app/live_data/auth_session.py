"""A small authenticated HTTP client for the standalone ingestion CLI
(`cli.py` / `ingest_runner.py` / `validation.py`'s `fetch_and_validate_via_api`)
— logs in once against a running StockNova backend and transparently re-logs-in
if a request comes back 401 (e.g. the access token — short-lived by design, see
backend/README.md's auth section — expired partway through a long-running
ingestion batch). Not used by the in-process `/live_data` API router, which
already has a `current_user`/DB session from FastAPI's own dependency injection
and never needs to make an HTTP call back to its own server."""

import httpx

from app.core.exceptions import ExternalServiceError


class AuthenticatedSession:
    def __init__(self, base_url: str, email: str, password: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._email = email
        self._password = password
        self._client = httpx.Client(timeout=timeout)
        self._access_token: str | None = None

    def _login(self) -> None:
        response = self._client.post(
            f"{self.base_url}/auth/login", json={"email": self._email, "password": self._password}
        )
        if response.status_code != 200:
            raise ExternalServiceError(f"Login to {self.base_url} failed ({response.status_code}): {response.text}")
        self._access_token = response.json()["access_token"]

    def _auth_headers(self) -> dict[str, str]:
        if self._access_token is None:
            self._login()
        return {"Authorization": f"Bearer {self._access_token}"}

    def get(self, path: str, params: dict | None = None) -> httpx.Response:
        response = self._client.get(f"{self.base_url}{path}", params=params, headers=self._auth_headers())
        if response.status_code == 401:
            self._login()
            response = self._client.get(f"{self.base_url}{path}", params=params, headers=self._auth_headers())
        return response

    def post_csv(self, path: str, filename: str, csv_content: str) -> httpx.Response:
        response = self._client.post(
            f"{self.base_url}{path}",
            files={"file": (filename, csv_content, "text/csv")},
            headers=self._auth_headers(),
        )
        if response.status_code == 401:
            self._login()
            response = self._client.post(
                f"{self.base_url}{path}",
                files={"file": (filename, csv_content, "text/csv")},
                headers=self._auth_headers(),
            )
        return response

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "AuthenticatedSession":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
