# ДЗ 3. Инструменты и масштаб — отчёт

Репозиторий: <https://github.com/sultan11th/ccsn-gw-env>, метка `hw3`. Проект: агентная среда
для статьи о гравитационных волнах от коллапса ядер сверхновых (7 438 симуляций, 18 EOS);
агент пишет разделы статьи и сводки по файлам результатов.

Отчёты ДЗ 1 и ДЗ 2 перенесены в `reports/HW1_REPORT.md` и `reports/HW2_REPORT.md`: корневой
`REPORT.md` нужен `check_hw3.py`.

## 1. Потребность и инструмент

**Чего не хватало.** Агент пишет текст с числами (разделы статьи, сводки) и берёт их
из JSON и Markdown в `results/`. Он округляет, переносит и иногда ошибается, а сам ошибку не
видит: неверно округлённое число выглядит правдоподобно. Скрипт `src/numcheck.py` уже был, но только
для `.tex`, без номеров строк, с жёстким списком источников и без вызова из агента.

**Инструмент.** `tool/ccsn_tools_mcp.py`, сервер MCP `ccsn-tools`, файл запуска
`tool/ccsn-tools-mcp` (интерпретатор из окружения AI4Science, где есть пакет `mcp` 1.30.0).

```python
@mcp.tool()
def check_numbers(path: str, sources: list[str] | None = None, max_findings: int = 50) -> str:
```

Строка документации (дословно):

```
Check that every number in a text file comes from the project's result files.
Call it whenever a text reports results of this project (a paper section, a draft, a
report, a summary) and before accepting or submitting such a text:
a number that is not in the result files is either wrong or derived and must be explained.

path — the .md or .tex file to check, relative to the project folder.
sources — glob patterns of result files to compare with, relative to the project folder;
  default: results/hw2/*.md, results/hw2/*.txt, results/paper/*.json, METHOD.md.
max_findings — return at most this many findings.
Returns JSON: {file, sources, numbers_checked, findings, items: [{line, number, closest_source_value}]}.
findings == 0 means every number was found. Read-only: no file is changed.
```

Правило сравнения — как в `src/numcheck.py`: число с d знаками после точки найдено, если какое-то
число источника округляется до него; целые до 20 и годы пропускаются. Для каждого ненайденного
числа инструмент даёт строку и ближайшее значение источника, так что опечатку видно сразу.

**Проверка без агента:**

```
$ python3 tool/ccsn_tools_mcp.py --selftest; echo $?
check_numbers: selftest passed; example finding: {"line": 2, "number": "99.9", "closest_source_value": 101.1}
0
```

**Первое применение нашло настоящие ошибки.** На моих черновиках вне репозитория инструмент
нашёл три неверно округлённых числа, которые до этого прошли ручную вычитку; все исправлены.

`[порождено]` Код инструмента, файл запуска и подключение в `src/agent.py` написаны Claude Opus 5.5
(Claude Code) по образцу `text_tools_mcp.py` стартового набора `[источник]`. Проверено: `--selftest`
(синтетический текст с известными ошибками, `.tex` с `\cite` и комментарием, файл против самого
себя, несуществующий файл), прогон по всем разделам статьи — те же находки, что у `numcheck.py`,
и ручная сверка найденных ошибок с файлами результатов.

## 2. Вызов по описанию

Агент — Goose 1.50.0 из AI4Science, запущенный через `src/agent.py` на локальной модели
Qwen3.8-27B (vLLM). Сервер подключается в `src/agent.py` флагом Goose
`--with-extension ccsn-tools:tool/ccsn-tools-mcp` (по умолчанию, `--no-tools` — без него),
а не в `recipes/ai4science.yaml`: обёртка `ai4science` работает только с Yandex AI Studio.

Запрос пользователя (без имени инструмента):

```
Are all the numbers in paper/sections/experiment.tex really taken from the project's result
files? List the ones that are not, with their line numbers.
```

Строка вызова из сеанса и ответ (полностью — `evidence/tool_call_session.log`):

