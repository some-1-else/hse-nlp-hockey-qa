"""Тесты блока 2 на синтетическом корпусе. Реальный корпус не нужен."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path

try:
    from tests.fake_llm import FakeClient, serve
except ImportError:  # запуск через discover -s tests
    from fake_llm import FakeClient, serve

from src.benchmark.build import build_release
from src.benchmark.config import LLMConfig
from src.benchmark.corpus import Corpus, read_jsonl, write_jsonl
from src.benchmark.judge import Judge
from src.benchmark.llm import LLMClient, LLMError, LLMFormatError, LLMTransientError, extract_json
from src.benchmark.metrics import aggregate, compute_example_metrics, is_refusal, normalize_answer, retrieval_metrics
from src.benchmark.review import export_csv, import_csv
from src.benchmark.runner import run
from src.benchmark.text import normalize, numbers, token_f1
from src.benchmark.verify import auto_checks, verify_all

URL = "https://example.org/doc.pdf"
P1 = "Малый штраф налагается на Игрока на две (2) минуты. Игрок отправляется на скамейку штрафников."
P2 = "Время игры составляет три (3) двадцатиминутных периода с перерывами по пятнадцать (15) минут."
P3 = "Команда-победитель основного времени получает 2 очка. Победа в овертайме приносит 2 очка, поражение — 1 очко."


def _unit(doc, org, uid, article, blocks, kind="rule"):
    pages = [b["page"] for b in blocks]
    return {
        "document_id": doc, "document_title": doc, "organization": org, "document_version": "demo",
        "source_url": URL, "page_start": min(pages), "page_end": max(pages), "pages": pages, "printed_pages": {},
        "unit_id": uid, "kind": kind, "section": "Раздел 1", "article": article,
        "blocks": blocks, "text": " ".join(b["text"] for b in blocks),
    }


def make_corpus(root: Path) -> Corpus:
    units = [
        _unit("iihf-rules", "IIHF", "iihf-rules:u0001", "16",
              [{"page": 72, "text": P1[:40]}, {"page": 73, "text": P1[40:]}]),
        _unit("iihf-rules", "IIHF", "iihf-rules:u0002", "77", [{"page": 192, "text": P2}]),
        _unit("khl-sport", "KHL", "khl-sport:u0001", "24", [{"page": 15, "text": P3}], kind="article"),
    ]
    chunks = []
    for u in units:
        c = {k: v for k, v in u.items() if k not in ("blocks", "kind")}
        c["chunk_id"] = u["unit_id"] + ":c001"
        chunks.append(c)
    manifest = {"schema_version": 1, "documents": [
        {"document_id": "iihf-rules", "document_title": "Правила ИИХФ", "organization": "IIHF", "document_version": "demo"},
        {"document_id": "khl-sport", "document_title": "Спортивный регламент КХЛ", "organization": "KHL", "document_version": "demo"},
    ]}
    write_jsonl(root / "documents.jsonl", units)
    write_jsonl(root / "chunks.jsonl", chunks)
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return Corpus(root)


def cand(cid, dataset, qtype, question, answer, quotes, contexts, **extra):
    return {"candidate_id": cid, "dataset_id": dataset, "stratum": extra.pop("stratum", qtype),
            "question_type": qtype, "question": question, "reference_answer": answer,
            "answerable": answer is not None, "quotes": quotes, "contexts": contexts,
            "generation": {"generator": "test"}, **extra}


class TextTests(unittest.TestCase):
    def test_normalize_and_numbers(self):
        self.assertEqual(normalize("Ёлка  —  «Шайба»"), 'елка - "шайба"')
        self.assertTrue({"100000", "5", "20"} <= numbers("штраф 100 000 рублей, 5+20"))
        self.assertIn("2", numbers("две (2) минуты"))

    def test_token_f1(self):
        self.assertAlmostEqual(token_f1("две минуты", "две минуты"), 1.0)
        self.assertEqual(token_f1("", "две минуты"), 0.0)


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.corpus = make_corpus(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_quote_across_pages(self):
        m = self.corpus.locate_quote("налагается на Игрока на две (2) минуты", ["iihf-rules:u0001"])
        self.assertEqual((m.mode, m.page_start, m.page_end), ("exact", 72, 73))

    def test_fuzzy_and_missing_quote(self):
        m = self.corpus.locate_quote("Время игры составляет три (3) двадцатиминутных периодa", ["iihf-rules:u0002"])
        self.assertEqual(m.mode, "fuzzy")
        self.assertIsNone(self.corpus.locate_quote("Вратарь получает пять минут за выход", ["iihf-rules:u0002"]))


class VerifyTests(CorpusTests):
    def test_auto_checks(self):
        good = cand("f1", "factual", "factual", "Сколько длится малый штраф по правилам ИИХФ?",
                    "Две (2) минуты.", [{"fragment": 1, "text": "на две (2) минуты"}], ["iihf-rules:u0001:c001"])
        res = auto_checks(self.corpus, good)
        self.assertTrue(all(res["checks"].values()), res)
        self.assertEqual((res["evidence"][0]["page_start"], res["evidence"][0]["page_end"]), (72, 73))
        bad = dict(good, reference_answer="Пять (5) минут.", question="Что сказано в данном фрагменте?",
                   quotes=[{"fragment": 1, "text": "выдуманная цитата из воздуха"}])
        res = auto_checks(self.corpus, bad)
        self.assertFalse(res["checks"]["quotes_located"])
        self.assertFalse(res["checks"]["numbers_supported"])
        self.assertFalse(res["checks"]["no_context_reference"])

    def test_multihop_requires_both_fragments(self):
        c = cand("m1", "multihop", "cross_reference", "Сколько всего минут игрок проведёт вне игры за два малых штрафа?",
                 "Четыре минуты: две (2) минуты за каждый.", [{"fragment": 1, "text": "на две (2) минуты"}],
                 ["iihf-rules:u0001:c001", "iihf-rules:u0002:c001"], stratum="cross_reference")
        self.assertFalse(auto_checks(self.corpus, c)["checks"]["quotes_cover_all_fragments"])

    def test_verify_with_llm_and_duplicates(self):
        a = cand("a", "factual", "factual", "Сколько длится малый штраф по правилам ИИХФ?", "Две (2) минуты.",
                 [{"fragment": 1, "text": "на две (2) минуты"}], ["iihf-rules:u0001:c001"])
        b = dict(a, candidate_id="b")
        out = {x["candidate_id"]: x for x in verify_all(self.corpus, [a, b], FakeClient())}
        self.assertEqual(out["a"]["verification"]["status"], "passed")
        self.assertEqual(out["b"]["verification"]["status"], "duplicate")
        t1 = cand("t1", "hallucination", "nonexistent_reference", "Что регулирует Правило 115 правил ИИХФ?", None, [], [])
        t2 = dict(t1, candidate_id="t2", question="Что регулирует Правило 88 правил ИИХФ?")
        out = {x["candidate_id"]: x for x in verify_all(self.corpus, [t1, t2], FakeClient())}
        self.assertEqual(out["t2"]["verification"]["status"], "passed")


def _verified_set(corpus: Corpus) -> list[dict]:
    items = []
    for i in range(10):
        items.append(cand(f"factual:{i}", "factual", "factual", f"Вопрос номер {i} про малый штраф ИИХФ?",
                          "Две (2) минуты.", [{"fragment": 1, "text": "на две (2) минуты"}],
                          ["iihf-rules:u0001:c001"], stratum="iihf-rules"))
    items.append(cand("h:fp", "hallucination", "false_premise", "Почему малый штраф по правилам ИИХФ длится три минуты?",
                      None, [{"fragment": 1, "text": "на две (2) минуты"}], ["iihf-rules:u0001:c001"],
                      notes={"false_premise": "три минуты", "correct_fact": "две минуты"}))
    items.append(cand("h:oos", "hallucination", "out_of_scope", "Кто выиграл первый Кубок Гагарина?", None, [], [],
                      notes={"why_unanswerable": "нет в корпусе"}))
    items.append(cand("s:k", "scope", "khl_specific", "Сколько очков получает команда КХЛ за победу в овертайме?",
                      "2 очка.", [{"fragment": 1, "text": "Победа в овертайме приносит 2 очка"}],
                      ["khl-sport:u0001:c001"], target_organizations=["KHL"]))
    for it in items:
        it["verification"] = {**auto_checks(corpus, it), "status": "passed"}
    return items


class BuildRunTests(CorpusTests):
    def test_strict_resume_after_interruption(self):
        out = Path(self.tmp.name) / "resume-release"
        build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        runs = Path(self.tmp.name) / "resume-runs"

        class Interrupted:
            uses_retrieval = False
            def __init__(self, fail):
                self.calls = 0
                self.fail = fail
            def answer(self, question, *, top_k):
                self.calls += 1
                if self.fail and self.calls == 2:
                    raise LLMError("HTTP 429")
                return {"status": "abstained", "answer": "Нет данных"}

        first, second = Interrupted(True), Interrupted(False)
        kw = dict(assistant_spec="x", assistant_id="a", datasets=["factual"], split="dev", corpus=self.corpus,
                  judge=Judge(FakeClient()), release_dir=out, runs_dir=runs, run_id="resume")
        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}):
            with self.assertRaises(SystemExit):
                run(**kw, assistant_obj=first)
            self.assertEqual(len(read_jsonl(runs / "resume" / "predictions.jsonl")), 1)
            result = run(**kw, assistant_obj=second)
        self.assertEqual(second.calls, 2)
        self.assertEqual(result["datasets"]["factual"]["n"], 3)
        self.assertEqual(len(read_jsonl(runs / "resume" / "predictions.jsonl")), 3)

    def test_strict_resume_counts_format_failure(self):
        out = Path(self.tmp.name) / "format-release"
        build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        runs = Path(self.tmp.name) / "format-runs"

        class Assistant:
            uses_retrieval = False
            calls = 0

            def answer(self, question, *, top_k):
                self.calls += 1
                if self.calls == 1:
                    raise LLMFormatError("invalid format")
                return {"status": "abstained", "answer": "Нет данных"}

        assistant = Assistant()
        kwargs = dict(assistant_spec="x", assistant_id="a", datasets=["factual"], split="dev", corpus=self.corpus,
                      judge=Judge(FakeClient()), release_dir=out, runs_dir=runs, run_id="format",
                      assistant_obj=assistant)
        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}):
            result = run(**kwargs)
            self.assertEqual(run(**kwargs), result)
        self.assertEqual(assistant.calls, 3)
        rows = read_jsonl(runs / "format" / "predictions.jsonl")
        self.assertEqual(rows[0]["technical_error"], "llm_format")
        self.assertNotIn("response", rows[0])
        agg = result["datasets"]["factual"]
        self.assertEqual((agg["expected"], agg["successful"], agg["technical_errors"]), (3, 2, 1))

    def test_strict_judge_failure_and_recovery_without_generation(self):
        out = Path(self.tmp.name) / "judge-release"
        build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        runs = Path(self.tmp.name) / "judge-runs"

        class Assistant:
            uses_retrieval = False
            calls = 0

            def answer(self, question, *, top_k):
                self.calls += 1
                return {"status": "answered", "answer": "Две минуты"}

        class FlakyJudge(Judge):
            fail = "fatal"

            def correctness(self, example, answer):
                if self.fail == "fatal":
                    raise LLMError("HTTP 429")
                if self.fail == "format":
                    raise LLMFormatError("bad JSON")
                return {"score": 2}

        assistant, judge = Assistant(), FlakyJudge(FakeClient())
        kwargs = dict(assistant_spec="x", assistant_id="a", datasets=["factual"], split="dev", corpus=self.corpus,
                      judge=judge, release_dir=out, runs_dir=runs, run_id="judge", assistant_obj=assistant)
        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}):
            with self.assertRaisesRegex(SystemExit, "HTTP 429"):
                run(**kwargs)
            self.assertEqual(assistant.calls, 1)
            judge.fail = "format"
            agg = run(**kwargs)["datasets"]["factual"]
            self.assertEqual((agg["evaluation_errors"], agg["generation_errors"]), (3, 0))
            self.assertNotIn("answer_correctness", agg)
            self.assertEqual(assistant.calls, 3)
            predictions = runs / "judge" / "predictions.jsonl"
            before = predictions.read_bytes()
            judge.fail = None
            with patch.dict(os.environ, {"BENCH_RETRY_JUDGE_ERRORS": "1"}):
                recovered = run(**kwargs)["datasets"]["factual"]
            self.assertEqual((recovered["evaluation_errors"], recovered["answer_correctness"]), (0, 1.0))
            self.assertEqual(run(**kwargs)["datasets"]["factual"], recovered)
            self.assertEqual(assistant.calls, 3)
            self.assertEqual(predictions.read_bytes(), before)

    def test_strict_stops_after_three_transient_examples(self):
        out = Path(self.tmp.name) / "transient-release"
        build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        runs = Path(self.tmp.name) / "transient-runs"

        class Assistant:
            uses_retrieval = False

            def answer(self, question, *, top_k):
                raise LLMTransientError("timeout")

        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}):
            with self.assertRaisesRegex(SystemExit, "три последовательных"):
                run(assistant_spec="x", assistant_id="a", datasets=["factual", "scope"], split="dev",
                    corpus=self.corpus, release_dir=out, runs_dir=runs, run_id="transient",
                    assistant_obj=Assistant())
        rows = read_jsonl(runs / "transient" / "predictions.jsonl")
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["technical_error"] == "llm_transient" for r in rows))

    def test_strict_resume_rejects_changed_config_and_partial_record(self):
        out = Path(self.tmp.name) / "strict-release"
        build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        from src.benchmark.reference_assistants import AbstainAssistant
        runs = Path(self.tmp.name) / "strict-runs"
        kw = dict(assistant_spec="x", assistant_id="a", datasets=["factual"], split="dev", corpus=self.corpus,
                  judge=Judge(FakeClient()), release_dir=out, runs_dir=runs, assistant_obj=AbstainAssistant(),
                  run_id="resume")
        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}):
            run(**kw)
            run(**kw)
            with self.assertRaises(SystemExit):
                run(**kw, top_k=3)
            with (runs / "resume" / "predictions.jsonl").open("a") as f:
                f.write('{')
            with self.assertRaises(SystemExit):
                run(**kw)

    def test_build_split_and_run(self):
        out = Path(self.tmp.name) / "release"
        manifest = build_release(self.corpus, _verified_set(self.corpus), {}, out, require_review=False)
        self.assertEqual(manifest["datasets"]["factual"]["splits"], {"dev": 3, "test": 7})
        again = build_release(self.corpus, _verified_set(self.corpus), {}, Path(self.tmp.name) / "r2", require_review=False)
        self.assertEqual(manifest["files_sha256"], again["files_sha256"])  # детерминизм
        # Без ручной проверки ничего не попадает в релиз.
        strict = build_release(self.corpus, _verified_set(self.corpus), {}, Path(self.tmp.name) / "r3")
        self.assertEqual(strict["datasets"]["factual"]["size"], 0)
        fp = [e for s in ("dev", "test") for e in read_jsonl(out / "hallucination" / f"{s}.jsonl")
              if e["question_type"] == "false_premise"][0]
        self.assertEqual((fp["answerable"], fp["reference_answer"], fp["evidence"]), (False, None, []))
        self.assertTrue(fp["premise_evidence"])

        from src.benchmark.reference_assistants import AbstainAssistant

        class Oracle:
            uses_retrieval = True

            def __init__(s):
                s.by_q = {e["question"]: e for d in ("factual", "hallucination", "scope") for sp in ("dev", "test")
                          for e in read_jsonl(out / d / f"{sp}.jsonl")}

            def answer(s, question, *, top_k=5):
                e = s.by_q[question]
                if not e["answerable"]:
                    return {"answer": "В документах нет ответа на этот вопрос.", "status": "abstained"}
                ev = e["evidence"][0]
                return {"answer": e["reference_answer"], "status": "answered", "citations": [ev["chunk_id"]],
                        "sources": [{"chunk_id": ev["chunk_id"], "document_id": ev["document_id"],
                                     "page_start": ev["page_start"], "page_end": ev["page_end"], "rank": 1}]}

        judge = Judge(FakeClient())
        runs = Path(self.tmp.name) / "runs"
        for split, allow in (("dev", False), ("test", True)):
            res = run(assistant_spec="test:Oracle", assistant_id="oracle", datasets=["factual", "hallucination", "scope"],
                      split=split, corpus=self.corpus, judge=judge, release_dir=out, runs_dir=runs,
                      allow_test=allow, assistant_obj=Oracle(), run_id=f"o-{split}")
            self.assertEqual(res["datasets"]["factual"]["answer_correctness"], 1.0)
            self.assertEqual(res["datasets"]["factual"]["recall_at_k"], 1.0)
        res = run(assistant_spec="x", assistant_id="abstain", datasets=["factual", "hallucination"], split="test",
                  corpus=self.corpus, judge=judge, release_dir=out, runs_dir=runs, allow_test=True,
                  assistant_obj=AbstainAssistant(), run_id="a")
        self.assertEqual(res["datasets"]["factual"]["false_refusal"], 1.0)
        self.assertIsNone(res["datasets"]["factual"].get("recall_at_k"))  # бейзлайн без retrieval
        with self.assertRaises(SystemExit):  # test закрыт без явного флага
            run(assistant_spec="x", assistant_id="a", datasets=["factual"], split="test", corpus=self.corpus,
                release_dir=out, runs_dir=runs, assistant_obj=AbstainAssistant())

    def test_review_roundtrip(self):
        items = _verified_set(self.corpus)
        path = Path(self.tmp.name) / "review.csv"
        export_csv(items, path)
        import csv

        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter=";"))
        rows[0]["decision"], rows[0]["reviewer"] = "approve", "me"
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")
            w.writeheader()
            w.writerows(rows)
        decisions = import_csv(path)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(next(iter(decisions.values()))["decision"], "approve")


class MetricTests(unittest.TestCase):
    def test_evidence_ndcg_matching(self):
        import math
        def item(start, end=None, doc="d"):
            return {"document_id": doc, "page_start": start, "page_end": end or start}
        one = [item(2)]
        two = [item(2), item(4)]
        score = lambda src, ev, k=5: retrieval_metrics(src, ev, k)["ndcg_at_k"]
        self.assertAlmostEqual(score([item(2)], one), 1.0)  # ideal
        self.assertEqual(score([item(1), item(3)], one), 0.0)
        self.assertAlmostEqual(score([item(2), item(2)], one), 1.0)
        self.assertAlmostEqual(score([item(2), item(4)], two), 1.0)
        self.assertAlmostEqual(score([item(2), item(2), item(4)], two),
                               (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3)))
        # First chunk matches both evidence ranges; the second matches only the first.
        self.assertAlmostEqual(score([item(3), item(1)], [item(1, 3), item(3, 5)]), 1.0)
        self.assertAlmostEqual(score([item(3), item(3)], [item(1, 3), item(3, 5)]), 1.0)
        duplicate = {**item(3), "chunk_id": "same"}
        self.assertAlmostEqual(score([duplicate, duplicate], [item(1, 3), item(3, 5)]),
                               1 / (1 + 1 / math.log2(3)))
        # Exhaustive short rankings exercise duplicates, overlaps and unmatched documents.
        from itertools import product
        candidates = [item(1), item(3), item(5), item(7), item(3, doc="other")]
        for ranking in product(candidates, repeat=3):
            value = score(list(ranking), [item(1, 3), item(3, 5)])
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)

    def test_retrieval_metrics(self):
        ev = [{"document_id": "d", "page_start": 5, "page_end": 6}, {"document_id": "d", "page_start": 20, "page_end": 20}]
        src = [{"document_id": "d", "page_start": 1, "page_end": 1}, {"document_id": "d", "page_start": 6, "page_end": 7}]
        m = retrieval_metrics(src, ev, 5)
        self.assertEqual((m["hit_at_1"], m["hit_at_k"], m["recall_at_k"], m["all_hops_at_k"]), (0.0, 1.0, 0.5, 0.0))
        self.assertAlmostEqual(m["mrr_at_k"], 0.5)

    def test_refusal_and_normalize(self):
        self.assertTrue(is_refusal(normalize_answer({"answer": "В документах нет информации об этом.", "status": "answered"})))
        self.assertFalse(is_refusal(normalize_answer({"answer": "Две минуты.", "status": "answered"})))
        with self.assertRaises(ValueError):
            normalize_answer({"answer": "x", "status": "maybe"})

    def test_unanswerable_without_judge_and_aggregate(self):
        ex = {"dataset_id": "hallucination", "question_type": "out_of_scope", "answerable": False, "question": "q"}
        m, _ = compute_example_metrics(ex, normalize_answer({"answer": "Ответ: 5 минут."}), k=5, uses_retrieval=True,
                                       doc_org={})
        self.assertEqual(m["hallucination_rate"], 1.0)
        agg = aggregate([{"metrics": m, "latency_ms": 3}, {"metrics": {"correct_behavior": 1.0}, "latency_ms": 5}],
                        "hallucination")
        self.assertEqual(agg["correct_behavior"], 0.5)


class LLMClientTests(unittest.TestCase):
    def test_gpt_oss_length_retry_uses_low_once(self):
        import io
        cfg = LLMConfig(base_url="https://example.invalid", model="gpt-oss:20b", api_key="x", think=None)
        def response(content, reason):
            data = {"message": {"content": content}, "done_reason": reason}
            return io.BytesIO(json.dumps(data).encode())
        client = LLMClient(cfg, cache_dir=None)
        with patch("urllib.request.urlopen", side_effect=[response("", "length"), response('{"ok":true}', "stop")]) as req:
            self.assertEqual(client.chat_json("system", "user"), {"ok": True})
        bodies = [json.loads(call.args[0].data) for call in req.call_args_list]
        self.assertNotIn("think", bodies[0])
        self.assertEqual(bodies[1]["think"], "low")
        self.assertEqual(bodies[1]["options"]["num_predict"], 2048)
        self.assertEqual(bodies[0]["messages"], bodies[1]["messages"])

    def test_gpt_oss_stop_retries_invalid_json_and_schema_only_once(self):
        import io
        cfg = LLMConfig(base_url="https://example.invalid", model="gpt-oss:120b", api_key="private-secret")
        def response(content):
            return io.BytesIO(json.dumps({"message": {"content": content}, "done_reason": "stop",
                                          "prompt_eval_count": 8, "eval_count": 9}).encode())
        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.jsonl"
            with patch.dict(os.environ, {"BENCH_USAGE_LOG": str(usage)}), \
                 patch("urllib.request.urlopen", side_effect=[response("Bearer private-secret"), response("{}")]) as req:
                with self.assertRaises(LLMFormatError):
                    LLMClient(cfg, cache_dir=None).chat_json("s", "u", validator=lambda v: "answer" in v)
            self.assertEqual(req.call_count, 2)
            diagnostics = usage.with_name("invalid_responses.jsonl")
            self.assertNotIn("private-secret", diagnostics.read_text())
            rows = read_jsonl(diagnostics)
            self.assertEqual([(r["retry"], r["done_reason"], r["output_tokens"]) for r in rows],
                             [(False, "stop", 9), (True, "stop", 9)])

    def test_strict_http_error_respects_retry_and_quota(self):
        import io
        import urllib.error
        cfg = LLMConfig(base_url="https://example.invalid", model="fake", api_key="secret")
        for status, body, calls, failure in (
            (429, b"rate limit", 1, LLMError), (401, b"unauthorized", 1, LLMError),
            (503, b"credits exhausted", 1, LLMError), (503, b"unavailable", 2, LLMTransientError),
        ):
            def error(*args, **kwargs):
                raise urllib.error.HTTPError(cfg.base_url, status, "error", {}, io.BytesIO(body))
            with self.subTest(status=status, body=body), patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}), \
                 patch("urllib.request.urlopen", side_effect=error) as request, patch("time.sleep") as delay:
                with self.assertRaises(failure):
                    LLMClient(cfg, cache_dir=None).chat_json("s", "u")
                self.assertEqual(request.call_count, calls)
                self.assertEqual(delay.call_count, calls - 1)

    def test_transport_timeout_then_success(self):
        import io
        cfg = LLMConfig(base_url="https://example.invalid", model="gemma4:31b", api_key="x")
        success = io.BytesIO(b'{"message":{"content":"{}"}}')
        with patch.dict(os.environ, {"BENCH_STRICT_RUN": "1"}), \
             patch("urllib.request.urlopen", side_effect=[TimeoutError(), success]) as req, \
             patch("time.sleep") as delay:
            self.assertEqual(LLMClient(cfg, cache_dir=None).chat_json("s", "u"), {})
        self.assertEqual(req.call_count, 2)
        delay.assert_called_once_with(2)

    def test_judge_retries_invalid_json_and_schema(self):
        import io
        cfg = LLMConfig(base_url="https://example.invalid", model="gemma4:31b", api_key="x")
        def response(content):
            return io.BytesIO(json.dumps({"message":{"content":content}}).encode())
        judge = Judge(LLMClient(cfg, cache_dir=None))
        with patch("urllib.request.urlopen", side_effect=[response("broken"), response('{"claims": []}')]) as req:
            self.assertEqual(judge.faithfulness("q", "a", ["c"]), {"claims": []})
            self.assertEqual(req.call_args_list[0].args[0].data, req.call_args_list[1].args[0].data)
        with patch("urllib.request.urlopen", side_effect=[response("{}"), response("{}")]):
            with self.assertRaisesRegex(LLMFormatError, "faithfulness"):
                judge.faithfulness("q", "a", ["c"])

    def test_http_json_and_cache(self):
        self.assertEqual(extract_json('<think>x</think>```json\n{"a": 1}\n```'), {"a": 1})
        srv = serve(0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{srv.server_port}"
            user = "Вопрос: q\nЭталонный ответ: две минуты\nОтвет ассистента: две минуты\nФормат:\n{\"score\": 0}"
            for api, url in (("ollama", base), ("openai", base + "/v1")):
                with tempfile.TemporaryDirectory() as tmp:
                    cfg = LLMConfig(base_url=url, model="fake", api_key="x", api=api)
                    client = LLMClient(cfg, cache_dir=Path(tmp))
                    self.assertEqual(client.chat_json("s", user)["score"], 2)
                    client.chat_json("s", user)
                    self.assertEqual((client.calls, client.cache_hits), (1, 1))
            ollama = LLMClient(LLMConfig(base_url=base, model="fake", api_key="x"), cache_dir=None)
            self.assertEqual(ollama.list_models(), ["fake:latest"])
            missing = LLMClient(LLMConfig(base_url=base, model="missing", api_key="x"), cache_dir=None)
            with self.assertRaises(LLMError):
                missing.chat_json("s", user)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
