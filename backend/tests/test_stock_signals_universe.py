from app.stock_signals.refresh_universe import parse_constituents
from app.stock_signals.universe import load_universe, to_yahoo_symbol


def _write_csv(tmp_path, rows):
    path = tmp_path / "universe.csv"
    lines = ["symbol,name,gics_sector,as_of"] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_load_universe_converts_share_classes_and_reads_as_of(tmp_path):
    path = _write_csv(
        tmp_path,
        [
            ["AAPL", "Apple Inc.", "Information Technology", "2026-09-29"],
            ["BRK.B", "Berkshire Hathaway", "Financials", "2026-09-29"],
            ["BF.B", "Brown-Forman", "Consumer Staples", "2026-09-29"],
        ],
    )
    members, as_of = load_universe(path=path)

    assert [m.symbol for m in members] == ["AAPL", "BRK-B", "BF-B"]
    assert members[1].sector == "Financials"
    assert as_of == "2026-09-29"


def test_load_universe_limit(tmp_path):
    path = _write_csv(tmp_path, [[s, s, "Energy", "2026-09-29"] for s in ["A", "B", "C"]])
    members, _ = load_universe(limit=2, path=path)
    assert [m.symbol for m in members] == ["A", "B"]


def test_to_yahoo_symbol():
    assert to_yahoo_symbol(" brk.b ") == "BRK-B"


def test_committed_universe_is_the_real_sp500_list():
    members, as_of = load_universe()
    assert 490 <= len(members) <= 510
    assert len({m.sector for m in members}) == 11
    assert as_of is not None


def test_parse_constituents_handles_line_break_in_header():
    html = """
    <table id="constituents">
      <tr><th>Symbol</th><th>Security</th><th>GICS<br>Sector</th><th>GICS Sub-Industry</th></tr>
      <tr><td><a>MMM</a></td><td><a>3M</a></td><td>Industrials</td><td>Conglomerates</td></tr>
      <tr><td><a>BRK.B</a></td><td><a>Berkshire Hathaway</a></td><td>Financials</td><td>Insurance</td></tr>
    </table>
    """
    members = parse_constituents(html)
    assert members == [
        {"symbol": "MMM", "name": "3M", "gics_sector": "Industrials"},
        {"symbol": "BRK.B", "name": "Berkshire Hathaway", "gics_sector": "Financials"},
    ]
