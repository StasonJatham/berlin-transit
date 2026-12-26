# Copyright 2026 StasonJatham
"""Expose the next departure and current timetable."""

from typing import cast

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
)
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from . import Entry, Settings, Snapshot


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Entry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one timetable sensor."""
    del hass
    async_add_entities([TransitBoard(entry)])


class TransitBoard(
    CoordinatorEntity[DataUpdateCoordinator[Snapshot]], SensorEntity
):
    """Next departure with non-recorded schedule details."""

    _attr_icon = "mdi:train"
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"departures", "routes", "updated"})

    def __init__(self, entry: Entry) -> None:
        """Bind to the coordinator."""
        super().__init__(entry.runtime_data)
        self._attr_unique_id = entry.entry_id
        self._attr_name = (
            "Berlin Transit " + cast("Settings", entry.data)["origin"]["name"]
        )

    @property
    def native_value(self) -> str | None:
        """Return the next non-cancelled departure."""
        return next(
            (
                r["when"]
                for r in self.coordinator.data["departures"]["rows"]
                if not r["cancelled"]
            ),
            None,
        )

    @property
    def extra_state_attributes(self) -> Snapshot:
        """Return the latest boards."""
        return self.coordinator.data
