"""Write the paper sections with the selected local agent (METHOD.md §11, AGENTS.md §8).

    python3 scripts/write_paper.py [--model qwen3.8-27b] [section ...]

One agent run (src/agent.py run) per section; each writes paper/sections/<name>.tex, which
paper/paper.tex includes. Transcripts and the automatic checks (numcheck, citecheck) go to
results/paper/writing_log/<name>.txt and results/paper/writing_log/checks.json.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import citecheck  # noqa: E402
import numcheck  # noqa: E402

LOG = ROOT / "results" / "paper" / "writing_log"
COMMON = (
    "Write one section of the paper (LaTeX, English, AGENTS.md §8) to paper/sections/{name}.tex. Write only "
    "the body: no \\section, \\label, \\begin{{document}} or preamble (paper/paper.tex adds them); start with "
    "\\generated[<your model name>]{{}}. The macro \\TW{{}} prints T/|W|. Plain, precise scientific prose; no "
    "bullet lists unless asked. Every number must be copied from the files named below (read them with sed -n); "
    "for a derived number (a percentage, a ratio) say in the text how it is derived. Do not edit other files. "
    "Read only the files named here (and the library via src/search.py); do not read scripts/, src/, paper/paper.tex or other sections. "
    "Run python3 src/numcheck.py paper/sections/{name}.tex before finishing and fix what it reports. "
    "Section content ({words}): ")

SECTIONS = {
    "abstract": ("about 190 words, one paragraph, no citations", (
        "Abstract of a paper that tests a physical claim on a verified simulation dataset. (1) Problem: "
        "machine-learning studies of gravitational waves (GW) from rotating core collapse rest on two rarely checked "
        "assumptions: that the simulation data are what they claim, and that evaluation does not leak the test "
        "equations of state (EOS) into training. (2) We build a verifier for 7,438 two-dimensional general-"
        "relativistic simulations (3 progenitors, 18 EOS, 138 rotation profiles): a 14-rule data contract, each rule "
        "shown to reject corrupted data, 7 physical properties, checks of the split and statistics code (METHOD.md "
        "§4-§6). (3) Only 10 of the 18 EOS give distinguishable signals, so we group them into 10 families and "
        "evaluate on unseen families (METHOD.md §9). (4) Result for the 15 Msun progenitor from "
        "results/hw2/experiment_full_family.md: held-out RMSE of the bounce amplitude for T/|W| vs Omega_0 (mean ± SD "
        "over 5 seeds); the advantage holds for all three progenitors after Holm correction. (5) A naive split over "
        "simulations (rows) understates this error (results/paper/numbers_full.json, per_progenitor.15: rows vs "
        "family, beta_ic_b mean and sd; give the percentage and the ratio of SDs and say they are derived). (6) The "
        "text of the paper was written by a locally run agent, Qwen3.8-27B, chosen among 10 local models by a "
        "pre-registered protocol (results/paper/model_selection.json).")),
    "introduction": ("about 330 words, 3-4 paragraphs", (
        "Work efficiently: for each cited paper run one search with --file <key>, read only the hit lines with sed -n, and read numbers only from results/hw2/experiment_full_family.md and results/paper/numbers_full.json (key eos_folds_with_family_in_train). Paragraph 1: the bounce of a rotating core emits a short GW burst whose shape is set mainly by inner-core "
        "rotation and more weakly by the EOS (search the library; cite dimmelmeier2008 and richers2017 with passages); "
        "a body of work trains classifiers and regressors on simulated catalogs to infer the EOS or rotation (cite "
        "edwards2021, mitra2024_eos, abylkairov2024_mlcompare, abylkairov2025_distance, akhmetali2026_networkeos, each "
        "with a passage). Paragraph 2: two failure modes: a catalog is a large derived product where a misaligned row "
        "or a wrong unit propagates silently; random splits put waveforms of the same EOS in training and test, and "
        "under leave-one-EOS-out validation regressors become worse than predicting the mean (mitra2026_generalization, "
        "with passage). Then copy EXACTLY these two lines, unchanged, as the author's own statement:\n"
        "\\written{}\nIn earlier work with this dataset only 10 of the 18 EOS give distinguishable bounce signals; "
        "each of the other eight gives GWs very similar to one of these 10.\n"
        "then \\generated[<your model name>]{} again and: leave-one-EOS-out evaluation therefore still leaks through "
        "near-identical EOS. Paragraph 3: \\textbf{Question.} Does T/|W| of the inner core at bounce predict the "
        "bounce amplitude on unseen EOS families better than the initial angular velocity Omega_0, and can the numbers "
        "be trusted? Paragraph 4: \\textbf{Contributions.} (i) a verifier (14-rule contract with a mutation test per "
        "rule, 7 physical properties, property tests of split and statistics code) that caught an injected leak and "
        "a real bug (Section~\\ref{sec:verification}); (ii) a family structure of the 18 EOS exposing a leak in "
        "leave-one-EOS-out folds (numbers_full.json eos_folds_with_family_in_train: how many of how many test folds); "
        "(iii) the answer: on unseen families T/|W| lowers the held-out error by the range of |d| in "
        "experiment_full_family.md, more than ten times the threshold delta, for all three progenitors "
        "(Section~\\ref{sec:experiment}); (iv) the paper text was written by a local agent selected by a "
        "pre-registered comparison of 10 models (Section~\\ref{sec:agent}).")),
    "agent": ("about 300 words of prose plus one table", (
        "Section 'Choice of the local agent' (Experiment 2, METHOD.md §11; read §11 with sed -n, it ends the file). "
        "Explain: the paper was to be written by an agent running locally (no data or text leaves the machine); "
        "hardware (one 48 GB GPU, 251 GB RAM); candidates and why (open weights, fit the machine, tool calling); "
        "the protocol: the same agent harness, 9 fixed literature and data questions of the project's evaluation "
        "set (describe their kinds from METHOD.md §11, do not read eval/), one writing task (the results paragraph), "
        "one pass per model, graded by Claude Opus 5.5 with the rubric yes/partial/no and the writing grade; the "
        "score S and the eligibility limit of 60 minutes, the tie-breaks; the revisions that added models and the "
        "fourth revision that dropped two models for the deadline. Then a table (\\begin{table}[t] ... "
        "\\caption{...}\\label{tab:agents} \\small \\begin{tabular}{@{}lllccc@{}} with booktabs rules) built from "
        "results/paper/model_selection.json 'models' (keep the rank order): columns Model, Params (B, total/active), "
        "Placement (GPU or GPU+RAM), yes/partial/no, S, Time [min] (questions_minutes); mark the ineligible model; add "
        "the two 'not_run' models as a last row group with '--'. Then 2-3 sentences of findings read from the table "
        "(e.g. which models wrote a passing paragraph, GPU-only vs GPU+RAM, speed) and the selection: which model and "
        "why under the rule. Use \\citep-free prose; no literature citations needed.")),
    "problem": ("about 200 words", (
        "Problem statement, three bold run-in paragraphs. \\textbf{Given.} simulations i with progenitor, EOS, family, "
        "bounce amplitude y = D Delta h (peak-to-peak strain of the bounce signal times distance, cm), beta = (T/|W|) "
        "of the inner core at bounce, Omega_0; restriction to the slow regime 0.02 <= T/|W| <= 0.06, where the "
        "amplitude is expected to be linear in T/|W| (cite richers2017 with passage). \\textbf{Required.} for each "
        "progenitor compare x in {beta, Omega_0} in y = a + b x fitted on training folds, by the pooled held-out RMSE "
        "R_x on folds holding out whole EOS families. \\textbf{Criterion.} copy the acceptance rule of METHOD.md §7 "
        "(paired differences d_s over 5 seeds, Holm-adjusted paired t-test p < 0.05, 95% interval below zero, "
        "|d| >= delta = 5% of the Omega_0 error; 'no practical difference', 'inconclusive'; claim accepted if T/|W| "
        "better for all three progenitors), in math notation.")),
    "related": ("about 230 words, one or two paragraphs", (
        "Related work, every sentence about other work with \\cite{key} and its passage comment. Cover: the bounce "
        "signal and rotation from 2D GR simulations (dimmelmeier2007_prl, dimmelmeier2008); differential rotation "
        "imprint (abdikamalov2014); Richers et al. 1,824 simulations with 18 EOS, the linear dependence on T/|W| "
        "(richers2017); regression and Bayesian inference of core parameters (engels2014, afle2021, pastormarcos2024); "
        "EOS classifiers (edwards2021, mitra2024_eos, abylkairov2024_mlcompare); confusion of EOS sharing low-density "
        "physics and a reduced set of 10 distinguishable EOS (abylkairov2025_distance, akhmetali2026_networkeos); the "
        "generalisation gap under leave-one-EOS-out (mitra2026_generalization). Search for each claim; if a passage "
        "does not support it, drop the claim. End with one uncited sentence: how this work differs (it verifies data "
        "and splits and tests a physical relation, not a classifier, under leave-family-out folds).")),
    "method": ("about 330 words, three bold run-in paragraphs", (
        "Read only METHOD.md lines 34-62 (data), 123-205 (plan, families, revision R1) and results/paper/numbers_full.json (n_slow); nothing else is needed. \\textbf{Data.} from METHOD.md §2-§3 and AGENTS.md §3: 7,438 axisymmetric GR simulations, 3 progenitors "
        "(15, 27, 40 Msun), 18 EOS, rotation profiles with A and Omega_0 ranges, simulations missing, 30 parameters "
        "and the strain D h_+ sampled at the rate in METHOD.md; slow-regime counts per progenitor (numbers_full.json "
        "n_slow). Cite richers2017 for the 18 EOS if a passage supports it. \\textbf{Families.} the 10 families of "
        "METHOD.md §9 (R1), each led by one distinguishable EOS: list them; three pairings follow "
        "abylkairov2025_distance (cite with passage if supported). Then copy EXACTLY, as the author's statement: "
        "\\written{}\nthe remaining four reflect the author's earlier classification work.\nthen "
        "\\generated[<your model name>]{} again. \\textbf{Evaluation.} per progenitor and seed, families shuffled and "
        "dealt two per fold (five folds), least-squares line on four folds, evaluated on the fifth, R_x pooled over "
        "the five test folds; also six folds of three single EOS (leave-EOS-out) and a naive six-fold split over "
        "simulations; the method was committed before the first run and the switch to families recorded as a dated "
        "revision before its first run, after the leave-EOS-out result was known (METHOD.md §8-§9).")),
    "verification": ("about 380 words, five bold run-in paragraphs", (
        "From METHOD.md §4-§6 and §9 and results/hw2/verifier_full.txt. \\textbf{Data contract.} what the 14 rules "
        "C1-C14 fix (columns, types, units, key, grid, rotation rescaling, identities, ranges, revision MD5, strain "
        "alignment, time grid, strain-minimum bound); all hold on the full data; the 1% tolerance of C14 and why. "
        "\\textbf{Strength.} for every rule a corrupted copy (mutation test) is rejected and the clean copy passes; "
        "give examples of corruptions from METHOD.md. \\textbf{Physical properties.} P1-P7 in words; all hold. "
        "\\textbf{Splits and statistics.} property tests on generated inputs and real labels; the family map; t "
        "distribution, paired test and Holm reproduce tabulated values. \\textbf{Caught errors.} the injected error "
        "(split over rows instead of groups): number of failed checks and that the experiment refused to run; the "
        "real bug found by the staged plan (METHOD.md §9); and that leave-EOS-out folds split families in 28 of 30 "
        "test folds. Say how many checks the verifier runs (verifier_full.txt).")),
    "experiment": ("about 330 words, 3 paragraphs; the table and figure already exist", (
        "Experiment results. Paragraph 1: what is varied (predictor, progenitor, 5 seeds) and fixed (regime, linear "
        "model, fold scheme); refer to Table~\\ref{tab:main} (held-out errors) and Figure~\\ref{fig:scatter} "
        "(amplitude vs T/|W| and vs Omega_0 for 27 Msun). Do not write the table or figure. Paragraph 2: on unseen "
        "families (experiment_full_family.md) the relative error reduction per progenitor (derived: 1 - "
        "R_beta/R_Omega0, say so), the Holm-adjusted p-values, intervals vs zero, |d| vs delta; claim accepted for "
        "every progenitor; same decision with leave-EOS-out folds (experiment_full.md). Explain with the correlations "
        "of the fits (numbers_full.json fit_beta_ic_b.r and fit_omega_0.r for progenitor 27) why: Omega_0 ignores "
        "differential rotation A, T/|W| at bounce absorbs it. Paragraph 3: family vs leave-EOS-out folds: change of "
        "the mean difference (derived) and of the seed spread of R_beta; the naive row split (numbers_full.json "
        "rows) is lower and has a much smaller seed spread: optimistic and overconfident (give derived percentages "
        "or ratios and say how). One sentence linking to the literature: the linear dependence on T/|W| in the slow "
        "regime reported by Richers et al. (cite richers2017 with passage).")),
    "limitations": ("about 230 words, one paragraph", (
        "Limitations, from METHOD.md §10 and §11: the contract checks internal consistency, not the physics of the "
        "simulations (axisymmetry, neutrino treatment, resolution); properties are necessary conditions only; errors "
        "below the bounds and the 1% tolerance pass; one code, one rotation law, 18 EOS, so 'unseen' means unseen "
        "among these families; four of ten family assignments rest on the author's earlier work; the family protocol "
        "was adopted after the leave-EOS-out result (a robustness check, not a blind test); seeds sample only the "
        "fold assignment; simple baseline (Omega_0 with A would narrow the gap); predictive, not causal. For the "
        "agent comparison: one pass per model, a single grader, 9 questions, different quantizations, two models not "
        "run.")),
    "reproducibility": ("about 150 words", (
        "Reproducibility: code, method, results and an 810-simulation fragment of the data are in the attached "
        "archive and in \\anonymized{the repository \\url{https://github.com/sultan11th/ccsn-gw-env}, tag "
        "\\texttt{paper}} (copy this command exactly). Commands (in \\texttt{}): the verifier "
        "python3 -m unittest discover -s checks (number of checks from verifier_full.txt, Python version and "
        "standard library only from results/hw2/ENVIRONMENT.txt if stated), python3 scripts/amp_experiment.py full "
        "--group family, python3 scripts/paper_numbers.py, python3 scripts/model_trial.py and "
        "python3 scripts/selection_table.py for the agent comparison. Seeds fixed in code. On the fragment the "
        "decision is the same; give the fragment differences from results/hw2/experiment_fragment_family.md.")),
    "conclusion": ("about 150 words, one paragraph", (
        "Conclusion: on a verified dataset of 7,438 simulations, T/|W| predicts the bounce amplitude on unseen EOS "
        "families with held-out error ranges for T/|W| and Omega_0 and the difference range (experiment_full_family.md); "
        "grouping 18 EOS into 10 families closes a leak left by leave-EOS-out; the naive split is optimistic and "
        "overconfident; a locally run agent chosen by a pre-registered comparison wrote the text, checked "
        "automatically for numbers and citations. Next step: the same verifier and leave-family-out protocol for EOS "
        "classification, where the leak matters most.")),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.8-27b")
    ap.add_argument("sections", nargs="*")
    a = ap.parse_args()
    LOG.mkdir(parents=True, exist_ok=True)
    checks_path = LOG / os.environ.get("CHECKS_FILE", "checks.json")
    checks = json.loads(checks_path.read_text()) if checks_path.exists() else {}
    for name in a.sections or SECTIONS:
        words, content = SECTIONS[name]
        task = COMMON.format(name=name, words=words) + content
        out = ROOT / "paper" / "sections" / f"{name}.tex"
        out.unlink(missing_ok=True)
        t0 = dt.datetime.now()
        r = subprocess.run([sys.executable, "src/agent.py", "--backend", "local", "--model", a.model, "run", task],
                           cwd=ROOT, capture_output=True, text=True, timeout=2400, env=dict(os.environ))
        transcript = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", r.stdout + "\n" + r.stderr)
        (LOG / f"{name}.txt").write_text(f"TASK: {task}\n\n{transcript}", encoding="utf-8")
        c = {"seconds": round((dt.datetime.now() - t0).total_seconds()), "exit": r.returncode, "written": out.exists()}
        if out.exists():
            body = out.read_text(encoding="utf-8")
            cc = citecheck.check(transcript + "\n" + body)
            c.update({"words": len(re.sub(r"(?<!\\)%.*", "", body).split()), "numbers_not_found": numcheck.check(out),
                      "cites": sorted(set(re.findall(r"\\cite[pt]?\{([^}]*)\}", body))),
                      "invalid": cc["invalid"], "unsearched": cc["unsearched"], "tex_unknown": cc["tex_unknown"]})
        checks[name] = c
        checks_path.write_text(json.dumps(checks, indent=1) + "\n", encoding="utf-8")
        print(name, json.dumps(c), flush=True)


if __name__ == "__main__":
    main()
