"""Market modules: everything that differs between the markets StockNova is
deployed for (currency, locale, calendar, benchmark, tax regime, which
features may exist at all). One codebase serves each market as a separate
deployment, selected by `settings.MARKET`; see `registry.get_market()`."""
