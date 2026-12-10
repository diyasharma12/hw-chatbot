"""Runs every macOS command this project uses, once, and saves scrubbed output to
tests/fixtures/ so parser tests can run on any machine without a live Mac or sudo.

Fixtures are committed to git (see .gitignore), so sensitive key names are scrubbed
recursively regardless of nesting depth -- this is a stricter/simpler pass than the
live redaction logic in collectors.py, since these files live in git history forever.
Run again any time a parser needs re-grounding against real output:

    python scripts/record_fixtures.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collectors import (  # noqa: E402
    run_core_counts,
    run_memory_pressure,
    run_pmset_therm,
    run_system_profiler,
    run_sw_vers,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

SENSITIVE_KEYS = {
    "serial_number",
    "platform_UUID",
    "provisioning_UDID",
    "volume_uuid",
    "sppower_battery_serial_number",
    "_spdisplays_display-serial-number",
    "spairport_wireless_mac_address",
    "controller_address",
    "device_address",
    "USBDeviceKeySerialNumber",
    "device_serial",
    "spcamera_unique-id",
    "domain_uuid_key",
    "switch_uid_key",
}


def scrub(value):
    if isinstance(value, dict):
        return {
            key: ("<REDACTED-FOR-FIXTURE>" if key in SENSITIVE_KEYS else scrub(val))
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value


def save_json(name: str, raw: str) -> None:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print(f"  WARNING: {name} did not parse as JSON, saving raw text instead")
        (FIXTURES_DIR / f"{name}.json").write_text(raw)
        return
    scrubbed = scrub(payload)
    (FIXTURES_DIR / f"{name}.json").write_text(json.dumps(scrubbed, indent=2))


def save_text(name: str, raw: str) -> None:
    (FIXTURES_DIR / f"{name}.txt").write_text(raw)


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)

    json_commands = {
        "sphardware": lambda: run_system_profiler("SPHardwareDataType"),
        "spstorage": lambda: run_system_profiler("SPStorageDataType"),
        "sppower": lambda: run_system_profiler("SPPowerDataType"),
        "spdisplays": lambda: run_system_profiler("SPDisplaysDataType"),
        "spairport": lambda: run_system_profiler("SPAirPortDataType"),
        "spbluetooth": lambda: run_system_profiler("SPBluetoothDataType"),
        # get_system_info fallback tool sections -- spusbhost was captured with a
        # real phone connected over USB-C, so this fixture has a real device entry,
        # not just the empty built-in bus controllers (see NOTES.md).
        "spusbhost": lambda: run_system_profiler("SPUSBHostDataType"),
        "spthunderbolt": lambda: run_system_profiler("SPThunderboltDataType"),
        "spaudio": lambda: run_system_profiler("SPAudioDataType"),
        "spcamera": lambda: run_system_profiler("SPCameraDataType"),
        "spmemory": lambda: run_system_profiler("SPMemoryDataType"),
        "spnvme": lambda: run_system_profiler("SPNVMeDataType"),
    }
    text_commands = {
        "sw_vers": run_sw_vers,
        "core_counts": run_core_counts,
        "memory_pressure": run_memory_pressure,
        "pmset_therm": run_pmset_therm,
    }

    for name, runner in json_commands.items():
        print(f"recording {name} ...")
        result = runner()
        if not result.ok:
            print(f"  FAILED: {result.error}")
            continue
        save_json(name, result.stdout)

    for name, runner in text_commands.items():
        print(f"recording {name} ...")
        result = runner()
        if not result.ok:
            print(f"  FAILED: {result.error}")
            continue
        save_text(name, result.stdout)

    print(f"done, fixtures written to {FIXTURES_DIR}")


if __name__ == "__main__":
    main()
