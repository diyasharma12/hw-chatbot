# Research notes

Machine used for all research below: Apple M5 MacBook Air, macOS 26.7.1, 16 GB RAM,
10 cores (4 performance + 6 efficiency), 1 built-in display, no external display tested.

## system_profiler SPHardwareDataType -json

Real keys (Apple Silicon, macOS 26.7.1):

```
chip_type           "Apple M5"            -- NOT "chip"
machine_model        "Mac17,3"
machine_name         "MacBook Air"
model_number          "MDH74HN/A"
number_processors     "proc 10:4:6:0"       -- "proc <total>:<perf>:<efficiency>:<?>"
physical_memory        "16 GB"               -- STRING, not bytes. Parse the leading int.
platform_UUID, provisioning_UDID, serial_number  -- all redact, all are stable
                                                     hardware/device identifiers
```

No `model_identifier` or `cpu_type` key on Apple Silicon (those existed on Intel Macs).
`number_processors` total matches `sysctl hw.ncpu`; perf/efficiency split better read
from `sysctl hw.perflevel0.physicalcpu` / `hw.perflevel1.physicalcpu` directly rather
than parsed out of the "proc 10:4:6:0" string (more robust, avoids string-format
assumptions).

## sysctl

```
hw.perflevel0.physicalcpu   4   (performance cores)
hw.perflevel1.physicalcpu   6   (efficiency cores)
hw.ncpu / hw.physicalcpu / hw.logicalcpu   all 10 (no hyperthreading on Apple Silicon)
machdep.cpu.brand_string    "Apple M5"   (sanity cross-check against chip_type)
```

## psutil

```
psutil.sensors_battery()  -> sbattery(percent=66, secsleft=40140, power_plugged=False)
psutil.cpu_percent(interval=0.5)  -> float, blocks for `interval` seconds
psutil.virtual_memory()  -> total/available/used/free/percent/active/inactive/wired (bytes)
psutil.disk_usage('/')   -> decided approach for storage; avoids the SPStorageDataType
                             mount-point ambiguity below
```

`cpu_percent` needs a nonzero `interval` to return a meaningful (non-zero-on-first-call)
reading; use `interval=0.3`-`0.5`, which the user will feel as a short pause.

## memory_pressure / vm_stat

`memory_pressure` (no args) runs fine under `subprocess.run(..., timeout=5)` -- takes
~1-2s, not interactive, no hang risk. Last line of output is the one we want:

```
System-wide memory free percentage: 56%
```

Parse that one line with a regex; ignore the rest of the (very verbose) page-table dump.
`vm_stat` gives raw page counts with no "pressure" summary line -- `memory_pressure` is
strictly better for this purpose despite being slightly less commonly known.

## system_profiler SPStorageDataType -json

Returns 3 entries for a stock single-volume Mac: the APFS "Macintosh HD" system volume
(read-only snapshot, mount point `/System/Volumes/Update/mnt1`), the writable "Data"
volume (mount point `/System/Volumes/Data`), and a second "Macintosh HD" entry that is
the live root (mount point `/`, read-only). All three report identical
`size_in_bytes`/`free_space_in_bytes` because they share one APFS container.

This confirms the original decision to use `psutil.disk_usage('/')` as the primary
source for capacity/free space, and treat `system_profiler` only as an optional
enrichment (device name / SSD model), not the primary source of truth for free space.

**Caught during tool smoke-testing, not in the plan originally:** `psutil.disk_usage
('/').used` is badly misleading on modern macOS. `/` is the sealed, mostly-empty
system snapshot; the real data volume is mounted at `/System/Volumes/Data`. Confirmed
with `df -h`:

```
/dev/disk3s1s1   460Gi    15Gi   236Gi     7%   /
/dev/disk3s5     460Gi   187Gi   236Gi    45%   /System/Volumes/Data
```

Both share one APFS container, so `total`/`free` are identical and trustworthy either
way -- only `.used` is volume-specific and wrong for `/`. Fix: compute
`used_percent` from `total - free`, never from `.used` directly. Worth remembering if
extending this tool later: don't add a raw `.used` field without this caveat.

## system_profiler SPPowerDataType -json

```
sppower_battery_charge_info.sppower_battery_state_of_charge   66   (percent, int)
sppower_battery_charge_info.sppower_battery_is_charging       "FALSE" (string, not bool!)
sppower_battery_health_info.sppower_battery_cycle_count        40
sppower_battery_health_info.sppower_battery_health             "Good"
sppower_battery_health_info.sppower_battery_health_maximum_capacity  "100%" (string)
sppower_battery_model_info.sppower_battery_serial_number        -- redact, device identifier
```

