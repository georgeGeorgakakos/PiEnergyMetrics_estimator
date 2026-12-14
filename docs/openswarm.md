# How OpenSwarm collects energy metrics, and how to feed it

[OpenSwarm](https://openswarm.eu) is a Horizon Europe project on swarm computing. Its energy use case,
a renewable-energy-community controller led by Siemens, is the part that deals with power measurements.
This note summarises how that code receives metrics, based on reading the public repositories.

## Where the code lives

| Repository | Language | Role | Files to read |
|---|---|---|---|
| [`openswarm-eu/bifrost-openswarm-module-controller`](https://github.com/openswarm-eu/bifrost-openswarm-module-controller) | Go | The nodes (sensor, PV, charger, battery) and the control logic | `mqtt/connector.go`, `cmd/sensor/sensor.go`, `dso/connector.go`, `controller/energyCommunityConnector.go`, `common/messages.go` |
| [`openswarm-eu/bifrost-openswarm-module-controller-connector`](https://github.com/openswarm-eu/bifrost-openswarm-module-controller-connector) | TypeScript | Bridge from the BIFROST grid simulator to MQTT: plays the role of the real meters | `src/mqttConnector.ts`, `src/processUpdate.ts` |
| [`openswarm-eu/dda`](https://github.com/openswarm-eu/dda) | Go | Siemens Data Distribution Agent: pub/sub, request/reply, Raft-replicated state over MQTT 5 | `services/com/mqtt5/`, `apis/grpc/protos/` |
| `openswarm-eu/bifrost-openswarm-scenarios` | — | Simulation scenarios | `data/`, `configs/` |

## The two layers

```mermaid
flowchart LR
    M[Meter / simulator] -- "MQTT topic id/measurement<br/>JSON value" --> S[sensor node]
    L[DSO leader] -- "DDA action<br/>com.siemens.openswarm.measurement" --> S
    S -- "{Id, Timestamp, Value}" --> L
    L -- "set points (DDA events)" --> N[PV / charger / battery nodes]
```

1. **Device → node, plain MQTT.** Each node subscribes to a topic named after its own ID and keeps only the latest value:
   - grid sensor: `<id>/measurement` → `{"measurement": 11.5}`
   - PV or charger: `<id>/demand` → `{"demand": 3.5}`
   - battery: `<id>/potential` → `{"chargePotential": 3.5, "dischargePotential": 2.5}`
2. **Node → leader, DDA request/reply.** The leader, elected through DDA's Raft-based state service, sends an action to
   all sensors every round (5 s by default), waits about 250 ms, and discards replies older than its request.

So OpenSwarm does not have a metrics pipeline in the monitoring sense: no time series, no dashboards, no hardware drivers.
It asks for fresh snapshots so that it can make control decisions without a central server.

## Feeding it from a Raspberry Pi

`pipower` already speaks the layer-1 format:

```bash
pipower watch --mqtt <broker>:1883 --sensor-id sensor1 --scale 0.001   # watts → kW
```

Requirements for the OpenSwarm `sensor` binary itself:

- 64-bit OS (arm64): Pi 3, 4, 5 or Zero 2 W. DDA publishes arm64 builds only.
- An MQTT **5** broker reachable by every node (Mosquitto 2.x or EMQX).
- One node started as DSO leader (`-l -b`), with `dso1.xml` … `dso3.xml` in its `-sctFilesPath` directory.
  Without a leader, the other sensors keep retrying registration.
- Synchronised clocks (NTP): the leader rejects replies time-stamped before its request.
- Flags: `-url`, a unique `-id`, `-parentId` (the parent sensor in the grid topology), `-limit` in the same unit as the measurements.

Build on the Pi (Go 1.24):

```bash
git clone --depth 1 https://github.com/openswarm-eu/bifrost-openswarm-module-controller.git
cd bifrost-openswarm-module-controller
CGO_ENABLED=0 go build -o sensor ./cmd/sensor
./sensor -url tcp://<broker>:1883 -id sensor1 -parentId "" -limit 100 -l -b -sctFilesPath resources/
```

> [!NOTE]
> The OpenSwarm energy controller was validated on the BIFROST virtual testbed, not on physical meters.
> Running it on Raspberry Pis is possible but is not something the project itself documents.
