"""Exchange holiday data (weekday closures) and special weekend sessions.

Refresh yearly when the exchanges publish next year's calendar (NSE/BSE
circulars usually appear in mid-December; NYSE publishes years ahead), then
bump KNOWN_THROUGH. A year past KNOWN_THROUGH falls back to plain weekdays.

Sources:
- 2024 through 2026-11-05: the exchanges' actual trading record (weekdays
  with no traded volume in NSE/BSE stocks and in SPY), which also catches
  unscheduled closures such as the 2026-01-15 Maharashtra municipal
  elections (NSE/CMTR/72260) and the 2025-01-09 US national day of mourning.
- The rest of 2026 and NYSE 2027: the published calendars (NSE/CMTR/71775 for
  2026; NYSE holiday schedule).
NSE and BSE close on the same days.
"""

from datetime import date


def _dates(*isos: str) -> frozenset[date]:
    return frozenset(date.fromisoformat(iso) for iso in isos)


NSE_HOLIDAYS = _dates(
    # 2024
    "2024-01-22", "2024-01-26", "2024-03-08", "2024-03-25", "2024-03-29", "2024-04-11", "2024-04-17",
    "2024-05-01", "2024-05-20", "2024-06-17", "2024-07-17", "2024-08-15", "2024-10-02", "2024-11-15",
    "2024-11-20", "2024-12-25",
    # 2025
    "2025-02-26", "2025-03-14", "2025-03-31", "2025-04-10", "2025-04-14", "2025-04-18", "2025-05-01",
    "2025-08-15", "2025-08-27", "2025-10-02", "2025-10-22", "2025-11-05", "2025-12-25",
    # 2026 (16 weekday holidays incl. the added 01-15 election closure)
    "2026-01-15", "2026-01-26", "2026-03-03", "2026-03-26", "2026-03-31", "2026-04-03", "2026-04-14",
    "2026-05-01", "2026-05-28", "2026-06-26", "2026-09-14", "2026-10-02", "2026-10-20",
    "2026-11-10",  # Diwali Balipratipada (one source says 11-09; most, incl. the circular summaries, 11-10)
    "2026-11-24", "2026-12-25",
)
# Weekend sessions: Union Budget day (2025-02-01, Saturday) and Diwali Muhurat
# trading (2026-11-08, Sunday).
NSE_SPECIAL_SESSIONS = _dates("2025-02-01", "2026-11-08")

NYSE_HOLIDAYS = _dates(
    # 2024
    "2024-01-01", "2024-01-15", "2024-02-19", "2024-03-29", "2024-05-27", "2024-06-19", "2024-07-04",
    "2024-09-02", "2024-11-28", "2024-12-25",
    # 2025 (incl. 01-09, national day of mourning for President Carter)
    "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18", "2025-05-26", "2025-06-19",
    "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25",
    # 2026
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
    "2026-09-07", "2026-11-26", "2026-12-25",
    # 2027
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
    "2027-09-06", "2027-11-25", "2027-12-24",
)
NYSE_SPECIAL_SESSIONS: frozenset[date] = frozenset()

KNOWN_THROUGH = {"XNYS": 2027, "XNSE": 2026}
