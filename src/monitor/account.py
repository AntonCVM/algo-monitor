"""cTrader Open API client for on-demand account queries.

Connects via TCP/Protobuf to fetch account status, positions, and trade history.
Uses Twisted reactor for the async connection, but exposes a synchronous API
for CLI usage.
"""

import time
from datetime import datetime, timezone

from ctrader_open_api import Client, Protobuf, EndPoints
from ctrader_open_api.messages.OpenApiCommonMessages_pb2 import *  # noqa: F403
from ctrader_open_api.messages.OpenApiMessages_pb2 import *  # noqa: F403
from twisted.internet import reactor, defer

from monitor.config import CTraderConfig


def _ms_from_midnight_cet() -> tuple[int, int]:
    """Return (from_ts, to_ts) as millisecond timestamps for today CET."""
    from datetime import timedelta

    now_utc = datetime.now(timezone.utc)
    cet_offset = timedelta(hours=2)  # CET+2 (CEST during summer)
    now_cet = now_utc + cet_offset
    midnight_cet = now_cet.replace(hour=0, minute=0, second=0, microsecond=0)
    midnight_utc = midnight_cet - cet_offset

    from_ts = int(midnight_utc.timestamp() * 1000)
    to_ts = int(now_utc.timestamp() * 1000)
    return from_ts, to_ts


class AccountClient:
    """One-shot client that connects, queries, and disconnects."""

    def __init__(self, cfg: CTraderConfig):
        self._cfg = cfg
        self._client = Client(
            EndPoints.PROTOBUF_LIVE_HOST if cfg.host == "live.ctraderapi.com"
            else EndPoints.PROTOBUF_DEMO_HOST,
            EndPoints.PROTOBUF_PORT,
            TcpProtocol,  # noqa: F405
        )
        self._results: dict = {}

    @defer.inlineCallbacks
    def _run(self, queries: list[str]):
        """Connect, authenticate, run queries, disconnect."""
        # Connect
        yield self._client.connect()

        # Application auth
        app_req = ProtoOAApplicationAuthReq()  # noqa: F405
        app_req.clientId = self._cfg.client_id
        app_req.clientSecret = self._cfg.client_secret
        yield self._client.send(app_req)

        # Account auth
        acc_req = ProtoOAAccountAuthReq()  # noqa: F405
        acc_req.ctidTraderAccountId = self._cfg.account_id
        acc_req.accessToken = self._cfg.access_token
        yield self._client.send(acc_req)

        # Run requested queries
        if "status" in queries:
            yield self._query_status()
        if "positions" in queries:
            yield self._query_positions()
        if "trades" in queries:
            yield self._query_trades_today()

        # Disconnect
        self._client.disconnect()
        reactor.stop()

    @defer.inlineCallbacks
    def _query_status(self):
        """Fetch account balance, equity info."""
        req = ProtoOATraderReq()  # noqa: F405
        req.ctidTraderAccountId = self._cfg.account_id
        resp = yield self._client.send(req)

        trader = resp.trader
        # Balance is in cents (integer) — convert to currency
        balance = trader.balance / 100.0

        self._results["status"] = {
            "balance": balance,
            "account_id": trader.ctidTraderAccountId,
            "deposit_currency": trader.depositAssetId,
            "leverage": trader.leverageInCents / 100,
            "registered": datetime.fromtimestamp(
                trader.registrationTimestamp / 1000, tz=timezone.utc
            ).isoformat() if trader.registrationTimestamp else None,
        }

    @defer.inlineCallbacks
    def _query_positions(self):
        """Fetch open positions."""
        req = ProtoOAReconcileReq()  # noqa: F405
        req.ctidTraderAccountId = self._cfg.account_id
        resp = yield self._client.send(req)

        positions = []
        for pos in resp.position:
            positions.append({
                "position_id": pos.positionId,
                "symbol": pos.tradeData.symbolId,
                "side": "Buy" if pos.tradeData.tradeSide == 1 else "Sell",
                "volume": pos.tradeData.volume / 100.0,  # in lots
                "entry_price": pos.price,
                "sl": pos.stopLoss if pos.HasField("stopLoss") else None,
                "tp": pos.takeProfit if pos.HasField("takeProfit") else None,
                "swap": pos.swap / 100.0,
                "commission": pos.commission / 100.0 if pos.commission else 0,
                "open_time": datetime.fromtimestamp(
                    pos.tradeData.openTimestamp / 1000, tz=timezone.utc
                ).isoformat(),
            })

        # Also fetch unrealized P&L if there are positions
        unrealized = {}
        if positions:
            pnl_req = ProtoOAGetPositionUnrealizedPnLReq()  # noqa: F405
            pnl_req.ctidTraderAccountId = self._cfg.account_id
            pnl_resp = yield self._client.send(pnl_req)
            for entry in pnl_resp.positionUnrealizedPnL:
                unrealized[entry.positionId] = entry.grossUnrealizedPnL / 100.0

        for pos in positions:
            pos["unrealized_pnl"] = unrealized.get(pos["position_id"], 0)

        self._results["positions"] = positions

    @defer.inlineCallbacks
    def _query_trades_today(self):
        """Fetch closed trades since midnight CET."""
        from_ts, to_ts = _ms_from_midnight_cet()

        req = ProtoOADealListReq()  # noqa: F405
        req.ctidTraderAccountId = self._cfg.account_id
        req.fromTimestamp = from_ts
        req.toTimestamp = to_ts

        resp = yield self._client.send(req)

        trades = []
        for deal in resp.deal:
            # Only include closing deals (SELL closes BUY, etc.)
            if deal.closePositionDetail.ByteSize() == 0:
                continue
            detail = deal.closePositionDetail
            trades.append({
                "deal_id": deal.dealId,
                "position_id": deal.positionId,
                "symbol": deal.symbolId,
                "side": "Buy" if deal.tradeSide == 1 else "Sell",
                "volume": deal.volume / 100.0,
                "entry_price": detail.entryPrice,
                "close_price": deal.executionPrice,
                "gross_profit": detail.grossProfit / 100.0,
                "commission": deal.commission / 100.0 if deal.commission else 0,
                "close_time": datetime.fromtimestamp(
                    deal.executionTimestamp / 1000, tz=timezone.utc
                ).isoformat(),
            })

        self._results["trades"] = sorted(trades, key=lambda t: t["close_time"])


def fetch_account(cfg: CTraderConfig, queries: list[str] | None = None) -> dict:
    """Synchronous entry point: connect, query, return results.

    Args:
        cfg: cTrader connection configuration.
        queries: List of query types: "status", "positions", "trades".
            Defaults to all three.

    Returns:
        Dict with keys matching the requested queries.
    """
    if queries is None:
        queries = ["status", "positions", "trades"]

    client = AccountClient(cfg)

    reactor.callWhenRunning(client._run, queries)
    reactor.run()

    return client._results
