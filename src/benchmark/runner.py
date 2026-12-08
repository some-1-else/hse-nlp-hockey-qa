"""Прогон ассистентов на наборах, протокол запуска и сводная таблица assistant × dataset."""

from __future__ import annotations

import csv
import datetime as dt
import importlib
import inspect
import importlib.metadata
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from .config import BENCH_RELEASE_DIR, DATASETS, RESULTS_DIR, RUNS_DIR, ROOT
from .corpus import Corpus, read_jsonl, sha256_file
from .llm import LLMError, LLMFormatError, LLMTransientError
from .metrics import LOWER_IS_BETTER, PRIMARY, REPORTED, aggregate, compute_example_metrics, normalize_answer


def load_assistant(spec: str, kwargs: dict | None = None):
    """spec = 'package.module:attr'. attr — класс, фабрика или готовый объект с методом answer()."""
    module_name, _, attr = spec.partition(":")
    obj = getattr(importlib.import_module(module_name), attr or "assistant")
    if inspect.isclass(obj) or (callable(obj) and not hasattr(obj, "answer") and kwargs is not None):
        obj = obj(**(kwargs or {}))
    if not hasattr(obj, "answer") and not callable(obj):
        raise SystemExit(f"{spec}: объект без метода answer()")
    return obj


def describe_assistant(obj) -> dict:
    for name in ("describe", "config"):
        val = getattr(obj, name, None)
        if callable(val):
            try:
                return val()
            except TypeError:
                continue
        if isinstance(val, dict):
            return val
    return {"class": type(obj).__name__}


