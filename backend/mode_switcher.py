"""
Broker Mode Switcher Module

Switches between paper mode (simulated) and real money mode (live trading).
Requires proper environment variables and validates credentials before switching.
"""

import os
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger("mode_switcher")


BROKER_MODES = {
    "paper": {
        "name": "Paper Trading (Simulated)",
        "env_vars": [],
        "description": "Simulated trading with fake money. No risk.",
    },
    "alpaca": {
        "name": "Alpaca (US Stocks/ETFs)",
        "env_vars": ["ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_BASE_URL"],
        "description": "Live US stock and ETF trading via Alpaca Markets.",
    },
    "binance": {
        "name": "Binance (Crypto)",
        "env_vars": ["BINANCE_API_KEY", "BINANCE_API_SECRET"],
        "description": "Live cryptocurrency trading via Binance.",
    },
    "ib": {
        "name": "Interactive Brokers (Global)",
        "env_vars": ["IB_HOST", "IB_PORT", "IB_CLIENT_ID"],
        "description": "Global trading via Interactive Brokers.",
    },
}


def get_current_mode() -> str:
    """Get current broker mode from environment."""
    return os.environ.get("BROKER", "paper").lower()


def get_mode_info() -> Dict[str, Any]:
    """Get information about current mode and available modes."""
    current = get_current_mode()
    info = {
        "current_mode": current,
        "mode_name": BROKER_MODES.get(current, {}).get("name", "Unknown"),
        "is_paper": current == "paper",
        "is_live": current != "paper",
        "available_modes": {},
    }
    for mode, data in BROKER_MODES.items():
        info["available_modes"][mode] = {
            "name": data["name"],
            "description": data["description"],
            "configured": _check_env_varsConfigured(data["env_vars"]),
        }
    return info


def _check_env_varsConfigured(env_vars: list) -> bool:
    """Check if required environment variables are set."""
    return all(os.environ.get(var) for var in env_vars)


def validate_paper_mode() -> Dict[str, Any]:
    """Validate paper mode - always works."""
    return {
        "status": "ok",
        "mode": "paper",
        "message": "Paper mode is always available.",
    }


def validate_alpaca() -> Dict[str, Any]:
    """Validate Alpaca credentials."""
    required = ["ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_BASE_URL"]
    missing = [v for v in required if not os.environ.get(v)]

    if missing:
        return {
            "status": "error",
            "mode": "alpaca",
            "missing": missing,
            "message": f"Missing environment variables: {', '.join(missing)}",
        }

    try:
        from backend.broker_api import _get_alpaca_api

        api = _get_alpaca_api()
        account = api.get_account()
        return {
            "status": "ok",
            "mode": "alpaca",
            "account_id": getattr(account, "id", "unknown")[:8] + "...",
            "message": f"Connected. Account: {getattr(account, 'id', 'unknown')[:8]}***",
        }
    except Exception as e:
        return {
            "status": "error",
            "mode": "alpaca",
            "message": f"Connection failed: {str(e)}",
        }


def validate_binance() -> Dict[str, Any]:
    """Validate Binance credentials."""
    required = ["BINANCE_API_KEY", "BINANCE_API_SECRET"]
    missing = [v for v in required if not os.environ.get(v)]

    if missing:
        return {
            "status": "error",
            "mode": "binance",
            "missing": missing,
            "message": f"Missing environment variables: {', '.join(missing)}",
        }

    try:
        from backend.binance_api import _get_binance_client

        client = _get_binance_client()
        account = client.get_account()
        return {
            "status": "ok",
            "mode": "binance",
            "account_id": account.get("accountId", "unknown")[:8] + "...",
            "message": f"Connected. Account: {account.get('accountId', 'unknown')[:8]}***",
        }
    except Exception as e:
        return {
            "status": "error",
            "mode": "binance",
            "message": f"Connection failed: {str(e)}",
        }


def validate_ib() -> Dict[str, Any]:
    """Validate Interactive Brokers credentials."""
    required = ["IB_HOST", "IB_PORT", "IB_CLIENT_ID"]
    missing = [v for v in required if not os.environ.get(v)]

    if missing:
        return {
            "status": "error",
            "mode": "ib",
            "missing": missing,
            "message": f"Missing environment variables: {', '.join(missing)}",
        }

    try:
        from backend.ib_api import _get_ib

        ib = _get_ib()
        if ib.isConnected():
            return {
                "status": "ok",
                "mode": "ib",
                "message": "Connected to Interactive Brokers.",
            }
        else:
            return {"status": "error", "mode": "ib", "message": "Not connected to IB."}
    except Exception as e:
        return {
            "status": "error",
            "mode": "ib",
            "message": f"Connection failed: {str(e)}",
        }


def validate_broker(mode: str) -> Dict[str, Any]:
    """Validate broker credentials for specified mode."""
    validators = {
        "paper": validate_paper_mode,
        "alpaca": validate_alpaca,
        "binance": validate_binance,
        "ib": validate_ib,
    }

    if mode not in validators:
        return {
            "status": "error",
            "mode": mode,
            "message": f"Unknown broker mode: {mode}",
        }

    return validators[mode]()


def switch_mode(new_mode: str, require_confirmation: bool = True) -> Dict[str, Any]:
    """
    Switch to a different broker mode.

    Args:
        new_mode: Target mode ('paper', 'alpaca', 'binance', 'ib')
        require_confirmation: If True, requires explicit confirmation string

    Returns:
        Dict with status and instructions
    """
    new_mode = new_mode.lower()

    if new_mode not in BROKER_MODES:
        return {
            "status": "error",
            "message": f"Invalid mode. Available: {', '.join(BROKER_MODES.keys())}",
        }

    if new_mode == get_current_mode():
        return {"status": "ok", "message": f"Already in {new_mode} mode."}

    validation = validate_broker(new_mode)

    if validation["status"] != "ok":
        return {
            "status": "error",
            "message": validation["message"],
            "missing": validation.get("missing", []),
            "instructions": f"Set these environment variables before switching:\n"
            + "\n".join(
                f"  export {v}=your_value" for v in BROKER_MODES[new_mode]["env_vars"]
            ),
        }

    if require_confirmation and new_mode != "paper":
        return {
            "status": "confirmation_required",
            "message": f"WARNING: Switching to LIVE trading mode ({BROKER_MODES[new_mode]['name']})",
            "instructions": f"To confirm, set environment variable:\n"
            + f"  export BROKER={new_mode}\n"
            + f"Then restart the application.",
            "confirmation_needed": True,
        }

    return {
        "status": "ok",
        "message": f"Ready to switch to {new_mode} mode. Set BROKER={new_mode} and restart.",
        "confirmation_needed": False,
    }


def get_switch_instructions(mode: str) -> str:
    """Get detailed instructions for switching to a mode."""
    mode = mode.lower()
    if mode not in BROKER_MODES:
        return f"Unknown mode: {mode}"

    info = BROKER_MODES[mode]
    lines = [f"# Switch to {info['name']}", "", f"# Required environment variables:"]

    if info["env_vars"]:
        for var in info["env_vars"]:
            current = os.environ.get(var, "")
            lines.append(
                f"export {var}={'<' + var + '>'}  # Current: {current[:10] + '...' if current else 'NOT SET'}"
            )
    else:
        lines.append("# No environment variables required")

    lines.extend(
        [
            "",
            f"# Set broker mode:",
            f"export BROKER={mode}",
            "",
            "# Then restart your application",
        ]
    )

    return "\n".join(lines)
