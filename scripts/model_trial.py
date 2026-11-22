"""Experiment 2 of METHOD.md §11: one pass of one local model through the protocol.

    python3 scripts/model_trial.py --model qwen3.6-27b --server "vLLM ..." --context 131072

The model server (vLLM or llama.cpp) must already be running at LOCAL_URL (default
http://localhost:8000) and serve the model under --model. Runs the 9 questions of
eval/queries.yaml in read-only sandboxes, then the fixed writing task, without diary
entries, and writes everything to results/model_selection/<model>/:
  q1.md ... q9.md, summary.json, SUMMARY.md   transcripts and automatic checks (run_queries.py)
  writing.tex, writing_transcript.txt         the paragraph and the agent's transcript
  trial.json                                  wall times, tokens, numcheck/citecheck of the paragraph
Grades are added by hand in grades.yaml (rubric of METHOD.md §11).
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import citecheck  # noqa: E402
import numcheck  # noqa: E402

USAGE = ROOT / "results" / "agent_runs" / "usage.jsonl"
SECTION = ROOT / "paper" / "sections" / "results_trial.tex"
WRITING_TASK = (
    "Write the Experiment results paragraph of the paper (about 180 words, LaTeX, English) following "
    "AGENTS.md §8, to paper/sections/results_trial.tex. Content: for each progenitor (15, 27, 40 Msun), the "
    "held-out RMSE of the bounce amplitude with T/|W| and with Omega_0 on unseen EOS families (mean ± SD over "
    "5 seeds), the paired difference with its 95% interval and the decision; one sentence comparing with "
    "leave-EOS-out folds; one sentence relating the result to the linear dependence on T/|W| reported in the "
    "literature, with a citation and its passage comment. Take every number from "
    "results/hw2/experiment_full_family.md and results/hw2/experiment_full.md. Run src/numcheck.py on the "
    "file before finishing.")


def usage_lines():
    return USAGE.read_text(encoding="utf-8").splitlines() if USAGE.exists() else []


def tokens(lines):
    rows = [json.loads(l) for l in lines if l.strip()]
    return {"requests": len(rows), "prompt": sum(r.get("prompt_tokens") or 0 for r in rows),
            "completion": sum(r.get("completion_tokens") or 0 for r in rows),
            "errors": sum(1 for r in rows if (r.get("status") or 200) >= 400)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="served model name")
    ap.add_argument("--server", required=True, help="server and weights, recorded in trial.json")
    ap.add_argument("--context", type=int, default=131072, help="served context length")
    a = ap.parse_args()
    out = ROOT / "results" / "model_selection" / a.model
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, LOCAL_CONTEXT=str(a.context))
    trial = {"model": a.model, "server": a.server, "context": a.context,
             "started": dt.datetime.now().isoformat(timespec="seconds")}

    n0, t0 = len(usage_lines()), dt.datetime.now()
    subprocess.run([sys.executable, "src/run_queries.py", "--agent", "local", "--model", a.model,
                    "--no-diary", "--out", str(out)], cwd=ROOT, env=env, check=True)
    trial["questions"] = {"seconds": round((dt.datetime.now() - t0).total_seconds()),
                          "tokens": tokens(usage_lines()[n0:])}

    SECTION.unlink(missing_ok=True)
    n0, t0 = len(usage_lines()), dt.datetime.now()
    r = subprocess.run([sys.executable, "src/agent.py", "--backend", "local", "--model", a.model, "--no-diary",
                        "run", WRITING_TASK], cwd=ROOT, env=env, capture_output=True, text=True, timeout=3600)
    transcript = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", r.stdout + "\n" + r.stderr)
    (out / "writing_transcript.txt").write_text(transcript, encoding="utf-8")
    w = {"seconds": round((dt.datetime.now() - t0).total_seconds()), "tokens": tokens(usage_lines()[n0:]),
         "exit_code": r.returncode, "written": SECTION.exists()}
    if SECTION.exists():
        shutil.move(SECTION, out / "writing.tex")
        body = (out / "writing.tex").read_text(encoding="utf-8")
        c = citecheck.check(transcript + "\n" + body)
        w.update({"words": len(re.sub(r"(?<!\\)%.*", "", body).split()),
                  "numbers_not_in_results": numcheck.check(out / "writing.tex"),
                  "citations": {k: c[k] for k in ("valid", "invalid", "unsearched", "tex_unknown", "tex_without_passage")}})
    trial["writing"] = w
    trial["finished"] = dt.datetime.now().isoformat(timespec="seconds")
    (out / "trial.json").write_text(json.dumps(trial, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: trial[k] for k in ("questions", "writing")}, indent=1, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
