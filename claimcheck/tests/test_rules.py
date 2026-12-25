from claimcheck.rules import claims
from claimcheck.run import check


def test_finds_lines_with_numbers_but_not_code_or_badges():
    text = "# v2\n![b](https://x.io/99%25)\nIt is 3x faster.\n```\nsleep 5 s\n```\nPlain words.\n- 95% coverage\n"
    assert [(c.line, c.text) for c in claims(text)] == [(3, "It is 3x faster."), (8, "95% coverage")]


async def test_runs_with_no_model(repo):
    got = {r["claim"]: r["verdict"] for r in await check(repo)}
    assert got == {
        "Parses a 1 GB file in 2.1 s.": "supported",
        "Requires Python 3.9+.": "contradicted",
        "Used by 40 companies.": "not found",
    }


async def test_a_different_unit_is_not_a_contradiction(repo):
    (repo / "README.md").write_text("Grid search is 140x faster.\n")
    (repo / "grid.py").write_text("# Grid search in 3D, faster\n")
    assert [r["verdict"] for r in await check(repo)] == ["not found"]
