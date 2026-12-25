import re

from .graph import ECHO, Claim, answer

NUM = r"(?<![\w.])\d[\d,]*(?:\.\d+)?"
FACT = re.compile(rf"{NUM}\s?(?:x|×|%|\+|ms|s|sec|seconds|minutes|fps|[KMG]B|k|M|million|times|[a-z]{{4,}})(?!\w)|\bv?\d+\.\d+\b")
HIT = re.compile(r"^(.+?):(\d+): (.*)$")
DULL = {"with", "than", "from", "this", "that", "over", "file", "requires", "using", "used", "about", "each", "more"}


def numbers(text):
    return {n.replace(",", "") for n in re.findall(NUM, text)}


def units(text):
    return {(n.replace(",", ""), u.lower().replace("×", "x")) for n, u in re.findall(rf"({NUM})\s?([a-zA-Z%×]*)", text)}


def clash(claim, text):
    mine, theirs = units(claim), units(text)
    return not mine & theirs and bool({u for _, u in mine} & {u for _, u in theirs})


def words(text):
    return {w.rstrip("s") for w in set(re.findall(r"[a-z]{4,}", text.lower())) - DULL}


def claims(readme):
    out, code = [], False
    for i, x in enumerate(readme.splitlines(), 1):
        if x.strip().startswith("```"):
            code = not code
        text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", x).strip()
        if not code and not text.startswith(("#", "!", "[!", "<", "|")) and FACT.search(re.sub(r"\(https?:[^)]*\)", "", text)):
            out.append(Claim(line=i, text=text))
    return out


def rules(tools):
    find = next(t for t in tools if t.name == "search")

    async def hits(text):
        out = await find.ainvoke({"text": text})
        out = out if isinstance(out, str) else out[0]["text"]
        got = [HIT.match(x) for x in out.splitlines()]
        return [(m[1], int(m[2]), m[3]) for m in got if m and not ECHO.search(m[1])]

    async def think(claim, _):
        nums, keys = numbers(claim.text), words(claim.text)
        other = None
        for w in sorted(keys, key=len, reverse=True):
            for path, line, text in await hits(w):
                same = {k for k in keys if k in text.lower()}
                cite = {"path": path, "line": line, "quote": text}
                if nums and nums <= numbers(text):
                    return answer("supported", "Same numbers and wording in the repo.", cite)
                if clash(claim.text, text) and len(same) >= min(2, len(keys)):
                    other = other or cite
        if other:
            return answer("contradicted", "Same wording in the repo with a different number.", other)
        return answer("not found", "No matching line in the repo.")

    async def find_claims(readme):
        return claims(readme)

    return find_claims, think
