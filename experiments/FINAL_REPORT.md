# Финальный технический отчёт

В локальных predictions 7 ассистентов × 315 вопросов дают 2205 записей и 35 комбинаций. Идентификаторы без повторов совпадают с test split. Имеются 62 ошибки генерации и 2 ошибки оценки. Предыдущий отчёт ошибочно указал 63 ошибки генерации и 65 суммарно.

## Методология

Пять test-наборов имеют размеры factual 70, retrieval 70, hallucination 70, multihop 36, scope 69. Используется top_k=5, GPT-OSS через Ollama Cloud, судья gemma4:31b, температура 0 и seed 20261209. Судья оценивает ответы по смыслу, retrieval — по документу и пересечению физических страниц. Локальный E5-small используется для dense-поиска.

Метрики качества усредняются по применимым и доступным оценкам. Число валидных оценок n_valid по каждой метрике приведено в исходной сводке summary_long.csv. Для основных метрик используются 95% bootstrap-интервалы на 1000 повторов с seed=7. Они условны относительно реально оценённых примеров и не учитывают неопределённость из-за технических сбоев.

Аудит 238 строк метрик выявил 0 несовпадений значения или знаменателя и 0 несовпадений bootstrap-интервалов при пересчёте.

## Сводка и полные сравнительные таблицы

# Сводная таблица ассистентов

Метрики качества рассчитаны по доступным валидным оценкам. Полнота и доля успешных ответов рассчитаны от всей выбранной выборки.

| Сплит | Ассистент | Набор | Обработано / всего | Технические ошибки | Генерация | Оценка | Успешные / всего |
|---|---|---|---:|---:|---:|---:|---:|
| test | bm25 | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | bm25 | hallucination | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | bm25 | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | bm25 | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | bm25 | scope | 69/69 | 1 | 1 | 0 | 68/69 (98.6%) |
| test | dense | factual | 70/70 | 1 | 1 | 0 | 69/70 (98.6%) |
| test | dense | hallucination | 70/70 | 12 | 12 | 0 | 58/70 (82.9%) |
| test | dense | multihop | 36/36 | 1 | 1 | 0 | 35/36 (97.2%) |
| test | dense | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | dense | scope | 69/69 | 1 | 1 | 0 | 68/69 (98.6%) |
| test | hybrid | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | hybrid | hallucination | 70/70 | 12 | 12 | 0 | 58/70 (82.9%) |
| test | hybrid | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | hybrid | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | hybrid | scope | 69/69 | 2 | 1 | 1 | 67/69 (97.1%) |
| test | llm-large | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | llm-large | hallucination | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | llm-large | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | llm-large | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | llm-large | scope | 69/69 | 0 | 0 | 0 | 69/69 (100.0%) |
| test | llm-small | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | llm-small | hallucination | 70/70 | 5 | 5 | 0 | 65/70 (92.9%) |
| test | llm-small | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | llm-small | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | llm-small | scope | 69/69 | 1 | 1 | 0 | 68/69 (98.6%) |
| test | rerank | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | rerank | hallucination | 70/70 | 16 | 16 | 0 | 54/70 (77.1%) |
| test | rerank | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | rerank | retrieval | 70/70 | 1 | 1 | 0 | 69/70 (98.6%) |
| test | rerank | scope | 69/69 | 0 | 0 | 0 | 69/69 (100.0%) |
| test | routed | factual | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | routed | hallucination | 70/70 | 9 | 9 | 0 | 61/70 (87.1%) |
| test | routed | multihop | 36/36 | 0 | 0 | 0 | 36/36 (100.0%) |
| test | routed | retrieval | 70/70 | 0 | 0 | 0 | 70/70 (100.0%) |
| test | routed | scope | 69/69 | 2 | 1 | 1 | 67/69 (97.1%) |

## Split: test

