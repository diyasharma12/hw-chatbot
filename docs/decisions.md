# Decisions: why this, why not that

## Manual function calling, not the SDK's automatic mode

`google-genai` can execute plain Python functions passed as tools itself
(`automatic_function_calling`). We disable it
(`AutomaticFunctionCallingConfig(disable=True)`) and run the loop by hand in
`llm.py` instead. Reasons:

- **Logging/timing/caps are the point.** The brief asks for failure analysis -- that
  requires knowing which tool was called, with what args, how long it took, and
  stopping after a bounded number of rounds. The automatic mode hides all of that.
- **The allowlist boundary stays explicit.** `tools.FUNCTIONS` is the one place that
  decides what the model can touch. Automatic calling would still respect that
  boundary (it only sees the declared tools), but keeping the loop manual makes the
  boundary visible in the code, not implicit in an SDK flag.

## Static vs. live data split

Model, chip, core counts, RAM size, GPU cores, and display configuration genuinely
can't change while this process runs (`cache.py`, collected once at `cache.get()`'s
first call). Everything else (`tools.py`) runs its subprocess/psutil calls fresh on
every invocation. This isn't a cache for performance -- `system_profiler` calls take
0.1-3s each (see `docs/failure_modes.md`), and re-running the hardware-identity ones
every turn would make the chat feel sluggish for data that cannot have changed.

One static field (`get_cpu_memory`'s performance/efficiency core counts) was
originally planned as a per-call `sysctl` call per the brief's tool description, but
since those counts are static too, they're read from the same startup cache instead --
one fewer subprocess call per question, same data. Documented as a deviation here
rather than silently changing the brief's tool list.

## No DB, no RAG, no agent framework

There's nothing to retrieve -- the entire corpus of "facts" is ~7 tool calls against
the one machine this process runs on. A vector DB or LangChain agent loop would add
moving parts with nothing for them to do. Plain `google-genai` + a hand-rolled
function-calling loop is the whole of what the problem needs.

## Redaction list: added MAC addresses beyond the original spec

The brief called for redacting serial number and hardware UUID. Running
`SPAirPortDataType`/`SPBluetoothDataType` for real turned up
`spairport_wireless_mac_address` and `controller_address` -- this Mac's own Wi-Fi and
Bluetooth MAC addresses, present and unredacted by macOS. These are the same category
of stable, machine-identifying string as a serial number, so they were added to the
never-extract list in `collectors.py` (`parse_airport_json`/`parse_bluetooth_json`
simply never read those keys into the returned dict). `spairport_wireless_country_code`
also leaks the country the machine is in; left unredacted since it isn't
machine-identifying on its own, but noted here in case that judgment call is wrong.

## `get_storage`: used_percent derived from `total - free`, not `.used`

`psutil.disk_usage('/').used` reports usage for the near-empty sealed system
snapshot mounted at `/` on modern macOS, not the actual data volume -- it would have
reported ~7% used on a disk that's actually ~49% full. Caught by actually comparing
against `df -h` output during tool smoke-testing (see NOTES.md for the comparison).
Fixed by computing `used_percent` from the container-wide `total`/`free` fields
instead, which are shared and reliable across all volumes in the container.


## Terminal UI: plain prompt loop, light `rich` use

No chart/table UI, no persistent layout -- just `console.input()` for the prompt and
`Markdown(answer)` for rendering the model's reply (the model naturally uses
markdown headers/bold in longer answers; rendering it as plain text looked worse, not
better). `--mode snapshot` reuses the same `rich.console.Console` for pretty-printing
raw tool output, with no API key required, so the tool layer can be demoed or
debugged independently of the LLM.

## `get_system_info(section)`: an 8th tool, deliberately shaped differently

USB devices, Thunderbolt, audio, camera, memory modules, and NVMe weren't covered by
the original 7 tools. This was initially scoped out as "future work" -- not because
it was hard, but because at the time nothing had been verified: no real
`system_profiler` output had been looked at for any of these sections, and the
project's whole standard (every other parser verified against real output before
being trusted) couldn't be met on guesses alone.

That blocker was resolved by actually running all 6 commands for real (see NOTES.md)
rather than assuming -- including a device plugged in over USB specifically, so the
connected-device case (not just "nothing attached") was observed, not guessed. One
concrete thing that check caught: `SPUSBDataType` does not exist on this macOS;
`system_profiler SPUSBDataType -json` silently returns an empty array instead of
erroring. The real data type is `SPUSBHostDataType`. Shipping the originally-guessed
name would have made the "USB devices" eval question always return an empty list,
with nothing ever flagging it as wrong.

Once real output existed for every section, two things were confirmed:

- Audio and memory modules have **no identifier-shaped fields at all** -- nothing to
  redact.
- USB, camera, and NVMe each have exactly one (`USBDeviceKeySerialNumber`,
  `spcamera_unique-id`, `device_serial`), but under three *different* key names.
  There's no single exact key that works across sections, and a new device/vendor
  could introduce a key never seen here. So `get_system_info` redacts by key-name
  *pattern* (`collectors._redact_identifier_keys`: any key containing "serial",
  "uuid", or "unique", case-insensitive) rather than the hand-picked exact-key
  allowlist the other 7 tools use. This is the one real architectural difference
  from the rest of the project, and it's deliberate: a per-device schema can't be
  enumerated in advance the way a fixed macOS command's output can.

The section itself is still a closed enum (`collectors.SYSTEM_INFO_SECTIONS`),
validated before anything runs -- an unknown section never reaches `subprocess` at
all. So the tool is a fallback *within* the same fixed-allowlist design as the rest
of the project, not an escape hatch from it; only the redaction strategy for its
contents had to generalize.

Known remaining gap, same category as the external-display one already documented:
Thunderbolt and USB were each verified with exactly one real example (a phone over
USB-C; an empty Thunderbolt port). A different connected device could expose a field
this hasn't seen.