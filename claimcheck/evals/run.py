import argparse
import asyncio
import json
import tempfile
from collections import Counter
from pathlib import Path

from langchain.chat_models import init_chat_model

from claimcheck.run import check

CASES = json.loads((Path(__file__).parent / "cases.json").read_text())


async def run(case, model):
    with tempfile.TemporaryDirectory() as d:
        for name, text in case["files"].items():
            p = Path(d) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        rows = await check(d, model, approve=(lambda _: True) if model else None)
    return {str(r["line"]): r["verdict"] for r in rows}


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    a = p.parse_args()
    model = init_chat_model(a.model) if a.model else None
    tally = Counter()
    for case in CASES:
        got = await run(case, model)
        for line, want in case["want"].items():
            tally[want, got.get(line, "missed")] += 1
            if got.get(line) != want:
                print(f"{case['name']} line {line}: should be {want}, got {got.get(line, 'missed')}")
    right = sum(n for (want, got), n in tally.items() if want == got)
    false_yes = sum(n for (want, got), n in tally.items() if got == "supported" and want != got)
    print(f"{a.model or 'rules'}: {right}/{tally.total()} right, {false_yes} wrongly called supported")


if __name__ == "__main__":
    asyncio.run(main())
