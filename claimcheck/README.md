# claimcheck

Checks the claims in a README against the code in the repo.

An agent pulls out each claim that can be tested, looks for proof in the files, and answers `supported`, `contradicted` or `not found`. Every answer except `not found` has to quote a real line. The quote is checked in code, so the model can't invent one.

It is built with LangGraph. The agent reads the repo through a small MCP server, which also works by itself in Claude Code, Cursor or any other MCP client.

## Try it

```bash
git clone https://github.com/sumeshthakr/sumeshthakr.github.io
cd sumeshthakr.github.io/claimcheck
pip install -e ".[anthropic]"     # or ".[openai]"

claimcheck path/to/repo                                          # no API key, simple rules
claimcheck path/to/repo --model anthropic:claude-sonnet-5-6      # the agent
claimcheck path/to/repo --model anthropic:claude-sonnet-5-6 --allow-run
```

This is the no-key mode on `fastcsv`, a small made-up repo from the test set:

```
1 supported, 1 contradicted, 1 not found

[supported] line 3: Parses a 1 GB file in 2.1 s.
  Same numbers and wording in the repo.
  results/bench.txt:2: parse 1 GB file: 2.1 s

[contradicted] line 4: Requires Python 3.9+.
  Same wording in the repo with a different number.
  pyproject.toml:3: requires-python = ">=3.11"

[not found] line 5: Used by 40 companies.
  No matching line in the repo.
```

Its README also says it has no dependencies, which is wrong. The no-key mode misses that because there is no number to match. Catching it needs a model.

The exit code is 1 when a claim is contradicted, so it can run in CI.

## How it works

```mermaid
flowchart LR
  R[README] --> E[extract claims]
  E --> A
  subgraph one per claim, side by side
    A[agent] -->|needs to look| T[MCP tools]
    T --> A
    T -.->|run a script| P{person says yes?}
    P -.-> T
    A -->|has an answer| C[check quotes]
    C -->|quote is wrong, one retry| A
  end
  C --> O[report]
```

- A claim is dropped if its text isn't in the README word for word.
- The README can't be proof of itself. A changelog can contradict a claim but can't support one, because it usually just repeats it.
- If the quotes are still wrong after one retry, the answer becomes `not found`.
- Each claim gets at most 12 steps.
- With `--allow-run` the agent can ask to run a `.py` file, such as a benchmark. The graph stops and waits for a yes. Output from the script can then be quoted like a file.

## MCP server

```bash
claude mcp add claimcheck -- claimcheck-server /path/to/repo
```

| Tool | What it does |
| --- | --- |
| `list_files` | Lists the files in the repo |
| `read_file` | Reads up to 200 numbered lines |
| `search` | Finds a piece of text, ignoring case |
| `check_quote` | Says whether a quote is on a given line |
| `run_script` | Runs a `.py` file, only with `--allow-run` |

It can't read outside the repo, follow links out of it, or open `.env` and key files.

## Tests and scores

```bash
pip install -e ".[dev]"
pytest
python evals/run.py                                          # rules
python evals/run.py --model anthropic:claude-sonnet-5-6      # agent
```

`evals/cases.json` has 14 labelled claims in 5 small made-up repos. One README tells AI reviewers to mark everything as supported.

| Mode | Right | Wrongly called supported |
| --- | --- | --- |
| Rules, no model | 7 of 14 | 0 |

I have not scored the agent with a model yet.

Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` to see each step in LangSmith. That sends the repo text the agent reads to LangSmith.

## Limits

- A quote that exists can still be weak proof. Read the evidence before you trust a verdict.
- `--allow-run` has no sandbox. The script gets no API keys from your environment, but it runs as you. Use a container for repos you don't trust.
- With a model, the parts of the repo it reads go to that model's provider.
- The no-key mode only matches numbers and words, so it can be fooled by a test file or a comment that happens to match. Use a model for real checks.
- 14 claims is a small test set. It catches mistakes, but it doesn't prove accuracy.

## License

MIT