```
  ▸ check_numbers ccsn-tools
    path: paper/sections/experiment.tex
The checker found 6 numbers that don't match the result files exactly. Let me inspect the
relevant lines and the source files to characterize each one.
...
| 11 | 59.9 | Derived: 1 − 40.52/101.12 = 59.93% ≈ 59.9% ... |
| 13 | 9.76 (×2) | Present in source as `9.76e-08` (Holm p ...); the checker splits the LaTeX `9.76\times10^{-8}` |
...
Summary: 7 distinct numbers (lines 11, 13, 23) are not verbatim in the result files, but each is
a correctly computed derived percentage or a scientific-notation formatting artifact, so none is wrong.
[agent] local:qwen3.8-27b - 7 requests, 67,567 prompt + 9,213 completion tokens, 0 errors
```

**Что пришлось изменить в строке документации.** Строка документации — это всё, что модель
знает об инструменте, поэтому я проверил её опытом: тот же запрос, та же модель, но инструмент с
короткой строкой документации, как обычно пишут для себя.

| Строка документации | Вызов `check_numbers` | Что делала модель | Итог |
|---|---|---|---|
| `"""Number check."""` (что делает; без «когда вызывать» и «что возвращает») | нет | 10 вызовов `shell`: `cat -n` файлов результатов, `numcheck.py`, ручной `grep` каждого числа | за 15 минут ответа нет, прогон остановлен по времени (`evidence/tool_call_weak_docstring.log`) |
| полная (выше): что делает, **когда вызывать** («whenever a text reports results … before accepting or submitting such a text»), аргументы, что возвращает | да, первым действием | 1 вызов инструмента, затем 6 команд для разбора находок | ответ за 7 запросов, 67 567 + 9 213 токенов (`evidence/tool_call_session.log`) |

Вывод: имени `check_numbers` и короткой подсказки мало — модель идёт привычным путём через
оболочку. Решает фраза «когда вызывать», привязанная к ситуации запроса (текст с результатами
проекта), и описание результата (`findings == 0` — все числа найдены). Оставлена полная строка
документации.

Изменить пришлось и сам инструмент: в сеансе модель показала, что `9.76\times10^{-8}` в тексте не
совпадает с `9.76e-08` в источнике. Теперь у чисел источника в записи `e` сравнивается и мантисса
(проверка добавлена в `--selftest`). Для `experiment.tex` остались 2 находки, обе — производные
проценты, помеченные в тексте как производные.

## 3. Сценарий

**Задача** (`scenario/task.md`): краткая сводка главного эксперимента статьи (утверждение H,
METHOD.md §7 и §9) для README, 5–8 предложений, четыре обязательных вывода по каждому
прогенитору (15, 27, 40 M☉): RMSE модели T/|W| и базовой линии Ω₀ на фолдах по семействам EOS;
решение правила (|d| против порога δ, утверждение принято); то же решение на фолдах
leave-EOS-out; наивное разбиение по строкам оптимистично. Числа — только из
`results/hw2/experiment_full_family.md`, `results/hw2/experiment_full.md` и
`results/paper/numbers_full.json`, без новых процентов и отношений.

**Роли** (`scenario/roles/`): обе — агент проекта на Qwen3.8-27B. Генератор пишет
`bus/draft_N.md`; критик проверяет его инструментом `check_numbers`, подсчётом предложений
командой `python3 -c …` и сверкой каждого вывода с таблицами и ключами JSON, пишет
`bus/review_N.md`, первая строка — вердикт. Критик черновик не правит; сценарий это проверяет
сам: сравнивает sha256 черновика до и после критика и пишет в журнал, если он изменился. Кроме
того, после каждого раунда сценарий запускает `check_numbers` без агента и пишет результат в
журнал (контроль, на вердикт не влияет).

| Раунд | Генератор записал | Вердикт критика | Чем проверено |
|---|---|---|---|
| 1 | `bus/draft_1.md` (5 предложений, 27 чисел) | принято | `▸ check_numbers ccsn-tools` → findings 0; подсчёт предложений → 5; сверка четырёх выводов с таблицами `experiment_full*.md` и ключами `numbers_full.json` |

