from datetime import datetime, timezone


class AIMonitor:
    """Rule-based commentary generator reacting to streaming risk events —
    same deterministic-text-over-real-LLM pattern as `app.ai.service`."""

    def __init__(self) -> None:
        self.history: list[dict] = []

    def react_to_events(self, events: list[dict]) -> dict:
        if not events:
            commentary = "No material risk changes detected."
            insights: list[str] = []
        else:
            insights = [event["message"] for event in events]
            severities = {event["severity"] for event in events}
            if "critical" in severities:
                headline = "Critical risk conditions detected."
            elif "warning" in severities:
                headline = "Elevated risk conditions detected."
            else:
                headline = "Minor risk changes detected."
            commentary = f"{headline} {' '.join(insights)}"

        message = {
            "commentary": commentary,
            "key_insights": insights,
            "triggered_by": events[0]["type"] if events else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.history.append(message)
        self.history = self.history[-50:]
        return message

    def latest(self) -> dict | None:
        return self.history[-1] if self.history else None

    def recent(self, limit: int = 20) -> list[dict]:
        return self.history[-limit:]


ai_monitor = AIMonitor()