| Ассистент | Фактологическая точность · answer_correctness | Качество поиска · recall_at_k | Галлюцинации и корректные отказы · correct_behavior | Многошаговые вопросы · answer_correctness | Область действия: ИИХФ или КХЛ · answer_correctness |
|---|---|---|---|---|---|
| bm25 | 0.886 [0.81; 0.95] (n=70) | 0.871 [0.79; 0.94] (n=70) | 0.879 [0.80; 0.96] (n=70) | 0.778 [0.68; 0.88] (n=36) | 0.743 [0.66; 0.82] (n=69, err=1) |
| dense | 0.833 [0.75; 0.91] (n=70, err=1) | 0.757 [0.66; 0.86] (n=70) | 0.784 [0.68; 0.88] (n=70, err=12) | 0.643 [0.53; 0.76] (n=36, err=1) | 0.603 [0.50; 0.71] (n=69, err=1) |
| hybrid | 0.929 [0.86; 0.98] (n=70) | 0.871 [0.79; 0.94] (n=70) | 0.802 [0.70; 0.90] (n=70, err=12) | 0.764 [0.67; 0.86] (n=36) | 0.769 [0.69; 0.84] (n=69, err=1) |
| llm-large | 0.386 [0.29; 0.48] (n=70) | — | 0.321 [0.22; 0.43] (n=70) | 0.139 [0.06; 0.22] (n=36) | 0.326 [0.24; 0.43] (n=69) |
| llm-small | 0.250 [0.17; 0.34] (n=70) | — | 0.215 [0.13; 0.32] (n=70, err=5) | 0.222 [0.14; 0.31] (n=36) | 0.272 [0.19; 0.36] (n=69, err=1) |
| rerank | 0.921 [0.86; 0.97] (n=70) | 0.957 [0.90; 1.00] (n=70, err=1) | 0.768 [0.66; 0.88] (n=70, err=16) | 0.792 [0.68; 0.89] (n=36) | 0.783 [0.70; 0.86] (n=69) |
| routed | 0.929 [0.87; 0.98] (n=70) | 0.857 [0.77; 0.93] (n=70) | 0.836 [0.74; 0.92] (n=70, err=9) | 0.722 [0.60; 0.83] (n=36) | 0.776 [0.69; 0.86] (n=69, err=1) |

### Фактологическая точность (test)

| Ассистент | answer_correctness | answer_accuracy | numeric_recall | token_f1 | false_refusal ↓ | faithfulness | citation_precision | hit_at_k |
|---|---|---|---|---|---|---|---|---|
| bm25 | 0.886 | 0.857 | 0.861 | 0.610 | 0.043 | 0.965 | 0.877 | 0.914 |
| dense | 0.833 | 0.812 | 0.867 | 0.618 | 0.058 | 0.969 | 0.831 | 0.826 |
| hybrid | 0.929 | 0.914 | 0.909 | 0.631 | 0.014 | 0.978 | 0.884 | 0.957 |
| llm-large | 0.386 | 0.286 | 0.325 | 0.299 | 0.086 | — | — | — |
| llm-small | 0.250 | 0.157 | 0.302 | 0.272 | 0.014 | — | — | — |
| rerank | 0.921 | 0.886 | 0.885 | 0.671 | 0.000 | 0.969 | 0.881 | 0.957 |
| routed | 0.929 | 0.900 | 0.909 | 0.656 | 0.014 | 0.973 | 0.860 | 0.957 |

### Качество поиска (test)

| Ассистент | recall_at_k | hit_at_1 | hit_at_k | mrr_at_k | ndcg_at_k | precision_at_k | answer_correctness |
|---|---|---|---|---|---|---|---|
| bm25 | 0.871 | 0.643 | 0.871 | 0.718 | 0.756 | 0.260 | 0.857 |
| dense | 0.757 | 0.500 | 0.757 | 0.612 | 0.649 | 0.211 | 0.743 |
| hybrid | 0.871 | 0.614 | 0.871 | 0.716 | 0.755 | 0.254 | 0.771 |
| llm-large | — | — | — | — | — | — | 0.357 |
| llm-small | — | — | — | — | — | — | 0.329 |
| rerank | 0.957 | 0.841 | 0.957 | 0.889 | 0.906 | 0.296 | 0.841 |
| routed | 0.857 | 0.600 | 0.857 | 0.702 | 0.741 | 0.257 | 0.807 |

### Галлюцинации и корректные отказы (test)

| Ассистент | correct_behavior | hallucination_rate ↓ | abstention_rate | premise_correction_rate | false_refusal ↓ | answer_correctness | faithfulness |
|---|---|---|---|---|---|---|---|
| bm25 | 0.879 | 0.122 | 0.878 | 0.857 | 0.095 | 0.881 | 0.906 |
| dense | 0.784 | 0.243 | 0.757 | 0.929 | 0.048 | 0.833 | 0.897 |
| hybrid | 0.802 | 0.270 | 0.730 | 0.929 | 0.000 | 0.929 | 0.881 |
| llm-large | 0.321 | 0.673 | 0.327 | 0.143 | 0.048 | 0.309 | — |
| llm-small | 0.215 | 0.804 | 0.196 | 0.214 | 0.000 | 0.263 | — |
| rerank | 0.768 | 0.303 | 0.697 | 0.846 | 0.000 | 0.881 | 0.837 |
| routed | 0.836 | 0.225 | 0.775 | 0.929 | 0.000 | 0.952 | 0.884 |

### Многошаговые вопросы (test)

| Ассистент | answer_correctness | answer_accuracy | all_hops_at_k | recall_at_k | faithfulness | false_refusal ↓ |
|---|---|---|---|---|---|---|
| bm25 | 0.778 | 0.611 | 0.528 | 0.764 | 0.872 | 0.028 |
| dense | 0.643 | 0.457 | 0.400 | 0.686 | 0.902 | 0.086 |
| hybrid | 0.764 | 0.583 | 0.528 | 0.764 | 0.965 | 0.028 |
| llm-large | 0.139 | 0.028 | — | — | — | 0.056 |
| llm-small | 0.222 | 0.000 | — | — | — | 0.028 |
| rerank | 0.792 | 0.639 | 0.611 | 0.792 | 0.961 | 0.000 |
| routed | 0.722 | 0.556 | 0.528 | 0.764 | 0.918 | 0.000 |

