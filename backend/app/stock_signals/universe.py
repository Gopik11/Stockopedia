import csv
from dataclasses import dataclass
from pathlib import Path

UNIVERSE_CSV = Path(__file__).parent / "data" / "sp500_constituents.csv"


@dataclass(frozen=True)
class UniverseMember:
    symbol: str
    name: str
    sector: str


def to_yahoo_symbol(symbol: str) -> str:
    """Wikipedia/exchange share-class notation (BRK.B) → Yahoo's (BRK-B)."""
    return symbol.strip().upper().replace(".", "-")


def load_universe(limit: int | None = None, path: Path = UNIVERSE_CSV) -> tuple[list[UniverseMember], str | None]:
    """Returns the members (in file order, which is alphabetical) and the
    list's `as_of` date. `limit` (0/None = all) is for local runs against a
    small subset."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    members = [
        UniverseMember(symbol=to_yahoo_symbol(row["symbol"]), name=row["name"].strip(), sector=row["gics_sector"].strip())
        for row in rows
        if row.get("symbol")
    ]
    if limit:
        members = members[:limit]
    as_of = rows[0]["as_of"] if rows else None
    return members, as_of
