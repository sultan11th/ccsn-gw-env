"""Print expected gist and final answer of each question for one trial (for grading, METHOD.md §11).
    python3 scripts/show_answers.py results/model_selection/<model> [q1,q2,...] [chars]"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
d = Path(sys.argv[1])
ids = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] else None
width = int(sys.argv[3]) if len(sys.argv) > 3 else 1400
for q in yaml.safe_load((ROOT / "eval" / "queries.yaml").read_text(encoding="utf-8"))["queries"]:
    if ids and q["id"] not in ids:
        continue
    t = (d / f"{q['id']}.md").read_text(encoding="utf-8").split("## Transcript", 1)[1].replace("```", "")
    lines = t.splitlines()
    last = max((i for i, l in enumerate(lines) if re.match(r"\s*command:", l)), default=-1)
    body = " ".join(l.strip() for l in lines[last + 1:] if l.strip() and not l.startswith(("[agent]", "[citations]", "  not found", "  invalid")))
    cmds = [re.sub(r"\s*command:\s*", "", l)[:90] for l in lines if re.match(r"\s*command:", l)]
    print(f"===== {q['id']}: {q['question']}\nEXPECTED: {' '.join(q['expected'].split())[:400]}")
    print(f"COMMANDS ({len(cmds)}): " + " | ".join(cmds[:8]))
    print(f"ANSWER: {body[-width:]}\n")
