"""Ấm giả trả lời đúng như yunmi.kettle.r2 thật (đọc ngày 02/01/2027)."""

import json
import socket
import threading
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_DHCP, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.smart_kettle import kettle as proto, water_heater  # noqa: F401

DOMAIN, TOKEN, MAC = "smart_kettle", "0123456789abcdef" * 2, "aa:bb:cc:dd:ee:ff"
E = "water_heater.am"


class Fake:
    def __init__(self):
        self.online, self.deaf, self.mac, self.sent = True, False, MAC.upper(), []
        self.props = {
            "curr_tempe": 45, "setup_tempe": 100, "min_set_tempe": 40,
            "custom_tempe1": 40, "work_mode": 2, "run_status": 0, "tds": 49,
            "water_remain_time": 61, "drink_remind_time": 12, "drink_time_count": 0,
        }  # fmt: skip

    def send(self, host, token, method, params):
        if not self.online:
            raise proto.KettleError("timeout")
        if method == "miIO.info":
            return {"model": "yunmi.kettle.r2", "mac": self.mac, "fw_ver": "2.1.3"}
        if method == "get_prop":
            return [self.props.get(p, "error") for p in params]
        assert method == "set_tempe_setup"
        self.sent.append(params)
        if not self.deaf:
            self.props["custom_tempe1"] = params[1]
        return ["ok"]


@pytest.fixture(autouse=True)
def kettle(enable_custom_integrations):
    fake = Fake()
    with (
        patch.object(proto, "request", side_effect=fake.send),
        patch("custom_components.smart_kettle.water_heater.CONFIRM_WAIT", 0),
    ):
        yield fake


def start(hass, source="user", **kw):
    return hass.config_entries.flow.async_init(DOMAIN, context={"source": source}, **kw)


def go(hass, flow, data):
    return hass.config_entries.flow.async_configure(flow["flow_id"], data)


async def add(hass):
    flow = await start(hass)
    assert flow["step_id"] == "manual"
    done = await go(hass, flow, {"name": "Am", "host": "1.2.3.4", "token": TOKEN})
    await hass.async_block_till_done()
    assert done["type"] == "create_entry"
    return done["result"]


async def test_entities(hass):
    entry = await add(hass)
    assert entry.state is ConfigEntryState.LOADED and entry.unique_id == MAC
    s = hass.states.get(E)
    assert s.state == "boiled"
    a = s.attributes
    assert (a["current_temperature"], a["temperature"]) == (45, 40)
    assert (a["min_temp"], a["max_temp"]) == (40, 90)
    values = {x.state for x in hass.states.async_all("sensor")}
    assert values == {"45", "100", "49", "61"}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_from_miot(hass):
    MockConfigEntry(domain="xiaomi_miot", data={"username": "x"}).add_to_hass(hass)
    miot = MockConfigEntry(
        domain="xiaomi_miot", title="Ấm",
        data={"model": "yunmi.kettle.r2", "host": "1.1.1.1", "token": TOKEN},
        options={"host": "1.2.3.4"},
    )  # fmt: skip
    miot.add_to_hass(hass)
    flow = await start(hass)
    assert flow["step_id"] == "user"
    done = await go(hass, flow, {"source": miot.entry_id, "name": "Am"})
    assert done["data"]["host"] == "1.2.3.4" and done["data"]["token"] == TOKEN
    flow = await start(hass)
    assert (await go(hass, flow, {"source": "manual", "name": "x"}))["step_id"] == "manual"


async def test_form_errors(hass, kettle):
    good = {"name": "Am", "host": "1.2.3.4", "token": TOKEN}
    flow = await start(hass)
    assert (await go(hass, flow, {**good, "token": "xx"}))["errors"] == {"token": "bad_token"}
    kettle.online = False
    assert (await go(hass, flow, good))["errors"] == {"base": "cannot_connect"}
    kettle.online, kettle.props = True, {}
    assert (await go(hass, flow, good))["errors"] == {"base": "not_supported"}


