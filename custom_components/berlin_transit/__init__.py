"""Berlin Transit integration."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .transit import board

DOMAIN = "berlin_transit"


async def async_setup(hass, config):
    await hass.http.async_register_static_paths(
        [StaticPathConfig("/berlin_transit", str(Path(__file__).parent / "www"), False)]
    )
    add_extra_js_url(hass, "/berlin_transit/cards.js?v=1.0.0")
    return True


async def async_setup_entry(hass, entry):
    session = async_get_clientsession(hass)
    cfg = entry.data

    async def refresh():
        boards = await asyncio.gather(
            *(
                board(session, cfg["origin"], d, cfg["filter"])
                for d in [None, *cfg["stops"]]
            )
        )
        if all(b["source"] == "offline" for b in boards):
            raise UpdateFailed("VBB and BVG unavailable")
        return {
            "updated": datetime.now(UTC).isoformat(),
            "departures": boards[0],
            "routes": boards[1:],
        }

    entry.runtime_data = DataUpdateCoordinator(
        hass,
        logging.getLogger(__name__),
        name=DOMAIN,
        config_entry=entry,
        update_method=refresh,
        update_interval=timedelta(seconds=90),
    )
    await entry.runtime_data.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, ["sensor"])