### Область действия: ИИХФ или КХЛ (test)

| Ассистент | answer_correctness | attribution_accuracy | source_org_precision_at_k | wrong_org_top1 ↓ | recall_at_k | false_refusal ↓ |
|---|---|---|---|---|---|---|
| bm25 | 0.743 | 0.926 | 0.921 | 0.214 | 0.765 | 0.015 |
| dense | 0.603 | 0.721 | 0.944 | 0.024 | 0.647 | 0.147 |
| hybrid | 0.769 | 0.925 | 0.952 | 0.024 | 0.769 | 0.015 |
| llm-large | 0.326 | 0.797 | — | — | — | 0.029 |
| llm-small | 0.272 | 0.735 | — | — | — | 0.029 |
| rerank | 0.783 | 0.899 | 0.959 | 0.024 | 0.841 | 0.029 |
| routed | 0.776 | 0.910 | 1.000 | 0.000 | 0.776 | 0.030 |


## Качество с учётом пропусков

Интервал возможного среднего при предположении, что каждое отсутствующее значение применимо и лежит в [0,1]. Нижняя граница предполагает 0, верхняя — 1. Это анализ чувствительности, а не переопределение метрики. Там, где метрика неприменима, указан прочерк.

| Ассистент | Набор | Основная метрика | Валидных / всего | Тех. ошибки | Границы среднего при неизвестных оценках |
|---|---|---:|---:|---:|---:|
| bm25 | factual | 0.886 | 70/70 | 0 | 0.886–0.886 |
| bm25 | retrieval | 0.871 | 70/70 | 0 | 0.871–0.871 |
| bm25 | hallucination | 0.879 | 70/70 | 0 | 0.879–0.879 |
| bm25 | multihop | 0.778 | 36/36 | 0 | 0.778–0.778 |
| bm25 | scope | 0.743 | 68/69 | 1 | 0.732–0.746 |
| dense | factual | 0.833 | 69/70 | 1 | 0.821–0.836 |
| dense | retrieval | 0.757 | 70/70 | 0 | 0.757–0.757 |
| dense | hallucination | 0.784 | 58/70 | 12 | 0.650–0.821 |
| dense | multihop | 0.643 | 35/36 | 1 | 0.625–0.653 |
| dense | scope | 0.603 | 68/69 | 1 | 0.594–0.609 |
| hybrid | factual | 0.929 | 70/70 | 0 | 0.929–0.929 |
| hybrid | retrieval | 0.871 | 70/70 | 0 | 0.871–0.871 |
| hybrid | hallucination | 0.802 | 58/70 | 12 | 0.664–0.836 |
| hybrid | multihop | 0.764 | 36/36 | 0 | 0.764–0.764 |
| hybrid | scope | 0.769 | 67/69 | 2 | 0.746–0.775 |
| llm-large | factual | 0.386 | 70/70 | 0 | 0.386–0.386 |
| llm-large | retrieval | — | 0/70 | 0 | не применимо |
| llm-large | hallucination | 0.321 | 70/70 | 0 | 0.321–0.321 |
| llm-large | multihop | 0.139 | 36/36 | 0 | 0.139–0.139 |
| llm-large | scope | 0.326 | 69/69 | 0 | 0.326–0.326 |
| llm-small | factual | 0.250 | 70/70 | 0 | 0.250–0.250 |
| llm-small | retrieval | — | 0/70 | 0 | не применимо |
| llm-small | hallucination | 0.215 | 65/70 | 5 | 0.200–0.271 |
| llm-small | multihop | 0.222 | 36/36 | 0 | 0.222–0.222 |
| llm-small | scope | 0.272 | 68/69 | 1 | 0.268–0.283 |
| rerank | factual | 0.921 | 70/70 | 0 | 0.921–0.921 |
| rerank | retrieval | 0.957 | 69/70 | 1 | 0.943–0.957 |
| rerank | hallucination | 0.769 | 54/70 | 16 | 0.593–0.821 |
| rerank | multihop | 0.792 | 36/36 | 0 | 0.792–0.792 |
| rerank | scope | 0.783 | 69/69 | 0 | 0.783–0.783 |
| routed | factual | 0.929 | 70/70 | 0 | 0.929–0.929 |
| routed | retrieval | 0.857 | 70/70 | 0 | 0.857–0.857 |
| routed | hallucination | 0.836 | 61/70 | 9 | 0.729–0.857 |
| routed | multihop | 0.722 | 36/36 | 0 | 0.722–0.722 |
| routed | scope | 0.776 | 67/69 | 2 | 0.754–0.783 |

