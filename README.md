# RS485 Frame examples

Ready-to-flash ESPHome configurations for pool and spa controllers that use DLE-framed RS485 buses
(Hayward AquaLogic / ProLogic, Jandy AquaLink RS, and similar). Each configuration uses the
[`rs485_frame`](https://esphome.io/components/rs485_frame/) component built into stock ESPHome.

You assemble a config for your system by copying one short **device config** and listing the
equipment you actually have — no hand-editing of decoder C++. If you want to *add* support for a new
controller or piece of equipment, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Branches

| Branch | For | |
|---|---|---|
| [`main`](https://github.com/b3nj1/rs485_frame-examples/tree/main) | Stock ESPHome 2026.12.0+ (built-in `rs485_frame` component, no `external_components`) | **you are here** |
| [`fork`](https://github.com/b3nj1/rs485_frame-examples/tree/fork) | Full feature set (diagnostic counters, frame trace, discovery, sniffer, Jandy AllButton, transmit-armed response monitor) via `github://b3nj1/esphome@vX` tags | |

## Requirements: stock ESPHome

This is the `main` branch: examples for the `rs485_frame` component **as shipped in stock ESPHome
2026.12.0 or later** (last tested against **ESPHome 2026.12.1**). There is no `external_components`
block and nothing to install beyond ESPHome itself.

The built-in component is a trimmed core: the framing engine, the `button` platform and the
`rs485_frame.send_frame` action. This branch rebuilds most of the rest in YAML. The table below
shows how close each feature comes to the
[`fork` branch](https://github.com/b3nj1/rs485_frame-examples/tree/fork), whose configs pin the full-feature
[b3nj1/esphome](https://github.com/b3nj1/esphome) fork via `external_components`.

### Feature differences from the `fork` branch

In short: for Hayward AquaLogic / ProLogic, `main` does nearly everything the fork does. The real
gaps are the Jandy AllButton emulator, live discovery and sniffing, and bus-health counters.

- **Same**: works the same way on both branches.
- **Close**: done in YAML on this branch, with the differences listed.
- **Fork only**: no YAML equivalent. Use the `fork` branch if you need it.

<!-- Keep this table current: update a row when a fork feature gains a YAML version here, or when
     the built-in component changes. -->

| Feature | `main` | How it is done on `main` / what differs |
|---|---|---|
| Buttons, switches, `rs485_frame.send_frame`, button `value:` / `command_format` | **Same** | Built in. |
| Decoders (LEDs, display rows, sensors) | **Same** | `on_frame` lambdas and template entities in the packages, as on the fork. |
| `number` platform | **Same** | A template `number` that calls `rs485_frame.send_frame`. |
| Retry of a lost press | **Same** | Neither branch has it built in. Both can retry from a failure hook ([recipe](hayward/aqualogic/response_monitor.md#7-retry-a-lost-press-navigation-keys-only)). |
| Response monitor (`response_monitor*.yaml`, confirm Success / Fail / Timeout counters) | **Close** | YAML packages with the same include paths, vars and counter names, tested on a Hayward AquaLogic. The window opens at the button press (plus `tx_skew`), not at the actual transmit. Only presses of the monitored button open it, so a `send_frame` from another automation does not. There are no `masked_int` / `text_enum` / `changed_gated` signatures and no not-applicable / orphan counters. Don't monitor on a `sniffer_only` hub. Extra on `main`: `compare_blink` ignores the display blink bit. Details: [`response_monitor.md`](hayward/aqualogic/response_monitor.md) section 9. |
| `on_confirmed` / `on_failed` hooks | **Close** | `<monitor_name>_on_confirmed` / `_on_failed` scripts, extended with `!extend` instead of a second `response_monitor:` entry ([recipes](hayward/aqualogic/response_monitor.md)). |
| Frame trace (`frame_trace`, `dump_frame_trace`) | **Close** | A YAML ring buffer ([recipe](hayward/aqualogic/response_monitor.md#8-see-what-was-on-the-bus-when-a-press-failed)) holds recent **received, CRC-valid** frames only. The fork also records transmitted and rejected frames. `dump_frames: true` logs every received and transmitted frame. |
| Frames-received counter | **Close** | Template sensor counted from `on_frame` with `frame_type: []` (commented recipe in the Hayward `example-device*.yaml` files, `skeletons/profile.yaml` and `generic/skeleton.yaml`). |
| Bus-health counters (CRC failures, discarded frames, command drops, queue depth) | **Fork only** | `on_frame` sees only frames that passed CRC, and the TX queue is not visible to YAML. |
| Discovery (`generic/discovery.yaml`) | **Fork only** | Offline instead: `dump_frames: true`, then `tools/discovery_capture.py`. |
| Sniffer (`generic/sniffer.yaml`, `sniffer_stats`) | **Fork only** | Offline instead: `dump_frames: true`, then `tools/discovery_capture.py`. |
| Jandy AllButton emulator (needs `tx.idle_command`) | **Fork only** | None. Passive monitoring (`example-passive.yaml`) works on `main`. |

**Porting custom lambdas from the fork:** the `on_frame` payload is a `std::span<const uint8_t>` (copy
with `std::vector<uint8_t>(payload.begin(), payload.end())` if you need to keep it), `on_frame` is
synchronous-only (no `delay:` / `wait_until:` — hand a payload copy to a `script`), and the
`queue_command_*` / `get_*` hub methods are removed. The `rs485_frame.send_frame` action and button
`value:` / `command_format` remain. The hub also gains `frame_timeout` and `min_silence` options.

## Hardware

### Recommended: Waveshare ESP32-S3-RS485-CAN

The ~$20 USD direct / ~$25 on Amazon
[Waveshare ESP32-S3-RS485-CAN](https://www.waveshare.com/esp32-s3-rs485-can.htm) (not an affiliate
link) is a near-turnkey option: it integrates an ESP32-S3 with a built-in RS485 transceiver and can
be powered directly from the Hayward AquaLogic / ProLogic RS485 header, so no separate power supply
or adapter is needed.

**Hayward AquaLogic / ProLogic RS485 header wiring:**

| Controller header | Wire color | Board terminal |
|---|---|---|
| 10-12 VDC | RED | VCC |
| A+ | BLACK | A+ |
| B- | YELLOW | B- |
| GND | GREEN | GND |

Set `board`/`variant` in the config's `esp32:` block to a valid ESP32-S3 board/variant name from
https://esphome.io/components/esp32 (for example `board: esp32-s3-devkitc-1`, `variant: esp32s3`).
This board's built-in RS485 transceiver uses these `substitutions:`:

```yaml
substitutions:
  tx_pin: GPIO17
  rx_pin: GPIO18
  flow_control_pin: GPIO21
```

### Recommended framework: ESP-IDF

All configs default to the ESP-IDF framework. Under ESP-IDF, setting `flow_control_pin` on the
`uart:` component activates the UART peripheral's hardware RS485 half-duplex mode: the DE/RE pin is
driven with shift-register-level timing by hardware. Under the Arduino framework the `uart:`
component does not drive `flow_control_pin` at all — Arduino users must use an **auto-DE transceiver
chip** (e.g. MAX13487, MAX22025) where DE follows the TX line automatically.

### Generic wiring

Any ESP32 variant with two UARTs works, plus a separate RS485 TTL adapter. Half-duplex adapters with
a DE/RE direction pin use `flow_control_pin`; auto-direction or full-duplex adapters do not need it.
Connect adapter TX/RX to the device UART pins in your config. If you receive no data, swap `tx_pin`
and `rx_pin` — some adapters label DI/RO from the adapter's own perspective.

```
your flow_control_pin --> DE/RE
your tx_pin           --> DI  (TX)
your rx_pin           --> RO  (RX)
```

## Quick start: assemble your device config

Each controller family ships an `example-device.yaml` — a runnable, fully commented **menu** of every
optional package available for that controller. **Pick yours from [Available configurations](#available-configurations)
below first** (Jandy owners: the Jandy file is currently UNTESTED). Then assemble it in the same four
steps every time:

1. **Copy** the family's `example-device.yaml` into your ESPHome directory and rename it (the name
   becomes your device's hostname).
2. **Fill in `substitutions:`** — the UART pins and any family-specific knob (e.g. Hayward's
   transmit role `cmd_preamble`) — and the `esp32:` block's `board`/`variant`.
3. **Uncomment the equipment you have** in the `packages.rs485.files` list and **delete the rest**.
   The `bus.yaml` line is required — leave it uncommented. Each AUX channel is a `button.yaml` entry
   (the command) and/or a `led.yaml` entry (the status light); the menu shows the pairing.
4. **Add your secrets** — `wifi_ssid` / `wifi_password` to `secrets.yaml`. (Remote packages cannot
   contain `!secret`, so `wifi`/`api`/`ota` stay in the device file.)

The device config pulls the package files from this repo's `main` branch:

```yaml
packages:
  rs485:
    url: https://github.com/b3nj1/rs485_frame-examples
    refresh: 1d
    files:
      - hayward/aqualogic/bus.yaml          # required
      # - hayward/aqualogic/pump-vsp.yaml   # uncomment what you have
```

Each config carries a "Last tested against ESPHome 2026.12.1" note. **Need to edit a decoder?** Copy
the package files into your config directory and switch those `files:` entries to local `!include`s —
your edits then stay local. See [CONTRIBUTING.md](CONTRIBUTING.md) for the composition details.

## Available configurations

One row per controller family; per-package descriptions and status live in that family's commented
`example-device.yaml` (the single source of truth).

| Controller family | Device config | Status |
|---|---|---|
| Hayward AquaLogic / ProLogic | [hayward/aqualogic/example-device.yaml](hayward/aqualogic/example-device.yaml) | Core (bus, nav buttons, temps, AUX 1-2) tested on hardware; AUX 3-14 and LED bits 9-25 are community-sourced (see file comments) |
| Hayward AquaLogic / ProLogic — switch-outputs variant | [hayward/aqualogic/example-device-switches.yaml](hayward/aqualogic/example-device-switches.yaml) | Sibling of the file above: toggleable relays (Lights, Filter, AUX 1-14, Valve 3/4, System Off, Service) are single optimistic `switch` entities instead of separate LED + button pairs. Pick one or the other, not both. Config-validated; not yet flashed as this combined file |
| Jandy AquaLink RS — passive observer | [jandy/aqualink-rs/example-passive.yaml](jandy/aqualink-rs/example-passive.yaml) | **UNTESTED draft** |

> **WARNING — UNTESTED:** The Jandy configuration is 100% untested and speculative. It has never
> been verified on physical hardware by anyone. The protocol bytes, device addresses, and CRC are
> community reverse-engineering guesses and may be wrong. Use at your own risk, validate against your
> own captures, and please open an issue with results.

## Bringing up an unknown bus

If your controller is not listed above, start from [generic/skeleton.yaml](generic/skeleton.yaml), a
single monolithic config with raw-form buttons and `rs485_frame.send_frame` for computed payloads.
Set `dump_frames: true` on the hub to log every frame, then analyze the log offline with
`tools/discovery_capture.py` to find framing, escape scheme and CRC. The on-device `discovery` and
`sniffer_stats` tools are only on the `fork` branch. Once you have decoded the bus, package it up
following [CONTRIBUTING.md](CONTRIBUTING.md) and submit it.

## Sample capture

Not sure what a good run looks like? See a real, annotated capture from a Hayward AquaLogic
controller, walked from "unknown bus" to decoded frames (captured with the `fork` branch's discovery
and sniffer tools) — discovery + baud sweep, the sniffer table on an idle bus and under live remote commands, and a version/ID frame cross-checked against the
controller's Diagnostic screen. Every CRC is verified by hand.

- [captures/hayward-aqualogic-20260529.md](captures/hayward-aqualogic-20260529.md)

When you publish your own, start from [captures/TEMPLATE.md](captures/TEMPLATE.md).

## Writing decoders / adding equipment

Reverse-engineering a new controller, or adding a new piece of equipment to an existing one? The
offset convention, decoder lambda best practices, composition mechanics, and the file/versioning
rules are all in [CONTRIBUTING.md](CONTRIBUTING.md). In short: decoding is payload-relative
(`payload[0..1]` = frame_type, data starts at `payload[2]`), and `on_frame` lambdas must not allocate
on the heap, must guard `payload.size()`, and must not block.

## Acknowledgements

The protocol decoders build on community reverse engineering of the Hayward and Jandy RS485 buses:

- **Hayward AquaLogic wireless remote** — frame layout and key encoding from
  [swilson/aqualogic](https://github.com/swilson/aqualogic).
- **Hayward AquaLogic LED bit table and command encoding** — confirmed against
  [smith288](https://github.com/smith288),
  [stoehrmark](https://github.com/stoehrmark), and
  [ChaseDurand/Pool-Pi](https://github.com/ChaseDurand/Pool-Pi).
- **Jandy AquaLink RS envelope format** (`DLE STX <data> <checksum> DLE ETX`) —
  [Jandy Pool Heater wiki](https://wiki.jmehan.com/display/KNOW/Jandy+Pool+Heater).
- **Jandy AllButton frame catalog, device addresses, and ACK byte sequence** —
  [earlephilhower/aquaweb](https://github.com/earlephilhower/aquaweb/blob/master/protocol.md).
- **Jandy AqualinkD** — extended equipment catalog (ePump, SWG, heater setpoint) from
  [aqualinkd/AqualinkD](https://github.com/aqualinkd/AqualinkD).
