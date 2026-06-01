"""Railway CLI wrapper for deploy health checks.

Shells out to the `railway` CLI to fetch deploy status, logs, and errors.
Requires the Railway CLI to be authenticated (`railway login`).
"""

import json
import re
import subprocess
from datetime import datetime, timezone


def _run(args: list[str], timeout: int = 30) -> str:
    """Run a railway CLI command and return stdout."""
    result = subprocess.run(
        ["railway", *args],
        capture_output=True, text=True, timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError(f"railway {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def get_status() -> dict:
    """Get current Railway service status.

    Returns:
        Dict with service name, status, and deployment info.
    """
    try:
        raw = _run(["status", "--json"])
        data = json.loads(raw)
        return {
            "status": "running" if data else "unknown",
            "raw": data,
        }
    except (json.JSONDecodeError, RuntimeError):
        # Fallback: parse text output
        try:
            raw = _run(["status"])
            return {"status": "running" if raw else "unknown", "raw_text": raw}
        except RuntimeError as e:
            return {"status": "error", "error": str(e)}


def get_logs(lines: int = 200) -> list[str]:
    """Fetch recent Railway logs.

    Args:
        lines: Number of log lines to fetch.

    Returns:
        List of log lines (most recent last).
    """
    try:
        raw = _run(["logs", "--lines", str(lines)], timeout=60)
        return raw.splitlines()
    except RuntimeError as e:
        return [f"ERROR: {e}"]


def get_errors(lines: int = 500) -> list[str]:
    """Fetch log lines containing errors.

    Args:
        lines: Number of log lines to search through.

    Returns:
        List of lines matching error patterns.
    """
    all_logs = get_logs(lines)
    error_patterns = re.compile(
        r"(ERROR|Exception|FATAL|Crash|panic|Unhandled|SIGTERM|SIGKILL|OOM)",
        re.IGNORECASE,
    )
    return [line for line in all_logs if error_patterns.search(line)]


_KV_RE = re.compile(r"(\w+)=(.*?)(?=\s+\w+=|$)")


def get_risk_logs(lines: int = 500) -> list[dict]:
    """Extract [RISK] log entries from Railway logs.

    Parses the structured key=val format from EscalpingUS100 bot.

    Returns:
        List of dicts with parsed risk metrics (equity, balance, floors, etc.)
    """
    all_logs = get_logs(lines)
    risk_entries = []

    for line in all_logs:
        if "[RISK]" not in line:
            continue
        # Parse key=val pairs after [RISK]
        match = re.search(r"\[RISK\]\s*(.+)$", line)
        if not match:
            continue
        pairs = {k: v.strip() for k, v in _KV_RE.findall(match.group(1))}
        # Convert numeric values
        for key in pairs:
            if key == "ts":
                continue
            try:
                pairs[key] = float(pairs[key])
            except (ValueError, TypeError):
                pass
        if pairs:
            risk_entries.append(pairs)

    return risk_entries


def get_health_summary(lines: int = 500) -> dict:
    """Comprehensive health check combining status, errors, and risk data.

    Returns:
        Dict with status, error_count, last_risk, and last_trade info.
    """
    status = get_status()
    errors = get_errors(lines)
    risk_logs = get_risk_logs(lines)

    # Find last trade from logs
    all_logs = get_logs(lines)
    last_trade_line = None
    for line in reversed(all_logs):
        if any(tag in line for tag in ("[ENTRY]", "[EXIT]", "[CLOSE_ALL]")):
            last_trade_line = line
            break

    return {
        "deploy_status": status.get("status", "unknown"),
        "error_count_recent": len(errors),
        "errors": errors[-5:],  # last 5 errors
        "last_risk": risk_logs[-1] if risk_logs else None,
        "last_trade_log": last_trade_line,
    }
