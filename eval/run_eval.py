"""Runs eval/questions.yaml against the real Gemini API and writes eval/results.md.

Each question is a fresh conversation. expect_tools is checked as a subset (did the
model call at least these tools), except an empty expect_tools, which is checked
strictly (the model must call no tool at all). This is a sanity/regression check,
not a correctness judge of the model's prose -- see eval/results.md's notes column
for anything that needs a human read.

    python eval/run_eval.py
"""

import sys
import time
from pathlib import Path

import yaml
from google import genai
from google.genai import types

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import llm  # noqa: E402

QUESTIONS_PATH = Path(__file__).parent / "questions.yaml"
RESULTS_PATH = Path(__file__).parent / "results.md"


def run_one(client, item: dict) -> dict:
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=item["question"])])]
    trace: list = []
    start = time.monotonic()
    try:
        answer = llm.ask(client, contents, verbose=False, trace=trace)
    except Exception as e:  # the eval run itself must not die on one bad question
        answer = f"[eval harness caught an exception: {e}]"
    elapsed = time.monotonic() - start

    # llm.ask() catches API errors internally and returns an explanatory string
    # instead of raising (see llm.py) -- that string must not be scored as if the
    # model had legitimately chosen not to call a tool. Caught a real bug here: an
    # earlier version of this script silently passed "no-tool-needed"-style
    # questions on a quota error for exactly this reason.
    errored = answer.startswith("The Gemini API returned an error")

    called = [t["name"] for t in trace]
    expected = item.get("expect_tools", [])
    if errored:
        passed = None
    elif expected:
        passed = set(expected).issubset(called)
    else:
        passed = len(called) == 0

    return {
        "id": item["id"],
        "question": item["question"],
        "expected": expected,
        "called": called,
        "passed": passed,
        "errored": errored,
        "elapsed": elapsed,
        "answer": answer,
        "note": item.get("note", ""),
    }


def render_results(results: list) -> str:
    scored = [r for r in results if not r["errored"]]
    errored = [r for r in results if r["errored"]]
    lines = [
        "# Eval results",
        "",
        f"Ran {len(results)} questions against `{config.GEMINI_MODEL}` on {time.strftime('%Y-%m-%d %H:%M %Z')}.",
        f"**{sum(r['passed'] for r in scored)}/{len(scored)} passed** (tool-call subset check -- see eval/run_eval.py docstring).",
    ]
    if errored:
        lines.append(
            f"**{len(errored)} excluded from scoring** due to a Gemini API error (not a model/tool "
            f"correctness result) -- see docs/failure_modes.md."
        )
    lines += [
        "",
        "| id | status | expected tools | tools called | time (s) |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        status = "ERROR" if r["errored"] else ("✓" if r["passed"] else "✗")
        lines.append(
            f"| {r['id']} | {status} | "
            f"{', '.join(r['expected']) or '(none)'} | {', '.join(r['called']) or '(none)'} | "
            f"{r['elapsed']:.1f} |"
        )
    lines.append("")
    for r in results:
        lines.append(f"## {r['id']}")
        lines.append(f"**Q:** {r['question']}")
        if r["note"]:
            lines.append(f"*{r['note']}*")
        lines.append("")
        lines.append(f"**A:** {r['answer']}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    config.require_llm_config()
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    items = yaml.safe_load(QUESTIONS_PATH.read_text())

    results = []
    for item in items:
        print(f"running {item['id']} ...")
        result = run_one(client, item)
        status = "PASS" if result["passed"] else "FAIL"
        print(f"  {status} ({result['elapsed']:.1f}s, called {result['called'] or 'nothing'})")
        results.append(result)

    RESULTS_PATH.write_text(render_results(results))
    print(f"\nwrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
