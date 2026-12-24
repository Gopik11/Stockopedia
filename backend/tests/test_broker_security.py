import pytest

from app.broker.client import AlpacaClient
from app.broker.schemas import BrokerCredentials
from app.core.exceptions import ExternalServiceError


@pytest.mark.parametrize(
    "base_url",
    [
        "http://paper-api.alpaca.markets",
        "https://127.0.0.1",
        "https://localhost",
        "https://attacker.example",
        "https://paper-api.alpaca.markets.attacker.example",
        "https://user:pass@paper-api.alpaca.markets",
        "https://paper-api.alpaca.markets:8443",
        "https://paper-api.alpaca.markets/v1",
    ],
)
def test_broker_client_rejects_untrusted_api_destinations(base_url):
    credentials = BrokerCredentials(api_key="key", api_secret="secret", base_url=base_url)
    with pytest.raises(ExternalServiceError):
        AlpacaClient(credentials)


@pytest.mark.parametrize(
    "base_url",
    [
        "https://paper-api.alpaca.markets",
        "https://api.alpaca.markets",
    ],
)
def test_broker_client_accepts_only_official_alpaca_https_hosts(base_url):
    client = AlpacaClient(BrokerCredentials(api_key="key", api_secret="secret", base_url=base_url))
    assert client.credentials.base_url == base_url
