import asyncio
import logging

from app.broker import service
from app.broker.credential_repository import BrokerCredentialRepository
from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)
JOB_NAME = "broker_sync"


def _sync_all_accounts() -> None:
    db = SessionLocal()
    try:
        for credential in BrokerCredentialRepository(db).list_all():
            try:
                positions_result = service.sync_positions(db, credential.org_id, credential.account_id)
                if positions_result.errors:
                    logger.warning(
                        "Broker position sync errors for account %s: %s",
                        credential.account_id,
                        positions_result.errors,
                    )
                trades_result = service.sync_trades(db, credential.org_id, credential.account_id)
                if trades_result.errors:
                    logger.warning(
                        "Broker trade sync errors for account %s: %s",
                        credential.account_id,
                        trades_result.errors,
                    )
                BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
            except Exception:
                BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
                logger.exception("Broker periodic sync failed for account %s", credential.account_id)
    finally:
        db.close()


async def run_periodic_sync(interval_seconds: float = 300.0) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        # Broker HTTP calls run in a worker thread so a slow broker never
        # stalls every other request on the event loop.
        await asyncio.to_thread(_sync_all_accounts)
