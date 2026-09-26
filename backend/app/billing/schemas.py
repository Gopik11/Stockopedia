from typing import Any

from pydantic import BaseModel, ConfigDict


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    edition: str
    price_cents: int
    currency: str
    interval: str
    trial_days: int
    seat_limit: int | None
    features: dict[str, Any]
