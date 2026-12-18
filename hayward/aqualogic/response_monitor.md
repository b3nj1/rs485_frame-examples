# Response monitor recipes: `fork` branch vs. stock ESPHome (`main`)

A response monitor watches the bus after a button press and decides whether the panel actually
acted on it: an LED bit flipped, or the display text changed. Each monitored button gets three
diagnostic counters (**Confirm Success / Fail / Timeout**) and two hooks (**confirmed**, **failed**)
that your own automations can use.

There are two implementations, declared the same way:

| | `fork` branch | `main` branch (this one) |
|---|---|---|
| Component | `external_components: github://b3nj1/esphome@vX` (component-level `response_monitor:`) | stock `rs485_frame` in ESPHome 2026.12+, no `external_components` |
| Monitor packages | `response_monitor_fields.yaml` + `response_monitor.yaml` / `_mask.yaml` / `_display.yaml` | **same file names, same vars**, implemented in YAML (globals, scripts, template sensors, `on_frame` lambdas), tested on a Hayward AquaLogic |
| Counters in Home Assistant | `<Button> Confirm Success/Fail/Timeout` | **same names**, so the same entity ids |
| Window opens at | the actual wire transmit | the button press; `window` + `tx_skew` (default 200 ms + 250 ms) covers the queue delay |
| Hooks | `on_confirmed:` / `on_failed:` on a `response_monitor:` entry | `<monitor_name>_on_confirmed` / `_on_failed` scripts, extended with `!extend` |

Everything below is shown side by side. Wherever a row says **identical**, the same YAML works on
both branches. Every stock (`main`) snippet here is compiled by
[`tests/response_monitor/cookbook.esp32-idf.yaml`](tests/response_monitor/cookbook.esp32-idf.yaml)
against ESPHome 2026.12.1. The `fork` snippets come from the `fork` branch's own
`example-device.yaml` and the fork component docs.

Contents:

