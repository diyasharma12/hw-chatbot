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

## Gemini API reality vs. SDK README

Two things in the `google-genai` README didn't survive contact with the real API,
both caught by actually running the loop rather than trusting the docs:

1. The README's function-response example uses `types.Content(role="tool", ...)`.
   The live API rejects this: `400 INVALID_ARGUMENT: Role 'tool' is not supported.
   Please use a valid role: user, model.` Fixed by using `role="user"` for the
   function-response content, which the model correctly interprets as the result of
   the function call it just requested.
2. The README's own code is internally inconsistent about whether
   `response.function_calls[0]` exposes `.name`/`.args` directly or nested under
   `.function_call.name`/`.function_call.args`. `llm._extract_function_calls` handles
   both (`getattr(item, "function_call", None) or item`) rather than picking one and
   hoping.

This is the concrete reason the brief's instruction to "read the current docs, don't
rely on memory" wasn't enough on its own here -- the docs themselves needed a real
API call to verify.

## Terminal UI: plain prompt loop, light `rich` use

No chart/table UI, no persistent layout -- just `console.input()` for the prompt and
`Markdown(answer)` for rendering the model's reply (the model naturally uses
markdown headers/bold in longer answers; rendering it as plain text looked worse, not
better). `--mode snapshot` reuses the same `rich.console.Console` for pretty-printing
raw tool output, with no API key required, so the tool layer can be demoed or
debugged independently of the LLM.
