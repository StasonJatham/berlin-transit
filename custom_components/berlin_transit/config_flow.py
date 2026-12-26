# Copyright 2026 StasonJatham
"""Native route, station choice and departure filter forms."""

import asyncio
import logging
from collections import Counter
from collections.abc import Mapping
from time import time
from typing import TYPE_CHECKING, TypedDict, cast

from homeassistant.config_entries import (
    ConfigEntryBaseFlow,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector as sel
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from . import DOMAIN, Entry, Settings
from .client import client_for
from .transit import (
    ERRORS,
    Station,
    StationChoiceError,
    available_lines,
    station,
    station_name,
)

if TYPE_CHECKING:
    import probatio as vol
else:
    try:
        import probatio as vol
    except ImportError:
        import voluptuous as vol

MAX_STATIONS = 5
MAX_LENGTH = 120
MIN_SECONDS = 60
MAX_SECONDS = 900
type Input = dict[str, object]


DAY = 86400
MAX_AGE = 7 * DAY
MAX_STOPS = 64
_LOG = logging.getLogger(__name__)


class Catalog(TypedDict):
    """Only directory responses qualify for persistent storage."""

    fetched: float
    lines: list[str]


class LineCache:
    """Share station catalogues across forms without caching live trips."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Serialize rare form lookups so concurrent edits share one fetch."""
        self.store = Store[dict[str, Catalog]](hass, 1, DOMAIN + ".lines")
        self.lock = asyncio.Lock()
        self.entries: dict[str, Catalog] | None = None

    async def lookup(
        self, hass: HomeAssistant, stop: Station
    ) -> tuple[set[str], bool]:
        """Refresh after one day and bound stale use to one week."""
        async with self.lock:
            if self.entries is None:
                try:
                    self.entries = await self.store.async_load() or {}
                except (HomeAssistantError, OSError):
                    _LOG.warning("Cannot read line cache", exc_info=True)
                    return await available_lines(client_for(hass), stop)
            sid = stop["id"]
            cached = self.entries.get(sid)
            if cached and 0 <= time() - cached["fetched"] < DAY:
                _LOG.debug("Line directory cache hit for %s", sid)
                return set(cached["lines"]), True
            lines, complete = await available_lines(client_for(hass), stop)
            now = time()
            if not complete or not lines:
                if cached and 0 <= now - cached["fetched"] < MAX_AGE:
                    _LOG.debug("Using stale line directory for %s", sid)
                    lines = lines.union(cached["lines"])
                return lines, False
            self.entries = {
                k: v
                for k, v in self.entries.items()
                if k != sid and 0 <= now - v["fetched"] < MAX_AGE
            }
            self.entries[sid] = Catalog(fetched=now, lines=sorted(lines))
            while len(self.entries) > MAX_STOPS:
                del self.entries[next(iter(self.entries))]
            try:
                await self.store.async_save(self.entries)
            except (HomeAssistantError, OSError):
                _LOG.warning("Cannot save line cache", exc_info=True)
            return lines, True


_CACHE = HassKey[LineCache](DOMAIN + ".line_cache")


def targets(old: Mapping[str, object]) -> list[str]:
    """Accept legacy comma-separated settings and native text lists."""
    value = old.get("destinations", [])
    if isinstance(value, str):
        return [s.strip() for s in value.split(",") if s.strip()]
    return list(cast("list[str]", value))


class RouteForms(ConfigEntryBaseFlow):
    """Commit only after the last step."""

    _step: str
    _old: Mapping[str, object]
    _names: list[str]
    _resolved: list[Station]
    _options: dict[str, str]
    _lines: set[str]
    _interval: float
    _catalog: bool
    _selected: list[str]

    _quick: bool = False

    def _form(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=self._step,
            last_step=self._step == "init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "home", default=self._names[0]
                    ): sel.TextSelector(),
                    vol.Optional(
                        "destinations", default=self._names[1:]
                    ): sel.TextSelector({"multiple": True}),
                    **(
                        {
                            vol.Optional(
                                "settings", default=not self._quick
                            ): sel.BooleanSelector()
                        }
                        if self._step == "init"
                        else {}
                    ),
                }
            ),
        )

    async def _route(self, values: Input | None) -> ConfigFlowResult:
        source = values if values is not None else self._old
        self._names = [
            str(source.get("home", "")).strip(),
            *(s.strip() for s in targets(source) if s.strip()),
        ]
        self._resolved = []
        if values is None:
            return self._form()
        if len(self._names) > MAX_STATIONS:
            return self._form({"destinations": "too_many"})
        for i, name in enumerate(self._names):
            if not name or len(name) > MAX_LENGTH:
                return self._form(
                    {"home" if not i else "destinations": "invalid"}
                )
        if len(set(map(station_name, self._names))) != len(self._names):
            return self._form({"destinations": "duplicate"})
        return await self._resolve()

    def _known(self, name: str) -> Station | None:
        if not self._old:
            return None
        cfg = cast("Settings", self._old)
        for saved, stop in zip(
            [self._old["home"], *targets(self._old)],
            [cfg["origin"], *cfg["stops"]],
            strict=False,
        ):
            if name in (saved, stop["id"]):
                return stop
        return None

    async def _resolve(self) -> ConfigFlowResult:
        client = client_for(self.hass)
        while len(self._resolved) < len(self._names):
            index = len(self._resolved)
            field = "home" if not index else "destinations"
            name = self._names[index]
            try:
                stop = self._known(name) or await station(client, name)
            except StationChoiceError as exc:
                if not exc.options:
                    return self._form({field: "invalid"})
                self._options = exc.options
                return await self.async_step_choose()
            except ERRORS:
                return self._form({"base": "cannot_connect"})
            except LookupError:
                return self._form({field: "invalid"})
            if any(s["id"] == stop["id"] for s in self._resolved):
                return self._form({field: "duplicate"})
            self._resolved.append(stop)
        return await self._filters()

    async def _filters(self) -> ConfigFlowResult:
        origin = self._resolved[0]
        same = (
            self._old
            and cast("Settings", self._old)["origin"]["id"] == origin["id"]
        )
        self._selected = (
            list(cast("Settings", self._old)["filter"]) if same else []
        )
        if same and self._quick:
            return self._save(self._selected, {})
        self._interval = float(cast("int", self._old.get("interval", 90)))
        self._lines = set()
        await self._load_lines()
        return await self.async_step_filter()

    async def _load_lines(self) -> None:
        try:
            if _CACHE not in self.hass.data:
                self.hass.data[_CACHE] = LineCache(self.hass)
            found, self._catalog = await self.hass.data[_CACHE].lookup(
                self.hass, self._resolved[0]
            )
        except ERRORS:
            self._catalog = False
        else:
            if self._catalog:
                self._lines = found
            else:
                self._lines.update(found)

    async def async_step_choose(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Ask the user instead of guessing at similar names."""
        index = len(self._resolved)
        if user_input is not None:
            if not user_input.get("stop"):
                return self._choices({"stop": "choose_stop"})
            sid = str(user_input["stop"])
            if sid in self._options:
                if any(s["id"] == sid for s in self._resolved):
                    return self._form({"destinations": "duplicate"})
                self._names[index] = self._options[sid]
                self._resolved.append({"id": sid, "name": self._names[index]})
                return await self._resolve()
            return self._form()
        return self._choices({})

    def _choices(self, errors: dict[str, str]) -> ConfigFlowResult:
        index = len(self._resolved)
        counts = Counter(name.casefold() for name in self._options.values())
        choices: list[sel.SelectOptionDict] = [
            {
                "value": key,
                "label": f"{label} · {key}"
                if counts[label.casefold()] > 1
                else label,
            }
            for key, label in self._options.items()
        ]
        choices.append({"value": "edit", "label": "↩ " + self._names[index]})
        return self.async_show_form(
            step_id="choose",
            errors=errors,
            last_step=False,
            description_placeholders={"query": self._names[index]},
            data_schema=vol.Schema(
                {
                    vol.Optional("stop"): sel.SelectSelector(
                        {
                            "options": choices,
                            "mode": sel.SelectSelectorMode.DROPDOWN,
                        }
                    )
                }
            ),
        )

    async def async_step_filter(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Keep existing filters during outages."""
        errors = {}
        if user_input is not None:
            lines = cast("list[str]", user_input.get("lines", []))
            advanced = cast("Input", user_input.get("advanced", {}))
            value = cast("float", advanced.get("interval", self._interval))
            if len(set(lines)) != len(lines) or not set(
                lines
            ) <= self._lines.union(self._selected):
                errors["lines"] = "invalid_lines"
            else:
                self._selected = lines
                if (
                    not MIN_SECONDS <= value <= MAX_SECONDS
                    or not float(value).is_integer()
                ):
                    errors["base"] = "invalid_interval"
                else:
                    self._interval = value
                    if not user_input.get("retry"):
                        return self._save(lines, user_input)
                    await self._load_lines()
        options = sorted(self._lines.union(self._selected))
        schema: dict[object, object] = {}
        if options:
            schema[vol.Optional("lines", default=self._selected)] = (
                sel.SelectSelector(
                    {
                        "options": options,
                        "multiple": True,
                        "mode": sel.SelectSelectorMode.DROPDOWN,
                    }
                )
            )
        if not self._catalog:
            schema[vol.Optional("retry", default=not options)] = (
                sel.BooleanSelector()
            )
        interval = self._interval
        schema[vol.Required("advanced", default={"interval": interval})] = (
            section(
                vol.Schema(
                    {
                        vol.Required(
                            "interval", default=interval
                        ): sel.NumberSelector(
                            {
                                "step": 1,
                                "unit_of_measurement": "s",
                                "mode": sel.NumberSelectorMode.BOX,
                            }
                        )
                    }
                ),
                {"collapsed": "base" not in errors},
            )
        )
        return self.async_show_form(
            step_id="filter" if self._catalog else "limited",
            last_step=True,
            errors=errors,
            description_placeholders={
                "station": self._resolved[0]["name"],
                "count": str(len(self._lines)),
            },
            data_schema=vol.Schema(schema),
        )

    async def async_step_limited(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Retry through the same provider budget or accept partial choices."""
        return await self.async_step_filter(user_input)

    def _save(self, lines: list[str], values: Input) -> ConfigFlowResult:
        advanced = cast("Input", values.get("advanced", {}))
        interval = int(
            cast(
                "float",
                advanced.get("interval", self._old.get("interval", 90)),
            )
        )
        origin = self._resolved[0]
        data = {
            "home": self._names[0],
            "destinations": self._names[1:],
            "origin": origin,
            "stops": self._resolved[1:],
            "filter": lines,
            "lines": ", ".join(lines),
            "interval": interval,
        }
        return self._commit(data, origin["name"])

    def _commit(self, data: Input, title: str) -> ConfigFlowResult:
        raise NotImplementedError


class BerlinTransitFlow(RouteForms, ConfigFlow, domain=DOMAIN):
    """Set up a board or open the full reconfiguration wizard."""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Entry) -> OptionsFlow:
        """Expose a direct settings button on the integration entry."""
        del config_entry
        return EditRoute()

    async def async_step_user(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Set up a new board."""
        self._step = "user"
        self._old = {}
        return await self._route(user_input)

    async def async_step_reconfigure(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Edit an existing board without changing the sensor."""
        self._step = "reconfigure"
        self._old = self._get_reconfigure_entry().data
        return await self._route(user_input)

    def _commit(self, data: Input, title: str) -> ConfigFlowResult:
        if self._step == "reconfigure":
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data=data, title=title
            )
        return self.async_create_entry(title=title, data=data)


class EditRoute(RouteForms, OptionsFlow):
    """Edit a board in place. Keep a single source of settings."""

    async def async_step_init(
        self, user_input: Input | None = None
    ) -> ConfigFlowResult:
        """Skip filter discovery when editing destinations only."""
        self._step = "init"
        if user_input is None:
            self._old = self.config_entry.data
        self._quick = not (user_input and user_input.get("settings"))
        return await self._route(user_input)

    def _commit(self, data: Input, title: str) -> ConfigFlowResult:
        entry = self.config_entry
        if entry.data != self._old:
            return self.async_abort(reason="changed")
        if self.hass.config_entries.async_update_entry(
            entry, data=data, title=title
        ):
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(title="", data=dict(entry.options))
