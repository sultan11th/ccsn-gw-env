#!/usr/bin/env bash
# Сценарий «генератор — критик» без участия человека (ДЗ 3; основа — scenario/run_scenario.sh стартового набора).
#
#   bash scenario/run_scenario.sh                         # обычный запуск
#   tmux new -d -s hw3 'bash scenario/run_scenario.sh'    # запуск, который переживает обрыв связи
#   tmux attach -t hw3                                    # вернуться к сеансу
#   bash scenario/run_scenario.sh --reset                 # начать заново (удаляет bus/ и состояние)
#
# Роли — агент проекта (Goose, src/agent.py) на локальной модели Qwen3.8-27B (vLLM, http://localhost:8000)
# с инструментом MCP check_numbers (tool/ccsn_tools_mcp.py). Роли по очереди пишут на шину bus/:
# генератор — draft_N.md, критик — review_N.md. Сценарий останавливается, когда критик принял черновик
# или исчерпаны раунды. Состояние — в scenario/state: прерванный сценарий продолжается с прерванного шага.
set -u
cd "$(dirname "$0")/.."

MODEL="${MODEL:-qwen3.8-27b}"
MAX_ROUNDS="${MAX_ROUNDS:-3}"
BUS=bus
LOG=scenario/journal.log
STATE=scenario/state
export LOCAL_MODEL="$MODEL" MAX_OUTPUT_TOKENS="${MAX_OUTPUT_TOKENS:-16384}" TOKEN_BUDGET="${TOKEN_BUDGET:-600000}"

if [ "${1:-}" = --reset ]; then rm -rf "$BUS" "$STATE" "$LOG" scenario/run_*.log; fi
mkdir -p "$BUS"

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$LOG"; }
sha() { sha256sum "$1" 2>/dev/null | cut -c1-16; }

# запись на шину регистрируется с контрольной суммой: по ней видно, кто и когда что написал
register() {
  local role="$1" file="$2"
  if [ -f "$file" ]; then
    printf '%s | %s | %s | sha256 %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$role" "$file" "$(sha "$file")" >> "$BUS/INDEX.md"
  else
    log "ошибка: роль «$role» не записала $file"
  fi
}

role() {   # role <имя> <раунд>
  local name="$1" round="$2" prev=$(( $2 - 1 )) rc out="scenario/run_${1}_${2}.log"
  local prompt; prompt="$(sed -e "s/{round}/$round/g" -e "s/{prev}/$prev/g" "scenario/roles/$name.md")"
  log "раунд $round: $name начал"
  python3 src/agent.py --backend local --no-diary run "$prompt" > "$out" 2>&1
  rc=$?
  log "раунд $round: $name закончил, код $rc; токены: $(grep -o '[0-9,]* prompt + [0-9,]* completion tokens' "$out" | tail -1)"
}

if ! curl -sf "${LOCAL_URL:-http://localhost:8000}/v1/models" > /dev/null; then
  log "ошибка: сервер модели не отвечает (${LOCAL_URL:-http://localhost:8000}); запустите vllm serve (README)"
  exit 2
fi

round=1; step=generator
if [ -f "$STATE" ]; then
  read -r round step < "$STATE"
  [ "$round" = done ] && { log "сценарий уже завершён: $step"; exit 0; }
  log "продолжение после остановки: раунд $round, шаг $step"
else
  log "начало сценария: модель $MODEL (локально, vLLM), раундов не больше $MAX_ROUNDS"
fi

while [ "$round" -le "$MAX_ROUNDS" ]; do
  draft="$BUS/draft_$round.md" review="$BUS/review_$round.md"
  if [ "$step" = generator ]; then
    role generator "$round"
    register генератор "$draft"
    step=critic; echo "$round $step" > "$STATE"
  fi
  before="$(sha "$draft")"
  role critic "$round"
  register критик "$review"
  [ "$(sha "$draft")" = "$before" ] || log "раунд $round: ошибка: критик изменил черновик"
  # контроль сценария (не влияет на вердикт): тот же инструмент без агента
  log "раунд $round: контроль check_numbers: $(python3 tool/ccsn_tools_mcp.py --check "$draft" 2>/dev/null | grep -o '"findings": [0-9]*')"
  if head -1 "$review" 2>/dev/null | grep -q '^ВЕРДИКТ: принято'; then
    log "итог: черновик принят в раунде $round"
    echo "done принято в раунде $round" > "$STATE"
    exit 0
  fi
  log "раунд $round: критик отклонил черновик"
  round=$(( round + 1 )); step=generator; echo "$round $step" > "$STATE"
done
log "итог: раунды исчерпаны, черновик не принят"
echo "done не принят за $MAX_ROUNDS раундов" > "$STATE"
exit 1
