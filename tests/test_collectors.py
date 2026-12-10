"""Parser tests run against real (scrubbed) command output recorded by
scripts/record_fixtures.py -- no subprocess calls, no live Mac needed."""

import json
from pathlib import Path

import collectors

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_text(name: str) -> str:
    for ext in (".json", ".txt"):
        path = FIXTURES / f"{name}{ext}"
        if path.exists():
            return path.read_text()
    raise FileNotFoundError(name)


def test_parse_hardware_json():
    result = collectors.parse_hardware_json(fixture_text("sphardware"))
    assert result["chip"] == "Apple M5"
    assert result["model_name"] == "MacBook Air"
    assert result["model_identifier"] == "Mac17,3"
    assert result["memory_gb"] == 16.0
    # redacted fields must never appear
    assert "serial_number" not in result
    assert "platform_UUID" not in result


def test_parse_hardware_json_missing_fields():
    assert collectors.parse_hardware_json('{"SPHardwareDataType": []}') == {}
    assert collectors.parse_hardware_json("not json") == {}


def test_parse_core_counts():
    result = collectors.parse_core_counts(fixture_text("core_counts"))
    assert result == {"performance_cores": 4, "efficiency_cores": 6, "total_cores": 10}


def test_parse_sw_vers():
    result = collectors.parse_sw_vers(fixture_text("sw_vers"))
    assert result["macos_version"] == "26.7.1"
    assert result["macos_build"]


def test_parse_memory_pressure():
    result = collectors.parse_memory_pressure(fixture_text("memory_pressure"))
    assert isinstance(result["free_percent"], int)
    assert 0 <= result["free_percent"] <= 100


def test_parse_memory_pressure_unparseable():
    assert collectors.parse_memory_pressure("garbage output") == {"free_percent": None}


def test_parse_pmset_therm_nominal():
    result = collectors.parse_pmset_therm(fixture_text("pmset_therm"))
    assert result["nominal"] is True
    assert result["detail"] is None


def test_parse_pmset_therm_with_content():
    raw = "CPU_Scheduler_Limit  =  100\nCPU_Available_CPUs  =  10"
    result = collectors.parse_pmset_therm(raw)
    assert result["nominal"] is False
    assert "CPU_Scheduler_Limit" in result["detail"]


def test_parse_storage_json():
    result = collectors.parse_storage_json(fixture_text("spstorage"))
    assert result["medium_type"] == "ssd"
    assert result["smart_status"] == "Verified"


def test_parse_power_json():
    result = collectors.parse_power_json(fixture_text("sppower"))
    assert result["health"] == "Good"
    assert isinstance(result["cycle_count"], int)
    assert "no_battery" not in result


def test_parse_power_json_no_battery():
    assert collectors.parse_power_json('{"SPPowerDataType": []}') == {"no_battery": True}


def test_parse_displays_json():
    result = collectors.parse_displays_json(fixture_text("spdisplays"))
    assert result["gpu_cores"] == 8
    assert len(result["displays"]) == 1
    display = result["displays"][0]
    assert display["is_builtin"] is True
    assert display["is_main"] is True
    assert "@" in display["resolution"]


def test_parse_airport_json_ssid_redacted_by_macos():
    result = collectors.parse_airport_json(fixture_text("spairport"))
    assert result["connected"] is True
    assert result["ssid_redacted"] is True
    assert result["ssid"] is None
    assert result["channel"]
    assert result["phy_mode"]


def test_parse_airport_json_disconnected():
    payload = '{"SPAirPortDataType": [{"spairport_airport_interfaces": [{"_name": "en0", "spairport_status_information": "spairport_status_disconnected"}]}]}'
    assert collectors.parse_airport_json(payload) == {"connected": False}


def test_parse_bluetooth_json():
    result = collectors.parse_bluetooth_json(fixture_text("spbluetooth"))
    assert "connected_devices" in result
    assert isinstance(result["connected_devices"], list)


def test_parse_system_info_usb_redacts_serial_but_keeps_device_name():
    # Structural checks, not string-search -- avoids ever needing to hardcode the
    # real serial number (that was captured in this fixture) anywhere in this file.
    result = collectors.parse_system_info(fixture_text("spusbhost"), "usb")
    assert result["section"] == "usb"
    device = result["items"][0]["_items"][0]
    assert device["_name"] == "Pixel 7a"
    assert device["USBDeviceKeyVendorName"] == "Google"
    # The fixture is already scrubbed to "<REDACTED-FOR-FIXTURE>" by record_fixtures.py;
    # parse_system_info's own live key-name redaction runs on top of that and replaces
    # it again with "<REDACTED>" -- both layers firing is correct, not a bug.
    assert device["USBDeviceKeySerialNumber"] == "<REDACTED>"


def test_parse_system_info_camera_redacts_unique_id():
    result = collectors.parse_system_info(fixture_text("spcamera"), "camera")
    serialized = json.dumps(result["items"])
    assert "MacBook Air Camera" in serialized
    assert "<REDACTED>" in serialized


def test_parse_system_info_audio_needs_no_redaction():
    result = collectors.parse_system_info(fixture_text("spaudio"), "audio")
    serialized = json.dumps(result["items"])
    assert "MacBook Air Microphone" in serialized
    assert "REDACTED" not in serialized  # confirmed clean -- no identifier-shaped keys in this section


def test_parse_system_info_memory_modules():
    result = collectors.parse_system_info(fixture_text("spmemory"), "memory_modules")
    serialized = json.dumps(result["items"])
    assert "LPDDR5" in serialized


def test_parse_system_info_unknown_section_returns_empty():
    result = collectors.parse_system_info(fixture_text("spusbhost"), "not_a_real_section")
    assert result["items"] == []


def test_parse_system_info_truncates_oversized_output():
    huge_items = [{"_name": f"device-{i}", "padding": "x" * 200} for i in range(100)]
    raw = json.dumps({"SPUSBHostDataType": huge_items})
    result = collectors.parse_system_info(raw, "usb")
    assert result["truncated"] is True
    assert len(result["items"]) < len(huge_items)
    assert len(json.dumps(result["items"])) <= collectors.MAX_SYSTEM_INFO_BYTES
