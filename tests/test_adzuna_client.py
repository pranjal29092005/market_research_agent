import httpx
import pytest

from tools.adzuna_client import AdzunaClient, AdzunaError


def test_missing_credentials_fail_clearly(monkeypatch):
    monkeypatch.delenv("ADZUNA_APP_ID", raising=False)
    monkeypatch.delenv("ADZUNA_APP_KEY", raising=False)
    with pytest.raises(AdzunaError, match="ADZUNA_APP_ID"):
        AdzunaClient().search("Analyst", "London")


def test_rate_limit_retries_then_returns_results(monkeypatch):
    responses = [httpx.Response(429, request=httpx.Request("GET", "https://example.org")),
                 httpx.Response(200, json={"results": [{"id": "job-1"}]}, request=httpx.Request("GET", "https://example.org"))]
    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: responses.pop(0))
    monkeypatch.setattr("tools.adzuna_client.time.sleep", lambda _: None)
    result = AdzunaClient("app", "key").search("Analyst", "London")
    assert result == [{"id": "job-1"}]
    assert not responses


def test_retry_exhaustion_surfaces_timeout(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timed out")
    monkeypatch.setattr(httpx, "get", timeout)
    monkeypatch.setattr("tools.adzuna_client.time.sleep", lambda _: None)
    with pytest.raises(AdzunaError, match="after 3 attempts"):
        AdzunaClient("app", "key").search("Analyst", "London")
