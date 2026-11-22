"""Numbers, table and figure data of the paper (paper/paper.tex).

    python3 scripts/paper_numbers.py [--data DIR]

Writes results/paper/numbers_<revision>.json and, for the figure, paper/figures/amp_s27.csv.
Fold schemes, per progenitor, both predictors, seeds 0-4 (METHOD.md §7 and revision R1):
  rows    naive shuffled 6-fold over simulations (EOS leak into training; diagnostic only)
  eos     6 folds of 3 EOS (METHOD.md §7)
  family  5 folds of 2 EOS families (METHOD.md §9, R1)
Standard library only.
"""
import argparse
import csv
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import ccsn_contract as cc  # noqa: E402
from hw2lib import EOS_FAMILY, group_kfold, ols, paired_t, rmse  # noqa: E402

PROGENITORS, SEEDS, REGIME = (15, 27, 40), (0, 1, 2, 3, 4), (0.02, 0.06)
PREDICTORS = ("beta_ic_b", "omega_0")


def row_kfold(n, k, seed):
    """Naive k-fold over rows (what the verifier rejects): ignores the EOS."""
    order = list(range(n))
    random.Random(seed).shuffle(order)
    fold_of = {i: j % k for j, i in enumerate(order)}
    return [([i for i in range(n) if fold_of[i] != f], [i for i in range(n) if fold_of[i] == f]) for f in range(k)]


def folds(rows, scheme, seed):
    if scheme == "rows":
        return row_kfold(len(rows), 6, seed)
    if scheme == "eos":
        return group_kfold([r["eos"] for r in rows], 6, seed)
    return group_kfold([EOS_FAMILY[r["eos"]] for r in rows], 5, seed)


def cv_rmse(rows, x, fl):
    y, yh = [], []
    for train, test in fl:
        a, b = ols([rows[i][x] for i in train], [rows[i]["delta_dh"] for i in train])
        y += [rows[i]["delta_dh"] for i in test]
        yh += [a + b * rows[i][x] for i in test]
    return rmse(y, yh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data")
    a = ap.parse_args()
    d = cc.data_dir(a.data)
    rev = cc.revision(d) or "unknown"
    rows = cc.load(d)
    out = {"data": rev, "n_runs": len(rows), "per_progenitor": {}}
    for p in PROGENITORS:
        sel = [r for r in rows if r["progenitor_mass"] == p and REGIME[0] <= r["beta_ic_b"] <= REGIME[1]]
        res = {"n_slow": len(sel)}
        for scheme in ("rows", "eos", "family"):
            per = {x: [cv_rmse(sel, x, folds(sel, scheme, s)) for s in SEEDS] for x in PREDICTORS}
            dvals = [b - o for b, o in zip(per["beta_ic_b"], per["omega_0"])]
            t = paired_t(dvals)
            res[scheme] = {x: {"mean": statistics.fmean(v), "sd": statistics.stdev(v)} for x, v in per.items()}
            res[scheme]["d"] = {"mean": t["mean"], "sd": t["sd"], "ci": list(t["ci"])}
        # fraction of EOS-grouped test folds whose EOS family also appears in training
        split = total = 0
        for s in SEEDS:
            for train, test in folds(sel, "eos", s):
                total += 1
                split += bool({EOS_FAMILY[sel[i]["eos"]] for i in train} & {EOS_FAMILY[sel[i]["eos"]] for i in test})
        res["eos_folds_with_family_in_train"] = [split, total]
        # full-sample fits (description of the figure)
        for x in PREDICTORS:
            xs, ys = [r[x] for r in sel], [r["delta_dh"] for r in sel]
            a0, b0 = ols(xs, ys)
            res[f"fit_{x}"] = {"a": a0, "b": b0, "r": statistics.correlation(xs, ys)}
        out["per_progenitor"][str(p)] = res
        if p == 27:
            fig = ROOT / "paper" / "figures" / f"amp_s27{'' if rev == 'full' else '_' + rev}.csv"
            fig.parent.mkdir(parents=True, exist_ok=True)
            with open(fig, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["beta", "omega0", "A", "dh"])
                for r in sel:
                    w.writerow([f"{r['beta_ic_b']:.5f}", f"{r['omega_0']:.2f}", int(r["A"]), f"{r['delta_dh']:.3f}"])
    dst = ROOT / "results" / "paper" / f"numbers_{rev}.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for p, r in out["per_progenitor"].items():
        print(f"s{p} (n={r['n_slow']}): " + "; ".join(
            f"{s}: beta {r[s]['beta_ic_b']['mean']:.2f}±{r[s]['beta_ic_b']['sd']:.2f}, "
            f"omega {r[s]['omega_0']['mean']:.2f}±{r[s]['omega_0']['sd']:.2f}, d {r[s]['d']['mean']:.2f}±{r[s]['d']['sd']:.2f}"
            for s in ("rows", "eos", "family")) + f"; split {r['eos_folds_with_family_in_train']}"
              + f"; r(beta)={r['fit_beta_ic_b']['r']:.3f} r(omega)={r['fit_omega_0']['r']:.3f}")
    print(f"-> {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
