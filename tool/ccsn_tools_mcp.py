"""ccsn_tools_mcp — MCP tool of the ccsn-gw-env project (HW3).

One tool: `check_numbers` finds the numbers of a text (.md or .tex) that are not in the
project's result files. The agent needs it when it writes about results (paper sections,
reports, summaries): it copies or rounds numbers from JSON/Markdown
results and does not notice a wrong or invented one. The matching rules are those of
src/numcheck.py (a number with d decimals matches a source number rounded to d decimals;
integers up to 20 and years are ignored).

Connection to the agent: src/agent.py adds this server to Goose (on by default; `--no-tools` to omit);
the launcher is tool/ccsn-tools-mcp. Dependencies: the `mcp` package (in the AI4Science
environment) and the standard library.

Check without the agent:  python3 tool/ccsn_tools_mcp.py --selftest
From the command line:    python3 tool/ccsn_tools_mcp.py --check bus/draft_1.md [--sources 'results/hw2/*.md']
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import numcheck  # noqa: E402  (number extraction and matching rules of the paper checks)

try:                       # mcp 1.x
    from mcp.server.fastmcp import FastMCP
except ImportError:
    try:                   # mcp 2.x
        from mcp.server.mcpserver import MCPServer as FastMCP
    except ImportError:    # without mcp the --selftest and --check modes still work
        class FastMCP:     # type: ignore[no-redef]
            def __init__(self, name: str) -> None:
                self.name = name

            def tool(self):
                return lambda f: f

            def run(self) -> None:
                sys.exit("no `mcp` package: start with the AI4Science environment (tool/ccsn-tools-mcp)")

mcp = FastMCP("ccsn-tools")

DEFAULT_SOURCES = ["results/hw2/*.md", "results/hw2/*.txt", "results/paper/*.json", "METHOD.md"]
TEX_SCRUB = numcheck.SCRUB                                    # comments, \cite{..}, \ref{..}, commands
MD_SCRUB = [re.compile(p) for p in (r"`[^`]*`", r"\]\([^)]*\)", r"https?://\S+")]   # code, link targets


def source_files(patterns: list[str]) -> list[Path]:
    files = []
    for p in patterns:
        files += sorted(ROOT.glob(p)) if any(c in p for c in "*?[") else [ROOT / p]
    return [f for f in dict.fromkeys(files) if f.is_file()]


def source_values(files: list[Path]) -> list[float]:
    vals = []
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        if f.suffix == ".json":
            text = json.dumps(json.loads(text))
        for _, c in numcheck.numbers(text):
            vals.append(float(c))
            if "e" in c.lower():                              # 9.76e-08 also matches "9.76\times10^{-8}"
                vals.append(float(re.split("[eE]", c)[0]))
    return vals


def nearest(clean: str, vals: list[float]) -> float | None:
    x = abs(float(clean))
    return min((abs(v) for v in vals), key=lambda v: abs(v - x), default=None)


def check(text: str, vals: list[float], tex: bool) -> list[dict]:
    """Numbers of `text` not found in `vals`: line, number, closest source value."""
    out = []
    for number, line in enumerate(text.splitlines(), start=1):
        for rx in (TEX_SCRUB if tex else MD_SCRUB):
            line = rx.sub(" ", line)
        for tok, clean in numcheck.numbers(line):
            x = abs(float(clean))
            if "." not in clean and (x <= 20 or (1900 <= x <= 2100 and len(clean.lstrip("-")) == 4)):
                continue
            if not numcheck.found(clean, vals):
                out.append({"line": number, "number": tok, "closest_source_value": nearest(clean, vals)})
    return out


@mcp.tool()
def check_numbers(path: str, sources: list[str] | None = None, max_findings: int = 50) -> str:
    """Check that every number in a text file comes from the project's result files.
    Call it whenever a text reports results of this project (a paper section, a draft, a
    report, a summary) and before accepting or submitting such a text:
    a number that is not in the result files is either wrong or derived and must be explained.

    path — the .md or .tex file to check, relative to the project folder.
    sources — glob patterns of result files to compare with, relative to the project folder;
      default: results/hw2/*.md, results/hw2/*.txt, results/paper/*.json, METHOD.md.
    max_findings — return at most this many findings.
    Returns JSON: {file, sources, numbers_checked, findings, items: [{line, number, closest_source_value}]}.
    findings == 0 means every number was found. Read-only: no file is changed.
    """
    f = Path(path).expanduser()
    f = f if f.is_absolute() else ROOT / f
    if not f.is_file():
        return json.dumps({"error": f"no file {path}"}, ensure_ascii=False)
    files = source_files(sources or DEFAULT_SOURCES)
    if not files:
        return json.dumps({"error": f"no source files match {sources}"}, ensure_ascii=False)
    text = f.read_text(encoding="utf-8", errors="replace")
    tex = f.suffix == ".tex"
    items = check(text, source_values(files), tex)
    checked = sum(len(numcheck.numbers(l)) for l in text.splitlines())
    return json.dumps({"file": path, "sources": [str(s.relative_to(ROOT)) for s in files],
                       "numbers_checked": checked, "findings": len(items), "items": items[:max_findings]},
                      ensure_ascii=False, indent=1)


def selftest() -> None:
    vals = [40.1234, 95.67, 0.7412, 7438.0, 101.1]
    sci = Path(__import__("tempfile").mkdtemp()) / "p.md"
    sci.write_text("p (Holm) 9.76e-08\n", encoding="utf-8")
    assert source_values([sci]) == [9.76e-08, 9.76], source_values([sci])
    text = ("The error was 40.1 cm against 95.67 cm (7,438 runs).\n"
            "The EOS explains 74 % of it; the baseline gives 99.9 cm.\n"
            "Seeds 0-4, 2017, `results/x_123.json`.")
    found = check(text, vals, tex=False)
    assert [(x["line"], x["number"]) for x in found] == [(2, "74"), (2, "99.9")], found
    assert found[1]["closest_source_value"] == 101.1, found
    assert check("$40.12$~cm \\cite{richers2017} % 555", vals, tex=True) == []
    real = json.loads(check_numbers("METHOD.md", ["METHOD.md"]))   # a file checked against itself
    assert real["findings"] == 0 and real["numbers_checked"] > 0, real
    assert "error" in json.loads(check_numbers("no/such/file.md"))
    print("check_numbers: selftest passed; example finding:", json.dumps(found[1], ensure_ascii=False))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--check" in sys.argv:
        src = [sys.argv[sys.argv.index("--sources") + 1]] if "--sources" in sys.argv else None
        res = check_numbers(sys.argv[sys.argv.index("--check") + 1], src)
        print(res)
        sys.exit(1 if json.loads(res).get("findings", 1) else 0)
    else:
        mcp.run()
