# Smart Kettle

Brings older Yunmi/Viomi instant hot water dispensers (`yunmi.kettle.r2`) into Home Assistant, over the local network, without the cloud.

[Tiếng Việt](README.vi.md)

> **About this project:** I don't write code. The ideas come from needs at home, and all the code was written by [Claude](https://claude.ai) (Anthropic's AI). Please keep that in mind. Bug reports, suggestions and fixes are very welcome.

> **Early version:** covered by automated tests. Reading is based on the answers of a real `yunmi.kettle.r2`.

## Why

These machines speak the older miIO protocol. Xiaomi Miot Auto asks them in MIoT, gets error `-4004`, and its entities stay empty.

## Features

- A **water heater** card: water temperature, selected mode, and the temperature of the warm water button (up to 90 °C)
- Sensors for **water temperature**, **current set temperature**, **TDS** and **water storage time**
- Three diagnostic sensors, off by default: status code, drink reminder interval, drink count
- Reads the setting back after a change to make sure the machine took it
- Copies the IP and token from Xiaomi Miot Auto if the machine is already there
- Scan interval from 5 to 300 seconds (default 30) under **Configure**
- Follows IP changes when Home Assistant can see the network's DHCP traffic

Not available: power, child lock, pouring and changing the mode remotely. No matching commands were found.

## Models

| Model | Status |
|---|---|
| `yunmi.kettle.r2` | Reading tested on a real machine |
| `yunmi.kettle.r1`, `yunmi.kettle.r3` | Same commands according to other projects, untested |

## Installation

Requires Home Assistant 2026.10 or newer.

**HACS:** ⋮ → Custom repositories → add `https://github.com/haigaru/ha-smart-kettle`, type **Integration** → download → restart Home Assistant.

**Manual:** copy `custom_components/smart_kettle` into Home Assistant's `custom_components` folder and restart.

Then go to **Settings → Devices & services → Add integration → Smart Kettle**.

## Credits

Command names come from [lukezzz/homeassistant-yunmi-kettle](https://github.com/lukezzz/homeassistant-yunmi-kettle) and [goto100/homeassistant-yunmi](https://github.com/goto100/homeassistant-yunmi).
