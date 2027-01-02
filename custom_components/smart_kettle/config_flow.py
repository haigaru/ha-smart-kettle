"""Cài đặt trên giao diện: lấy ấm có sẵn trong Xiaomi Miot Auto, hoặc gõ IP và token."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_MAC,
    CONF_MODEL,
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
)
from homeassistant.core import callback
from homeassistant.helpers import selector as sel
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import DEFAULT_SCAN, DOMAIN
from .kettle import Kettle, KettleError, NotSupported

MIOT = "xiaomi_miot"
MANUAL = "manual"
TOKEN = sel.TextSelector(sel.TextSelectorConfig(type=sel.TextSelectorType.PASSWORD))


class KettleConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> KettleOptionsFlow:
        return KettleOptionsFlow()

    def _known(self) -> dict[str, dict[str, Any]]:
        """Ấm Yunmi đã khai báo bằng IP và token trong Xiaomi Miot Auto."""
        found = {}
        for entry in self.hass.config_entries.async_entries(MIOT):
            conf = {**entry.data, **entry.options}
            if (
                str(conf.get(CONF_MODEL)).startswith("yunmi.kettle.r")
                and conf.get(CONF_HOST)
                and conf.get(CONF_TOKEN)
            ):
                found[entry.entry_id] = {
                    CONF_NAME: entry.title,
                    CONF_HOST: conf[CONF_HOST],
                    CONF_TOKEN: conf[CONF_TOKEN],
                }
        return found

    async def _check(self, conf: dict[str, Any], errors: dict[str, str]) -> dict | None:
        """Hỏi thử ấm; trả về dữ liệu để lưu."""
        host, token = conf[CONF_HOST].strip(), conf[CONF_TOKEN].strip().lower()
        if len(token) != 32 or set(token) - set("0123456789abcdef"):
            errors[CONF_TOKEN] = "bad_token"
            return None

        def ask() -> tuple[str, str, str | None]:
            kettle = Kettle(host, token)
            info = kettle.info()
            kettle.read()
            return info

        try:
            model, mac, firmware = await self.hass.async_add_executor_job(ask)
        except NotSupported:
            errors["base"] = "not_supported"
            return None
        except KettleError:
            errors["base"] = "cannot_connect"
            return None
        return {
            CONF_HOST: host,
            CONF_TOKEN: token,
            CONF_MODEL: model,
            CONF_MAC: format_mac(mac),
            "firmware": firmware,
        }

    async def _create(self, name: str, data: dict[str, Any]) -> ConfigFlowResult:
        await self.async_set_unique_id(data[CONF_MAC])
        self._abort_if_unique_id_configured(updates=data)
        return self.async_create_entry(title=name, data=data)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not (known := self._known()):
            return await self.async_step_manual()
        errors: dict[str, str] = {}
        if user_input is not None:
            if (chosen := known.get(user_input["source"])) is None:
                return await self.async_step_manual()
            if data := await self._check(chosen, errors):
                return await self._create(user_input[CONF_NAME], data)
        first = next(iter(known))
        options = [
            sel.SelectOptionDict(value=k, label=f"{v[CONF_NAME]} ({v[CONF_HOST]})")
            for k, v in known.items()
        ]
        # Nhãn của "manual" nằm trong file dịch.
        options.append(sel.SelectOptionDict(value=MANUAL, label=MANUAL))
        schema = vol.Schema(
            {
                vol.Required("source", default=first): sel.SelectSelector(
                    sel.SelectSelectorConfig(
                        options=options,
                        mode=sel.SelectSelectorMode.LIST,
                        translation_key="source",
                    )
                ),
                vol.Required(CONF_NAME, default=known[first][CONF_NAME]): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None and (data := await self._check(user_input, errors)):
            return await self._create(user_input[CONF_NAME], data)
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): str,
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_TOKEN): TOKEN,
            }
        )
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Đổi IP hoặc token mà không phải xóa đi thêm lại."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            # Để trống token là giữ token cũ.
            conf = {**entry.data, **{k: v for k, v in user_input.items() if v}}
            if data := await self._check(conf, errors):
                await self.async_set_unique_id(data[CONF_MAC])
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data=data)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST, default=(user_input or entry.data)[CONF_HOST]
                ): str,
                vol.Optional(CONF_TOKEN): TOKEN,
            }
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )

    async def async_step_dhcp(self, info: DhcpServiceInfo) -> ConfigFlowResult:
        """Router cấp IP mới thì tự cập nhật."""
        await self.async_set_unique_id(format_mac(info.macaddress))
        self._abort_if_unique_id_configured(updates={CONF_HOST: info.ip})
        return self.async_abort(reason="not_supported")


class KettleOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )
        now = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN)
        seconds = sel.NumberSelector(
            sel.NumberSelectorConfig(
                min=5,
                max=300,
                step=1,
                unit_of_measurement="s",
                mode=sel.NumberSelectorMode.BOX,
            )
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(CONF_SCAN_INTERVAL, default=now): seconds}
            ),
        )
