"""Smart Kettle: máy nước nóng uống liền Yunmi/Viomi đời miIO cũ."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_MAC,
    CONF_MODEL,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import DEFAULT_SCAN, DOMAIN
from .kettle import Kettle, KettleError

PLATFORMS = [Platform.SENSOR, Platform.WATER_HEATER]
_LOGGER = logging.getLogger(__name__)

type KettleEntry = ConfigEntry[KettleCoordinator]


class KettleCoordinator(DataUpdateCoordinator[dict[str, int]]):
    def __init__(self, hass: HomeAssistant, entry: KettleEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN)
            ),
        )
        self.kettle = Kettle(entry.data[CONF_HOST], entry.data[CONF_TOKEN])

    async def _async_update_data(self) -> dict[str, int]:
        try:
            return await self.hass.async_add_executor_job(self.kettle.read)
        except KettleError as err:
            raise UpdateFailed(str(err)) from err


class KettleEntity(CoordinatorEntity[KettleCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: KettleCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = entry.data[CONF_MAC]
        self._attr_unique_id = f"{mac}-{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            manufacturer="Yunmi",
            model=entry.data[CONF_MODEL],
            name=entry.title,
            sw_version=entry.data.get("firmware"),
        )


async def async_setup_entry(hass: HomeAssistant, entry: KettleEntry) -> bool:
    coordinator = KettleCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KettleEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
