"""Subprocess runners (impure) and parse functions (pure) for each macOS command.

Each macOS command gets a run_* function (calls subprocess, never raises) and a
parse_* function (pure, takes raw text, returns a dict). The split exists so parse_*
functions can be tested against recorded fixtures without touching a real subprocess
-- see scripts/record_fixtures.py and tests/.

Known hardware/device identifiers (serial number, platform UUID, provisioning UDID,
Wi-Fi/Bluetooth MAC addresses, battery serial) are never extracted into the returned
dicts -- see docs/decisions.md for the redaction list and why MAC addresses were added
to it beyond what was originally specified.
"""

import json
import re
import subprocess
from dataclasses import dataclass

from config import DEFAULT_TIMEOUT, SYSTEM_PROFILER_TIMEOUT


@dataclass
class CommandResult:
    ok: bool
    stdout: str
    error: str | None = None


def run(args: list[str], timeout: int = DEFAULT_TIMEOUT) -> CommandResult:
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return CommandResult(ok=False, stdout="", error=f"command not found: {args[0]}")
    except subprocess.TimeoutExpired:
        return CommandResult(ok=False, stdout="", error=f"timed out after {timeout}s: {' '.join(args)}")
    if proc.returncode != 0:
        return CommandResult(ok=False, stdout="", error=proc.stderr.strip() or f"exit code {proc.returncode}")
    return CommandResult(ok=True, stdout=proc.stdout)


def run_system_profiler(data_type: str) -> CommandResult:
    return run(["system_profiler", data_type, "-json"], timeout=SYSTEM_PROFILER_TIMEOUT)


def run_sw_vers() -> CommandResult:
    return run(["sw_vers"])


def run_core_counts() -> CommandResult:
    return run(["sysctl", "hw.perflevel0.physicalcpu", "hw.perflevel1.physicalcpu", "hw.ncpu"])


def run_memory_pressure() -> CommandResult:
    return run(["memory_pressure"])


def run_pmset_therm() -> CommandResult:
    return run(["pmset", "-g", "therm"])


# Fallback tool sections, verified by actually running each one on a real Mac (see
# NOTES.md) -- not guessed. "SPUSBDataType" does NOT exist on current macOS (checked
# against `system_profiler -listDataTypes`); it silently returns an empty array
# instead of erroring, so the real name (SPUSBHostDataType) matters.
SYSTEM_INFO_SECTIONS = {
    "usb": "SPUSBHostDataType",
    "thunderbolt": "SPThunderboltDataType",
    "audio": "SPAudioDataType",
    "camera": "SPCameraDataType",
    "memory_modules": "SPMemoryDataType",
    "nvme": "SPNVMeDataType",
}

MAX_SYSTEM_INFO_BYTES = 4096


# ---- pure parsers ----


