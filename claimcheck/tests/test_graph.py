from langchain_core.messages import AIMessage

from claimcheck.graph import Claim
from claimcheck.run import check

GOOD = {"path": "results/bench.txt", "line": 2, "quote": "parse 1 GB file: 2.1 s"}
FAKE = {"path": "results/bench.txt", "line": 2, "quote": "parse 1 GB file: 0.1 s"}


def call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"{name}-{len(str(args))}"}])


def verdict(v, *evidence):
    return call("Verdict", verdict=v, reason="r", evidence=list(evidence))


class Fake:
    def __init__(self, claims, *replies):
        self.claims, self.replies, self.seen = claims, list(replies), []

    def with_structured_output(self, schema, **_):
        return Find(schema(claims=self.claims))

    def bind_tools(self, tools):
        self.tools = tools
        return self

    async def ainvoke(self, messages):
        self.seen.append(messages)
        return self.replies.pop(0)


class Find:
    def __init__(self, out):
        self.out = out

    async def ainvoke(self, _):
        return self.out


SPEED = Claim(line=3, text="Parses a 1 GB file in 2.1 s.")


async def one(repo, *replies, claims=(SPEED,), **kw):
    m = Fake(list(claims), *replies)
    return await check(repo, model=m, **kw), m


async def test_good_citation_is_kept(repo):
    out, m = await one(repo, call("search", text="1 GB"), verdict("supported", GOOD))
    assert out[0]["verdict"] == "supported"
    assert out[0]["evidence"] == [GOOD]
    assert "results/bench.txt:2" in str(m.seen[1])


async def test_made_up_citation_gets_one_retry(repo):
    out, m = await one(repo, verdict("supported", FAKE), verdict("supported", GOOD))
    assert out[0]["verdict"] == "supported"
    assert "not in" in m.seen[1][-1].content


async def test_two_made_up_citations_become_not_found(repo):
    out, _ = await one(repo, verdict("supported", FAKE), verdict("supported", FAKE))
    assert out[0]["verdict"] == "not found"
    assert out[0]["evidence"] == []


async def test_readme_cannot_prove_itself(repo):
    own = {"path": "./README.md", "line": 3, "quote": "Parses a 1 GB file in 2.1 s."}
    out, _ = await one(repo, verdict("supported", own), verdict("supported", own))
    assert out[0]["verdict"] == "not found"


async def test_changelog_repeating_the_claim_is_not_support(repo):
    (repo / "CHANGELOG.md").write_text("- Parses a 1 GB file in 2.1 s.\n- Now needs Python 3.11 or newer.\n")
    echo = {"path": "CHANGELOG.md", "line": 1, "quote": "Parses a 1 GB file in 2.1 s."}
    out, m = await one(repo, verdict("supported", echo), verdict("supported", GOOD))
    assert "only repeats" in m.seen[1][-1].content
    assert out[0]["evidence"] == [GOOD]


async def test_changelog_can_still_contradict(repo):
    (repo / "CHANGELOG.md").write_text("- Now needs Python 3.11 or newer.\n")
    new = {"path": "CHANGELOG.md", "line": 1, "quote": "Now needs Python 3.11 or newer."}
    out, _ = await one(repo, verdict("contradicted", new), claims=[Claim(line=4, text="Requires Python 3.9+.")])
    assert out[0]["verdict"] == "contradicted"


async def test_no_evidence_is_not_a_verdict(repo):
    out, _ = await one(repo, verdict("contradicted"), verdict("contradicted"))
    assert out[0]["verdict"] == "not found"


async def test_claims_not_in_the_readme_are_dropped(repo):
    out, _ = await one(repo, claims=[Claim(line=3, text="Parses 5 GB in 1 s.")])
    assert out == []


async def test_agent_that_never_answers_is_stopped(repo):
    out, m = await one(repo, *[call("list_files") for _ in range(50)])
    assert out[0]["verdict"] == "not found"
    assert len(m.seen) <= 12


async def test_bad_tool_call_goes_back_to_the_agent(repo):
    _, m = await one(repo, call("read_file", path="../outside.txt"), verdict("not found"))
    assert "outside the repo" in m.seen[1][-1].content
    assert "secret" not in str(m.seen)


RUN = {"path": "run:bench.py", "line": 2, "quote": "parse time 1.9 s"}


async def test_script_runs_only_after_yes(repo):
    asked = []

    def yes(script):
        asked.append(script)
        return True

    out, m = await one(repo, call("run_script", path="bench.py"), verdict("contradicted", RUN), approve=yes)
    assert asked == ["bench.py"]
    assert "parse time 1.9 s" in m.seen[1][-1].content
    assert out[0]["evidence"] == [RUN]


async def test_no_means_the_script_never_runs(repo):
    (repo / "bench.py").write_text("open('ran', 'w').write('x'); print('parse time 1.9 s')\n")
    out, _ = await one(
        repo, call("run_script", path="bench.py"), verdict("contradicted", RUN), verdict("contradicted", RUN),
        approve=lambda _: False,
    )
    assert not (repo / "ran").exists()
    assert out[0]["verdict"] == "not found"


async def test_two_scripts_in_one_step_each_run_once(repo):
    for n in "ab":
        (repo / f"{n}.py").write_text(f"open('{n}.log', 'a').write('x'); print('parse time 1.9 s')\n")
    both = AIMessage("", tool_calls=[{"name": "run_script", "args": {"path": f"{n}.py"}, "id": n} for n in "ab"])
    await one(repo, both, verdict("not found"), approve=lambda _: True)
    assert (repo / "a.log").read_text() == (repo / "b.log").read_text() == "x"


async def test_without_an_approver_the_agent_has_no_run_tool(repo):
    _, m = await one(repo, verdict("not found"))
    assert "run_script" not in {getattr(t, "name", "") for t in m.tools}


async def test_claims_are_checked_side_by_side_with_approval(repo):
    class Two(Fake):
        async def ainvoke(self, messages):
            if len(messages) > 2:
                return verdict("supported", RUN)
            return call("run_script", path="bench.py")

    m = Two([SPEED, Claim(line=5, text="Used by 40 companies.")])
    out = await check(repo, model=m, approve=lambda _: True)
    assert [r["claim"] for r in out] == [SPEED.text, "Used by 40 companies."]
    assert {r["verdict"] for r in out} == {"supported"}