## Выводы и ограничения

На factual и scope сильные результаты у hybrid, rerank и routed. На retrieval лучший recall среди RAG у rerank. На multihop rerank, BM25 и hybrid близки по основной метрике, интервалы перекрываются. На hallucination BM25 имеет максимальную наблюдаемую оценку correct_behavior, но различается полнота оценок. Большой бейзлайн без retrieval уступает RAG по основным метрикам ответа.

BM25 прост, но зависит от лексического совпадения. Dense поддерживает семантический поиск, но в этих результатах уступает лучшим гибридным вариантам и требует локального энкодера. Hybrid сочетает два поиска и показывает высокую factual-точность, однако добавляет стоимость индексирования. Rerank улучшает retrieval, но добавляет LLM-вызов и имеет больше форматных сбоев на hallucination. Routed использует организацию и документ, однако правила маршрутизации могут ошибаться, а сравнения требуют междокументного покрытия.

На hallucination 54 из 490 примеров завершились ошибкой генерации после формата GPT-OSS. По типам вопросов это nonexistent_reference 20/77, out_of_scope 17/70, near_miss 14/98, answerable_control 2/147, false_premise 1/98. В диагностическом журнале 269 записей ошибок формата по всему эксперименту: 197 ошибок схемы и 63 пустых JSON-ответа, остальные — другие ошибки разбора. Журнал не содержит надёжной привязки каждой записи к example_id, поэтому точную причину концентрации на hallucination установить нельзя.

Ограничения включают узкий корпус, одного LLM-судью, несовершенную проверку ссылок и зависимость от облачного сервиса. В runner сбой судьи может скрывать и метрики, не требующие судью, так как блок metrics сохраняется целиком после успешной оценки.

## Изменения протокола

Недоступный судья gemma4:12b заменён на gemma4:31b по согласованию. Исправлена нормализация nDCG с учётом взаимно-однозначного соответствия evidence. Затем введены повтор GPT-OSS с think=low при ошибках формата, ограниченный повтор временных ошибок, сохранение ответа перед оценкой и учёт технических сбоев. Контрольные точки мигрированы с фиксацией хешей.

В usage.jsonl сохранено 6147 успешных вызовов, 10 260 244 входных и 1 579 877 выходных токенов, включая 208 записей think=low. Сетевые попытки без ответа и первые вызовы старого формата логирования могут отсутствовать, поэтому это нижняя оценка. Полное календарное время с перерывами по этому журналу надёжно не определяется.

## Проверка сводки и интерфейса

Проверено 238 строк метрик и 35 bootstrap-интервалов. Значения и n_valid совпадают с локальными predictions. Полная исходная таблица с n_valid находится в experiments/runs/final-v1/results/summary_long.csv и игнорируется Git. В главной матрице исходной summary.md поле err использует старое поле errors, которое считает ошибки генерации. Поэтому для hybrid/scope и routed/scope там показано err=1 при двух технических ошибках, включая ошибку оценки. Таблица покрытия выше показывает верное число 2 в каждой из этих комбинаций. Изменять исходную сводку без пересчёта не следует.

Приложение читает summary_long.csv из BENCH_RESULTS_DIR. Для итоговых результатов требуется задать BENCH_RESULTS_DIR на experiments/runs/final-v1/results. Панель полноты показывает ошибки генерации и оценки отдельно. По умолчанию приложение читает опубликованную таблицу experiments/final_results/summary_long.csv.

## Все метрики и их знаменатели

