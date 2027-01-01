"""Các số đo của ấm."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONCENTRATION_PARTS_PER_MILLION,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KettleEntity, KettleEntry

MEASURE = SensorStateClass.MEASUREMENT
DIAGNOSTIC = {
    "entity_category": EntityCategory.DIAGNOSTIC,
    "entity_registry_enabled_default": False,
}

SENSORS = (
    SensorEntityDescription(
        key="curr_tempe",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=MEASURE,
    ),
    SensorEntityDescription(
        key="setup_tempe",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    SensorEntityDescription(
        key="tds",
        native_unit_of_measurement=CONCENTRATION_PARTS_PER_MILLION,
        state_class=MEASURE,
    ),
    SensorEntityDescription(
        key="water_remain_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
    ),
    SensorEntityDescription(key="run_status", **DIAGNOSTIC),
    SensorEntityDescription(key="drink_remind_time", **DIAGNOSTIC),
    SensorEntityDescription(key="drink_time_count", **DIAGNOSTIC),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KettleEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        KettleSensor(coordinator, description)
        for description in SENSORS
        if description.key in coordinator.data
    )


class KettleSensor(KettleEntity, SensorEntity):
    def __init__(self, coordinator, description: SensorEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_translation_key = description.key

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get(self.entity_description.key)
