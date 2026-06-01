#!/usr/bin/env python3
"""algo-monitor CLI — on-demand observability for cTrader/FTMO.

Usage:
    observe.py status              Account state + FTMO risk
    observe.py positions           Open positions detail
    observe.py trades              Today's closed trades
    observe.py compare [--date]    Live vs backtest comparison
    observe.py health              Railway deploy health
    observe.py dashboard [--port]  Launch web dashboard
"""

import argparse
import sys
from datetime import date


def cmd_status(args):
    from monitor.config import load_config
    from monitor.account import fetch_account
    from monitor.report import print_status, print_positions, print_trades_today

    config = load_config()
    data = fetch_account(config.ctrader, queries=["status", "positions", "trades"])

    if "status" in data:
        print_status(data["status"], config.ftmo.initial_capital)
    if "positions" in data:
        print_positions(data["positions"])
    if "trades" in data:
        print_trades_today(data["trades"])


def cmd_positions(args):
    from monitor.config import load_config
    from monitor.account import fetch_account
    from monitor.report import print_positions

    config = load_config()
    data = fetch_account(config.ctrader, queries=["positions"])
    print_positions(data.get("positions", []))


def cmd_trades(args):
    from monitor.config import load_config
    from monitor.account import fetch_account
    from monitor.report import print_trades_today

    config = load_config()
    data = fetch_account(config.ctrader, queries=["trades"])
    print_trades_today(data.get("trades", []))


def cmd_compare(args):
    from monitor.config import load_config
    from monitor.account import fetch_account
    from monitor.compare import run_backtest, load_cached_backtest, compare
    from monitor.report import print_comparison

    config = load_config()

    target_date = date.fromisoformat(args.date) if args.date else date.today()

    # Fetch live trades
    data = fetch_account(config.ctrader, queries=["trades"])
    live_trades = data.get("trades", [])

    # Run or load backtest
    if args.cached:
        bt_df = load_cached_backtest(config)
    else:
        bt_df = run_backtest(config, target_date)

    comp = compare(live_trades, bt_df)
    print_comparison(comp)


def cmd_health(args):
    from monitor.railway import get_health_summary
    from monitor.report import print_health

    health = get_health_summary()
    print_health(health)


def cmd_dashboard(args):
    from monitor.dashboard import create_app

    app = create_app()
    print(f"Starting dashboard on http://localhost:{args.port}")
    app.run(debug=args.debug, port=args.port)


def main():
    parser = argparse.ArgumentParser(
        prog="observe",
        description="On-demand observability for cTrader/FTMO trading bot",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Account state + FTMO risk + positions + trades")
    sub.add_parser("positions", help="Open positions detail")
    sub.add_parser("trades", help="Today's closed trades")

    compare_p = sub.add_parser("compare", help="Live vs backtest comparison")
    compare_p.add_argument("--date", help="Date to compare (YYYY-MM-DD, default: today)")
    compare_p.add_argument("--cached", action="store_true",
                           help="Use cached backtest results instead of re-running")

    sub.add_parser("health", help="Railway deploy health")

    dash_p = sub.add_parser("dashboard", help="Launch web dashboard")
    dash_p.add_argument("--port", type=int, default=8060)
    dash_p.add_argument("--debug", action="store_true")

    args = parser.parse_args()

    commands = {
        "status": cmd_status,
        "positions": cmd_positions,
        "trades": cmd_trades,
        "compare": cmd_compare,
        "health": cmd_health,
        "dashboard": cmd_dashboard,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
