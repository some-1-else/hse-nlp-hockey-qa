# Hockey Rules QA — проект №3 по NLP

Учебный проект магистратуры ВШЭ ФТИАД. QA-ассистент отвечает на вопросы по официальной книге правил ИИХФ и регламентам КХЛ с указанием документа, редакции и страниц. Тему согласовал преподаватель. Целевая сдача — 9 декабря 2026 года.

Команда: Никита Судариков, Михаил Ротарь, Глеб Кругликов, Эльвина Гаряева.

[Исходные файлы команды](https://drive.google.com/drive/folders/1xiFE_WtYOyuCmw27830g7QFNaQf8V36c) · [Таблица проектов](https://docs.google.com/spreadsheets/d/1BXCuNJe1EYaVzGKxhJxYNtIN68j3ohuy4p6WiOQHImI/edit) · [Документы КХЛ](https://www.khl.ru/official/documents/)

## Начало работы

1. Получите доступ к приватному репозиторию и клонируйте его. Доступ к исходной папке Drive нужен для самостоятельной сборки и сверки с оригиналами.
2. Прочитайте [правила для агентов](AGENTS.md), [требования](REQUIREMENTS.md), [план](PROJECT_PLAN.md), [архитектуру](docs/architecture.md) и [контракты](docs/data_contracts.md).
3. После согласования своей зоны создайте тематическую ветку от `main`. Для блоков 2–4 доступны примеры форматов в контрактах. Полный корпус подключается через `data/processed/`.
4. Создайте локальный `.env` по `.env.example`, когда вашему блоку понадобятся настройки модели. Добавляйте ключи только локально.

## Структура

- `data/raw/`, `data/processed/` — исходники и результаты локальной обработки.
- `src/ingestion/`, `src/benchmark/`, `src/assistants/`, `src/app/` — четыре рабочих блока проекта.
- `docs/` — архитектура, контракты и отчёты.
- `experiments/` — конфигурации и результаты запусков.
- `tests/` — автоматические проверки.

Храните полные исходники, извлечённый текст и архив вне Git. Для передачи через закрытое хранилище сначала подтвердите право на обработку и распространение. В Git доступны код, манифест, схемы, агрегированные показатели и синтетические примеры.

## Подключить готовый корпус

После подтверждения права на передачу получите у ответственного за корпус архив `hockey-qa-corpus-v1.zip` через согласованный закрытый канал. Из корня checkout распакуйте архив в `data/processed/`. Парсинг PDF и установка PDFium для этого шага не требуются.

**Windows (PowerShell)**

```powershell
py -3.12 -m zipfile -e "путь\к\hockey-qa-corpus-v1.zip" data/processed
```

**macOS и Linux**

```bash
python3.12 -m zipfile -e "/путь/к/hockey-qa-corpus-v1.zip" data/processed
```

В `data/processed/` должны появиться `documents.jsonl`, `chunks.jsonl`, `positioned_pages.jsonl`, `quality.json` и `manifest.json`. Манифест из архива должен совпадать с `data/manifest.json` в Git. Проверяйте версию корпуса по этому манифесту. Уведомление на странице 3 книги правил ИИХФ ограничивает передачу и хранение текста в поисковой системе. До подтверждения прав архив остаётся у ответственного за корпус локально.

## Подключить бенчмарк

Наборы вопросов блока 2 содержат цитаты из PDF и, как корпус, передаются архивом `benchmark-v1-release.zip` через закрытый канал. Распакуйте его в корень checkout:

```bash
python3 -m zipfile -e "/путь/к/benchmark-v1-release.zip" .
```

Появятся `data/benchmark/v1/<набор>/{dev,test}.jsonl` и `manifest.json` с хэшем корпуса. Для настройки используйте только dev, test — для итогового прогона с `--final`. Интерфейс ассистента, метрики и команды запуска — в [docs/benchmark.md](docs/benchmark.md).

## Самостоятельная сборка корпуса

Используйте Python 3.12. Если у вас есть доступ и право обработки исходников, возьмите четыре PDF и `terms.jsonl` из исходной папки Drive. Положите файлы в `data/raw/`, переименовав PDF согласно полям `file_name` в [манифесте](data/manifest.json). Словарь сохраните как `terms.jsonl`. Строгая проверка SHA-256 обнаружит случайно выбранную редакцию или повреждённый файл.

Запустите из корня репозитория.

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ingestion.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m src.ingestion
```

**macOS и Linux**

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements-ingestion.txt
./.venv/bin/python -m unittest discover -s tests -v
./.venv/bin/python -m src.ingestion
```

Результат появляется в `data/processed/`. Можно задать `--manifest`, `--raw` и `--out`. Путь с пробелами заключайте в кавычки.

## Старт блоков 2–4

Из чистого checkout выполните `git switch main`, `git pull --ff-only` и создайте свою ветку через `git switch -c feature/имя-блока`. До подключения корпуса используйте синтетические записи из [контрактов](docs/data_contracts.md).

- **Блок 2.** Используйте `documents.jsonl`, `blocks` и физические страницы для эталонных ответов. Для вопросов по сложным таблицам сверяйте PDF и `positioned_pages.jsonl`.
- **Блок 3.** Используйте `chunks.jsonl` для индексов. Сохраняйте `chunk_id`, редакцию и физические страницы в найденных источниках. Настраивайте retrieval на dev-вопросах бенчмарка: `python3 -m src.benchmark run --assistant модуль:Класс --id имя`.
- **Блок 4.** Используйте примеры интерфейса и протокола прогона из [контрактов](docs/data_contracts.md). Прогоняйте 7 ассистентов на 5 наборах после фиксации конфигураций: `run ... --final`, затем `summarize --split test`.

[Результаты сверки и ограничения корпуса](docs/ingestion_report.md) · [Обезличенная статистика](docs/corpus_statistics.json)

## Итоговая версия

Приложение объединяет четыре блока: обработку PDF в структурированный корпус и чанки, пять наборов вопросов с оценкой, семь ассистентов и Streamlit-интерфейс. Реализованы BM25, dense E5-small, hybrid, hybrid с LLM-reranking, маршрутизация по документам и два LLM-бейзлайна. Архитектура и форматы описаны в [docs/architecture.md](docs/architecture.md), [docs/assistants.md](docs/assistants.md) и [docs/data_contracts.md](docs/data_contracts.md).

Для macOS или Linux установите Python 3.12 и зависимости:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-ingestion.txt -r requirements-assistants.txt -r requirements-app.txt
.venv/bin/python -m unittest discover -s tests -v
```

Запустите приложение из корня репозитория:

```bash
.venv/bin/streamlit run src/app/streamlit_app.py --server.address=127.0.0.1
```

Агрегированные итоговые таблицы читаются по умолчанию из [experiments/final_results/summary_long.csv](experiments/final_results/summary_long.csv). Для демонстрации ответов RAG подключите корпус согласно инструкции выше. Все генеративные модели вызываются через Ollama Cloud. Добавьте локально `OLLAMA_API_KEY` для ассистентов и `BENCH_LLM_API_KEY` для судьи в игнорируемый `.env`. Не передавайте ключи в Git. Генератор пяти RAG и малого бейзлайна — `gpt-oss:20b`, большого бейзлайна — `gpt-oss:120b`, судья финального test — `gemma4:31b`. Dense-варианты используют закреплённый локальный энкодер E5-small, который при первом использовании может скачиваться с Hugging Face; заранее скачанные файлы можно указать через `HOCKEY_E5_DIR`.

Для воспроизведения финального эксперимента помимо корпуса нужен локальный архив benchmark v1. Задайте в `.env` `BENCH_LLM_API=ollama`, `BENCH_LLM_BASE_URL=https://ollama.com` и `BENCH_JUDGE_MODEL=gemma4:31b`. После фиксации конфигураций и подключения данных сценарий `bash scripts/run_final_all.sh` выполняет test и сохраняет результаты в игнорируемой `experiments/runs/final-v1`. Команда обращается к облачным моделям и расходует доступный лимит. Изменения протокола и восстановление описаны в [experiments/EXPERIMENTS_STAGE3.md](experiments/EXPERIMENTS_STAGE3.md).

Итог включает 2205 примеров: семь ассистентов по 315 вопросов в пяти наборах. Сохранены 62 ошибки генерации и две ошибки оценки. По наблюдаемому `answer_correctness` на factual hybrid и routed получили 0,929, по `recall_at_k` на retrieval rerank — 0,957. Значения рассчитаны по доступным оценкам; полнота и число ошибок приведены рядом в таблице. Дополнительный анализ с учётом пропусков и ограничения находятся в [experiments/FINAL_REPORT.md](experiments/FINAL_REPORT.md).

Корпус, исходные PDF, benchmark и отдельные ответы не распространяются в репозитории. Архивы передаются только после подтверждения прав. Результаты ограничены одним специализированным корпусом и LLM-судьёй, а замены модели судьи и изменения правил повтора по ходу эксперимента учитываются при интерпретации.
