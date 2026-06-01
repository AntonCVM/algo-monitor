"""Dash web dashboard for algo-monitor.

Provides a web UI with tabs for Account Status, Live vs Backtest comparison,
and Railway Health. Launch via: observe.py dashboard
"""

import dash
from dash import dcc, html, dash_table, Input, Output, callback


def create_app() -> dash.Dash:
    app = dash.Dash(__name__, title="algo-monitor")

    app.layout = html.Div([
        html.H1("algo-monitor", style={"textAlign": "center", "padding": "20px"}),

        dcc.Tabs(id="tabs", value="tab-status", children=[
            dcc.Tab(label="Account Status", value="tab-status"),
            dcc.Tab(label="Live vs Backtest", value="tab-compare"),
            dcc.Tab(label="Railway Health", value="tab-health"),
        ]),

        html.Div(id="tab-content", style={"padding": "20px"}),

        # Auto-refresh every 60 seconds
        dcc.Interval(id="refresh", interval=60_000, n_intervals=0),
    ])

    @callback(
        Output("tab-content", "children"),
        Input("tabs", "value"),
        Input("refresh", "n_intervals"),
    )
    def render_tab(tab, _n):
        if tab == "tab-status":
            return _render_status()
        elif tab == "tab-compare":
            return _render_compare()
        elif tab == "tab-health":
            return _render_health()
        return html.P("Unknown tab")

    return app


def _render_status():
    """Render account status tab."""
    try:
        from monitor.config import load_config
        from monitor.account import fetch_account

        config = load_config()
        data = fetch_account(config.ctrader, queries=["status", "positions"])
        status = data.get("status", {})
        positions = data.get("positions", [])

        balance = status.get("balance", 0)
        initial = config.ftmo.initial_capital
        pnl = balance - initial
        pnl_pct = (pnl / initial) * 100 if initial else 0
        daily_floor = balance - (initial * 0.05)
        overall_floor = initial * 0.90

        cards = html.Div([
            _card("Balance", f"${balance:,.2f}"),
            _card("P&L", f"${pnl:+,.2f} ({pnl_pct:+.1f}%)",
                  color="green" if pnl >= 0 else "red"),
            _card("Daily Floor", f"${daily_floor:,.2f}"),
            _card("Overall Floor", f"${overall_floor:,.2f}"),
            _card("Positions", str(len(positions))),
        ], style={"display": "flex", "gap": "20px", "flexWrap": "wrap"})

        pos_table = html.Div()
        if positions:
            pos_table = dash_table.DataTable(
                columns=[
                    {"name": "ID", "id": "position_id"},
                    {"name": "Side", "id": "side"},
                    {"name": "Volume", "id": "volume"},
                    {"name": "Entry", "id": "entry_price"},
                    {"name": "P&L", "id": "unrealized_pnl"},
                    {"name": "Opened", "id": "open_time"},
                ],
                data=positions,
                style_cell={"textAlign": "right", "padding": "8px"},
                style_header={"fontWeight": "bold"},
            )

        return html.Div([cards, html.Hr(), pos_table])
    except Exception as e:
        return html.Pre(f"Error loading account data: {e}", style={"color": "red"})


def _render_compare():
    """Render live vs backtest comparison tab."""
    try:
        from monitor.config import load_config
        from monitor.account import fetch_account
        from monitor.compare import load_cached_backtest, compare

        config = load_config()
        data = fetch_account(config.ctrader, queries=["trades"])
        live_trades = data.get("trades", [])
        bt_df = load_cached_backtest(config)
        comp = compare(live_trades, bt_df)

        rows = []
        for key, label in [
            ("trade_count", "Trades"),
            ("pnl", "P&L"),
            ("win_rate", "Win Rate"),
            ("avg_trade", "Avg Trade"),
        ]:
            rows.append({
                "Metric": label,
                "Live": comp["live"][key],
                "Backtest": comp["backtest"][key],
                "Delta": comp["delta"].get(key, ""),
            })

        return dash_table.DataTable(
            columns=[
                {"name": c, "id": c} for c in ["Metric", "Live", "Backtest", "Delta"]
            ],
            data=rows,
            style_cell={"textAlign": "right", "padding": "10px"},
            style_header={"fontWeight": "bold"},
            style_data_conditional=[
                {"if": {"column_id": "Metric"}, "textAlign": "left", "fontWeight": "bold"},
            ],
        )
    except Exception as e:
        return html.Pre(f"Error loading comparison: {e}", style={"color": "red"})


def _render_health():
    """Render Railway health tab."""
    try:
        from monitor.railway import get_health_summary

        health = get_health_summary()
        status = health.get("deploy_status", "unknown")
        color = "green" if status == "running" else "red"

        cards = html.Div([
            _card("Status", status, color=color),
            _card("Errors", str(health.get("error_count_recent", 0)),
                  color="red" if health.get("error_count_recent", 0) > 0 else "green"),
        ], style={"display": "flex", "gap": "20px"})

        risk = health.get("last_risk")
        risk_info = html.Div()
        if risk:
            risk_info = html.Div([
                html.H4("Last Risk Check"),
                html.Pre(
                    "\n".join(f"  {k}: {v}" for k, v in risk.items()),
                    style={"background": "#f5f5f5", "padding": "10px"},
                ),
            ])

        errors = health.get("errors", [])
        error_list = html.Div()
        if errors:
            error_list = html.Div([
                html.H4(f"Recent Errors ({len(errors)})"),
                html.Pre(
                    "\n".join(errors),
                    style={"background": "#fff0f0", "padding": "10px", "color": "red"},
                ),
            ])

        return html.Div([cards, html.Hr(), risk_info, error_list])
    except Exception as e:
        return html.Pre(f"Error loading health data: {e}", style={"color": "red"})


def _card(title: str, value: str, color: str = "black") -> html.Div:
    """Create a metric card."""
    return html.Div([
        html.Div(title, style={"fontSize": "14px", "color": "#666"}),
        html.Div(value, style={"fontSize": "24px", "fontWeight": "bold", "color": color}),
    ], style={
        "border": "1px solid #ddd",
        "borderRadius": "8px",
        "padding": "16px 24px",
        "minWidth": "150px",
    })
