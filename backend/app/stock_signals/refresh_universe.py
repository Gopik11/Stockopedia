"""Rewrites `data/sp500_constituents.csv` from Wikipedia's "List of S&P 500
companies" table. A manual, dev-time tool — run it, review the diff, commit:

    python -m app.stock_signals.refresh_universe

The committed CSV is what the app actually reads, so a Wikipedia outage or
layout change never affects a running deployment, only the next manual
refresh. GICS sector comes from the same table, so the scorer needs no
separate per-symbol sector lookup.
"""

import csv
import sys
from datetime import date
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

WIKIPEDIA_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
USER_AGENT = "StockNova/1.0 (S&P 500 universe refresh; manual dev tool)"
CSV_PATH = Path(__file__).parent / "data" / "sp500_constituents.csv"
CSV_COLUMNS = ["symbol", "name", "gics_sector", "as_of"]


def _cell_text(cell) -> str:
    # Join with a space, then collapse whitespace: headers like "GICS<br>Sector"
    # would otherwise come out as "GICSSector".
    return " ".join(cell.get_text(" ", strip=True).split())


def parse_constituents(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", id="constituents")
    if table is None:
        raise ValueError("No table with id='constituents' found — Wikipedia's layout may have changed")

    header_cells = [_cell_text(th) for th in table.find("tr").find_all("th")]
    try:
        symbol_idx = header_cells.index("Symbol")
        name_idx = header_cells.index("Security")
        sector_idx = header_cells.index("GICS Sector")
    except ValueError as exc:
        raise ValueError(f"Unexpected constituents table header: {header_cells}") from exc

    members: list[dict] = []
    for row in table.find_all("tr")[1:]:
        cells = [_cell_text(cell) for cell in row.find_all(["td", "th"])]
        if len(cells) <= max(symbol_idx, name_idx, sector_idx):
            continue
        members.append(
            {"symbol": cells[symbol_idx], "name": cells[name_idx], "gics_sector": cells[sector_idx]}
        )
    return members


def main() -> int:
    response = httpx.get(WIKIPEDIA_URL, headers={"User-Agent": USER_AGENT}, timeout=30.0, follow_redirects=True)
    response.raise_for_status()
    members = parse_constituents(response.text)
    if len(members) < 450:
        print(f"Refusing to write: only parsed {len(members)} constituents (expected ~500)", file=sys.stderr)
        return 1

    as_of = date.today().isoformat()
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for member in sorted(members, key=lambda m: m["symbol"]):
            writer.writerow({**member, "as_of": as_of})

    sectors = {m["gics_sector"] for m in members}
    print(f"Wrote {len(members)} constituents across {len(sectors)} sectors to {CSV_PATH} (as of {as_of})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
