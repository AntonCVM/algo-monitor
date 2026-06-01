"""Rich terminal output for algo-monitor.

Formats account status, positions, comparison, and health data
as rich tables and panels for the terminal.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def print_status(status: dict, ftmo_initial_capital: float):
    """Print account status with FTMO risk metrics."""
    balance = status["balance"]
    leverage = status.get("leverage", "?")

    # FTMO floors
    daily_floor = balance - (ftmo_initial_capital * 0.05)
    overall_floor = ftmo_initial_capital * 0.90

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")

    table.add_row("Balance", f"${balance:,.2f}")
    table.add_row("Leverage", f"1:{leverage}")
    table.add_row("Account ID", str(status.get("account_id", "?")))
    table.add_row("", "")
    table.add_row("FTMO Initial Capital", f"${ftmo_initial_capital:,.2f}")
    table.add_row("Daily Loss Floor (5%)", f"${daily_floor:,.2f}")
    table.add_row("Overall Loss Floor (10%)", f"${overall_floor:,.2f}")

    # P&L from balance vs initial
    pnl = balance - ftmo_initial_capital
    pnl_pct = (pnl / ftmo_initial_capital) * 100
    style = "green" if pnl >= 0 else "red"
    table.add_row("", "")
    table.add_row("P&L vs Initial", f"[{style}]${pnl:+,.2f} ({pnl_pct:+.2f}%)[/]")

    console.print(Panel(table, title="Account Status", border_style="blue"))


def print_positions(positions: list[dict]):
    """Print open positions table."""
    if not positions:
        console.print(Panel("[dim]No open positions[/]", title="Positions"))
        return

    table = Table(title="Open Positions")
    table.add_column("ID", style="dim")
    table.add_column("Side")
    table.add_column("Volume", justify="right")
    table.add_column("Entry", justify="right")
    table.add_column("SL", justify="right")
    table.add_column("TP", justify="right")
    table.add_column("P&L", justify="right")
    table.add_column("Opened")

    total_pnl = 0
    for pos in positions:
        pnl = pos.get("unrealized_pnl", 0)
        total_pnl += pnl
        pnl_style = "green" if pnl >= 0 else "red"
        side_style = "green" if pos["side"] == "Buy" else "red"

        table.add_row(
            str(pos["position_id"]),
            f"[{side_style}]{pos['side']}[/]",
            f"{pos['volume']:.2f}",
            f"{pos['entry_price']:.2f}",
            f"{pos['sl']:.2f}" if pos["sl"] else "-",
            f"{pos['tp']:.2f}" if pos["tp"] else "-",
            f"[{pnl_style}]${pnl:+,.2f}[/]",
            pos["open_time"][:16],
        )

    pnl_style = "green" if total_pnl >= 0 else "red"
    console.print(table)
    console.print(f"  Total unrealized P&L: [{pnl_style}]${total_pnl:+,.2f}[/]")


def print_trades_today(trades: list[dict]):
    """Print today's closed trades."""
    if not trades:
        console.print(Panel("[dim]No trades today[/]", title="Today's Trades"))
        return

    table = Table(title="Trades Today")
    table.add_column("Side")
    table.add_column("Entry", justify="right")
    table.add_column("Close", justify="right")
    table.add_column("Volume", justify="right")
    table.add_column("P&L", justify="right")
    table.add_column("Time")

    total_pnl = 0
    wins = 0
    for t in trades:
        pnl = t["gross_profit"]
        total_pnl += pnl
        if pnl > 0:
            wins += 1
        pnl_style = "green" if pnl >= 0 else "red"
        side_style = "green" if t["side"] == "Buy" else "red"

        table.add_row(
            f"[{side_style}]{t['side']}[/]",
            f"{t['entry_price']:.2f}",
            f"{t['close_price']:.2f}",
            f"{t['volume']:.2f}",
            f"[{pnl_style}]${pnl:+,.2f}[/]",
            t["close_time"][:16],
        )

    console.print(table)
    wr = (wins / len(trades) * 100) if trades else 0
    pnl_style = "green" if total_pnl >= 0 else "red"
    console.print(
        f"  Total: [{pnl_style}]${total_pnl:+,.2f}[/]  |  "
        f"Win rate: {wr:.0f}%  |  Trades: {len(trades)}"
    )


def print_comparison(comp: dict):
    """Print side-by-side live vs backtest comparison."""
    table = Table(title="Live vs Backtest")
    table.add_column("Metric", style="bold")
    table.add_column("Live", justify="right")
    table.add_column("Backtest", justify="right")
    table.add_column("Delta", justify="right")

    live = comp["live"]
    bt = comp["backtest"]
    delta = comp["delta"]

    table.add_row(
        "Trades",
        str(live["trade_count"]),
        str(bt["trade_count"]),
        f"{delta['trade_count']:+d}",
    )

    for key, label in [("pnl", "P&L"), ("win_rate", "Win Rate"), ("avg_trade", "Avg Trade")]:
        lv = live[key]
        bv = bt[key]
        dv = delta.get(key, lv - bv)

        if key == "win_rate":
            fmt = lambda v: f"{v:.1f}%"
        else:
            fmt = lambda v: f"${v:+,.2f}" if v != 0 else "$0.00"

        d_style = "green" if dv >= 0 else "red"
        table.add_row(label, fmt(lv), fmt(bv), f"[{d_style}]{fmt(dv)}[/]")

    console.print(table)

    # Interpretation
    if live["trade_count"] == 0 and bt["trade_count"] == 0:
        console.print("[dim]No trades to compare.[/]")
    elif abs(delta["trade_count"]) > 2:
        console.print(
            "[yellow]Warning: significant trade count divergence. "
            "Check for missed signals or extra entries.[/]"
        )


def print_health(health: dict):
    """Print Railway deploy health summary."""
    status = health.get("deploy_status", "unknown")
    status_style = "green" if status == "running" else "red"

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Metric", style="bold")
    table.add_column("Value")

    table.add_row("Deploy Status", f"[{status_style}]{status}[/]")
    table.add_row("Errors (recent)", str(health.get("error_count_recent", "?")))

    last_risk = health.get("last_risk")
    if last_risk:
        table.add_row("", "")
        table.add_row("Last Risk Check", last_risk.get("ts", "?"))
        eq = last_risk.get("equity", "?")
        bal = last_risk.get("balance", "?")
        table.add_row("Equity", f"${eq:,.2f}" if isinstance(eq, float) else str(eq))
        table.add_row("Balance", f"${bal:,.2f}" if isinstance(bal, float) else str(bal))
        remaining = last_risk.get("remaining", "?")
        table.add_row(
            "FTMO Remaining",
            f"${remaining:,.2f}" if isinstance(remaining, float) else str(remaining),
        )

    last_trade = health.get("last_trade_log")
    table.add_row("", "")
    table.add_row("Last Trade Log", last_trade[:80] if last_trade else "[dim]none found[/]")

    console.print(Panel(table, title="Railway Health", border_style="blue"))

    # Show recent errors if any
    errors = health.get("errors", [])
    if errors:
        console.print(f"\n[red]Recent errors ({len(errors)}):[/]")
        for err in errors:
            console.print(f"  [dim]{err[:120]}[/]")