`psutil.sensors_battery()` stays the source for live percent/plugged/time-remaining
(cheaper, no subprocess); `system_profiler` is only used for cycle count / health /
max capacity, which psutil doesn't expose at all.

## system_profiler SPDisplaysDataType -json

```
sppci_cores             "8"            -- GPU core count, STRING
spdisplays_ndrvs[]      -- one entry per display
  spdisplays_resolution         "1470 x 956 @ 60.00Hz"   -- human "looks like" resolution
  _spdisplays_pixels            "2940 x 1912"             -- actual physical pixels
  spdisplays_display_type       "spdisplays_built-in-liquid-retina"
  spdisplays_connection_type     "spdisplays_internal"
  _spdisplays_display-vendor-id / display-product-id / display-serial-number
                                  -- display-level identifiers, treat as untrusted/low
                                     sensitivity (not this machine's own serial)
```

No external display was connected during research, so the external-display branch of
the parser is untested against real data -- documented as a known gap in
docs/failure_modes.md. The parser should iterate `spdisplays_ndrvs` generically (not
assume length 1) since this is the one array most likely to vary by machine/setup.

## system_profiler SPAirPortDataType -json

Confirms the brief's expectation exactly: without Location Services permission for the
calling process, every SSID (`_name` field, both in the scan list and in
`spairport_current_network_information`) comes back as the literal string
`"<redacted>"`. Channel, PHY mode, signal/noise, TX rate, MCS index all come through
fine even with SSID redacted -- report those honestly and say explicitly that the SSID
itself is withheld by macOS, not by us.

Additional finding not in the original brief: `spairport_wireless_mac_address` (this
Mac's own Wi-Fi MAC) is present and unredacted. This is a stable hardware identifier
like the serial number -- **adding it to the redaction list** alongside serial number
and hardware UUID (see docs/decisions.md). `spairport_wireless_country_code` also
leaks the country the machine is in; lower-severity, left unredacted since it's not
machine-identifying, but noting it here.

## system_profiler SPBluetoothDataType -json

```
controller_properties.controller_address   -- this Mac's own BT MAC, same redaction
                                               treatment as the Wi-Fi MAC
device_not_connected[] / device_connected[]  -- paired devices by name, e.g. a real
                                                 "Aavante Bar 610" headset
```

Paired/connected device names are arbitrary user-set strings (someone can name a
device anything, including text that looks like an instruction) -- pass them to the
LLM as inert data inside the tool-result JSON, never interpolate them into a prompt
string.

## pmset -g therm

On this Mac, with no sudo and no thermal event having occurred recently:

```
Note: No thermal warning level has been recorded
Note: No performance warning level has been recorded
Note: No CPU power status has been recorded
```

This is the expected default state, not a failure -- `pmset -g therm` only ever
reports a *warning level* (nominal/moderate/heavy/etc.), not a temperature in degrees,
and Apple Silicon has no public unprivileged API for actual die temperature. M-series
MacBook Airs are fanless, so "why no fan speed" is also an expected-empty case, not a
bug.

## Gemini function calling (google-genai SDK)

Verified against the actual SDK README (raw file, not AI-summarized, to rule out
hallucination -- see docs/decisions.md for why that check mattered) rather than
relying on memory, per the brief's instruction, since the SDK has changed recently.

```python
from google import genai
from google.genai import types

client = genai.Client(api_key=...)  # or omit api_key to read GEMINI_API_KEY from env

function = types.FunctionDeclaration(
    name="get_overview",
    description="...",
    parameters_json_schema={"type": "object", "properties": {...}, "required": [...]},
)
tool = types.Tool(function_declarations=[function])

response = client.models.generate_content(
    model=GEMINI_MODEL,
    contents=contents,
    config=types.GenerateContentConfig(
        tools=[tool],
        system_instruction=SYSTEM_PROMPT,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    ),
)

# response.function_calls -- list of function calls the model wants to make this round
# construct the reply with:
function_response_part = types.Part.from_function_response(name=..., response={...})
function_response_content = types.Content(role="tool", parts=[function_response_part])
```

`automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)` is
required -- otherwise the SDK will execute plain Python functions passed as tools
itself, which defeats the point of a logged/timed/capped manual loop.

**Open item to verify with a real API call** (needs the real `GEMINI_API_KEY`): the
README's own example code is internally inconsistent about whether
`response.function_calls[0]` exposes `.name`/`.args` directly or nested under
`.function_call.name`/`.function_call.args`. `llm.py` will read this defensively and
get pinned down by one real smoke-test call before being trusted.
