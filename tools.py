"""The fixed allowlist of tool functions exposed to Gemini, and their declarations.

Every function here never raises, and returns a dict with "available" (bool), data
fields, "source", and "as_of" (ISO timestamp) -- see docs/decisions.md for why that
shape. Static facts come from cache.get(); everything else is fetched fresh on every
call. All functions are no-argument except get_system_info(section), the one
fallback tool with a parameter -- its section is validated against an allowlisted
enum before anything runs.
"""

import datetime as dt

import psutil
from google.genai import types

import cache
import collectors
from config import CPU_PERCENT_INTERVAL


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _available(data: dict, source: str) -> dict:
    return {"available": True, **data, "source": source, "as_of": _now_iso()}


def _unavailable(reason: str, source: str) -> dict:
    return {"available": False, "reason": reason, "source": source, "as_of": _now_iso()}


def get_overview() -> dict:
    facts = cache.get()
    data = {
        "chip": facts.chip,
        "model_name": facts.model_name,
        "model_identifier": facts.model_identifier,
        "memory_gb": facts.memory_gb,
        "total_cores": facts.total_cores,
        "macos_version": facts.macos_version,
    }
    result = _available(data, source="system_profiler SPHardwareDataType, sw_vers, sysctl (collected at startup)")
    if facts.errors:
        result["warnings"] = facts.errors
    return result


def get_cpu_memory() -> dict:
    facts = cache.get()
    cpu_percent = psutil.cpu_percent(interval=CPU_PERCENT_INTERVAL)
    vm = psutil.virtual_memory()
    data = {
        "performance_cores": facts.performance_cores,
        "efficiency_cores": facts.efficiency_cores,
        "cpu_load_percent": cpu_percent,
        "memory_total_gb": round(vm.total / 1024**3, 1),
        "memory_used_gb": round(vm.used / 1024**3, 1),
        "memory_available_gb": round(vm.available / 1024**3, 1),
        "memory_used_percent": vm.percent,
    }
    pressure = collectors.run_memory_pressure()
    data["memory_free_percent_pressure"] = (
        collectors.parse_memory_pressure(pressure.stdout)["free_percent"] if pressure.ok else None
    )
    return _available(data, source="sysctl (cached at startup), psutil, memory_pressure")


def get_storage() -> dict:
    # psutil.disk_usage('/').used is specific to the near-empty sealed system
    # snapshot mounted at '/' on modern macOS, not the actual data volume -- it
    # would wildly understate real usage. total/free are shared across the APFS
    # container (reliable), so used_percent is derived from those instead. See
    # NOTES.md for the df(1) comparison that caught this.
    usage = psutil.disk_usage("/")
    used_bytes = usage.total - usage.free
    data = {
        "capacity_gb": round(usage.total / 1000**3, 1),
        "free_gb": round(usage.free / 1000**3, 1),
        "used_percent": round(used_bytes / usage.total * 100, 1),
    }
    enrichment = collectors.run_system_profiler("SPStorageDataType")
    if enrichment.ok:
        data.update(collectors.parse_storage_json(enrichment.stdout))
    return _available(data, source="psutil.disk_usage('/'), system_profiler SPStorageDataType")


def get_battery() -> dict:
    battery = psutil.sensors_battery()
    if battery is None:
        return _unavailable(
            "no battery sensor found -- this is expected on a Mac desktop, or in an "
            "environment where psutil can't reach the battery driver",
            source="psutil.sensors_battery",
        )
    time_known = battery.secsleft not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN)
    data = {
        "percent": battery.percent,
        "plugged_in": battery.power_plugged,
        "time_remaining_minutes": round(battery.secsleft / 60) if time_known else None,
    }
    enrichment = collectors.run_system_profiler("SPPowerDataType")
    if enrichment.ok:
        parsed = collectors.parse_power_json(enrichment.stdout)
        if not parsed.get("no_battery"):
            data["cycle_count"] = parsed.get("cycle_count")
            data["health"] = parsed.get("health")
            data["max_capacity"] = parsed.get("max_capacity")
    return _available(data, source="psutil.sensors_battery, system_profiler SPPowerDataType")


def get_display_gpu() -> dict:
    facts = cache.get()
    data = {"gpu_cores": facts.gpu_cores, "displays": facts.displays}
    return _available(data, source="system_profiler SPDisplaysDataType (collected at startup)")


