"""Prometheus metrics for this app — real counters/histograms updated on real
requests and real background job runs, exposed at GET /metrics in the
standard Prometheus text format. Nothing here assumes a Prometheus server is
actually scraping it: the endpoint is a passive, always-safe-to-add source of
truth, and wiring an actual scraper/dashboard on the VPS is a separate,
deliberate infra decision, not part of what this module does.
"""

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

__all__ = [
    "CONTENT_TYPE_LATEST",
    "HTTP_REQUESTS_TOTAL",
    "HTTP_REQUEST_DURATION_SECONDS",
    "BACKGROUND_JOB_RUNS_TOTAL",
    "render_metrics",
]

HTTP_REQUESTS_TOTAL = Counter(
    "stocknova_http_requests_total",
    "Total HTTP requests handled",
    ["method", "path", "status_code"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "stocknova_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)

# `job` is the scheduler name (alerts, intelligence, performance, reports,
# broker_sync); `outcome` is "success" or "failure" — see each scheduler
# module's `_forever` loop for where this gets incremented.
BACKGROUND_JOB_RUNS_TOTAL = Counter(
    "stocknova_background_job_runs_total",
    "Background scheduler job runs, by outcome",
    ["job", "outcome"],
)


def render_metrics() -> bytes:
    return generate_latest()
