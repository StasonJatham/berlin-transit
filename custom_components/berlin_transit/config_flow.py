# Copyright 2026 StasonJatham
"""Configuration for Berlin Transit."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigFlowResult

from .client import Client, client_for

if TYPE_CHECKING:
    import probatio as vol
else:
    try:
        import probatio as vol
    except ImportError:
        import voluptuous as vol
from homeassistant.config_entries import ConfigFlow

from . import DOMAIN
from .transit import ERRORS, Station, station

MAX_STATIONS = 5
MAX_LENGTH = 120


def split(value: str) -> list[str]:
    """Parse comma-separated inputs."""
    return [s.strip() for s in value.split(",") if s.strip()]


async def resolve(client: Client, names: list[str]) -> list[Station]:
    """Stop at the first missing or duplicate station."""
    stations: list[Station] = []
    for name in names:
        stop = await station(client, name)
        if any(s["id"] == stop["id"] for s in stations):
            raise LookupError(name)
        stations.append(stop)
    return stations


class BerlinTransitFlow(ConfigFlow, domain=DOMAIN):
    """Share validation between setup and reconfiguration."""

    async def async_step_user(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Collect station preferences."""
        return await self.form("user", user_input, {})

    async def async_step_reconfigure(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Collect station preferences."""
        return await self.form(
            "reconfigure", user_input, self._get_reconfigure_entry().data
        )

    async def form(
        self,
        step: str,
        values: dict[str, object] | None,
        old: Mapping[str, object],
    ) -> ConfigFlowResult:
        """Validate all stations before saving."""
        errors = {}
        if values is not None:
            names = [
                str(values["home"]).strip(),
                *split(str(values.get("destinations", ""))),
            ]
            if (
                not names[0]
                or len(names) > MAX_STATIONS
                or any(len(n) > MAX_LENGTH for n in names)
            ):
                errors["base"] = "invalid"
            else:
                data = {"destinations": "", "lines": "", **values}
                data["filter"] = split(str(data["lines"]).upper())
                if old and all(
                    data[k] == old.get(k, "") for k in ("home", "destinations")
                ):
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data_updates=data
                    )
                try:
                    home, *stops = await resolve(client_for(self.hass), names)
                except ERRORS:
                    errors["base"] = "cannot_connect"
                except LookupError:
                    errors["base"] = "invalid"
                else:
                    data.update(origin=home, stops=stops)
                    if step == "reconfigure":
                        return self.async_update_reload_and_abort(
                            self._get_reconfigure_entry(),
                            data=data,
                            title=home["name"],
                        )
                    return self.async_create_entry(
                        title=home["name"], data=data
                    )
        defaults = values or old
        schema = vol.Schema(
            {
                vol.Required("home", default=defaults.get("home", "")): str,
                vol.Optional(
                    "destinations", default=defaults.get("destinations", "")
                ): str,
                vol.Required(
                    "interval", default=defaults.get("interval", 90)
                ): vol.All(vol.Coerce(int), vol.Range(min=60, max=900)),
                vol.Optional("lines", default=defaults.get("lines", "")): str,
            }
        )
        return self.async_show_form(
            step_id=step, data_schema=schema, errors=errors
        )
