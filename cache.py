"""Collects static hardware facts once at process startup and caches them in memory.

These facts (chip, core counts, RAM size, GPU cores, display configuration at
startup) don't change while this process runs, with one known exception: plugging or
unplugging an external display mid-session won't be reflected until restart. See
docs/failure_modes.md.
"""

from dataclasses import dataclass, field

import collectors


@dataclass
class StaticFacts:
    chip: str | None = None
    model_name: str | None = None
    model_identifier: str | None = None
    memory_gb: float | None = None
    macos_version: str | None = None
    macos_build: str | None = None
    performance_cores: int | None = None
    efficiency_cores: int | None = None
    total_cores: int | None = None
    gpu_cores: int | None = None
    displays: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def collect() -> StaticFacts:
    facts = StaticFacts()

    hw = collectors.run_system_profiler("SPHardwareDataType")
    if hw.ok:
        parsed = collectors.parse_hardware_json(hw.stdout)
        facts.chip = parsed.get("chip")
        facts.model_name = parsed.get("model_name")
        facts.model_identifier = parsed.get("model_identifier")
        facts.memory_gb = parsed.get("memory_gb")
    else:
        facts.errors.append(f"hardware info unavailable: {hw.error}")

    sw = collectors.run_sw_vers()
    if sw.ok:
        parsed = collectors.parse_sw_vers(sw.stdout)
        facts.macos_version = parsed.get("macos_version")
        facts.macos_build = parsed.get("macos_build")
    else:
        facts.errors.append(f"macOS version unavailable: {sw.error}")

    cores = collectors.run_core_counts()
    if cores.ok:
        parsed = collectors.parse_core_counts(cores.stdout)
        facts.performance_cores = parsed.get("performance_cores")
        facts.efficiency_cores = parsed.get("efficiency_cores")
        facts.total_cores = parsed.get("total_cores")
    else:
        facts.errors.append(f"core counts unavailable: {cores.error}")

    displays = collectors.run_system_profiler("SPDisplaysDataType")
    if displays.ok:
        parsed = collectors.parse_displays_json(displays.stdout)
        facts.gpu_cores = parsed.get("gpu_cores")
        facts.displays = parsed.get("displays", [])
    else:
        facts.errors.append(f"display/GPU info unavailable: {displays.error}")

    return facts


_facts: StaticFacts | None = None


def get() -> StaticFacts:
    """Collects on first call, returns the cached result after that."""
    global _facts
    if _facts is None:
        _facts = collect()
    return _facts
