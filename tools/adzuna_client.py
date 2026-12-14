"""Small Adzuna client with bounded retries and explicit API errors."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx


class AdzunaError(RuntimeError):
    """Raised when Adzuna cannot return a usable result."""


class AdzunaClient:
    def __init__(self, app_id: str | None = None, app_key: str | None = None, timeout: float = 15.0):
        self.app_id = app_id or os.getenv("ADZUNA_APP_ID")
        self.app_key = app_key or os.getenv("ADZUNA_APP_KEY")
        self.timeout = timeout

    def search(self, query: str, location: str, country: str = "gb", page: int = 1, results_per_page: int = 50) -> list[dict[str, Any]]:
        if not self.app_id or not self.app_key:
            raise AdzunaError("Adzuna credentials are missing. Set ADZUNA_APP_ID and ADZUNA_APP_KEY in .env.")
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key,
            "what": query,
            "where": location,
            "results_per_page": results_per_page,
            "content-type": "application/json",
        }
        for attempt in range(3):
            try:
                response = httpx.get(url, params=params, timeout=self.timeout)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < 2:
                        time.sleep(0.25 * (2**attempt))
                        continue
                response.raise_for_status()
                payload = response.json()
                return payload.get("results", [])
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt == 2:
                    raise AdzunaError(f"Adzuna request failed after 3 attempts: {exc}") from exc
                time.sleep(0.25 * (2**attempt))
            except httpx.HTTPStatusError as exc:
                raise AdzunaError(f"Adzuna returned HTTP {exc.response.status_code}.") from exc
            except ValueError as exc:
                raise AdzunaError("Adzuna returned invalid JSON.") from exc
        raise AdzunaError("Adzuna request retry limit reached.")
