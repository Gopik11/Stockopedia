"""Explainable factor evidence for the isolated synthetic research universe."""
from __future__ import annotations

from math import isfinite

from app.markets.synthetic_backtest import FACTOR_METRICS


SCENARIO_RISKS = {
    "distressed": ["distress_profile"],
    "high_debt": ["elevated_leverage"],
    "declining_revenue": ["revenue_contraction"],
    "negative_earnings": ["negative_earnings"],
    "negative_operating_cashflow": ["negative_operating_cash_flow"],
    "incomplete_disclosure": ["incomplete_disclosure"],
    "newly_listed": ["short_listing_history"],
    "inactive": ["inactive_trading_history"],
}


def build_factor_evidence(rows: list[dict], scored: list[dict]) -> dict[str, dict]:
    """Return metric-level peer percentiles and transparent data/risk flags."""
    metric_distributions: dict[str, list[float]] = {}
    for factor_metrics in FACTOR_METRICS.values():
        for metric in factor_metrics:
            if metric in metric_distributions:
                continue
            values = [
                float(row["metrics"][metric])
                for row in rows
                if isinstance(row.get("metrics", {}).get(metric), (int, float))
                and not isinstance(row["metrics"][metric], bool)
                and isfinite(row["metrics"][metric])
            ]
            metric_distributions[metric] = sorted(values)

    evidence: dict[str, dict] = {}
    for row, score_row in zip(rows, scored):
        factor_details = {}
        for factor, metrics in FACTOR_METRICS.items():
            details = []
            for metric, higher_is_better in metrics.items():
                value = row.get("metrics", {}).get(metric)
                valid = (
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and isfinite(value)
                )
                distribution = metric_distributions[metric]
                percentile = None
                if valid and distribution:
                    below = sum(v < float(value) for v in distribution)
                    equal = sum(v == float(value) for v in distribution)
                    raw = 100.0 * (below + (equal + 1) / 2) / len(distribution)
                    percentile = round(raw if higher_is_better else 100.0 - raw, 2)
                details.append({
                    "metric": metric,
                    "value": float(value) if valid else None,
                    "higher_is_better": higher_is_better,
                    "peer_percentile": percentile,
                    "availability": "available" if valid else "unavailable",
                    "peer_count": len(distribution),
                })
            factor_details[factor] = {
                "factor_score": score_row.get("factor_scores", {}).get(factor),
                "metrics": details,
            }

        risks = list(SCENARIO_RISKS.get(row.get("scenario"), []))
        if row.get("disclosure_complete") is False:
            risks.append("disclosure_incomplete")
        unavailable_metrics = sorted({
            detail["metric"]
            for factor in factor_details.values()
            for detail in factor["metrics"]
            if detail["availability"] == "unavailable"
        })
        if unavailable_metrics:
            risks.append("missing_financial_metrics")
        evidence[row["symbol"]] = {
            "evidence_version": 1,
            "data_source": "SYNTHETIC",
            "simulated_data": True,
            "financial_year": row.get("financial_year"),
            "disclosure_complete": row.get("disclosure_complete"),
            "factor_details": factor_details,
            "unavailable_metrics": unavailable_metrics,
            "risk_flags": sorted(set(risks)),
            "limitations": [
                "Fictional generated financial statements and reference prices.",
                "Peer percentiles are calculated within the full synthetic universe.",
                "Risk flags describe generated scenarios, not real-world company conditions.",
            ],
        }
    return evidence
