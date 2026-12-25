import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
SECRET = re.compile(r"^\.env|\.(pem|key|p12)$|^id_(rsa|ed25519)")
MAX_BYTES = 400_000
MAX_LINES = 200
MAX_HITS = 40
MAX_WIDTH = 300


class Repo:
    def __init__(self, root, python=sys.executable):
        self.root = Path(root).resolve(strict=True)
        self.python = python

    def path(self, rel):
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root):
            raise ValueError(f"{rel} is outside the repo")
        parts = p.relative_to(self.root).parts
        if SKIP & set(parts) or any(SECRET.search(x) for x in parts) or not p.is_file():
            raise ValueError(f"{rel} is not a readable file")
        return p

    def files(self):
        out = []
        for base, dirs, names in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP)
            for n in sorted(names):
                rel = (Path(base) / n).relative_to(self.root).as_posix()
                try:
                    self.path(rel)
                except ValueError:
                    continue
                out.append(rel)
        return out

    def lines(self, rel):
        p = self.path(rel)
        raw = p.read_bytes()[:MAX_BYTES]
        if b"\0" in raw:
            raise ValueError(f"{rel} is a binary file")
        return raw.decode("utf-8", "replace").splitlines()

    def read(self, rel, start=1):
        start = max(start, 1)
        part = self.lines(rel)[start - 1 : start - 1 + MAX_LINES]
        return "\n".join(f"{i}: {x[:MAX_WIDTH]}" for i, x in enumerate(part, start)) or "No lines there."

    def search(self, text):
        text, hits = text.strip().lower(), []
        if not text:
            raise ValueError("search needs some text")
        for rel in self.files():
            try:
                lines = self.lines(rel)
            except ValueError:
                continue
            for i, x in enumerate(lines, 1):
                if text in x.lower():
                    hits.append(f"{rel}:{i}: {x.strip()[:MAX_WIDTH]}")
                    if len(hits) == MAX_HITS:
                        return "\n".join(hits) + "\nMore matches were cut. Search for something narrower."
        return "\n".join(hits) or "No matches."

    def quote(self, rel, line, text):
        return find(self.lines(rel), line, text, rel)

    def run(self, rel, timeout=300):
        p = self.path(rel)
        if p.suffix != ".py":
            raise ValueError("only .py files can be run")
        env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SYSTEMROOT") if k in os.environ}
        try:
            r = subprocess.run(
                [self.python, str(p)], check=False, cwd=self.root, env=env, timeout=timeout,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        except subprocess.TimeoutExpired:
            return f"stopped after {timeout} s"
        text = r.stdout.decode("utf-8", "replace").splitlines()[-MAX_LINES:]
        return "\n".join([f"exit code {r.returncode}", *(x[:MAX_WIDTH] for x in text)])


def find(lines, line, text, name):
    text = " ".join(text.split())
    clean = [" ".join(x.split()) for x in lines]
    at = [i for i, x in enumerate(clean, 1) if text and text in x]
    if not at:
        return f'"{text}" is not in {name}'
    if line not in at:
        return f'"{text}" is on line {at[0]} of {name}, not line {line}'
    if len(text) < min(10, len(clean[line - 1])):
        return f'"{text}" is too short, quote more of line {line}'
    return "ok"


def make(root, run=False, python=sys.executable):
    repo = Repo(root, python)
    app = FastMCP("claimcheck", log_level="WARNING")

    @app.tool()
    def list_files() -> str:
        """List the files in the repo."""
        return "\n".join(repo.files())

    @app.tool()
    def read_file(path: str, start: int = 1) -> str:
        """Read up to 200 numbered lines of a file, from line `start`."""
        return repo.read(path, start)

    @app.tool()
    def search(text: str) -> str:
        """Find lines that contain this text. Plain text, any case."""
        return repo.search(text)

    @app.tool()
    def check_quote(path: str, line: int, quote: str) -> str:
        """Check that a quote is on that line of a file. Returns "ok" or what is wrong."""
        return repo.quote(path, line, quote)

    if run:

        @app.tool()
        def run_script(path: str) -> str:
            """Run a Python script from the repo and return what it prints. A person must approve it first."""
            return repo.run(path)

    return app


def main():
    p = argparse.ArgumentParser(prog="claimcheck-server")
    p.add_argument("repo")
    p.add_argument("--allow-run", action="store_true", help="add the run_script tool")
    p.add_argument("--python", default=sys.executable, help="Python that run_script uses")
    a = p.parse_args()
    make(a.repo, a.allow_run, a.python).run()


if __name__ == "__main__":
    main()