def get_network() -> dict:
    wifi = collectors.run_system_profiler("SPAirPortDataType")
    bt = collectors.run_system_profiler("SPBluetoothDataType")
    if not wifi.ok and not bt.ok:
        return _unavailable(f"wifi: {wifi.error}; bluetooth: {bt.error}", source="system_profiler")

    data = {}
    sources = []
    if wifi.ok:
        data["wifi"] = collectors.parse_airport_json(wifi.stdout)
        sources.append("SPAirPortDataType")
    else:
        data["wifi"] = {"error": wifi.error}
    if bt.ok:
        data["bluetooth"] = collectors.parse_bluetooth_json(bt.stdout)
        sources.append("SPBluetoothDataType")
    else:
        data["bluetooth"] = {"error": bt.error}
    return _available(data, source="system_profiler " + " + ".join(sources))


def get_system_info(section: str = "") -> dict:
    """Fallback for hardware categories the other 6 tools don't cover: USB,
    Thunderbolt, audio, camera, memory modules, NVMe. The section is validated
    against collectors.SYSTEM_INFO_SECTIONS *before* anything runs -- an unknown
    section never reaches subprocess at all. Redaction is by key-name pattern, not a
    hand-picked allowlist, since device schemas vary by vendor -- see
    collectors.parse_system_info."""
    data_type = collectors.SYSTEM_INFO_SECTIONS.get(section)
    if data_type is None:
        allowed = ", ".join(collectors.SYSTEM_INFO_SECTIONS)
        return _unavailable(f"'{section}' is not an allowed section. Allowed: {allowed}", source="get_system_info")

    result = collectors.run_system_profiler(data_type)
    if not result.ok:
        return _unavailable(result.error, source=f"system_profiler {data_type}")
    data = collectors.parse_system_info(result.stdout, section)
    return _available(data, source=f"system_profiler {data_type}")


def get_thermal() -> dict:
    result = collectors.run_pmset_therm()
    if not result.ok:
        return _unavailable(result.error, source="pmset -g therm")
    data = collectors.parse_pmset_therm(result.stdout)
    data["note"] = (
        "Apple Silicon doesn't expose die temperature without sudo, so this is a "
        "warning-level flag, not a degree reading. M-series MacBook Airs are fanless, "
        "so there is no fan speed to report."
    )
    return _available(data, source="pmset -g therm")


FUNCTIONS = {
    "get_overview": get_overview,
    "get_cpu_memory": get_cpu_memory,
    "get_storage": get_storage,
    "get_battery": get_battery,
    "get_display_gpu": get_display_gpu,
    "get_network": get_network,
    "get_thermal": get_thermal,
    "get_system_info": get_system_info,
}

_DESCRIPTIONS = {
    "get_overview": "Model name/identifier, chip, total CPU cores, RAM size, and macOS version for this Mac.",
    "get_cpu_memory": "Live CPU load percent and performance/efficiency core counts; live memory total/used/available and memory pressure.",
    "get_storage": "Startup disk capacity, free space, and used percent.",
    "get_battery": "Battery percent, charging state, time remaining, cycle count, and health. Reports unavailable on a Mac with no battery.",
    "get_display_gpu": "GPU core count and connected displays (built-in and external) with resolutions, as of process startup.",
    "get_network": "Wi-Fi connection status, channel, signal/noise, PHY mode, and connected Bluetooth devices. Wi-Fi SSID is withheld by macOS without Location Services permission.",
    "get_thermal": "Thermal warning state from pmset. Does not report a temperature in degrees -- that requires sudo on Apple Silicon.",
    "get_system_info": (
        "Fallback for hardware categories none of the other tools cover: connected USB "
        "devices, Thunderbolt ports, audio input/output devices, the camera, memory "
        "module info, or the NVMe/SSD controller. Only use this when no other tool "
        "fits the question -- e.g. not for general storage capacity (use get_storage) "
        "or displays/GPU (use get_display_gpu)."
    ),
}

# Every tool is no-argument except get_system_info, which needs the section schema
# below instead of the empty {"type": "object", "properties": {}} the rest share.
_PARAMETER_SCHEMAS = {
    "get_system_info": {
        "type": "object",
        "properties": {
            "section": {
                "type": "string",
                "enum": list(collectors.SYSTEM_INFO_SECTIONS.keys()),
                "description": "Which hardware category to fetch.",
            }
        },
        "required": ["section"],
    },
}

GEMINI_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name=name,
            description=_DESCRIPTIONS[name],
            parameters_json_schema=_PARAMETER_SCHEMAS.get(name, {"type": "object", "properties": {}}),
        )
        for name in FUNCTIONS
    ]
)