def _redact_identifier_keys(value):
    """Unlike the other parsers (which hand-pick known-safe fields), this section's
    schemas vary per device/vendor and can't be enumerated in advance -- verified for
    6 sections (see NOTES.md), but a 7th device could have a key never seen here. So
    this redacts by key-name pattern instead of an exact allowlist: any key whose name
    contains "serial", "uuid", or "unique" (case-insensitive) is dropped. Confirmed
    against real output to catch USBDeviceKeySerialNumber, device_serial,
    spcamera_unique-id, domain_uuid_key, and switch_uid_key."""
    if isinstance(value, dict):
        return {
            key: ("<REDACTED>" if any(s in key.lower() for s in ("serial", "uuid", "unique")) else _redact_identifier_keys(val))
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [_redact_identifier_keys(item) for item in value]
    return value


def parse_system_info(raw: str, section: str) -> dict:
    """Generic parser for the fallback sections in SYSTEM_INFO_SECTIONS. Redacts by
    key-name pattern (see _redact_identifier_keys) and caps output at roughly
    MAX_SYSTEM_INFO_BYTES by dropping trailing top-level entries -- these sections are
    small lists of devices/items in practice, so trimming the list is enough; a single
    oversized entry is not handled specially since none was observed."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {"section": section, "items": [], "truncated": False}

    data_type = SYSTEM_INFO_SECTIONS.get(section)
    items = _redact_identifier_keys(payload.get(data_type) or [])

    truncated = False
    while isinstance(items, list) and len(items) > 1 and len(json.dumps(items)) > MAX_SYSTEM_INFO_BYTES:
        items = items[:-1]
        truncated = True

    return {"section": section, "items": items, "truncated": truncated}


def _parse_sysctl_lines(raw: str) -> dict[str, int]:
    """'key: value' per line, as sysctl prints with multiple keys."""
    values = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if value.isdigit():
            values[key] = int(value)
    return values


def parse_core_counts(raw: str) -> dict:
    values = _parse_sysctl_lines(raw)
    return {
        "performance_cores": values.get("hw.perflevel0.physicalcpu"),
        "efficiency_cores": values.get("hw.perflevel1.physicalcpu"),
        "total_cores": values.get("hw.ncpu"),
    }


def parse_sw_vers(raw: str) -> dict:
    values = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        values[key.strip()] = value.strip()
    return {
        "macos_version": values.get("ProductVersion"),
        "macos_build": values.get("BuildVersion"),
    }


def parse_memory_pressure(raw: str) -> dict:
    match = re.search(r"System-wide memory free percentage:\s*(\d+)%", raw)
    if not match:
        return {"free_percent": None}
    return {"free_percent": int(match.group(1))}


def parse_pmset_therm(raw: str) -> dict:
    """On every Mac observed during development, pmset only ever printed the three
    "No ... has been recorded" lines (expected default state, not a failure -- see
    NOTES.md). The exact field names for an actual recorded warning were never
    observed, so rather than guess a format, this reports whether anything was
    recorded and passes along the raw line for that case verbatim."""
    recorded_lines = [
        line.strip()
        for line in raw.splitlines()
        if line.strip() and "has been recorded" not in line.lower()
    ]
    return {
        "nominal": len(recorded_lines) == 0,
        "detail": None if not recorded_lines else " / ".join(recorded_lines),
    }


def _gb_from_label(label: str | None) -> float | None:
    """Parses macOS's '16 GB' style label into a float, e.g. for physical_memory."""
    if not label:
        return None
    match = re.search(r"([\d.]+)\s*GB", label)
    return float(match.group(1)) if match else None


def parse_hardware_json(raw: str) -> dict:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    items = payload.get("SPHardwareDataType") or []
    if not items:
        return {}
    item = items[0]
    return {
        "chip": item.get("chip_type"),
        "model_name": item.get("machine_name"),
        "model_identifier": item.get("machine_model"),
        "memory_gb": _gb_from_label(item.get("physical_memory")),
    }


def parse_storage_json(raw: str) -> dict:
    """Enrichment only (device name/medium) -- psutil.disk_usage('/') is the source of
    truth for capacity/free space; see NOTES.md for why (mount-point ambiguity)."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    for item in payload.get("SPStorageDataType") or []:
        if item.get("mount_point") == "/":
            drive = item.get("physical_drive") or {}
            return {
                "device_name": drive.get("device_name"),
                "medium_type": drive.get("medium_type"),
                "smart_status": drive.get("smart_status"),
            }
    return {}


def parse_power_json(raw: str) -> dict:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    for item in payload.get("SPPowerDataType") or []:
        if item.get("_name") == "spbattery_information":
            health = item.get("sppower_battery_health_info") or {}
            return {
                "cycle_count": health.get("sppower_battery_cycle_count"),
                "health": health.get("sppower_battery_health"),
                "max_capacity": health.get("sppower_battery_health_maximum_capacity"),
            }
    return {"no_battery": True}


def parse_displays_json(raw: str) -> dict:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    gpu_cores = None
    displays = []
    for gpu in payload.get("SPDisplaysDataType") or []:
        cores = gpu.get("sppci_cores")
        if cores is not None and cores.isdigit():
            gpu_cores = int(cores)
        for display in gpu.get("spdisplays_ndrvs") or []:
            displays.append(
                {
                    "name": display.get("_name"),
                    "resolution": display.get("_spdisplays_resolution"),
                    "is_builtin": display.get("spdisplays_connection_type") == "spdisplays_internal",
                    "is_main": display.get("spdisplays_main") == "spdisplays_yes",
                }
            )
    return {"gpu_cores": gpu_cores, "displays": displays}


def parse_airport_json(raw: str) -> dict:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    for entry in payload.get("SPAirPortDataType") or []:
        for interface in entry.get("spairport_airport_interfaces") or []:
            if interface.get("_name") != "en0":
                continue
            current = interface.get("spairport_current_network_information") or {}
            status = interface.get("spairport_status_information")
            if status != "spairport_status_connected" or not current:
                return {"connected": False}
            ssid = current.get("_name")
            return {
                "connected": True,
                "ssid_redacted": ssid == "<redacted>",
                "ssid": None if ssid == "<redacted>" else ssid,
                "channel": current.get("spairport_network_channel"),
                "phy_mode": current.get("spairport_network_phymode"),
                "signal_noise": current.get("spairport_signal_noise"),
                "tx_rate_mbps": current.get("spairport_network_rate"),
            }
    return {"connected": False}


def parse_bluetooth_json(raw: str) -> dict:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    items = payload.get("SPBluetoothDataType") or []
    if not items:
        return {"connected_devices": []}
    root = items[0]
    connected = []
    for device in root.get("device_connected") or []:
        connected.extend(device.keys())
    return {"connected_devices": connected}
