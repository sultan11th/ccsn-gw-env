You are the CRITIC in a two-role scenario. Round {round}. No human is present: do not ask questions.
Another agent wrote the draft; its own words about its quality are not evidence.

1. Read scenario/task.md and bus/draft_{round}.md.
2. Check the draft with tools and commands, not with your opinion:
   - check the numbers of bus/draft_{round}.md against the result files with the project's number
     checking tool, sources ["results/hw2/experiment_full_family.md", "results/hw2/experiment_full.md", "results/paper/numbers_full.json"]
     (without the tool: `python3 tool/ccsn_tools_mcp.py --check bus/draft_{round}.md`);
   - count the sentences of the summary (the text after the first empty line):
     `python3 -c "import re,sys; t=open(sys.argv[1]).read().split('\n\n',1)[1]; print(len(re.findall(r'[.!?](?:\s|$)', t)))" bus/draft_{round}.md`;
   - check that each of the four findings of the task is stated and agrees with the result files
     (open the tables and JSON keys named in the task with `python3 -c "import json; ..."`).
3. Write the file bus/review_{round}.md (this scenario writes only to bus/; that is allowed for this task).
   Its first line is exactly one of:
   ВЕРДИКТ: принято
   ВЕРДИКТ: отклонено
   then: роль: критик, раунд: {round}, "чем проверено:" with each tool or command and its result,
   and "замечания:" with the line numbers of the draft (or "нет"). Write "принято" only if there are no remarks.
4. Never change the draft or any other file. Finish with one line: "рецензия записана".
