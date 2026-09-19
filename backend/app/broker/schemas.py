from datetime import datetime

from pydantic import BaseModel


class BrokerCredentials(BaseModel):
    api_key: str
    api_secret: str
    base_url: str = "https://paper-api.alpaca.markets"


class BrokerConnectRequest(BaseModel):
    account_id: int
    credentials: BrokerCredentials


class BrokerConnectResponse(BaseModel):
    account_id: int
    connected: bool
    base_url: str


class SyncPositionsRequest(BaseModel):
    account_id: int
    credentials: BrokerCredentials | None = None


class SyncedPosition(BaseModel):
    symbol: str
    quantity: float
    avg_cost: float


class SyncPositionsResult(BaseModel):
    account_id: int
    synced: list[SyncedPosition]
    errors: list[str]


class SyncTradesRequest(BaseModel):
    account_id: int
    credentials: BrokerCredentials | None = None


class SyncedTrade(BaseModel):
    symbol: str
    trade_type: str
    quantity: float
    price: float
    trade_date: datetime


class SyncTradesResult(BaseModel):
    account_id: int
    synced: list[SyncedTrade]
    errors: list[str]
