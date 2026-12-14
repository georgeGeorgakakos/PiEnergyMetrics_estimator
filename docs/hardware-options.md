# If you later add external hardware

`pipower` deliberately needs none. When absolute watts matter (or to validate the Pi 4 model),
one of these gives a real reference.

| What you want to measure | Hardware | Connection | Effort |
|---|---|---|---|
| The Pi itself, at the wall | Smart plug with metering (e.g. Shelly Plug S) | Wi-Fi, local HTTP API | very low, no wiring |
| The Pi itself, at the 5 V input | USB-C inline power meter | display / Bluetooth | very low |
| The Pi's 5 V rail from software | INA219 / INA226 breakout in the supply line | I²C | low |
| A 230 V circuit | Modbus DIN-rail meter (e.g. Eastron SDM120 / SDM630) + USB-RS485 adapter | USB | medium, electrician required |
| A 230 V circuit without cutting wires | CT clamp + ADC, or a PZEM-004T module | I²C / UART | medium |
| Low-voltage DC (battery, small PV) | INA219 / INA226 | I²C | low |

Reading a Shelly Plug (Gen2+) from the Pi:

```bash
curl -s "http://<shelly-ip>/rpc/Switch.GetStatus?id=0" | jq .apower
```

Use it once to pin down `p_idle` and `p_max` for a Pi 4:

```bash
# idle
curl -s "http://<shelly-ip>/rpc/Switch.GetStatus?id=0" | jq .apower
# full load
stress-ng --cpu 4 --timeout 60 & sleep 30; curl -s "http://<shelly-ip>/rpc/Switch.GetStatus?id=0" | jq .apower
# then
pipower watch --p-idle <idle W> --p-max <load W>
```

> [!WARNING]
> Never connect mains voltage to the Pi's GPIO pins. Anything on 230 V belongs in a certified enclosure
> installed by an electrician.
