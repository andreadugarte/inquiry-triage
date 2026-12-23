"""Score the real model on labelled messages: python -m evals.run_evals

This calls the Claude API, so it needs ANTHROPIC_API_KEY and costs a little.
A null label means either answer is acceptable, so it is not scored.
"""

import json
import sys
from pathlib import Path

from app.triage import MODEL, triage_message

FIELDS = ["category", "language", "needs_human"]
PASS_MARK = 0.9


def main() -> int:
    cases = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
    right = dict.fromkeys(FIELDS, 0)
    total = dict.fromkeys(FIELDS, 0)

    for case in cases:
        result = triage_message(case["message"])
        for field in FIELDS:
            if case[field] is None:
                continue
            total[field] += 1
            got = getattr(result, field)
            if got == case[field]:
                right[field] += 1
            else:
                print(f"MISS {field}: expected {case[field]}, got {got} | {case['message'][:60]}")

    print(f"\nModel: {MODEL}, {len(cases)} messages")
    for field in FIELDS:
        print(f"{field}: {right[field]}/{total[field]} ({right[field] / total[field]:.0%})")
    return 0 if all(right[f] / total[f] >= PASS_MARK for f in FIELDS) else 1


if __name__ == "__main__":
    sys.exit(main())
