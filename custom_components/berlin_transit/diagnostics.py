# Copyright 2026 StasonJatham
"""Read-only coordinator and shared provider diagnostics."""

from time import monotonic

from homeassistant.core import HomeAssistant

from . import Entry
from .client import VBB, client_for


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: Entry
) -> dict[str, object]:
    """Export operational values only, without locations or response data."""
    if not hasattr(entry, "runtime_data") or not isinstance(
        entry.runtime_data.data, dict
    ):
        return {"loaded": False}
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    return {
        "last_update_success": coordinator.last_update_success,
        "last_success_utc": snapshot["updated"],
        "interval_seconds": snapshot["interval"],
        "last_success_sources": [
            item["source"]
            for item in [snapshot["departures"], *snapshot["routes"]]
        ],
        "shared_providers": {
            "VBB" if base == VBB else "BVG": {
                "limit_per_minute": budget.limit,
                "remaining": budget.remaining(),
                "cooldown_seconds": round(
                    max(0, budget.until - monotonic()), 1
                ),
                "last_http_status": budget.last_status,
                "last_request_ms": budget.last_ms,
                "last_error": budget.last_error,
            }
            for base, budget in client_for(hass).budgets.items()
        },
    }
