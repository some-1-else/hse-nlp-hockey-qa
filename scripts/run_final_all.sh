#!/usr/bin/env bash
# Финальный test: только по отдельному разрешению. Повторный запуск продолжает те же run-id.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
PY="$PWD/.venv/bin/python"
[ -x "$PY" ] || { echo 'Не найден Python в .venv' >&2; exit 1; }
BASE="$PWD/experiments/runs/final-v1"
mkdir -p "$BASE"
LOCK="$BASE/.lock"
mkdir "$LOCK" 2>/dev/null || { echo "Запуск уже выполняется или осталась блокировка: $LOCK" >&2; exit 1; }
trap 'rmdir "$LOCK"' EXIT
export BENCH_STRICT_RUN=1
export BENCH_RUNS_DIR="$BASE"
export BENCH_LLM_CACHE_DIR="$BASE/cache"
export BENCH_USAGE_LOG="$BASE/usage.jsonl"
export HF_HUB_OFFLINE=1
exec > >(tee -a "$BASE/run.log") 2>&1

# Каталог не генерирует ответы; проверяем только модели, нужные семи ассистентам и судье.
"$PY" - <<'PY'
import json, os, urllib.request, urllib.error
from pathlib import Path
from src.benchmark.config import load_dotenv, llm_config
from src.benchmark.corpus import sha256_file
load_dotenv()
cfg = llm_config('judge')
if cfg.api != 'ollama' or cfg.base_url != 'https://ollama.com' or cfg.model != 'gemma4:31b':
    raise SystemExit('Нужны Ollama Cloud и согласованный судья gemma4:31b')
if not os.environ.get('OLLAMA_API_KEY') and not os.environ.get('OLLAMA_API_KEY_FILE'):
    raise SystemExit('Нет ключа ассистентов')
if not os.environ.get('BENCH_LLM_API_KEY'):
    raise SystemExit('Нет ключа судьи')
encoder = Path(os.environ.get('HOCKEY_E5_DIR', ''))
if not all((encoder / n).is_file() for n in ('tokenizer.json', 'model_qint8_avx512_vnni.onnx')):
    raise SystemExit('Не найдены локальные файлы закреплённого E5')
corpus, release = Path('data/processed'), Path('data/benchmark/v1')
manifest = json.loads((release / 'manifest.json').read_text(encoding='utf-8'))
for name, key in (('manifest.json', 'manifest_sha256'), ('documents.jsonl', 'documents_sha256'),
                  ('chunks.jsonl', 'chunks_sha256')):
    if sha256_file(corpus / name) != manifest['corpus'][key]:
        raise SystemExit('Корпус не соответствует benchmark: ' + name)
for name, expected in manifest['files_sha256'].items():
    if sha256_file(release / name) != expected:
        raise SystemExit('Хеш benchmark не совпадает: ' + name)
req = urllib.request.Request('https://ollama.com/api/tags', headers={'Authorization': 'Bearer ' + cfg.api_key})
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        names = {m.get('name') or m.get('model') for m in json.load(resp).get('models', [])}
except (urllib.error.URLError, TimeoutError, ValueError):
    raise SystemExit('Ошибка API при проверке каталога; запуск остановлен')
required = {'gpt-oss:20b', 'gpt-oss:120b', 'gemma4:31b'}
missing = required - names
if missing:
    raise SystemExit('Нет моделей в каталоге: ' + ', '.join(sorted(missing)))
print('Каталог моделей проверен')
PY

run_one () {
  local spec="$1" id="$2"
  echo "== $id =="
  "$PY" -m src.benchmark run --assistant "$spec" --id "$id" --final --run-id "final-v1-$id"
}
run_one src.assistants:BM25Assistant bm25
run_one src.assistants:DenseAssistant dense
run_one src.assistants:HybridAssistant hybrid
run_one src.assistants:RerankAssistant rerank
run_one src.assistants:RoutedAssistant routed
run_one src.assistants:SmallBaseline llm-small
run_one src.assistants:LargeBaseline llm-large
"$PY" -m src.benchmark summarize --runs "$BASE" --out "$BASE/results" --split test
echo "Готово: $BASE/results/summary.md"
