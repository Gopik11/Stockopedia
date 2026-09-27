import uuid
from datetime import date as date_type

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.weekly_report import WeeklyReport
from app.reports.schemas import WeeklyReportRead


class WeeklyReportRepository:
    """Persists and retrieves `WeeklyReport` rows — the Phase 6 counterpart of
    `intelligence.repository.SignalRepository` / `performance.repository.PerformanceRepository`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(
        self,
        *,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        portfolio_id: int,
        week_start: date_type,
        week_end: date_type,
        report_json: dict,
        pdf_blob: bytes | None = None,
    ) -> WeeklyReport:
        existing = self.db.scalar(
            select(WeeklyReport).where(
                WeeklyReport.org_id == org_id,
                WeeklyReport.portfolio_id == portfolio_id,
                WeeklyReport.week_end == week_end,
            )
        )
        if existing is not None:
            existing.user_id = user_id
            existing.week_start = week_start
            existing.report_json = report_json
            if pdf_blob is not None:
                existing.pdf_blob = pdf_blob
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = WeeklyReport(
            user_id=user_id,
            org_id=org_id,
            portfolio_id=portfolio_id,
            week_start=week_start,
            week_end=week_end,
            report_json=report_json,
            pdf_blob=pdf_blob,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_latest(self, portfolio_id: int, org_id: uuid.UUID) -> WeeklyReport | None:
        return self.db.scalar(
            select(WeeklyReport)
            .where(WeeklyReport.portfolio_id == portfolio_id, WeeklyReport.org_id == org_id)
            .order_by(WeeklyReport.week_end.desc())
            .limit(1)
        )

    def get_history(self, portfolio_id: int, org_id: uuid.UUID, limit: int = 52) -> list[WeeklyReport]:
        return list(
            self.db.scalars(
                select(WeeklyReport)
                .where(WeeklyReport.portfolio_id == portfolio_id, WeeklyReport.org_id == org_id)
                .order_by(WeeklyReport.week_end.desc())
                .limit(limit)
            )
        )


def to_read(record: WeeklyReport) -> WeeklyReportRead:
    return WeeklyReportRead(
        id=record.id,
        user_id=record.user_id,
        portfolio_id=record.portfolio_id,
        week_start=record.week_start,
        week_end=record.week_end,
        report=record.report_json,
        created_at=record.created_at,
        has_pdf=record.pdf_blob is not None,
    )
