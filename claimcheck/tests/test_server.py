import pytest

from claimcheck.server import Repo, make


def test_list_skips_secrets_and_links_out(repo):
    files = Repo(repo).files()
    assert "results/bench.txt" in files
    assert ".env" not in files and "link.txt" not in files


@pytest.mark.parametrize("path", ["../outside.txt", "/etc/passwd", "link.txt", ".env", "results"])
def test_read_refuses(repo, path):
    with pytest.raises(ValueError):
        Repo(repo).read(path)


def test_read_numbers_lines(repo):
    assert Repo(repo).read("results/bench.txt", 2) == "2: parse 1 GB file: 2.1 s"


def test_search_is_plain_text(repo):
    r = Repo(repo)
    assert "results/bench.txt:2: parse 1 GB file: 2.1 s" in r.search("1 gb FILE")
    assert r.search("(a+)+$") == "No matches."


def test_quote_must_be_on_that_line(repo):
    r = Repo(repo)
    assert r.quote("results/bench.txt", 2, "1 GB file: 2.1 s") == "ok"
    assert "line 2" in r.quote("results/bench.txt", 1, "1 GB file: 2.1 s")
    assert "not in" in r.quote("results/bench.txt", 2, "1 GB file: 0.5 s")
    assert "too short" in r.quote("results/bench.txt", 2, "2.1")


def test_run_returns_output_and_hides_env(repo, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "abc")
    (repo / "env.py").write_text("import os; print('key', os.environ.get('OPENAI_API_KEY'))\n")
    assert "parse time 1.9 s" in Repo(repo).run("bench.py")
    assert "key None" in Repo(repo).run("env.py")


def test_run_stops_slow_scripts(repo):
    (repo / "slow.py").write_text("import time; time.sleep(30)\n")
    assert "stopped after 1 s" in Repo(repo).run("slow.py", timeout=1)


async def test_run_tool_is_off_by_default(repo):
    names = {t.name for t in await make(repo).list_tools()}
    assert names == {"list_files", "read_file", "search", "check_quote"}
    assert "run_script" in {t.name for t in await make(repo, run=True).list_tools()}
