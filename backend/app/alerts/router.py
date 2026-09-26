from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.alerts import notifier, service
from app.alerts.schemas import HealthCheckRequest, HealthCheckResponse, RunNotificationsResponse
from app.auth.dependencies import get_current_user
from app.db.models.user import User
from app.db.session import get_db

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=HealthCheckResponse)
def get_alerts(payload: HealthCheckRequest) -> HealthCheckResponse:
    return service.evaluate(payload)


@router.post("/run_now", response_model=RunNotificationsResponse)
def run_now(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> RunNotificationsResponse:
    """Evaluates real, current alert conditions across the caller's own
    accounts and emails any that are newly triggered — the same check the
    scheduled background job runs, available on demand for testing or an
    immediate check without waiting for the next scheduled run."""
    new_alerts = notifier.evaluate_and_notify_for_user(db, current_user.id)
    return RunNotificationsResponse(new_alerts=new_alerts)
