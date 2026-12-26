from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([TransitBoard(entry)])


class TransitBoard(CoordinatorEntity, SensorEntity):
    _attr_icon = "mdi:train"
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"departures", "routes", "updated"})

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_unique_id = entry.entry_id
        self._attr_name = "Berlin Transit " + entry.data["origin"]["name"]

    @property
    def native_value(self):
        return next(
            (
                r["when"]
                for r in self.coordinator.data["departures"]["rows"]
                if not r["cancelled"]
            ),
            None,
        )

    @property
    def extra_state_attributes(self):
        return self.coordinator.data
