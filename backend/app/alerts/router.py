from fastapi import APIRouter, Depends

from app.alerts import service
from app.alerts.schemas import HealthCheckRequest, HealthCheckResponse
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=HealthCheckResponse)
def get_alerts(payload: HealthCheckRequest) -> HealthCheckResponse:
    return service.evaluate(payload)
