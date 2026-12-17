# Adventurer 5M protocol notes

What this app uses, learned from [UshMask/flashforge-device-tab](https://github.com/UshMask/flashforge-device-tab)
and checked against a real Adventurer 5M running firmware v5.2.0.

## TCP 8899 (no login)

Line based, each command starts with `~` and ends with `\r\n`. Every reply ends with `\r\nok\r\n`.
Open a session with `~M601 S1` and release it with `~M602`. (`~M601` may answer "Control failed" when something
else holds the session; read commands still answer.)

| Command | Gives |
|---|---|
| `~M115` | Machine type, name, firmware, serial number, MAC |
| `~M105` | `T0:32.0/0.0 T1:0.0/0.0 B:34.0/0.0` (actual/target) |
| `~M119` | `MachineStatus` (`READY`, `BUILDING_FROM_SD`, `PAUSED`, ...), `LED`, `CurrentFile` |
| `~M27` | `SD printing byte 42/100` (a percentage) and `Layer: 10/200` |

## HTTP 8898 (needs serial number and CheckCode)

`POST` with a JSON body `{"serialNumber": "...", "checkCode": "...", ...}`. Answers `{"code": 0, ...}`; `code: 1`
means wrong serial ("SN is different") or wrong CheckCode ("Access code is different"), and `-2` means LAN mode is off.

| Path | Body extra | Gives / does |
|---|---|---|
| `/detail` | | Status, temperatures, `printProgress` (0 to 1), `printFileName`, layers, `estimatedTime`, `printDuration`, fans, `lightStatus`, `cameraStreamUrl` |
| `/control` | `{"payload": {"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": "pause"}}}` | `action` is `pause`, `continue` or `cancel` |
| `/control` | `{"payload": {"cmd": "lightControl_cmd", "args": {"status": "open"}}}` | `open` or `close` |
| `GET /getThum` | (no body, no credentials) | The current print's thumbnail, a 512×512 `image/bmp` (~770 KB) |

### `/detail` fields

From an Adventurer 5M on firmware 5.2.0. Units aren't documented anywhere. Where we state one it's from
the printer's own readings, or (marked *inferred*) the only reading that makes sense.

| Field | Example | Meaning | `parse_detail` key |
|---|---|---|---|
| `status` | `printing` | Machine state (upper-cased, see `monitor.PHASES`) | `status` |
| `rightTemp` / `rightTargetTemp` | `208.97` / `240` | Nozzle °C | `nozzle` / `nozzle_target` |
| `platTemp` / `platTargetTemp` | `85.86` / `85` | Bed °C | `bed` / `bed_target` |
| `chamberTemp` / `chamberTargetTemp` | `0` / `0` | Chamber °C. Always 0 on the 5M (no sensor), so 0 is dropped | `chamber` / `chamber_target` |
| `printProgress` | `0.42` | 0 to 1 | `progress` (percent) |
| `printLayer` / `targetPrintLayer` | `12` / `31` | Layers | `layer` / `layer_total` |
| `estimatedTime` / `printDuration` | `764` / `271` | Seconds left / elapsed | `remaining` / `elapsed` |
| `printFileName` | `Blade_PETG_12m44s.gcode.3mf` | Current file | `file` |
| `printFileThumbUrl` | `http://<ip>:8898/getThum` | Thumbnail URL; empty if the file has none | `thumbnail_url` |
| `currentPrintSpeed` | `180` | Toolhead speed, mm/s | `print_speed` |
| `printSpeedAdjust` | `100` | Speed override, % | `speed` |
| `coolingFanSpeed` / `chamberFanSpeed` | `100` / `0` | Part / chamber fan, % | `fan` / `chamber_fan` |
| `zAxisCompensation` | `-0.025` | Z offset, mm | `z_offset` |
| `rightFilamentType` | `PETG` | Filament type set on the printer | `filament` |
| `nozzleModel` | `0.4mm` | Nozzle size | `nozzle_size` |
| `estimatedRightLen` / `estimatedRightWeight` | `0` | This job's filament (from the file's metadata; 0 when absent). Length in mm (*inferred*), weight in g | `job_filament_mm` / `job_filament_g` |
| `remainingDiskSpace` | `5.04` | Free storage, GB | `disk_free_gb` |
| `cumulativePrintTime` / `cumulativeFilament` | `14917` / `2179.5` | Lifetime totals: minutes and metres (*inferred*: 249 h and 2.2 km is about 25 g/h; seconds and millimetres would be 0.5 m/h) | `lifetime_minutes` / `lifetime_filament_m` |
| `lightStatus` | `open` | Light on/off | `light` |
| `errorCode` | `""` | Error code, empty when fine | `error` |
| `name`, `firmwareVersion`, `macAddr`, `ipAddr`, `measure`, `location` | | Identity and build volume | `name`, `firmware`, `mac` |

Constant on the 5M and not used: `doorStatus`, `internalFanStatus`, `externalFanStatus`, `tvoc` (5M Pro sensors),
`leftTemp`/`leftFilamentType`/`estimatedLeft*` (single nozzle), `autoShutdown`/`autoShutdownTime`, `fillAmount`,
`camera`, `nozzleCnt`, `nozzleStyle`, `pid`, `flashRegisterCode`, `polarRegisterCode`.

## Camera, HTTP 8080

`GET /?action=stream` returns an MJPEG stream (`multipart/x-mixed-replace`). The printer handles few simultaneous
viewers, so the app opens one upstream connection and fans the frames out to every browser. It closes the stream a
few seconds after the last viewer leaves. The stream is only served while the printer's camera is active.

## UDP discovery

Send any datagram (one zero byte works) to multicast `225.0.0.9:19000` or broadcast port `48899`. Each printer
answers from its own address with 320 bytes (checked on firmware 5.2.0; `discovery.py` decodes it):

| Offset | Size | Content |
|---|---|---|
| 0 | 128 | Machine name, NUL padded (defaults to the serial number) |
| 132 | 2 | TCP control port, big endian (8899) |
| 142 | 2 | HTTP API port, big endian (8898) |
| 146 | 128 | Serial number, NUL padded |
| 280 | 16 | Firmware version, NUL padded |

The other bytes are constant on our printer and not decoded.