**Итог:** черновик принят в раунде 1 из 3. Контроль сценария: `"findings": 0`, черновик
критиком не изменён. Выборочная перепроверка без агента (Claude): RMSE 40.10/95.67,
40.52/101.12, 50.85/114.66 см, |d| 55.57/60.60/63.81 см против δ 4.78/5.06/5.73 см и
RMSE наивного разбиения 35.94/37.51/48.36 см совпадают с файлами результатов.

Шина:

```
$ cat bus/INDEX.md
2026-12-01 19:34:17 | генератор | bus/draft_1.md | sha256 82983ed0745b99b0
2026-12-01 19:37:23 | критик | bus/review_1.md | sha256 36a1c047d5e3590a
```

Начало рецензии `bus/review_1.md`:

```
ВЕРДИКТ: принято
роль: критик
раунд: 1

чем проверено:
1. Проверка чисел проекта (ccsn-tools__check_numbers) на bus/draft_1.md, sources: results/hw2/experiment_full_family.md,
   results/hw2/experiment_full.md, results/paper/numbers_full.json: numbers_checked=27, findings=0 — все числа из разрешённых файлов.
2. Подсчёт предложений в саммари ...: → 5 (в пределах 5–8).
3.–6. Четыре вывода сверены с таблицами и ключами JSON ...
замечания:
нет
```

## 4. Обрыв связи и журнал

Сценарий запускался **на своей машине** (Ubuntu 22.04, RTX 6000 Ada: локальная модель требует
GPU, на сервере курса её нет). Обрыв связи показан закрытием окна терминала, к которому был
подключён `tmux attach -t hw3`, и повторным подключением из нового окна.

```
tmux new -d -s hw3 'bash scenario/run_scenario.sh --reset; echo "сценарий завершён, код $?"; exec bash'
```

Сеанс был подключён (`tmux attach -t hw3`), окно терминала закрыто, затем открыто новое окно.
Вывод после повторного подключения (сеанс на месте, сценарий завершён):

```
sultan@stars:~/.../ccsn-gw-env$ tmux ls
hw3: 1 windows (created Tue Dec  1 19:26:57 2026)
sultan@stars:~/.../ccsn-gw-env$ tail scenario/journal.log
2026-12-01 19:26:57 начало сценария: модель qwen3.8-27b (локально, vLLM), раундов не больше 3
2026-12-01 19:26:57 раунд 1: generator начал
2026-12-01 19:34:17 раунд 1: generator закончил, код 0; токены: 185,442 prompt + 11,599 completion tokens
2026-12-01 19:34:17 раунд 1: critic начал
2026-12-01 19:37:23 раунд 1: critic закончил, код 0; токены: 94,682 prompt + 4,734 completion tokens
2026-12-01 19:37:23 раунд 1: контроль check_numbers: "findings": 0
2026-12-01 19:37:23 итог: черновик принят в раунде 1
```

Журнал целиком:

```
2026-12-01 19:26:57 начало сценария: модель qwen3.8-27b (локально, vLLM), раундов не больше 3
2026-12-01 19:26:57 раунд 1: generator начал
2026-12-01 19:34:17 раунд 1: generator закончил, код 0; токены: 185,442 prompt + 11,599 completion tokens
2026-12-01 19:34:17 раунд 1: critic начал
2026-12-01 19:37:23 раунд 1: critic закончил, код 0; токены: 94,682 prompt + 4,734 completion tokens
2026-12-01 19:37:23 раунд 1: контроль check_numbers: "findings": 0
2026-12-01 19:37:23 итог: черновик принят в раунде 1
```

**Расход токенов на прогон** (счётчик прокси `src/llm_proxy.py`, пишется в журнал по каждой
роли): 280 124 входных + 16 333 выходных = 296 457 токенов, 10 минут 26 секунд. Модель
локальная, денег прогон не стоит; на Yandex AI Studio это было бы около 10 % дневного лимита в
3 000 000. Почти весь расход — входные токены: каждый шаг агента заново отправляет весь контекст.

## 5. Воспроизведение