def load_examples(dataset_id: str, split: str, release_dir: Path = BENCH_RELEASE_DIR) -> list[dict]:
    path = release_dir / dataset_id / f"{split}.jsonl"
    if not path.exists():
        raise SystemExit(f"Нет файла {path}. Соберите наборы командой build.")
    return read_jsonl(path)


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def _write_json(path: Path, value: dict, *, durable: bool = False) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    if not durable:
        path.write_text(text, encoding="utf-8")
        return
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with temp.open("w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temp, path)


def run(
    *,
    assistant_spec: str,
    assistant_id: str,
    datasets: list[str],
    split: str,
    corpus: Corpus,
    top_k: int = 5,
    judge=None,
    faithfulness: bool = True,
    limit: int | None = None,
    allow_test: bool = False,
    release_dir: Path = BENCH_RELEASE_DIR,
    runs_dir: Path = RUNS_DIR,
    run_id: str | None = None,
    assistant_kwargs: dict | None = None,
    assistant_obj=None,
) -> dict:
    if split == "test" and not allow_test:
        raise SystemExit("Финальный test открывается только с флагом --final после фиксации конфигураций (AGENTS.md, п. 6).")
    assistant = assistant_obj if assistant_obj is not None else load_assistant(assistant_spec, assistant_kwargs)
    answer_fn = assistant.answer if hasattr(assistant, "answer") else assistant
    uses_retrieval = bool(getattr(assistant, "uses_retrieval", True))
    run_id = run_id or f"{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}-{assistant_id}-{split}"
    out_dir = runs_dir / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    doc_org = {d: meta["organization"] for d, meta in corpus.documents.items()}
    source_texts = {cid: c["text"] for cid, c in corpus.chunks.items()}
    bench_manifest = release_dir / "manifest.json"
    config = {
        "run_id": run_id,
        "assistant_id": assistant_id,
        "assistant_spec": assistant_spec,
        "assistant_config": describe_assistant(assistant),
        "uses_retrieval": uses_retrieval,
        "top_k": top_k,
        "split": split,
        "datasets": datasets,
        "limit": limit,
        "benchmark": {
            "release_dir": str(release_dir),
            "manifest_sha256": sha256_file(bench_manifest) if bench_manifest.exists() else None,
            "benchmark_version": json.loads(bench_manifest.read_text(encoding="utf-8")).get("benchmark_version")
            if bench_manifest.exists() else None,
        },
        "corpus": corpus.version,
        "judge": judge.config if judge is not None else None,
        "faithfulness": faithfulness,
        "git_commit": _git_commit(),
        "python": platform.python_version(),
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    strict = os.environ.get("BENCH_STRICT_RUN") == "1"
    config_path = out_dir / "config.json"
    pred_path = out_dir / "predictions.jsonl"
    if strict:
        code = sorted(ROOT.glob("src/**/*.py")) + [ROOT / "scripts/run_final_all.sh"]
        config["source_sha256"] = {str(p.relative_to(ROOT)): sha256_file(p) for p in code}
        config["dataset_sha256"] = {ds: sha256_file(release_dir / ds / f"{split}.jsonl") for ds in datasets}
        config["packages"] = sorted(f"{d.metadata['Name']}=={d.version}" for d in importlib.metadata.distributions())
        e5_dir = os.environ.get("HOCKEY_E5_DIR")
        if e5_dir:
            config["encoder_sha256"] = {name: sha256_file(Path(e5_dir) / name)
                                        for name in ("tokenizer.json", "model_qint8_avx512_vnni.onnx")}
        if config_path.exists():
            previous = json.loads(config_path.read_text(encoding="utf-8"))
            comparable = lambda c: {k: v for k, v in c.items() if k not in ("started_at", "finished_at")}
            if comparable(previous) != comparable(config):
                raise SystemExit("Конфигурация запуска изменилась: возобновление запрещено")
            config = previous
            config.pop("finished_at", None)
        elif pred_path.exists():
            raise SystemExit("Найдены predictions без config.json: возобновление запрещено")
    _write_json(config_path, config, durable=strict)
    done = {}
    if pred_path.exists():  # продолжение прерванного запуска
        if strict and pred_path.stat().st_size and not pred_path.read_bytes().endswith(b"\n"):
            raise SystemExit("Неполная последняя строка predictions: требуется ручная проверка")
        for r in read_jsonl(pred_path):
            key = (r["dataset_id"], r["example_id"])
            format_failure = (r.get("technical_error") in ("llm_format", "llm_transient") and bool(r.get("error"))
                              and "response" not in r and r.get("metrics") == {})
            valid = (not r.get("error") and not r.get("technical_error")
                     and isinstance(r.get("response"), dict))
            evaluation_failure = (valid and r.get("judge_error") and r.get("metrics") == {}
                                  and r.get("evaluation_error") in ("llm_format", "llm_transient"))
            if strict and (key in done or not (format_failure or valid and not r.get("judge_error") or evaluation_failure)
                           or r.get("run_id") != run_id or r.get("assistant_id") != assistant_id or r.get("split") != split):
                raise SystemExit("Несовместимая, дублирующаяся или ошибочная запись predictions")
            done[(r["dataset_id"], r["example_id"])] = r
        if strict:
            expected = {(ds, ex["example_id"]) for ds in datasets
                        for ex in load_examples(ds, split, release_dir)[:limit or None]}
            if not set(done).issubset(expected):
                raise SystemExit("В predictions есть записи вне выбранного набора")
    summary = {}
    transient_streak = 0
    retry_judge = os.environ.get("BENCH_RETRY_JUDGE_ERRORS") == "1"
    with open(pred_path, "a", encoding="utf-8") as fh:
        for ds in datasets:
            examples = load_examples(ds, split, release_dir)[:limit or None]
            records = []
            for i, ex in enumerate(examples, 1):
                key = (ds, ex["example_id"])
                tag = hashlib.sha256(json.dumps(key).encode()).hexdigest()
                pending = out_dir / "pending_answers" / f"{tag}.json"
                recovery = out_dir / "recovered_evaluations" / f"{tag}.json"
                saved = done.get(key)
                if saved and recovery.exists():
                    fixed = json.loads(recovery.read_text(encoding="utf-8"))
                    if (not saved.get("judge_error") or fixed.get("response") != saved.get("response")
                        or any(fixed.get(field) != saved.get(field) for field in
                               ("run_id", "assistant_id", "dataset_id", "example_id", "split"))
                        or fixed.get("error") or fixed.get("judge_error") or not isinstance(fixed.get("metrics"), dict)):
                        raise SystemExit("Несовместимая запись переоценки")
                    records.append(fixed)
                    continue
                rejudge = bool(saved and saved.get("judge_error") and retry_judge)
                if saved and not rejudge:
                    records.append(saved)
                    continue
                rec = {
                    "run_id": run_id, "assistant_id": assistant_id, "dataset_id": ds,
                    "example_id": ex["example_id"], "split": split, "question_type": ex.get("question_type"),
                    "latency_ms": None, "metrics": {}, "error": None,
                }
                transient = False
                if rejudge:
                    rec.update(response=saved["response"], latency_ms=saved["latency_ms"])
                elif pending.exists():
                    stored = json.loads(pending.read_text(encoding="utf-8"))
                    if (any(stored.get(k) != v for k, v in rec.items() if k != "latency_ms")
                        or not isinstance(stored.get("response"), dict)):
                        raise SystemExit("Несовместимый сохранённый ответ")
                    rec = stored
                else:
                    t0 = time.perf_counter()
                    try:
                        rec["response"] = normalize_answer(answer_fn(ex["question"], top_k=top_k))
                    except (LLMFormatError, LLMTransientError) as exc:
                        transient = isinstance(exc, LLMTransientError)
                        rec["error"] = str(exc)
                        rec["technical_error"] = "llm_transient" if transient else "llm_format"
                        print(f"Технический сбой генерации: {assistant_id} {ds} {ex['example_id']}: {exc}", file=sys.stderr)
                    except Exception as exc:
                        if strict:
                            raise SystemExit(f"Остановка: ассистент {assistant_id} {ds} {ex['example_id']}: {exc if isinstance(exc, LLMError) else type(exc).__name__}") from exc
                        rec["error"] = f"{type(exc).__name__}: {exc}"
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000)
                    if strict and rec["error"] is None and judge is not None:
                        pending.parent.mkdir(exist_ok=True)
                        _write_json(pending, rec, durable=True)
                if rec["error"] is None:
                    try:
                        rec["metrics"], rec["judge"] = compute_example_metrics(
                            ex, rec["response"], k=top_k, uses_retrieval=uses_retrieval, doc_org=doc_org,
                            judge=judge, source_texts=source_texts, faithfulness=faithfulness,
                        )
                    except (LLMFormatError, LLMTransientError) as exc:
                        transient = isinstance(exc, LLMTransientError)
                        rec["judge_error"] = str(exc)
                        rec["evaluation_error"] = "llm_transient" if transient else "llm_format"
                        print(f"Технический сбой оценки: {assistant_id} {ds} {ex['example_id']}: {exc}", file=sys.stderr)
                    except Exception as exc:
                        if strict or isinstance(exc, LLMError):
                            raise SystemExit(f"Остановка: судья {ds} {ex['example_id']}: {exc if isinstance(exc, LLMError) else type(exc).__name__}") from exc
                        rec["judge_error"] = f"{type(exc).__name__}: {exc}"
                if rejudge:
                    if rec.get("judge_error"):
                        records.append(saved)
                    else:
                        recovery.parent.mkdir(exist_ok=True)
                        _write_json(recovery, rec, durable=strict)
                        records.append(rec)
                else:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fh.flush()
                    if strict:
                        os.fsync(fh.fileno())
                    pending.unlink(missing_ok=True)
                    records.append(rec)
                transient_streak = transient_streak + 1 if transient else 0
                if strict and transient_streak >= 3:
                    raise SystemExit("Остановка: три последовательных примера с исчерпанными сетевыми повторами")
                print(f"  {assistant_id} {ds} {i}/{len(examples)}", file=sys.stderr, end="\r", flush=True)
            print(file=sys.stderr)
            agg = aggregate(records, ds)
            errors = sum(bool(r.get("error") or r.get("judge_error")) for r in records)
            agg.update(expected=len(examples), technical_errors=errors, successful=len(records) - errors,
                       generation_errors=sum(bool(r.get("error")) for r in records),
                       evaluation_errors=sum(bool(r.get("judge_error")) for r in records))
            summary[ds] = agg
    config["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    _write_json(config_path, config, durable=strict)
    result = {"run_id": run_id, "assistant_id": assistant_id, "split": split, "top_k": top_k, "datasets": summary}
    _write_json(out_dir / "summary.json", result, durable=strict)
    return result


def summarize(runs_dir: Path = RUNS_DIR, results_dir: Path = RESULTS_DIR, split: str | None = None) -> Path:
    """Собирает последние запуски каждого ассистента в общую таблицу (CSV + Markdown)."""
    latest: dict[tuple[str, str, str], dict] = {}
    for summary_path in sorted(runs_dir.glob("*/summary.json")):
        s = json.loads(summary_path.read_text(encoding="utf-8"))
        cfg = json.loads((summary_path.parent / "config.json").read_text(encoding="utf-8"))
        if split and s["split"] != split:
            continue
        for ds, agg in s["datasets"].items():
            key = (s["assistant_id"], ds, s["split"])
            prev = latest.get(key)
            if prev is None or cfg.get("finished_at", "") >= prev["finished_at"]:
                latest[key] = {"finished_at": cfg.get("finished_at", ""), "run_id": s["run_id"],
                               "top_k": s["top_k"], **agg}
    for agg in latest.values():
        agg.setdefault("expected", agg["n"])
        agg.setdefault("technical_errors", agg["errors"])
        agg.setdefault("generation_errors", agg["errors"])
        agg.setdefault("evaluation_errors", 0)
        agg.setdefault("successful", agg["n"] - agg["technical_errors"])
        expected = agg["expected"]
        agg["coverage"] = agg["n"] / expected if expected else None
        agg["success_rate"] = agg["successful"] / expected if expected else None
    results_dir.mkdir(parents=True, exist_ok=True)
    long_path = results_dir / "summary_long.csv"
    with open(long_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["assistant_id", "dataset_id", "split", "run_id", "top_k", "n", "errors", "metric", "value", "n_valid",
                    "expected", "technical_errors", "successful", "coverage", "success_rate",
                    "generation_errors", "evaluation_errors"])
        for (aid, ds, sp), agg in sorted(latest.items()):
            for metric in REPORTED.get(ds, []):
                w.writerow([aid, ds, sp, agg["run_id"], agg["top_k"], agg["n"], agg["errors"], metric,
                            agg.get(metric), agg.get(f"{metric}__n"), agg["expected"], agg["technical_errors"],
                            agg["successful"], agg["coverage"], agg["success_rate"],
                            agg["generation_errors"], agg["evaluation_errors"]])
    # Матрица по главным метрикам.
    assistants = sorted({k[0] for k in latest})
    splits = sorted({k[2] for k in latest})
    lines = ["Метрики качества рассчитаны по доступным валидным оценкам. "
             "Полнота и доля успешных ответов рассчитаны от всей выбранной выборки.\n",
             "| Сплит | Ассистент | Набор | Обработано / всего | Технические ошибки | Генерация | Оценка | Успешные / всего |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for (aid, ds, sp), agg in sorted(latest.items()):
        rate = f"{agg['success_rate']:.1%}" if agg["success_rate"] is not None else "—"
        lines.append(f"| {sp} | {aid} | {ds} | {agg['n']}/{agg['expected']} | "
                     f"{agg['technical_errors']} | {agg['generation_errors']} | {agg['evaluation_errors']} | {agg['successful']}/{agg['expected']} ({rate}) |")
    lines.append("")
    for sp in splits:
        lines.append(f"## Split: {sp}\n")
        header = ["Ассистент"] + [f"{DATASETS[d].title} · {PRIMARY[d]}" for d in DATASETS]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "---|" * len(header))
        for aid in assistants:
            row = [aid]
            for d in DATASETS:
                agg = latest.get((aid, d, sp))
                if not agg or agg.get(PRIMARY[d]) is None:
                    row.append("—")
                    continue
                ci = agg.get("primary_ci95")
                cell = f"{agg[PRIMARY[d]]:.3f}"
                if ci:
                    cell += f" [{ci[0]:.2f}; {ci[1]:.2f}]"
                cell += f" (n={agg['n']}" + (f", err={agg['errors']}" if agg["errors"] else "") + ")"
                row.append(cell)
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
        for d in DATASETS:
            metrics = REPORTED[d]
            lines.append(f"### {DATASETS[d].title} ({sp})\n")
            lines.append("| Ассистент | " + " | ".join(
                m + (" ↓" if m in LOWER_IS_BETTER else "") for m in metrics) + " |")
            lines.append("|---|" + "---|" * len(metrics))
            for aid in assistants:
                agg = latest.get((aid, d, sp))
                if not agg:
                    continue
                vals = ["—" if agg.get(m) is None else f"{agg[m]:.3f}" for m in metrics]
                lines.append(f"| {aid} | " + " | ".join(vals) + " |")
            lines.append("")
    md_path = results_dir / "summary.md"
    md_path.write_text("# Сводная таблица ассистентов\n\n" + "\n".join(lines), encoding="utf-8")
    return md_path
