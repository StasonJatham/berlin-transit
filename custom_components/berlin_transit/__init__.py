# Copyright 2026 StasonJatham
"""Berlin Transit integration."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.loader import async_get_integration

from .client import client_for
from .transit import Board, Station, board

_LOG = logging.getLogger(__name__)
DOMAIN = "berlin_transit"


class Settings(TypedDict):
    """Persisted configuration, including pre-interval entries."""

    origin: Station
    stops: list[Station]
    filter: list[str]
    interval: NotRequired[int]


class Snapshot(TypedDict):
    """Data shared by all three cards."""

    updated: str
    departures: Board
    routes: list[Board]
    interval: int


type Entry = ConfigEntry[DataUpdateCoordinator[Snapshot]]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register static resources once."""
    del config
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                "/berlin_transit",
                str(Path(__file__).parent / "www"),
                cache_headers=False,
            )
        ]
    )
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"/berlin_transit/cards.js?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: Entry) -> bool:
    """Start one coordinator for this entry."""
    client = client_for(hass)
    cfg = cast("Settings", entry.data)

    interval = max(60, min(900, int(cfg.get("interval", 90))))

    sources: dict[int, str] = {}

    async def refresh() -> Snapshot:
        boards = await asyncio.gather(
            *(
                board(client, cfg["origin"], d, cfg["filter"])
                for d in [None, *cfg["stops"]]
            )
        )
        offline = all(b["source"] == "offline" for b in boards)
        for index, item in enumerate(boards):
            source = item["source"]
            previous = sources.get(index, "VBB")
            if previous != source and not offline:
                log = _LOG.info if source == "VBB" else _LOG.warning
                log(
                    "%s source changed from %s to %s",
                    f"Route {index}" if index else "Departures",
                    previous,
                    source,
                )
            sources[index] = source
        if offline:
            msg = "VBB and BVG unavailable"
            raise UpdateFailed(msg)
        return {
            "interval": interval,
            "updated": datetime.now(UTC).isoformat(),
            "departures": boards[0],
            "routes": boards[1:],
        }

    entry.runtime_data = DataUpdateCoordinator(
        hass,
        _LOG,
        name=DOMAIN,
        config_entry=entry,
        update_method=refresh,
        update_interval=timedelta(seconds=interval),
    )
    await entry.runtime_data.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass: HomeAssistant, entry: Entry) -> bool:
    """Detach listeners and stop polling."""
    return await hass.config_entries.async_unload_platforms(entry, ["sensor"])