async def set_temp(hass, t):
    await hass.services.async_call(
        "water_heater", "set_temperature", {"entity_id": E, "temperature": t}, blocking=True
    )


async def test_set_temperature(hass, kettle):
    await add(hass)
    await set_temp(hass, 55)
    assert kettle.sent == [[1, 55]]
    assert hass.states.get(E).attributes["temperature"] == 55
    for bad in (39, 95):
        with pytest.raises(ServiceValidationError):
            await set_temp(hass, bad)
    assert len(kettle.sent) == 1
    kettle.deaf = True
    with pytest.raises(HomeAssistantError):
        await set_temp(hass, 60)
    kettle.online = False
    with pytest.raises(HomeAssistantError):
        await set_temp(hass, 60)


async def test_offline_and_back(hass, kettle):
    entry = await add(hass)
    kettle.online = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(E).state == "unavailable"
    kettle.online = True
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(E).state == "boiled"


async def test_reconfigure(hass, kettle):
    entry = await add(hass)
    for host, mac, reason in (
        ("1.2.3.9", MAC, "reconfigure_successful"),
        ("1.2.3.8", "11:22:33:44:55:66", "wrong_device"),
    ):
        kettle.mac = mac
        flow = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        done = await go(hass, flow, {"host": host})
        await hass.async_block_till_done()
        assert done["reason"] == reason
        assert entry.data["host"] == "1.2.3.9" and entry.data["token"] == TOKEN


async def test_scan_interval(hass):
    entry = await add(hass)
    assert entry.runtime_data.update_interval.total_seconds() == 30
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], {"scan_interval": 5})
    await hass.async_block_till_done()
    assert entry.options == {"scan_interval": 5}
    assert entry.runtime_data.update_interval.total_seconds() == 5


async def test_dhcp_updates_ip(hass):
    entry = await add(hass)
    info = DhcpServiceInfo(ip="1.2.3.77", hostname="k", macaddress=MAC.replace(":", ""))
    assert (await start(hass, SOURCE_DHCP, data=info))["type"] == "abort"
    await hass.async_block_till_done()
    assert entry.data["host"] == "1.2.3.77"


REQUEST = proto.request  # bản thật, trước khi fixture thay


def test_wire_format(socket_enabled, kettle):
    """Ấm thật tách tên theo dấu phẩy, không bỏ dấu cách."""
    key = bytes.fromhex(TOKEN)
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    seen = []

    def serve():
        for _ in range(2):
            data, peer = server.recvfrom(2048)
            head = b"\x21\x31\x00\x20" + bytes(4) + b"\x01\x02\x03\x04" + b"\x00\x00\x10\x00"
            if data == proto.HELLO:
                server.sendto(head + bytes(16), peer)
                continue
            assert data[16:32] == proto._md5(data[:16] + key + data[32:])
            assert int.from_bytes(data[2:4], "big") == len(data)
            assert data[8:12] == b"\x01\x02\x03\x04"
            text = proto.decrypt(key, data[32:]).rstrip(b"\0").decode()
            seen.append(text)
            names = [n.strip('"') for n in text.split("[")[1].split("]")[0].split(",")]
            reply = {"id": json.loads(text)["id"], "result": [kettle.props.get(n, "error") for n in names]}
            body = proto.encrypt(key, json.dumps(reply).encode() + b"\0")
            server.sendto(head + bytes(16) + body, peer)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    with patch.object(proto, "PORT", server.getsockname()[1]):
        values = REQUEST("127.0.0.1", key, "get_prop", proto.PROPS)
        assert values == [kettle.props[p] for p in proto.PROPS]
        assert " " not in seen[0]
    thread.join(2)
    server.close()


def test_silent_kettle(socket_enabled):
    with patch.object(proto, "TIMEOUT", 0.05), patch.object(proto, "PORT", 9):
        with pytest.raises(proto.KettleError):
            REQUEST("127.0.0.1", bytes(16), "get_prop", [])
