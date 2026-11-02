from typing import Any

from fpdf import FPDF

# fpdf2's built-in Helvetica only covers Latin-1, and any other character
# (the em dash in ai_weekly_analyst's own sentences, curly quotes, emoji) raised
# FPDFUnicodeEncodingException — every weekly report failed from 2026-10-11 on.
# Common typography maps to its plain equivalent; anything else outside
# Latin-1 becomes "?" so a report can always render.
_TYPOGRAPHY = str.maketrans(
    {
        "—": "-",  # em dash
        "–": "-",  # en dash
        "−": "-",  # minus sign
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "…": "...",
        "•": "-",  # bullet
        "→": "->",
        "←": "<-",
        "≤": "<=",
        "≥": ">=",
        " ": " ",  # non-breaking space
        " ": " ",  # thin space
    }
)


def _pdf_safe(text: str) -> str:
    return str(text).translate(_TYPOGRAPHY).encode("latin-1", errors="replace").decode("latin-1")


def _fmt_pct(value: float | None) -> str:
    return f"{value:.2%}" if value is not None else "N/A"


def _fmt_num(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "N/A"


def _title(pdf: FPDF, text: str) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(20, 20, 20)
    pdf.cell(0, 10, _pdf_safe(text))
    pdf.ln(11)


def _subtitle(pdf: FPDF, text: str) -> None:
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 8, _pdf_safe(text))
    pdf.ln(10)


def _section(pdf: FPDF, title: str) -> None:
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(20, 20, 20)
    pdf.cell(0, 8, _pdf_safe(title))
    pdf.ln(9)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(60, 60, 60)


def _line(pdf: FPDF, text: str) -> None:
    # multi_cell's default new_x is XPos.RIGHT (cursor ends where the last wrapped
    # line stopped, not the left margin) — explicit LMARGIN/NEXT keeps every line
    # starting fresh at the left margin regardless of how the previous one wrapped.
    pdf.multi_cell(0, 6, _pdf_safe(text), new_x="LMARGIN", new_y="NEXT")


def generate_weekly_report_pdf(report: dict[str, Any]) -> bytes:
    """Renders a `WeeklyReportBuilder.build()` output dict into a multi-section PDF.
    Text-only (no charts) — this is a backend-only artifact per the Phase 6 spec
    (no frontend download button), so a simple, dependency-light layout via `fpdf2`
    (pure Python, no native/compiled extensions — deliberately avoiding this
    project's repeated history of native-module install issues on this Windows
    environment, e.g. scipy/scikit-learn) is enough."""
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    _title(pdf, "StockNova Weekly Investor Report")
    _subtitle(pdf, f"Week: {report['week_start']} to {report['week_end']}")

    summary = report.get("summary", {})
    _section(pdf, "Weekly Summary")
    _line(pdf, f"Total portfolio return: {_fmt_pct(summary.get('total_return'))}")
    _line(pdf, f"Previous week return: {_fmt_pct(summary.get('previous_week_return'))}")
    _line(pdf, f"Volatility forecast (avg): {_fmt_pct(summary.get('volatility_forecast_avg'))}")
    _line(pdf, f"Volatility change vs. last week: {_fmt_pct(summary.get('volatility_change'))}")
    _line(pdf, f"Dominant regime: {summary.get('dominant_regime') or 'N/A'}")
    _line(pdf, f"Alpha score (avg): {_fmt_num(summary.get('alpha_score_avg'))}")
    _line(pdf, f"Alpha score change: {_fmt_num(summary.get('alpha_score_change'))}")

    contributors = report.get("contributors", {})
    _section(pdf, "Top / Bottom Contributors")
    if contributors.get("top"):
        _line(pdf, "Top contributors:")
        for entry in contributors["top"]:
            _line(pdf, f"  - {entry['asset']}: {_fmt_pct(entry['contribution'])}")
    if contributors.get("bottom"):
        _line(pdf, "Bottom contributors:")
        for entry in contributors["bottom"]:
            _line(pdf, f"  - {entry['asset']}: {_fmt_pct(entry['contribution'])}")
    if not contributors.get("top") and not contributors.get("bottom"):
        _line(pdf, "No contributor data available this week.")

    signal_performance = report.get("signal_performance", {})
    _section(pdf, "Signal Performance")
    _line(pdf, f"Hit rate: {_fmt_pct(signal_performance.get('hit_rate'))}")
    _line(pdf, f"Alpha: {_fmt_num(signal_performance.get('alpha'))}")
    _line(pdf, f"ML precision: {_fmt_pct(signal_performance.get('ml_precision'))}")
    _line(pdf, f"ML recall: {_fmt_pct(signal_performance.get('ml_recall'))}")
    _line(pdf, f"Sample size: {signal_performance.get('sample_size', 0)}")

    risk_and_regime = report.get("risk_and_regime", {})
    _section(pdf, "Risk & Regime")
    _line(pdf, f"Stress events flagged: {risk_and_regime.get('stress_events', 0)}")
    _line(pdf, f"Correlation spike events: {risk_and_regime.get('correlation_spike_events', 0)}")
    _line(pdf, f"Expected drawdown (avg): {_fmt_pct(risk_and_regime.get('expected_drawdown_avg'))}")
    _line(pdf, f"Expected drawdown change: {_fmt_pct(risk_and_regime.get('expected_drawdown_change'))}")
    transitions = risk_and_regime.get("regime_transitions", [])
    if transitions:
        _line(pdf, "Regime transitions:")
        for transition in transitions:
            _line(pdf, f"  - {transition['date']}: {transition['from']} -> {transition['to']}")

    factor_drift = report.get("factor_drift", {})
    _section(pdf, "Factor Drift")
    _line(pdf, f"Average drift score: {_fmt_num(factor_drift.get('average_drift_score'))}")
    for asset, score in factor_drift.get("drift_by_asset", {}).items():
        _line(pdf, f"  - {asset}: {_fmt_num(score)}")

    ai_analysis = report.get("ai_analysis", {})
    _section(pdf, "AI Weekly Analyst")
    _line(pdf, ai_analysis.get("narrative_summary", ""))
    if ai_analysis.get("top_three_this_week"):
        _line(pdf, "Top 3 things to know this week:")
        for item in ai_analysis["top_three_this_week"]:
            _line(pdf, f"  - {item}")
    if ai_analysis.get("recommended_actions"):
        _line(pdf, "Recommended actions:")
        for item in ai_analysis["recommended_actions"]:
            _line(pdf, f"  - {item}")

    return bytes(pdf.output())
