"""Configuration loading for algo-monitor.

Loads credentials and settings from environment variables (.env file supported).
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class CTraderConfig:
    client_id: str
    client_secret: str
    access_token: str
    account_id: int
    host: str = "demo.ctraderapi.com"
    port: int = 5035


@dataclass(frozen=True)
class FTMOConfig:
    initial_capital: float


@dataclass(frozen=True)
class Config:
    ctrader: CTraderConfig
    ftmo: FTMOConfig
    algo_research_path: Path


def load_config() -> Config:
    """Load configuration from environment variables.

    Raises:
        SystemExit: If required credentials are missing.
    """
    missing = []
    for var in ("CTRADER_CLIENT_ID", "CTRADER_CLIENT_SECRET",
                "CTRADER_ACCESS_TOKEN", "CTRADER_ACCOUNT_ID"):
        if not os.environ.get(var):
            missing.append(var)

    if missing:
        raise SystemExit(
            f"Missing required environment variables: {', '.join(missing)}\n"
            f"Copy .env.example to .env and fill in your credentials.\n"
            f"See ../algo-prod/SETUP-CTRADER-API.md for setup instructions."
        )

    return Config(
        ctrader=CTraderConfig(
            client_id=os.environ["CTRADER_CLIENT_ID"],
            client_secret=os.environ["CTRADER_CLIENT_SECRET"],
            access_token=os.environ["CTRADER_ACCESS_TOKEN"],
            account_id=int(os.environ["CTRADER_ACCOUNT_ID"]),
        ),
        ftmo=FTMOConfig(
            initial_capital=float(os.environ.get("FTMO_INITIAL_CAPITAL", "100000")),
        ),
        algo_research_path=Path(
            os.environ.get("ALGO_RESEARCH_PATH", str(_PROJECT_ROOT / ".." / "algo-research"))
        ).resolve(),
    )