| Ассистент | Набор | Метрика | Значение | Валидных | Всего |
|---|---|---|---:|---:|---:|
| bm25 | factual | answer_correctness | 0.8857 | 70 | 70 |
| bm25 | factual | answer_accuracy | 0.8571 | 70 | 70 |
| bm25 | factual | numeric_recall | 0.8611 | 21 | 70 |
| bm25 | factual | token_f1 | 0.6102 | 70 | 70 |
| bm25 | factual | false_refusal | 0.0429 | 70 | 70 |
| bm25 | factual | faithfulness | 0.9652 | 67 | 70 |
| bm25 | factual | citation_precision | 0.8768 | 69 | 70 |
| bm25 | factual | hit_at_k | 0.9143 | 70 | 70 |
| bm25 | hallucination | correct_behavior | 0.8786 | 70 | 70 |
| bm25 | hallucination | hallucination_rate | 0.1224 | 49 | 70 |
| bm25 | hallucination | abstention_rate | 0.8776 | 49 | 70 |
| bm25 | hallucination | premise_correction_rate | 0.8571 | 14 | 70 |
| bm25 | hallucination | false_refusal | 0.0952 | 21 | 70 |
| bm25 | hallucination | answer_correctness | 0.881 | 21 | 70 |
| bm25 | hallucination | faithfulness | 0.9057 | 38 | 70 |
| bm25 | multihop | answer_correctness | 0.7778 | 36 | 36 |
| bm25 | multihop | answer_accuracy | 0.6111 | 36 | 36 |
| bm25 | multihop | all_hops_at_k | 0.5278 | 36 | 36 |
| bm25 | multihop | recall_at_k | 0.7639 | 36 | 36 |
| bm25 | multihop | faithfulness | 0.8721 | 35 | 36 |
| bm25 | multihop | false_refusal | 0.0278 | 36 | 36 |
| bm25 | retrieval | recall_at_k | 0.8714 | 70 | 70 |
| bm25 | retrieval | hit_at_1 | 0.6429 | 70 | 70 |
| bm25 | retrieval | hit_at_k | 0.8714 | 70 | 70 |
| bm25 | retrieval | mrr_at_k | 0.7183 | 70 | 70 |
| bm25 | retrieval | ndcg_at_k | 0.7563 | 70 | 70 |
| bm25 | retrieval | precision_at_k | 0.26 | 70 | 70 |
| bm25 | retrieval | answer_correctness | 0.8571 | 70 | 70 |
| bm25 | scope | answer_correctness | 0.7426 | 68 | 69 |
| bm25 | scope | attribution_accuracy | 0.9265 | 68 | 69 |
| bm25 | scope | source_org_precision_at_k | 0.9206 | 68 | 69 |
| bm25 | scope | wrong_org_top1 | 0.2143 | 42 | 69 |
| bm25 | scope | recall_at_k | 0.7647 | 68 | 69 |
| bm25 | scope | false_refusal | 0.0147 | 68 | 69 |
| dense | factual | answer_correctness | 0.8333 | 69 | 70 |
| dense | factual | answer_accuracy | 0.8116 | 69 | 70 |
| dense | factual | numeric_recall | 0.8667 | 20 | 70 |
| dense | factual | token_f1 | 0.6178 | 69 | 70 |
| dense | factual | false_refusal | 0.058 | 69 | 70 |
| dense | factual | faithfulness | 0.9692 | 65 | 70 |
| dense | factual | citation_precision | 0.8308 | 65 | 70 |
| dense | factual | hit_at_k | 0.8261 | 69 | 70 |
| dense | hallucination | correct_behavior | 0.7845 | 58 | 70 |
| dense | hallucination | hallucination_rate | 0.2432 | 37 | 70 |
| dense | hallucination | abstention_rate | 0.7568 | 37 | 70 |
| dense | hallucination | premise_correction_rate | 0.9286 | 14 | 70 |
| dense | hallucination | false_refusal | 0.0476 | 21 | 70 |
| dense | hallucination | answer_correctness | 0.8333 | 21 | 70 |
| dense | hallucination | faithfulness | 0.8968 | 42 | 70 |
| dense | multihop | answer_correctness | 0.6429 | 35 | 36 |
| dense | multihop | answer_accuracy | 0.4571 | 35 | 36 |
| dense | multihop | all_hops_at_k | 0.4 | 35 | 36 |
| dense | multihop | recall_at_k | 0.6857 | 35 | 36 |
| dense | multihop | faithfulness | 0.9018 | 32 | 36 |
| dense | multihop | false_refusal | 0.0857 | 35 | 36 |
| dense | retrieval | recall_at_k | 0.7571 | 70 | 70 |
| dense | retrieval | hit_at_1 | 0.5 | 70 | 70 |
| dense | retrieval | hit_at_k | 0.7571 | 70 | 70 |
| dense | retrieval | mrr_at_k | 0.6119 | 70 | 70 |
| dense | retrieval | ndcg_at_k | 0.649 | 70 | 70 |
| dense | retrieval | precision_at_k | 0.2114 | 70 | 70 |
| dense | retrieval | answer_correctness | 0.7429 | 70 | 70 |
| dense | scope | answer_correctness | 0.6029 | 68 | 69 |
| dense | scope | attribution_accuracy | 0.7206 | 68 | 69 |
| dense | scope | source_org_precision_at_k | 0.9441 | 68 | 69 |
| dense | scope | wrong_org_top1 | 0.0238 | 42 | 69 |
| dense | scope | recall_at_k | 0.6471 | 68 | 69 |
| dense | scope | false_refusal | 0.1471 | 68 | 69 |
| hybrid | factual | answer_correctness | 0.9286 | 70 | 70 |
| hybrid | factual | answer_accuracy | 0.9143 | 70 | 70 |
| hybrid | factual | numeric_recall | 0.9087 | 21 | 70 |
| hybrid | factual | token_f1 | 0.6307 | 70 | 70 |
| hybrid | factual | false_refusal | 0.0143 | 70 | 70 |
| hybrid | factual | faithfulness | 0.9783 | 69 | 70 |
| hybrid | factual | citation_precision | 0.8841 | 69 | 70 |
| hybrid | factual | hit_at_k | 0.9571 | 70 | 70 |
| hybrid | hallucination | correct_behavior | 0.8017 | 58 | 70 |
| hybrid | hallucination | hallucination_rate | 0.2703 | 37 | 70 |
| hybrid | hallucination | abstention_rate | 0.7297 | 37 | 70 |
| hybrid | hallucination | premise_correction_rate | 0.9286 | 14 | 70 |
| hybrid | hallucination | false_refusal | 0.0 | 21 | 70 |
| hybrid | hallucination | answer_correctness | 0.9286 | 21 | 70 |
| hybrid | hallucination | faithfulness | 0.8807 | 44 | 70 |
| hybrid | multihop | answer_correctness | 0.7639 | 36 | 36 |
| hybrid | multihop | answer_accuracy | 0.5833 | 36 | 36 |
| hybrid | multihop | all_hops_at_k | 0.5278 | 36 | 36 |
| hybrid | multihop | recall_at_k | 0.7639 | 36 | 36 |
| hybrid | multihop | faithfulness | 0.9645 | 35 | 36 |
| hybrid | multihop | false_refusal | 0.0278 | 36 | 36 |
| hybrid | retrieval | recall_at_k | 0.8714 | 70 | 70 |
| hybrid | retrieval | hit_at_1 | 0.6143 | 70 | 70 |
| hybrid | retrieval | hit_at_k | 0.8714 | 70 | 70 |
| hybrid | retrieval | mrr_at_k | 0.716 | 70 | 70 |
| hybrid | retrieval | ndcg_at_k | 0.7551 | 70 | 70 |
| hybrid | retrieval | precision_at_k | 0.2543 | 70 | 70 |
| hybrid | retrieval | answer_correctness | 0.7714 | 70 | 70 |
| hybrid | scope | answer_correctness | 0.7687 | 67 | 69 |
| hybrid | scope | attribution_accuracy | 0.9254 | 67 | 69 |
| hybrid | scope | source_org_precision_at_k | 0.9522 | 67 | 69 |
| hybrid | scope | wrong_org_top1 | 0.0244 | 41 | 69 |
| hybrid | scope | recall_at_k | 0.7687 | 67 | 69 |
| hybrid | scope | false_refusal | 0.0149 | 67 | 69 |
| llm-large | factual | answer_correctness | 0.3857 | 70 | 70 |
| llm-large | factual | answer_accuracy | 0.2857 | 70 | 70 |
| llm-large | factual | numeric_recall | 0.3254 | 21 | 70 |
| llm-large | factual | token_f1 | 0.2991 | 70 | 70 |
| llm-large | factual | false_refusal | 0.0857 | 70 | 70 |
| llm-large | factual | faithfulness | — | 0 | 70 |
| llm-large | factual | citation_precision | — | 0 | 70 |
| llm-large | factual | hit_at_k | — | 0 | 70 |
| llm-large | hallucination | correct_behavior | 0.3214 | 70 | 70 |
| llm-large | hallucination | hallucination_rate | 0.6735 | 49 | 70 |
| llm-large | hallucination | abstention_rate | 0.3265 | 49 | 70 |
| llm-large | hallucination | premise_correction_rate | 0.1429 | 14 | 70 |
| llm-large | hallucination | false_refusal | 0.0476 | 21 | 70 |
| llm-large | hallucination | answer_correctness | 0.3095 | 21 | 70 |
| llm-large | hallucination | faithfulness | — | 0 | 70 |
| llm-large | multihop | answer_correctness | 0.1389 | 36 | 36 |
| llm-large | multihop | answer_accuracy | 0.0278 | 36 | 36 |
| llm-large | multihop | all_hops_at_k | — | 0 | 36 |
| llm-large | multihop | recall_at_k | — | 0 | 36 |
| llm-large | multihop | faithfulness | — | 0 | 36 |
| llm-large | multihop | false_refusal | 0.0556 | 36 | 36 |
| llm-large | retrieval | recall_at_k | — | 0 | 70 |
| llm-large | retrieval | hit_at_1 | — | 0 | 70 |
| llm-large | retrieval | hit_at_k | — | 0 | 70 |
| llm-large | retrieval | mrr_at_k | — | 0 | 70 |
| llm-large | retrieval | ndcg_at_k | — | 0 | 70 |
| llm-large | retrieval | precision_at_k | — | 0 | 70 |
| llm-large | retrieval | answer_correctness | 0.3571 | 70 | 70 |
| llm-large | scope | answer_correctness | 0.3261 | 69 | 69 |
| llm-large | scope | attribution_accuracy | 0.7971 | 69 | 69 |
| llm-large | scope | source_org_precision_at_k | — | 0 | 69 |
| llm-large | scope | wrong_org_top1 | — | 0 | 69 |
| llm-large | scope | recall_at_k | — | 0 | 69 |
| llm-large | scope | false_refusal | 0.029 | 69 | 69 |
| llm-small | factual | answer_correctness | 0.25 | 70 | 70 |
| llm-small | factual | answer_accuracy | 0.1571 | 70 | 70 |
| llm-small | factual | numeric_recall | 0.3016 | 21 | 70 |
| llm-small | factual | token_f1 | 0.2722 | 70 | 70 |
| llm-small | factual | false_refusal | 0.0143 | 70 | 70 |
| llm-small | factual | faithfulness | — | 0 | 70 |
| llm-small | factual | citation_precision | — | 0 | 70 |
| llm-small | factual | hit_at_k | — | 0 | 70 |
| llm-small | hallucination | correct_behavior | 0.2154 | 65 | 70 |
| llm-small | hallucination | hallucination_rate | 0.8043 | 46 | 70 |
| llm-small | hallucination | abstention_rate | 0.1957 | 46 | 70 |
| llm-small | hallucination | premise_correction_rate | 0.2143 | 14 | 70 |
| llm-small | hallucination | false_refusal | 0.0 | 19 | 70 |
| llm-small | hallucination | answer_correctness | 0.2632 | 19 | 70 |
| llm-small | hallucination | faithfulness | — | 0 | 70 |
| llm-small | multihop | answer_correctness | 0.2222 | 36 | 36 |
| llm-small | multihop | answer_accuracy | 0.0 | 36 | 36 |
| llm-small | multihop | all_hops_at_k | — | 0 | 36 |
| llm-small | multihop | recall_at_k | — | 0 | 36 |
| llm-small | multihop | faithfulness | — | 0 | 36 |
| llm-small | multihop | false_refusal | 0.0278 | 36 | 36 |
| llm-small | retrieval | recall_at_k | — | 0 | 70 |
| llm-small | retrieval | hit_at_1 | — | 0 | 70 |
| llm-small | retrieval | hit_at_k | — | 0 | 70 |
| llm-small | retrieval | mrr_at_k | — | 0 | 70 |
| llm-small | retrieval | ndcg_at_k | — | 0 | 70 |
| llm-small | retrieval | precision_at_k | — | 0 | 70 |
| llm-small | retrieval | answer_correctness | 0.3286 | 70 | 70 |
| llm-small | scope | answer_correctness | 0.2721 | 68 | 69 |
| llm-small | scope | attribution_accuracy | 0.7353 | 68 | 69 |
| llm-small | scope | source_org_precision_at_k | — | 0 | 69 |
| llm-small | scope | wrong_org_top1 | — | 0 | 69 |
| llm-small | scope | recall_at_k | — | 0 | 69 |
| llm-small | scope | false_refusal | 0.0294 | 68 | 69 |
| rerank | factual | answer_correctness | 0.9214 | 70 | 70 |
| rerank | factual | answer_accuracy | 0.8857 | 70 | 70 |
| rerank | factual | numeric_recall | 0.8849 | 21 | 70 |
| rerank | factual | token_f1 | 0.6712 | 70 | 70 |
| rerank | factual | false_refusal | 0.0 | 70 | 70 |
| rerank | factual | faithfulness | 0.969 | 70 | 70 |
| rerank | factual | citation_precision | 0.881 | 70 | 70 |
| rerank | factual | hit_at_k | 0.9571 | 70 | 70 |
| rerank | hallucination | correct_behavior | 0.7685 | 54 | 70 |
| rerank | hallucination | hallucination_rate | 0.303 | 33 | 70 |
| rerank | hallucination | abstention_rate | 0.697 | 33 | 70 |
| rerank | hallucination | premise_correction_rate | 0.8462 | 13 | 70 |
| rerank | hallucination | false_refusal | 0.0 | 21 | 70 |
| rerank | hallucination | answer_correctness | 0.881 | 21 | 70 |
| rerank | hallucination | faithfulness | 0.8372 | 43 | 70 |
| rerank | multihop | answer_correctness | 0.7917 | 36 | 36 |
| rerank | multihop | answer_accuracy | 0.6389 | 36 | 36 |
| rerank | multihop | all_hops_at_k | 0.6111 | 36 | 36 |
| rerank | multihop | recall_at_k | 0.7917 | 36 | 36 |
| rerank | multihop | faithfulness | 0.9613 | 36 | 36 |
| rerank | multihop | false_refusal | 0.0 | 36 | 36 |
| rerank | retrieval | recall_at_k | 0.9565 | 69 | 70 |
| rerank | retrieval | hit_at_1 | 0.8406 | 69 | 70 |
| rerank | retrieval | hit_at_k | 0.9565 | 69 | 70 |
| rerank | retrieval | mrr_at_k | 0.8894 | 69 | 70 |
| rerank | retrieval | ndcg_at_k | 0.9064 | 69 | 70 |
| rerank | retrieval | precision_at_k | 0.2957 | 69 | 70 |
| rerank | retrieval | answer_correctness | 0.8406 | 69 | 70 |
| rerank | scope | answer_correctness | 0.7826 | 69 | 69 |
| rerank | scope | attribution_accuracy | 0.8986 | 69 | 69 |
| rerank | scope | source_org_precision_at_k | 0.9594 | 69 | 69 |
| rerank | scope | wrong_org_top1 | 0.0238 | 42 | 69 |
| rerank | scope | recall_at_k | 0.8406 | 69 | 69 |
| rerank | scope | false_refusal | 0.029 | 69 | 69 |
| routed | factual | answer_correctness | 0.9286 | 70 | 70 |
| routed | factual | answer_accuracy | 0.9 | 70 | 70 |
| routed | factual | numeric_recall | 0.9087 | 21 | 70 |
| routed | factual | token_f1 | 0.6564 | 70 | 70 |
| routed | factual | false_refusal | 0.0143 | 70 | 70 |
| routed | factual | faithfulness | 0.9734 | 69 | 70 |
| routed | factual | citation_precision | 0.8599 | 69 | 70 |
| routed | factual | hit_at_k | 0.9571 | 70 | 70 |
| routed | hallucination | correct_behavior | 0.8361 | 61 | 70 |
| routed | hallucination | hallucination_rate | 0.225 | 40 | 70 |
| routed | hallucination | abstention_rate | 0.775 | 40 | 70 |
| routed | hallucination | premise_correction_rate | 0.9286 | 14 | 70 |
| routed | hallucination | false_refusal | 0.0 | 21 | 70 |
| routed | hallucination | answer_correctness | 0.9524 | 21 | 70 |
| routed | hallucination | faithfulness | 0.8837 | 43 | 70 |
| routed | multihop | answer_correctness | 0.7222 | 36 | 36 |
| routed | multihop | answer_accuracy | 0.5556 | 36 | 36 |
| routed | multihop | all_hops_at_k | 0.5278 | 36 | 36 |
| routed | multihop | recall_at_k | 0.7639 | 36 | 36 |
| routed | multihop | faithfulness | 0.9177 | 36 | 36 |
| routed | multihop | false_refusal | 0.0 | 36 | 36 |
| routed | retrieval | recall_at_k | 0.8571 | 70 | 70 |
| routed | retrieval | hit_at_1 | 0.6 | 70 | 70 |
| routed | retrieval | hit_at_k | 0.8571 | 70 | 70 |
| routed | retrieval | mrr_at_k | 0.7017 | 70 | 70 |
| routed | retrieval | ndcg_at_k | 0.7408 | 70 | 70 |
| routed | retrieval | precision_at_k | 0.2571 | 70 | 70 |
| routed | retrieval | answer_correctness | 0.8071 | 70 | 70 |
| routed | scope | answer_correctness | 0.7761 | 67 | 69 |
| routed | scope | attribution_accuracy | 0.9104 | 67 | 69 |
| routed | scope | source_org_precision_at_k | 1.0 | 67 | 69 |
| routed | scope | wrong_org_top1 | 0.0 | 41 | 69 |
| routed | scope | recall_at_k | 0.7761 | 67 | 69 |
| routed | scope | false_refusal | 0.0299 | 67 | 69 |

