"""Generate a two-stock teaching fixture in a new directory for RQAlpha 6.4.2."""

import json
import math
import pickle
from datetime import date, timedelta
from pathlib import Path

STOCKS = ("600000.XSHG", "000001.XSHE")
BENCHMARK = "000300.XSHG"
START = "2025-01-01"
END = "2025-12-31"
CASH = 100_000
FIELDS = ("open", "close", "high", "low", "volume", "total_turnover")


def sessions() -> list[date]:
    """Use every weekday, including holidays, as a fictitious trading day."""
    start, stop = date(2024, 9, 2), date(2026, 1, 3)
    return [start + timedelta(days=i) for i in range((stop - start).days) if i % 7 < 5]


def price(symbol: str, step: int) -> float:
    cycle = math.cos(math.pi * step / 42)
    if symbol == STOCKS[0]:
        return round(10 + 0.01 * step + 0.9 * cycle, 2)
    if symbol == STOCKS[1]:
        return round(20 + 0.02 * step - 1.2 * cycle, 2)
    if symbol == BENCHMARK:
        return 3000.0 + step
    raise ValueError("Unknown synthetic symbol")


def write_bundle(directory: Path) -> None:
    """Produce generated data only. Never reuse an existing bundle."""
    import h5py
    import numpy as np

    directory.mkdir(parents=True, exist_ok=False)
    dates = [int(d.strftime("%Y%m%d")) for d in sessions()]
    np.save(directory / "trading_dates.npy", dates)
    futures = [{"underlying_symbol": "TEST", "margin_rate": 0.1, "commission_type": "by_money"}]
    (directory / "future_info.json").write_text(json.dumps(futures), encoding="utf-8")
    (directory / "share_transformation.json").write_text("{}", encoding="utf-8")

    instruments = []
    # RQAlpha reads both its market calendar index and the study benchmark.
    for filename, symbols in (("stocks", STOCKS), ("indexes", ("000001.XSHG", BENCHMARK))):
        is_stock = filename == "stocks"
        fields = (*FIELDS, "limit_up", "limit_down") if is_stock else FIELDS
        with h5py.File(directory / f"{filename}.h5", "x") as table:
            for symbol in symbols:
                instruments.append(
                    {
                        "type": "CS" if is_stock else "INDX",
                        "order_book_id": symbol,
                        "symbol": f"FIXTURE-{symbol}",
                        "exchange": symbol.split(".")[-1],
                        "round_lot": 100,
                        "market_tplus": 1,
                        "listed_date": "2000-01-01",
                        "de_listed_date": "2999-12-31",
                        "board_type": "MainBoard",
                        "status": "Active",
                    }
                )
                bars = np.zeros(len(dates), dtype=[("datetime", "<i8"), *((name, "<f8") for name in fields)])
                bars["datetime"] = np.array(dates, dtype=np.int64) * 1_000_000
                closes = [price(symbol if is_stock else BENCHMARK, i) for i in range(len(dates))]
                for field in ("open", "close", "high", "low"):
                    bars[field] = closes
                bars["volume"] = 1_000_000
                bars["total_turnover"] = bars["close"] * bars["volume"]
                if is_stock:
                    previous = np.array([closes[0], *closes[:-1]])
                    bars["limit_up"] = np.round(previous * 1.1, 2)
                    bars["limit_down"] = np.round(previous * 0.9, 2)
                table[symbol] = bars

    (directory / "instruments.pk").write_bytes(pickle.dumps(instruments))
    for name in ("funds", "futures", "dividends", "split_factor", "ex_cum_factor", "st_stock_days", "suspended_days"):
        with h5py.File(directory / f"{name}.h5", "x"):
            pass
    with h5py.File(directory / "yield_curve.h5", "x") as table:
        table["data"] = np.array(
            [(day, 0.02, 0.02) for day in dates], dtype=[("date", "i8"), ("0S", "f8"), ("1Y", "f8")]
        )
