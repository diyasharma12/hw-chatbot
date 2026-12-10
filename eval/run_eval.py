"""Runs eval/questions.yaml against the real Gemini API and writes eval/results.md.

Each question is a fresh conversation. Three ways a question can be scored:
- expect_tools: [...] -- subset check, the model must call at least these tools
  (empty list is checked strictly: the model must call NO tool at all).
- expect_tools_any: [...] -- the model must call at least one of these. For
  questions where more than one tool is a legitimate way to get the answer (e.g.
  SSD model, answerable via get_storage or get_system_info(section='nvme')).
- neither key present -- unscored ("REVIEW"). For questions where tool-call choice
  isn't really the point (e.g. "does the model hallucinate a VRAM number for a GPU
  this Mac doesn't have" needs a human to read the prose, not a tool-call check).

This is a sanity/regression check, not a correctness judge of the model's prose --
REVIEW and ERROR rows always need a human read of the answer in eval/results.md.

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

# Discovered for real running this file: the free tier also enforces a per-MINUTE
# cap (separate from the per-day one in docs/failure_modes.md), and it's tighter on
# a lighter model -- 15 requests/minute hit gemini-3.5-flash-lite partway through a
# 14-question run with no pacing. Each question can cost 1-3 calls (tool round(s) +
# final answer), so a flat delay between questions keeps this comfortably under 15/min
# without needing to count calls exactly.
EVAL_PACING_SECONDS = 5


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
    expected_any = item.get("expect_tools_any")
    expected_all = item.get("expect_tools")

    if errored:
        status = "ERROR"
    elif expected_any is not None:
        status = "PASS" if any(t in called for t in expected_any) else "FAIL"
    elif expected_all is not None:
        ok = set(expected_all).issubset(called) if expected_all else len(called) == 0
        status = "PASS" if ok else "FAIL"
    else:
        status = "REVIEW"  # no tool-call expectation defined -- needs a human read

    expected_display = expected_any or expected_all or []

    return {
        "id": item["id"],
        "question": item["question"],
        "expected": expected_display,
        "expected_any": expected_any is not None,
        "called": called,
        "status": status,
        "elapsed": elapsed,
        "answer": answer,
        "note": item.get("note", ""),
    }


def render_results(results: list) -> str:
    scored = [r for r in results if r["status"] in ("PASS", "FAIL")]
    errored = [r for r in results if r["status"] == "ERROR"]
    review = [r for r in results if r["status"] == "REVIEW"]
    passed_count = sum(r["status"] == "PASS" for r in scored)
    lines = [
        "# Eval results",
        "",
        f"Ran {len(results)} questions against `{config.GEMINI_MODEL}` on {time.strftime('%Y-%m-%d %H:%M %Z')}.",
        f"**{passed_count}/{len(scored)} passed** (tool-call check -- see eval/run_eval.py docstring).",
    ]
    if errored:
        lines.append(
            f"**{len(errored)} excluded from scoring** due to a Gemini API error (not a model/tool "
            f"correctness result) -- see docs/failure_modes.md."
        )
    if review:
        lines.append(
            f"**{len(review)} need a human read** (no tool-call expectation defined -- "
            f"what matters is the prose, e.g. not hallucinating hardware this Mac doesn't have)."
        )
    lines += [
        "",
        "| id | status | expected tools | tools called | time (s) |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        mark = {"PASS": "✓", "FAIL": "✗", "ERROR": "ERROR", "REVIEW": "REVIEW"}[r["status"]]
        any_tag = " (any)" if r["expected_any"] else ""
        lines.append(
            f"| {r['id']} | {mark} | "
            f"{', '.join(r['expected']) or '(none)'}{any_tag} | {', '.join(r['called']) or '(none)'} | "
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
    for i, item in enumerate(items):
        print(f"running {item['id']} ...")
        result = run_one(client, item)
        print(f"  {result['status']} ({result['elapsed']:.1f}s, called {result['called'] or 'nothing'})")
        results.append(result)
        if i < len(items) - 1:
            time.sleep(EVAL_PACING_SECONDS)

    RESULTS_PATH.write_text(render_results(results))
    print(f"\nwrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
