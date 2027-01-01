"""Nói chuyện với ấm bằng giao thức miIO cũ (get_prop), không qua MIoT."""

from __future__ import annotations

from typing import Any

from miio import Device, DeviceException

PROPS = [
    "curr_tempe", "setup_tempe", "min_set_tempe", "custom_tempe1", "work_mode",
    "run_status", "tds", "water_remain_time", "drink_remind_time", "drink_time_count",
]  # fmt: skip


class KettleError(Exception):
    """Ấm không trả lời hoặc trả lời sai."""


class NotSupported(KettleError):
    """Thiết bị trả lời nhưng không dùng bộ lệnh này."""


class Kettle:
    """Các hàm ở đây chạy đồng bộ, phải gọi qua executor."""

    def __init__(self, host: str, token: str) -> None:
        self._device = Device(host, token, timeout=5)

    def _send(self, method: str, params: list) -> Any:
        try:
            return self._device.send(method, params)
        except (DeviceException, OSError, ValueError) as err:
            raise KettleError(str(err)) from err

    def info(self) -> tuple[str, str, str | None]:
        """Model, MAC, phiên bản firmware."""
        data = self._send("miIO.info", [])
        try:
            return data["model"], data["mac"], data.get("fw_ver")
        except (KeyError, TypeError) as err:
            raise KettleError("bad miIO.info answer") from err

    def read(self) -> dict[str, int]:
        """Đọc mọi thông số; tên nào ấm không có thì bỏ qua."""
        values = self._send("get_prop", PROPS)
        if not isinstance(values, list) or len(values) != len(PROPS):
            raise KettleError(f"unexpected answer: {values}")
        data = {}
        for name, value in zip(PROPS, values, strict=True):
            try:
                data[name] = int(value)
            except (TypeError, ValueError):
                continue  # firmware trả "error" cho tên nó không biết
        if "curr_tempe" not in data or "work_mode" not in data:
            raise NotSupported(f"unexpected answer: {values}")
        return data

    def set_warm(self, degrees: int) -> None:
        """Đặt nhiệt độ cho nút nước ấm."""
        if (answer := self._send("set_tempe_setup", [1, degrees])) != ["ok"]:
            raise KettleError(f"kettle refused: {answer}")