1. [Turn monitoring on](#1-turn-monitoring-on)
2. [LED, mask, display and switch-backed monitors](#2-led-mask-display-and-switch-backed-monitors)
3. [Counters in Home Assistant](#3-counters-in-home-assistant)
4. [Run actions on confirm / fail](#4-run-actions-on-confirm--fail)
5. [Notify Home Assistant when a press is lost](#5-notify-home-assistant-when-a-press-is-lost)
6. [Menu walks that stop on a lost press](#6-menu-walks-that-stop-on-a-lost-press)
7. [Retry a lost press (navigation keys only)](#7-retry-a-lost-press-navigation-keys-only)
8. [See what was on the bus when a press failed](#8-see-what-was-on-the-bus-when-a-press-failed)
9. [Fork-only features and other gaps](#9-fork-only-features-and-other-gaps)
10. [Choosing windows](#10-choosing-windows)
11. [Where these use cases come from](#11-where-these-use-cases-come-from)

---

## 1. Turn monitoring on

**Identical.** Include `response_monitor_fields.yaml` **once**, before any monitor, then one monitor
include per button. `button_name` must match the button's own include exactly.

```yaml
packages:
  rs485:
    url: https://github.com/b3nj1/rs485_frame-examples
    files:
      # ... bus.yaml, led.yaml, button.yaml includes ...
      - path: hayward/aqualogic/response_monitor_fields.yaml
      - path: hayward/aqualogic/response_monitor.yaml
        vars: { monitor_name: "lights", button_name: "Lights", bit: "${bit_lights}" }
```

The only difference is the pin. On `fork` the include carries `ref: vX.Y.Z` and there is an
`external_components:` block. On `main` neither is used.

> **Pitfall:** "`response_fields` is an invalid option" means the `fork` packages are running on a
> component that lacks `response_monitor:`, usually stock ESPHome or an old fork tag. Either
> point the packages at `main`, whose files don't use `response_fields:`, or pin both the fork
> component and the packages to the same release.

## 2. LED, mask, display and switch-backed monitors

**Identical declarations.** What the include expands into is different.

<table>
<tr><th>You write (both branches)</th><th><code>fork</code> expands to</th><th><code>main</code> expands to</th></tr>
<tr><td>

```yaml
# Single LED bit
- path: hayward/aqualogic/response_monitor.yaml
  vars:
    monitor_name: "lights"
    button_name: "Lights"
    bit: "${bit_lights}"
```

</td><td>

```yaml
rs485_frame:
  - id: !extend pool
    response_monitor:
      - name: "lights_confirm"
        trigger:
          button_name: "Lights"
        window: 200ms
        signature:
          - field: led_mask_01_02
            type: changed
            bit: 6
          - field: led_mask_04_0a
            type: changed
            bit: 6
sensor:   # x3
  - platform: rs485_frame
    decode: response_success
    monitor_id: "lights_confirm"
```

</td><td>

```yaml
button:
  - id: !extend btn_lights
    on_press:   # arm: snapshot LED mask
      ...
rs485_frame:
  - id: !extend pool
    on_frame:   # 01 02 / 04 0A: compare
      ...
script:         # window timer, close,
  - id: rm_lights_timer   # hooks
  - id: lights_on_confirmed
  - id: lights_on_failed
sensor:         # x3
  - platform: template
    name: "Lights Confirm Success"
```

</td></tr>
<tr><td>

```yaml
# Several bits (any may flip)
- path: hayward/aqualogic/response_monitor_mask.yaml
  vars:
    monitor_name: "pool_spa_mode"
    button_name: "Pool Spa Mode"
    mask: 0x8018
```

</td><td>

`changed` with `mask: 0x8018` on both LED fields.

</td><td>

Same as above with `mask` in place of `1 << bit`.

</td></tr>
<tr><td>

```yaml
# Display-text keys
- path: hayward/aqualogic/response_monitor_display.yaml
  vars: { monitor_name: "menu", button_name: "Menu" }
- path: hayward/aqualogic/response_monitor_display.yaml
  vars: { monitor_name: "right", button_name: "Right" }
```

</td><td>

`changed` on `display_01_03`, `display_04_0a_no_led` and `display_04_0a_with_led`, window 400 ms.
The comparison uses raw bytes, so the blink bit counts.

</td><td>

Compares the 40-character text, window 400 ms + `tx_skew`. The blink bit (bit 7) is ignored by
default; set `compare_blink: "true"` to compare raw bytes the way the fork does.

</td></tr>
<tr><td>

```yaml
# A switch.yaml switch
- path: hayward/aqualogic/switch.yaml
  vars:
    switch_name: "LightSwitch"
    bit: "${bit_lights}"
    switch_command: [...]
- path: hayward/aqualogic/response_monitor.yaml
  vars:
    monitor_name: "lightswitch"
    button_name: "LightSwitch"
    bit: "${bit_lights}"
```

</td><td>

`switch.yaml`'s internal button is named `${switch_name}`, so `trigger: button_name` finds it.

</td><td>

`switch.yaml`'s internal button gets the same derived id as a `button.yaml` button
(`btn_lightswitch`), which the monitor extends.

</td></tr>
</table>

Notes that apply to both:

- **Menu / Left / Right** always change the display, so they confirm reliably.
- **Plus / Minus** change the display only while a value is blinking for edit. A Fail or Timeout
  outside edit mode does not mean the press was lost.
- Some keypad-local actions never reach the bus, for example +/- in the *Display Light* submenu.
  They can't be confirmed at all.
- Don't use a display monitor for equipment keys (Lights, Filter, ...). Their display update can
  lag by more than a second. Use the LED monitor instead.

## 3. Counters in Home Assistant

**Identical names**, so the same entity ids, dashboards and automations work on both branches:
`sensor.<device>_lights_confirm_success`, `..._fail`, `..._timeout`. They are diagnostic entities
and disabled by default. Enable them in Home Assistant, or pass `disabled_by_default: "false"` in
the monitor's `vars:`.

On `main` the counters start at 0 at boot and increase by one for each outcome.

## 4. Run actions on confirm / fail

On both branches, "failed" covers Fail **and** Timeout.

<table>
<tr><th><code>fork</code></th><th><code>main</code></th></tr>
<tr><td>

```yaml
# response_monitor: is a list, and lists
# concatenate, so this is a SECOND,
# self-contained entry watching the
# same button. Its only job is to run
# the actions; the counters still come
# from the include.
rs485_frame:
  - id: !extend pool
    response_monitor:
      - name: lights_confirm_actions
        trigger:
          button_name: "Lights"
        window: 200ms
        signature:
          - field: led_mask_01_02
            type: changed
            bit: "${bit_lights}"
        on_confirmed:
          - logger.log: "Lights confirmed"
        on_failed:
          - logger.log: "Lights did not confirm"
```

</td><td>

```yaml
# Each monitor already has two no-op
# scripts. !extend appends your actions.
script:
  - id: !extend lights_on_confirmed
    then:
      - logger.log: "Lights confirmed"
  - id: !extend lights_on_failed
    then:
      - logger.log: "Lights did not confirm"
```

</td></tr>
</table>

The script ids come from `monitor_name`, not `button_name`.

## 5. Notify Home Assistant when a press is lost

Device side. Only the hook syntax differs (section 4). The actions are identical:

<table>
<tr><th><code>fork</code></th><th><code>main</code></th></tr>
<tr><td>

```yaml
        on_failed:
          - homeassistant.event:
              event: esphome.pool_press_failed
              data:
                button: Lights
          - homeassistant.action:
              action: persistent_notification.create
              data:
                title: Pool controller
                message: >-
                  The Lights press was not
                  confirmed by the panel.
```

</td><td>

```yaml
script:
  - id: !extend lights_on_failed
    then:
      - homeassistant.event:
          event: esphome.pool_press_failed
          data:
            button: Lights
      - homeassistant.action:
          action: persistent_notification.create
          data:
            title: Pool controller
            message: >-
              The Lights press was not
              confirmed by the panel.
```

</td></tr>
</table>

`homeassistant.action` only runs if the device is allowed to perform actions. Turn that on in
Home Assistant's ESPHome integration options.

Home Assistant side (**identical**). Use this instead of the device-side notification if you
prefer to keep notification logic in Home Assistant:

```yaml
automation:
  - alias: Pool press not confirmed
    triggers:
      - trigger: event
        event_type: esphome.pool_press_failed
    actions:
      - action: notify.notify
        data:
          message: "Pool: {{ trigger.event.data.button }} press was not confirmed"
```

## 6. Menu walks that stop on a lost press

This is the main reason people ask for confirmation. Scripts that walk the panel's settings,
timer or diagnostic menus with Menu / Right have to stop if a press is lost. Otherwise every later
step reads the wrong screen. poochkingdom's
[report scripts](https://github.com/poochkingdom/HomeAssistantHaywardAquaLogic) do this today by
pressing, then waiting up to several seconds for `Display Row 1/2` to change, then stopping with
"scan stopped safely" when it doesn't. A monitor turns that wait into an explicit yes/no within
about half a second.

### 6a. Home Assistant script: wait for the Success counter (identical on both branches)

Because the counter names match, this works unchanged on `fork` and `main`. Enable the
`... Confirm Success` sensors of the keys you walk with. This is a drop-in for the
`button.press` + `wait_template` pairs in a menu-walk script.

```yaml
script:
  pool_press_confirmed:
    alias: Pool - press a key and wait for confirmation
    fields:
      button: { description: "button entity, e.g. button.pool_right" }
      success: { description: "its counter, e.g. sensor.pool_right_confirm_success" }
    sequence:
      - variables:
          before: "{{ states(success) | int(0) }}"
      - action: button.press
        target: { entity_id: "{{ button }}" }
      - wait_template: "{{ states(success) | int(0) > before }}"
        timeout: "00:00:02"
        continue_on_timeout: true
      - variables:
          result: { confirmed: "{{ wait.completed }}" }
      - stop: done
        response_variable: result

  pool_walk_example:
    sequence:
      - action: script.pool_press_confirmed
        data: { button: button.pool_menu, success: sensor.pool_menu_confirm_success }
        response_variable: r
      - if: "{{ not r.confirmed }}"
        then:
          - stop: "Menu press was not confirmed; walk stopped"
      # ... read sensor.pool_display_row_1 / row_2, press Right the same way, repeat ...
```

Keep a short settle delay (or a `wait_template` on the display row) after a confirmed press if
your script parses the text. The counter only says the text *changed*. It does not say the new
screen has finished arriving.

### 6b. On the device (ESPHome script)

The same walk can run on the device, with no Home Assistant round trips.

<table>
<tr><th><code>fork</code></th><th><code>main</code></th></tr>
<tr><td>

```yaml
# One extra self-contained entry per
# key, purely for the hooks (lists
# concatenate, see section 4).
rs485_frame:
  - id: !extend pool
    response_monitor:
      - name: right_walk
        trigger:
          button_name: "Right"
        window: 400ms
        signature:
          - field: display_01_03
            type: changed
          - field: display_04_0a_no_led
            type: changed
          - field: display_04_0a_with_led
            type: changed
        on_confirmed:
          - lambda: id(walk_step) = 1;
        on_failed:
          - lambda: id(walk_step) = 2;
      # ...same again for "Menu"...
```

</td><td>

```yaml
script:
  - id: !extend right_on_confirmed
    then:
      - lambda: id(walk_step) = 1;
  - id: !extend right_on_failed
    then:
      - lambda: id(walk_step) = 2;
  # ...same again for menu_on_...
```

</td></tr>
</table>

The rest is **identical**:

```yaml
globals:
  - id: walk_step          # 0 pending, 1 confirmed, 2 failed/timeout
    type: uint8_t
    initial_value: "0"

script:
  - id: walk_press
    mode: single
    parameters:
      which: int           # 0 = Menu, 1 = Right
    then:
      - lambda: id(walk_step) = 0;
      - if:
          condition:
            lambda: return which == 0;
          then:
            - button.press: btn_menu
          else:
            - button.press: btn_right
      - wait_until:
          condition:
            lambda: return id(walk_step) != 0;
          timeout: 2s

  - id: menu_walk
    mode: single
    then:
      - script.execute: { id: walk_press, which: 0 }
      - script.wait: walk_press
      - if:
          condition:
            lambda: return id(walk_step) != 1;
          then:
            - logger.log: { level: WARN, format: "Menu press lost; walk stopped" }
            - script.stop: menu_walk
      - repeat:
          count: 8
          then:
            - script.execute: { id: walk_press, which: 1 }
            - script.wait: walk_press
            - if:
                condition:
                  lambda: return id(walk_step) != 1;
                then:
                  - logger.log: { level: WARN, format: "Right press lost; walk stopped" }
                  - script.stop: menu_walk
            - logger.log:
                format: "Row 1: %s"
                args: [ 'id(display_row1).state.c_str()' ]
      - logger.log: "Menu walk complete"

button:
  - platform: template
    name: "Walk Settings Menu"
    on_press:
      - script.execute: menu_walk
```

The `btn_menu` / `btn_right` ids above are the `main` branch's derived ids. On `fork`, give the
two buttons ids of your own and press those.

## 7. Retry a lost press (navigation keys only)

**Neither branch has a built-in retry.** The `fork` example only has a commented-out placeholder for
a future `retry:` key. A missing confirmation does not prove the press was lost. The press may
have landed and the response may simply be late. Retrying a toggle (Lights, Filter, Pool Spa Mode)
or a value key (Plus / Minus) can then undo or double the change. Only retry keys where an extra
press is harmless. poochkingdom's configuration report retries Right once ("Right only
navigates") and never retries Plus. That is the policy shown here.

<table>
<tr><th><code>fork</code></th><th><code>main</code></th></tr>
<tr><td>

```yaml
# In a hooks-only entry for "Right"
# (section 4):
        on_confirmed:
          - lambda: id(right_retries) = 0;
        on_failed:
          - if:
              condition:
                lambda: return id(right_retries) < 1;
              then:
                - lambda: id(right_retries)++;
                - button.press: my_right_button
              else:
                - lambda: id(right_retries) = 0;
```

</td><td>

```yaml
script:
  - id: !extend right_on_confirmed
    then:
      - lambda: id(right_retries) = 0;
  - id: !extend right_on_failed
    then:
      - if:
          condition:
            lambda: return id(right_retries) < 1;
          then:
            - lambda: id(right_retries)++;
            - logger.log: "Right not confirmed; retrying once"
            - button.press: btn_right
          else:
            - lambda: id(right_retries) = 0;
```

</td></tr>
</table>

```yaml
globals:          # both branches
  - id: right_retries
    type: uint8_t
    initial_value: "0"
```

Don't combine an automatic retry with a walk script that stops on failure (section 6). Pick one.
Otherwise the walk stops at the same moment the retry presses Right again.

## 8. See what was on the bus when a press failed

<table>
<tr><th><code>fork</code></th><th><code>main</code></th></tr>
<tr><td>

```yaml
# Ring buffer in the component
# (diagnostics.yaml exposes these as vars)
rs485_frame:
  - id: !extend pool
    frame_trace:
      size: 32
      capture_bytes: 24
      include_invalid: true

# ...and in the hook:
        on_failed:
          - rs485_frame.dump_frame_trace: pool
```

</td><td>

```yaml
# YAML ring buffer of the last 16 received
# frames (24 bytes each, ~0.5 kB RAM).
# Frames this device sends are not
# included: on_frame sees received frames
# only.
globals:
  - id: tr_data
    type: std::array<std::array<uint8_t, 24>, 16>
  - id: tr_len
    type: std::array<uint8_t, 16>
  - id: tr_ms
    type: std::array<uint32_t, 16>
  - id: tr_head
    type: uint8_t
    initial_value: "0"

rs485_frame:
  - id: !extend pool
    on_frame:
      - frame_type: []     # every frame
        then:
          - lambda: |-
              uint8_t i = id(tr_head);
              size_t n = std::min(payload.size(),
                                  id(tr_data)[i].size());
              memcpy(id(tr_data)[i].data(),
                     payload.data(), n);
              id(tr_len)[i] = n;
              id(tr_ms)[i] = millis();
              id(tr_head) = (i + 1) % id(tr_len).size();

script:
  - id: dump_trace
    then:
      - lambda: |-
          const uint32_t now = millis();
          const size_t slots = id(tr_len).size();
          for (size_t k = 0; k < slots; k++) {
            size_t i = (id(tr_head) + k) % slots;
            if (id(tr_len)[i] == 0) continue;
            char hex[2 * 24 + 1];
            for (size_t b = 0; b < id(tr_len)[i]; b++)
              snprintf(hex + 2 * b, 3, "%02X",
                       id(tr_data)[i][b]);
            ESP_LOGI("frame_trace", "-%5u ms RX %s",
                     (unsigned) (now - id(tr_ms)[i]), hex);
          }
  - id: !extend lights_on_failed
    then:
      - script.execute: dump_trace
```

</td></tr>
</table>

For timing work, both branches also have `dump_frames: true` on the hub. It logs every received
and sent frame at DEBUG level as it happens, and it is cheap enough to leave on while
investigating.

## 9. Fork-only features and other gaps

| Feature | `fork` | `main` |
|---|---|---|
| Arm on any transmit of the same bytes (`trigger: button_id` / `frame_type`), including `rs485_frame.send_frame` and other automations | yes | no. Only presses of the monitored button arm it. Use `button.press` |
| Window measured from the actual transmit | yes | from the press, plus `tx_skew` |
| Signature types `masked_int`, `text_enum`, `changed_gated` (gate on another field) | yes | no. LED `changed` (bit / mask) and display `changed` only |
| `response_not_applicable` / `response_orphan` counters | yes | no |
| Built-in frame trace + `dump_frame_trace` | yes | YAML ring buffer (section 8) |
| Retry | no (placeholder only) | no (hook recipe, section 7) |
| Ignore display blink bit when comparing | no | `compare_blink: "false"` (default) |
| Listen-only hub (`sniffer_only`) | nothing is transmitted, so nothing arms | `on_press` still fires, so every press counts as a Timeout. Don't monitor on a listen-only device |
| `tx.queue_policy: replace_latest` | only the transmitted frame arms | a second press before transmit closes the first (usually Fail or Timeout) and re-arms |
| Menu unlock (Left+Right held 5 s through repeated `send_frame`) | not covered by the packages | not covered. Check `Display Row 1/2` for "Menu-Locked" instead |

## 10. Choosing windows

On this bus every tested command was acknowledged 31–208 ms after it went out. LED keys took
31–62 ms, and navigation and text keys took 66–208 ms. The defaults are:

- `fork`: 200 ms (LED), 400 ms (display), measured from the transmit.
- `main`: the same `window`, plus `tx_skew: 250ms` for the wait between press and transmit (at
  most one keep-alive period, typically about 100 ms).

Raise `window` only if your counters show Timeouts that turn out to be late successes. A longer
window delays your hooks and your walk scripts by the same amount.

## 11. Where these use cases come from

- **Menu walks that stop on a lost press** (section 6):
  - poochkingdom's [diagnostics / timers / configuration report scripts](https://github.com/poochkingdom/HomeAssistantHaywardAquaLogic)
    use press + `wait_template` + "scan stopped safely".
  - In [issue #3](https://github.com/b3nj1/rs485_frame-examples/issues/3#issuecomment-5222401021)
    he says: "the script handles where the button press is lost by terminating the script".
  - [Issue #2](https://github.com/b3nj1/rs485_frame-examples/issues/2) reports that the scripts
    "work 95% of the time" because of press timing, and that the `Display Row` sensors keep the
    parsing simple.
  - Home Assistant forum [#677](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/677)
    and [#679](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/679):
    "My scripts fail occasionally ... but they tend to work when run a second time".
- **Retry only keys that are safe to repeat** (section 7):
  - poochkingdom's configuration report retries Right once and never retries Plus.
  - The risk of a retry acting twice is discussed in
    [issue #3](https://github.com/b3nj1/rs485_frame-examples/issues/3) and on the forum
    ([#626](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/626),
    [#630](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/630),
    [#631](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/631)).
- **Presses that silently don't take effect** (sections 3–5): forum
  [#531](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/531),
  [#543](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/543),
  [#625](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/625),
  [#629](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/629).
- **The `fork` monitor and its `on_confirmed` / `on_failed` / `dump_frame_trace` hooks**
  (sections 4 and 8): forum
  [#681](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/681).
- **Switches instead of button + LED pairs** (section 2): forum
  [#682](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/682)–[#686](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/686).
- **The "`response_fields` is an invalid option" pitfall** (section 1): forum
  [#688](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/688).
- **Why `main` needs a YAML version** (stock 2026.12 ships the trimmed component): forum
  [#698](https://community.home-assistant.io/t/hayward-aqualogic-prologic-automation/52340/698).