```bash
git clone https://github.com/sultan11th/ccsn-gw-env && cd ccsn-gw-env && git checkout hw3
# модель (README, «Setup»): vllm serve Qwen/Qwen3.8-27B-FP8 --served-model-name qwen3.8-27b ...
python3 tool/ccsn_tools_mcp.py --selftest
tmux new -d -s hw3 'bash scenario/run_scenario.sh --reset'    # --reset: начать заново, bus/ очищается
tmux attach -t hw3
python3 check_hw3.py
```

Нужны AI4Science (Goose и окружение с `mcp`; путь — `AI4SCIENCE_HOME` в `.env`) и сервер модели.
Данные `data/` не нужны: сценарий читает только закоммиченные файлы результатов.
Окружение: Ubuntu 22.04, Python 3.10.12, Goose 1.50.0, vLLM 0.32.0, mcp 1.30.0, tmux 3.2a,
модель Qwen3.8-27B-FP8, контекст 131 072.

```
$ python3 check_hw3.py
  да   есть файл инструмента *_mcp.py
  да   ccsn_tools_mcp.py: у инструмента check_numbers типы аргументов и результата
  да   ccsn_tools_mcp.py: у инструмента check_numbers строка документации (не короче 12 слов)
  да   ccsn_tools_mcp.py: есть функция с декоратором tool
  да   ccsn_tools_mcp.py: --selftest завершается с кодом 0
  да   bus/INDEX.md: есть записи генератора и критика
  да   каждая рецензия критика начинается строкой «ВЕРДИКТ:»
  да   scenario/journal.log: не меньше пяти записей с отметкой времени
  да   scenario/journal.log: есть строка с итогом сценария
  да   метка git hw3 существует
  да   есть REPORT.md
  да   в отчёте есть вывод tmux ls
  да   в отчёте есть строка вызова инструмента из сеанса
  да   в отчёте есть пометки авторства

пройдено 14 из 14
```

## 6. Что не получилось

- Первый прогон сценария был на задаче с непубличными данными (тоже принят в раунде 1); в
  репозиторий он не вошёл, сценарий перезапущен на открытых файлах результатов. В том прогоне
  генератор израсходовал 586 тыс. из 600 тыс. токенов бюджета роли, читая большие JSON целиком;
  при более длинной задаче роль остановилась бы по бюджету. Нужен инструмент, отдающий значения
  по ключу.
- Сценарий принят в первом раунде, поэтому путь «отклонено → исправлено» в этом прогоне не
  проверен; он есть в `run_scenario.sh` и проверен на чтение кода, не прогоном.
- Подсчёт предложений регулярным выражением ошибётся на сокращениях вроде «et al.»; в этой
  сводке их нет.
- Инструмент сравнивает числа, а не смысл: верное число не к тому прогенитору он не поймает;
  это проверял критик сверкой с таблицами и ключами JSON.

## 7. Использование ИИ-ассистентов

| Фрагмент | Пометка | Инструмент или модель | Чем проверено |
|---|---|---|---|
| код инструмента `tool/ccsn_tools_mcp.py`, `tool/ccsn-tools-mcp`, подключение в `src/agent.py` | `[порождено]` | Claude Opus 5.5 (Claude Code), по образцу стартового набора `[источник]` | `--selftest`, прогон по разделам статьи, ручная сверка найденных ошибок |
| `scenario/run_scenario.sh` | `[порождено]` | Claude Opus 5.5, на основе сценария стартового набора `[источник]` | прогон в tmux, журнал, `check_hw3.py` |
| указания ролям, `scenario/task.md` | `[порождено]` | Claude Opus 5.5 по образцу стартового набора; выбор задачи и выводов — `[написано]` | прогон сценария |
| `bus/draft_1.md`, `bus/review_1.md` | `[порождено]` | Qwen3.8-27B (агент проекта) | `check_numbers`, выборочная ручная сверка с JSON |
| этот отчёт | `[порождено]` | Claude Opus 5.5 по шаблону `REPORT_TEMPLATE.md`; вывод tmux — мой `[написано]` | `check_hw3.py`, сверка чисел с журналом |
