"""Nói chuyện với ấm bằng giao thức miIO cũ (get_prop), không qua MIoT."""

from __future__ import annotations

import hashlib
import json
import logging
import random
import socket
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

_LOGGER = logging.getLogger(__name__)
PORT, TIMEOUT, TRIES = 54321, 3, 3
HELLO = bytes.fromhex("21310020" + "ff" * 28)

PROPS = [
    "curr_tempe", "setup_tempe", "min_set_tempe", "custom_tempe1", "work_mode",
    "run_status", "tds", "water_remain_time", "drink_remind_time", "drink_time_count",
]  # fmt: skip


class KettleError(Exception):
    """Ấm không trả lời hoặc trả lời sai."""


class NotSupported(KettleError):
    """Thiết bị trả lời nhưng không dùng bộ lệnh này."""


def _md5(data: bytes) -> bytes:
    return hashlib.md5(data, usedforsecurity=False).digest()


def _cipher(token: bytes) -> Cipher:
    key = _md5(token)
    return Cipher(algorithms.AES(key), modes.CBC(_md5(key + token)))


def encrypt(token: bytes, text: bytes) -> bytes:
    pad, enc = PKCS7(128).padder(), _cipher(token).encryptor()
    return enc.update(pad.update(text) + pad.finalize()) + enc.finalize()


def decrypt(token: bytes, data: bytes) -> bytes:
    unpad, dec = PKCS7(128).unpadder(), _cipher(token).decryptor()
    return unpad.update(dec.update(data) + dec.finalize()) + unpad.finalize()


def request(host: str, token: bytes, method: str, params: list) -> Any:
    """Gửi một lệnh miIO và trả về phần "result".

    Không dùng python-miio: thư viện đó viết JSON có dấu cách sau dấu phẩy, firmware
    của ấm không hiểu nên trả "error" cho mọi tên từ tên thứ hai.
    """
    error = "no answer"
    for _ in range(TRIES):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(TIMEOUT)
            try:
                sock.connect((host, PORT))
                sock.send(HELLO)
                hello = sock.recv(1024)
                stamp = int.from_bytes(hello[12:16], "big") + 1
                number = random.randint(1, 999999999)
                body = {"id": number, "method": method, "params": params}
                text = json.dumps(body, separators=(",", ":")).encode() + b"\0"
                data = encrypt(token, text)
                head = b"\x21\x31" + (32 + len(data)).to_bytes(2, "big") + bytes(4)
                head += hello[8:12] + stamp.to_bytes(4, "big")
                sock.send(head + _md5(head + token + data) + data)
                answer = json.loads(
                    decrypt(token, sock.recv(4096)[32:]).rstrip(b"\0")
                )
            except (OSError, ValueError) as err:
                error = str(err) or type(err).__name__
                continue
        if not isinstance(answer, dict) or answer.get("id") != number:
            error = "wrong answer"
            continue
        if "result" in answer:
            return answer["result"]
        raise KettleError(f"{method}: {answer.get('error')}")
    raise KettleError(f"{method}: {error}")


class Kettle:
    """Các hàm ở đây chạy đồng bộ, phải gọi qua executor."""

    def __init__(self, host: str, token: str) -> None:
        self._host, self._token = host, bytes.fromhex(token)

    def _send(self, method: str, params: list) -> Any:
        return request(self._host, self._token, method, params)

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
            _LOGGER.warning("Kettle answered %s to get_prop", values)
            raise NotSupported(f"unexpected answer: {values}")
        return data

    def set_warm(self, degrees: int) -> None:
        """Đặt nhiệt độ cho nút nước ấm."""
        if (answer := self._send("set_tempe_setup", [1, degrees])) != ["ok"]:
            raise KettleError(f"kettle refused: {answer}")
