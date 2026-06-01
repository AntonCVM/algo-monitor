"""Compare live trades vs backtest trades for the same day.

Runs a backtest via algo-research/scripts/backtest.sh, parses the output,
and compares against live trades fetched from the cTrader Open API.
"""

import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from monitor.config import Config


def _load_events_json(path: Path) -> pd.DataFrame:
    """Parse ctrader-console events.json into a trades DataFrame.

    Replicates algo-research/src/research/loaders.py:load_events_json()
    to avoid cross-project imports.
    """
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()

    with open(path) as f:
        raw = json.load(f)

    opens: dict[int, dict] = {}
    trades: list[dict] = []
    for ev in raw:
        pid = ev["positionId"]
        if ev["event"] == "Create Position":
            opens[pid] = ev
        elif pid in opens:
            entry = opens.pop(pid)
            trades.append({
                "entry_time": pd.Timestamp(entry["time"], unit="ms"),
                "exit_time": pd.Timestamp(ev["time"], unit="ms"),
                "type": entry["type"],
                "entry_price": entry["entryPrice"],
                "close_price": ev["closePrice"],
                "sl": entry["sl"],
                "tp": entry["tp"],
                "gross_profit": ev["grossProfit"],
                "pips": ev["pips"],
                "balance": ev["balance"],
                "equity": ev["equity"],
                "exit_reason": ev["event"],
            })

    df = pd.DataFrame(trades)
    if not df.empty:
        df = df.sort_values("entry_time").reset_index(drop=True)
    return df


def run_backtest(config: Config, target_date: date | None = None) -> pd.DataFrame:
    """Run a backtest for the target date and return trades DataFrame.

    Args:
        config: Application config (for algo_research_path).
        target_date: Date to backtest. Defaults to today.

    Returns:
        DataFrame with backtest trades.
    """
    if target_date is None:
        target_date = date.today()

    research_path = config.algo_research_path
    backtest_script = research_path / "scripts" / "backtest.sh"

    if not backtest_script.exists():
        raise FileNotFoundError(
            f"Backtest script not found: {backtest_script}\n"
            f"Check ALGO_RESEARCH_PATH in .env"
        )

    start = target_date.strftime("%Y-%m-%d")
    # Backtest end is exclusive, so use next day
    end = (target_date + timedelta(days=1)).strftime("%Y-%m-%d")

    result = subprocess.run(
        [str(backtest_script), "EscalpingUS100", "US100.cash", "m5", start, end],
        capture_output=True, text=True, timeout=300,
        cwd=str(research_path),
    )

    if result.returncode != 0:
        raise RuntimeError(f"Backtest failed:\n{result.stderr}")

    # Parse the events.json output
    events_path = research_path / "data" / "backtest-results" / "events.json"
    return _load_events_json(events_path)


def load_cached_backtest(config: Config) -> pd.DataFrame:
    """Load the most recent backtest results without re-running.

    Returns:
        DataFrame with backtest trades, or empty DataFrame if no cache.
    """
    events_path = config.algo_research_path / "data" / "backtest-results" / "events.json"
    return _load_events_json(events_path)


def live_trades_to_df(trades: list[dict]) -> pd.DataFrame:
    """Convert live trades from account.py format to a comparable DataFrame.

    Args:
        trades: List of trade dicts from AccountClient.

    Returns:
        DataFrame with columns aligned to backtest format.
    """
    if not trades:
        return pd.DataFrame()

    df = pd.DataFrame(trades)
    df["close_time"] = pd.to_datetime(df["close_time"])
    return df.sort_values("close_time").reset_index(drop=True)


def compare(live_trades: list[dict], backtest_df: pd.DataFrame) -> dict:
    """Compare live trades vs backtest trades.

    Args:
        live_trades: Live trades from cTrader Open API.
        backtest_df: Backtest trades DataFrame.

    Returns:
        Comparison summary dict.
    """
    live_df = live_trades_to_df(live_trades)

    live_count = len(live_df)
    bt_count = len(backtest_df)

    # P&L
    live_pnl = live_df["gross_profit"].sum() if not live_df.empty else 0
    bt_pnl = backtest_df["gross_profit"].sum() if not backtest_df.empty else 0

    # Win rate
    live_wins = (live_df["gross_profit"] > 0).sum() if not live_df.empty else 0
    bt_wins = (backtest_df["gross_profit"] > 0).sum() if not backtest_df.empty else 0

    live_wr = (live_wins / live_count * 100) if live_count > 0 else 0
    bt_wr = (bt_wins / bt_count * 100) if bt_count > 0 else 0

    # Average trade
    live_avg = live_pnl / live_count if live_count > 0 else 0
    bt_avg = bt_pnl / bt_count if bt_count > 0 else 0

    return {
        "live": {
            "trade_count": live_count,
            "pnl": round(live_pnl, 2),
            "win_rate": round(live_wr, 1),
            "avg_trade": round(live_avg, 2),
        },
        "backtest": {
            "trade_count": bt_count,
            "pnl": round(bt_pnl, 2),
            "win_rate": round(bt_wr, 1),
            "avg_trade": round(bt_avg, 2),
        },
        "delta": {
            "trade_count": live_count - bt_count,
            "pnl": round(live_pnl - bt_pnl, 2),
            "win_rate": round(live_wr - bt_wr, 1),
        },
    }
