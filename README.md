# hw-chatbot

A terminal chatbot that answers plain-English questions about the hardware of the
Mac it's running on (model, chip, memory, storage, battery, display/GPU, network,
thermal state), using Gemini for language understanding and a fixed set of
read-only Python tools for every actual fact.

The LLM never runs a shell command directly. It picks from an allowlist of 8 Python
functions (`tools.py`); each runs specific, read-only macOS commands
(`system_profiler`, `sysctl`, `pmset`) or calls `psutil`, and returns a small JSON
dict. 7 of them are purpose-built (one per command); the 8th, `get_system_info`, is
a fallback for USB/Thunderbolt/audio/camera/memory-modules/NVMe, validated against a
closed enum before anything runs. See `docs/decisions.md` for why it's built this
way and `docs/failure_modes.md` for what's been found to break it and under what
conditions -- including a free-tier API quota limit worth knowing about before a
live demo.

## Setup

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`: paste your API key from https://aistudio.google.com/apikey into
`GEMINI_API_KEY`, and the exact model ID (e.g. `gemini-2.5-flash`) from AI Studio
into `GEMINI_MODEL`.

## Run

```
python app.py                 # interactive chat
python app.py --verbose       # + logs every tool call and its timing
python app.py --mode snapshot # dumps every tool's raw output once, no API key needed
```

Type `exit` or Ctrl-D to quit the chat.

## Tests and eval

```
python -m pytest tests/              # parser tests against recorded fixtures, no live Mac needed
python scripts/record_fixtures.py    # re-record fixtures from this machine's real command output
python eval/run_eval.py              # runs eval/questions.yaml against the live Gemini API
```

`eval/run_eval.py` makes real API calls -- see the free-tier quota note in
`docs/failure_modes.md` before running it right before a demo.

## Layout

```
app.py              CLI entry point
llm.py               Gemini client + manual function-calling loop
tools.py             the allowlisted tool functions + their Gemini declarations
collectors.py        subprocess runners + pure parsers, one pair per macOS command
cache.py              static facts collected once at startup
config.py             loads .env
scripts/record_fixtures.py   records real (scrubbed) command output for tests
tests/                parser tests against recorded fixtures
eval/                 question set + harness for testing the full LLM loop
docs/decisions.md     why this, why not that
docs/failure_modes.md known ways this breaks, and what hasn't been tested
NOTES.md               research notes from building this
```