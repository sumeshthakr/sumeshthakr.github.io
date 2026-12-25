import argparse
import asyncio
import json
import sys
from collections import Counter

from .run import check


def report(rows):
    n = Counter(r["verdict"] for r in rows)
    out = [f"{n['supported']} supported, {n['contradicted']} contradicted, {n['not found']} not found"]
    for r in rows:
        out += ["", f"[{r['verdict']}] line {r['line']}: {r['claim']}", f"  {r['reason']}"]
        out += [f"  {e['path']}:{e['line']}: {e['quote']}" for e in r["evidence"]]
    return "\n".join(out)


def ask(script):
    print(f"\nThe agent wants to run {script!r}. This runs code from the repo on your machine.", file=sys.stderr)
    print("Run it? [y/N] ", end="", file=sys.stderr, flush=True)
    return sys.stdin.readline().strip().lower() == "y"


def main(argv=None):
    p = argparse.ArgumentParser(prog="claimcheck", description="Check the claims in a README against its repo.")
    p.add_argument("repo")
    p.add_argument("--model", help="provider:name, for example anthropic:claude-sonnet-5-6. Without it, simple rules are used.")
    p.add_argument("--allow-run", action="store_true", help="let the agent ask to run scripts")
    p.add_argument("--python", default=sys.executable, help="Python for the repo's scripts")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    model = None
    if a.model:
        from langchain.chat_models import init_chat_model

        model = init_chat_model(a.model)
    try:
        rows = asyncio.run(check(a.repo, model, ask if a.allow_run else None, a.python))
    except OSError as e:
        sys.exit(str(e))
    print(json.dumps(rows, indent=2) if a.json else report(rows))
    return int(any(r["verdict"] == "contradicted" for r in rows))


if __name__ == "__main__":
    sys.exit(main())
