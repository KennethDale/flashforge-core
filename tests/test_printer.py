import httpx
import pytest

from flashforge_core import printer as p
from flashforge_core.simulator import CHECK_CODE, SERIAL, SimPrinter

REAL_M105 = "CMD M105 Received.\r\nT0:32.0/0.0 T1:0.0/0.0 B:34.0/0.0\r\nok\r\n"
REAL_M119 = (
    "CMD M119 Received.\r\nEndstop: X-max: 110 Y-max: 110 Z-min: 0\r\nMachineStatus: READY\r\n"
    "MoveMode: READY\r\nStatus: S:1 L:0 J:0 F:0\r\nLED: 1\r\nCurrentFile: \r\nok\r\n"
)


def test_parse_real_replies():
    assert p.parse_temps(REAL_M105) == {"nozzle": 32.0, "nozzle_target": 0.0, "bed": 34.0, "bed_target": 0.0}
    assert p.parse_status(REAL_M119) == {"status": "READY", "file": "", "light": True}
    assert p.parse_progress("CMD M27 Received.\r\nSD printing byte 42/100\r\nLayer: 10/200\r\nok\r\n") == {
        "progress": 42.0,
        "layer": 10,
        "layer_total": 200,
    }
    info = p.parse_info("Machine Type: Flashforge Adventurer 5M\r\nFirmware: v5.2.0\r\nSN: SN1\r\nMac Address:aa ")
    assert info["model"].endswith("5M") and info["firmware"] == "v5.2.0" and info["serial"] == "SN1"


def test_parse_detail_drops_bad_values():
    out = p.parse_detail(
        {
            "status": "building_from_sd",
            "rightTemp": 200.5,
            "platTemp": True,
            "printProgress": 5,
            "printFileName": "/data/a/b.gcode",
            "lightStatus": "open",
            "estimatedTime": "x",
        }
    )
    assert out == {"status": "BUILDING_FROM_SD", "nozzle": 200.5, "file": "b.gcode", "light": True}


def test_parse_detail_real_adventurer_5m():
    """Fields from a real Adventurer 5M (firmware 5.2.0), which has no chamber sensor."""
    out = p.parse_detail(
        {
            "status": "printing",
            "chamberTemp": 0,
            "chamberTargetTemp": 0,
            "currentPrintSpeed": 180,
            "zAxisCompensation": -0.02500000037252903,
            "remainingDiskSpace": 5.040126800537109,
            "cumulativePrintTime": 14917,
            "cumulativeFilament": 2179.5458984375,
            "estimatedRightLen": 0.0,
            "estimatedRightWeight": 12.5,
            "rightFilamentType": "PETG",
            "nozzleModel": "0.4mm",
            "printFileThumbUrl": "http://10.16.2.110:8898/getThum",
        }
    )
    assert "chamber" not in out and "job_filament_mm" not in out
    assert out["print_speed"] == 180 and out["z_offset"] == -0.02500000037252903
    assert out["lifetime_minutes"] == 14917 and out["lifetime_filament_m"] == 2179.5458984375
    assert out["disk_free_gb"] == 5.040126800537109 and out["job_filament_g"] == 12.5
    assert out["filament"] == "PETG" and out["nozzle_size"] == "0.4mm"
    assert out["thumbnail_url"] == "http://10.16.2.110:8898/getThum"


def test_parse_detail_keeps_a_real_chamber():
    assert p.parse_detail({"chamberTemp": 31.5, "chamberTargetTemp": 0}) == {"chamber": 31.5}
    assert p.parse_detail({"chamberTemp": 31.5, "chamberTargetTemp": 40}) == {"chamber": 31.5, "chamber_target": 40}


async def test_tcp_read(sim: SimPrinter):
    sim.start_print("cube.gcode")
    client = p.Printer("127.0.0.1", tcp_port=sim.tcp_port)
    data = await client.read_tcp()
    assert data["status"] == "BUILDING_FROM_SD" and data["file"] == "cube.gcode"
    assert data["model"] == "Flashforge Adventurer 5M"
    assert data["bed_target"] == 60.0


async def test_http_detail_and_control(sim: SimPrinter):
    sim.start_print()
    client = p.Printer("127.0.0.1", SERIAL, CHECK_CODE, api_port=sim.api_port)
    try:
        assert (await client.read_detail())["file"] == "benchy.gcode"
        await client.job("pause")
        assert sim.status == "PAUSED"
        await client.job("continue")
        await client.set_light(False)
        assert sim.status == "BUILDING_FROM_SD" and sim.light is False
    finally:
        await client.aclose()


async def test_wrong_check_code_is_rejected(sim: SimPrinter):
    client = p.Printer("127.0.0.1", SERIAL, "nope", api_port=sim.api_port)
    try:
        with pytest.raises(p.PrinterRejected):
            await client.read_detail()
    finally:
        await client.aclose()


async def test_unreachable_printer():
    client = p.Printer("127.0.0.1", tcp_port=1)
    with pytest.raises(p.PrinterError):
        await client.read_tcp()


async def test_control_needs_credentials():
    with pytest.raises(p.PrinterRejected):
        await p.Printer("127.0.0.1").job("pause")


async def test_simulator_serves_a_thumbnail(sim: SimPrinter):
    sim.start_print()
    client = p.Printer("127.0.0.1", SERIAL, CHECK_CODE, api_port=sim.api_port)
    try:
        url = (await client.read_detail())["thumbnail_url"]
    finally:
        await client.aclose()
    async with httpx.AsyncClient() as http:
        response = await http.get(url)
    assert response.headers["content-type"] == "image/bmp" and response.content[:2] == b"BM"
