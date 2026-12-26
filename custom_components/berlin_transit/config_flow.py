import asyncio

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import DOMAIN
from .transit import ERRORS, station


def split(value):
    return [s.strip() for s in value.split(",") if s.strip()]


class BerlinTransitFlow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        return await self.form("user", user_input, {})

    async def async_step_reconfigure(self, user_input=None):
        return await self.form(
            "reconfigure", user_input, self._get_reconfigure_entry().data
        )

    async def form(self, step, values, old):
        errors = {}
        if values is not None:
            names = [values["home"].strip(), *split(values.get("destinations", ""))]
            if not names[0] or len(names) > 5 or any(len(n) > 120 for n in names):
                errors["base"] = "invalid"
            else:
                try:
                    session = async_get_clientsession(self.hass)
                    home, *stops = await asyncio.gather(
                        *(station(session, n) for n in names)
                    )
                    if len({s["id"] for s in [home, *stops]}) != len(names):
                        raise LookupError
                except ERRORS:
                    errors["base"] = "cannot_connect"
                except LookupError:
                    errors["base"] = "invalid"
                else:
                    data = dict(
                        values,
                        origin=home,
                        stops=stops,
                        filter=split(values.get("lines", "").upper()),
                    )
                    if step == "reconfigure":
                        return self.async_update_reload_and_abort(
                            self._get_reconfigure_entry(),
                            data_updates=data,
                            title=home["name"],
                        )
                    return self.async_create_entry(title=home["name"], data=data)
        defaults = values or old
        schema = vol.Schema(
            {
                vol.Required("home", default=defaults.get("home", "")): str,
                vol.Optional(
                    "destinations", default=defaults.get("destinations", "")
                ): str,
                vol.Optional("lines", default=defaults.get("lines", "")): str,
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
