"""Check that the numbers in a LaTeX file come from the result files (paper writing, AGENTS.md §8).

    python3 src/numcheck.py paper/sections/experiment.tex

Every number in the text (comments, \\cite, \\ref, \\label and file names removed) is looked up
in the sources: results/hw2/*.md and *.txt, results/paper/*.json and METHOD.md. A number with d decimals
is found if some source number rounds to it at d decimals, an integer if one rounds to it
(7{,}438 counts as 7438). Integers up to 20 and four-digit years are ignored. Numbers that are
not found are listed: they are either derived (a percentage, a ratio: say how in the text) or
wrong. Exit code 1 if any number is not found. Standard library only.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [*sorted((ROOT / "results" / "hw2").glob("*.md")), *sorted((ROOT / "results" / "hw2").glob("*.txt")),
           *sorted((ROOT / "results" / "paper").glob("*.json")),
           ROOT / "METHOD.md"]
NUM = re.compile(r"(?<![\w.])-?\d[\d{},]*(?:\.\d+)?(?:[eE]-?\d+)?(?![\w.])")
SCRUB = [re.compile(p) for p in (r"(?<!\\)%.*", r"\\(?:cite[pt]?|ref|eqref|label|includegraphics|url|texttt|input)"
                                 r"(?:\[[^\]]*\])?\{[^}]*\}", r"\\\w+")]


def numbers(text):
    out = []
    for tok in NUM.findall(text):
        clean = tok.replace("{,}", "").replace("{", "").replace("}", "")
        if re.fullmatch(r"-?\d{1,3}(,\d{3})+", clean):
            clean = clean.replace(",", "")
        clean = clean.rstrip(",")
        try:
            float(clean)
        except ValueError:
            continue
        out.append((tok, clean))
    return out


def source_values():
    vals = []
    for f in SOURCES:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8")
        if f.suffix == ".json":
            text = json.dumps(json.loads(text))
        vals += [float(c) for _, c in numbers(text)]
    return vals


def found(clean, vals):
    x = abs(float(clean))
    if "." in clean and "e" not in clean.lower():
        d = len(clean.split(".")[1])
        return any(abs(round(abs(v), d) - x) < 10 ** -(d + 3) for v in vals)
    if "e" in clean.lower():
        return any(v != 0 and abs(abs(v) - x) / x < 0.05 for v in vals)
    return any(round(abs(v)) == x for v in vals)                 # an integer may be a rounded result


def check(path):
    text = Path(path).read_text(encoding="utf-8")
    if "\\begin{document}" in text:                          # a whole paper: skip the preamble
        text = text.split("\\begin{document}", 1)[1]
    text = re.sub(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", " ", text, flags=re.S)   # figure code
    text = re.sub(r"\\begin\{tabular\}\{[^}]*\}|\\setlength\{[^}]*\}\{[^}]*\}", " ", text)
    for rx in SCRUB:
        text = rx.sub(" ", text)
    vals = source_values()
    missing = []
    for tok, clean in numbers(text):
        x = abs(float(clean))
        if "." not in clean and (x <= 20 or (1900 <= x <= 2100 and len(clean.lstrip("-")) == 4)):
            continue
        if not found(clean, vals):
            missing.append(tok)
    return missing


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    missing = check(sys.argv[1])
    if missing:
        print(f"[numbers] {len(missing)} not found in the result files - CHECK (derived? then say how; else wrong):")
        for m in dict.fromkeys(missing):
            print(f"  {m}")
        sys.exit(1)
    print("[numbers] every number is in the result files - OK")


if __name__ == "__main__":
    main()
