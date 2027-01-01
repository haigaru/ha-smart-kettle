"""Thẻ bình nước nóng: nhiệt độ hiện tại, nút đang chọn, chỉnh nhiệt độ nước ấm."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_WHOLE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KettleEntity, KettleEntry
from .const import DOMAIN
from .kettle import KettleError

MODES = {0: "normal", 1: "warm", 2: "boiled", 3: "idle"}
CONFIRM_WAIT = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KettleEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([KettleHeater(entry.runtime_data, "kettle")])


class KettleHeater(KettleEntity, WaterHeaterEntity):
    _attr_name = None
    _attr_translation_key = "kettle"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_precision = PRECISION_WHOLE
    _attr_target_temperature_step = 1
    _attr_max_temp = 90
    _attr_supported_features = WaterHeaterEntityFeature.TARGET_TEMPERATURE

    @property
    def min_temp(self) -> float:
        return self.coordinator.data.get("min_set_tempe", 40)

    @property
    def current_temperature(self) -> float:
        return self.coordinator.data["curr_tempe"]

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.get("custom_tempe1")

    @property
    def current_operation(self) -> str | None:
        return MODES.get(self.coordinator.data["work_mode"])

    async def async_set_temperature(self, **kwargs: Any) -> None:
        wanted = round(kwargs[ATTR_TEMPERATURE])
        # Home Assistant không tự chặn số ngoài khoảng với water_heater.
        if not self.min_temp <= wanted <= self.max_temp:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="out_of_range",
                translation_placeholders={
                    "min": str(self.min_temp),
                    "max": str(self.max_temp),
                },
            )
        coordinator = self.coordinator
        try:
            await self.hass.async_add_executor_job(coordinator.kettle.set_warm, wanted)
        except KettleError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="set_failed"
            ) from err
        # Ấm trả "ok" chưa chắc đã đổi: đọc lại cho chắc.
        for _ in range(3):
            await asyncio.sleep(CONFIRM_WAIT)
            await coordinator.async_refresh()
            if coordinator.data.get("custom_tempe1") == wanted:
                return
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="set_failed"
        )
