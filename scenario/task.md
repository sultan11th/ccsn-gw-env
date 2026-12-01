# Scenario task

Write a short plain-language summary of the main experiment (claim H, METHOD.md §7 and §9) for
the README, in English. It goes to the bus file named in your role instructions.

Requirements:
1. 5–8 sentences of plain text (no tables, no lists, no headings).
2. It must state these four findings, per progenitor (15, 27 and 40 M☉):
   - on the family-grouped folds the held-out RMSE of the T/|W| model and of the Ω₀ baseline
     (`results/hw2/experiment_full_family.md`, table "Mean RMSE");
   - the decision of the rule: the mean paired difference |d| against the threshold δ
     (same file, table "Paired difference"), and that the claim is accepted;
   - the leave-EOS-out folds give the same decision (`results/hw2/experiment_full.md`);
   - a naive row split is optimistic: its T/|W| RMSE (`results/paper/numbers_full.json`,
     key `per_progenitor.<15|27|40>.rows.beta_ic_b.mean`) is lower than on the family folds.
3. Every number is copied or rounded from these three files. Round to two decimals at most.
   Do not compute new percentages, ratios or differences.
   Read the JSON with `python3 -c "import json; ..."` printing only the keys you need.

The critic accepts the summary only if the project's number check finds no number outside
these files, the sentence count is 5–8 and all four findings are stated correctly.