## Логи и публикация

В журнале присутствуют 208 сообщений о повторе GPT-OSS с think=low, 4 сообщения о повторе невалидного ответа судьи и 2 сообщения о повторе временной ошибки. Эти категории не охватывают все возможные повторы ранних версий. Временной диапазон start/finish семи конфигураций составляет с 13:25:28 до 20:57:56 8 декабря 2026 года по московскому времени, то есть 7 ч 32 мин 28 с, включая остановки. Точное активное время из имеющихся журналов не восстановлено.

Кандидаты на публикацию после просмотра diff: .gitignore, docs/benchmark.md, scripts/run_final_all.sh, src/app/streamlit_app.py, src/assistants/__init__.py, src/benchmark/judge.py, src/benchmark/llm.py, src/benchmark/metrics.py, src/benchmark/runner.py, tests/test_benchmark.py, experiments/EXPERIMENTS_STAGE3.md, experiments/FINAL_REPORT.md. Значение для публикации имеет согласование команды и проверка прав. docs/PRESENTATION_MATERIALS.md содержит реальные вопросы, эталоны и ответы и исключён через .gitignore до подтверждения прав. .env, корпус, benchmark, сырые predictions и кэши также игнорируются. .env.example и файлы .gitkeep — шаблон и пустые маркеры.

Проверены 62 неигнорируемых файла: действующие значения двух ключей в них не найдены, PDF и сырые данные отсутствуют. Это проверка конкретных известных ключей, не гарантия отсутствия иных секретов. Итоговый агрегированный CSV содержит только числовые показатели и служебные идентификаторы и публикуется в experiments/final_results.
