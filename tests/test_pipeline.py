"""不下载模型的回归检查；真实 BGE/Ollama 运行另外记录在开发日志。"""

import io
import json
import math
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from answer import generate_answer, validate_answer
from evaluate import evidence_matches, load_questions, retrieval_metrics, run_evaluation, summarize
from import_corpus import markdown_to_text, sha256
from prepare import ROOT, chunk_document, clean_text, load_chunks, prepare_folder, save_chunks
from retrieve import BM25, Retriever, reciprocal_rank_fusion
from review_failures import diagnose, restore_lines
from trace_evidence import count, locate_quote, trace


def record(chunk_id, text, source="notes.txt"):
    return {
        "chunk_id": chunk_id,
        "text": text,
        "source": source,
        "page": None,
        "start": 0,
        "end": len(text),
    }


class ReplayTests(unittest.TestCase):
    def test_newline_recovery_keeps_original_and_rejects_ambiguous_matches(self):
        item = {"source_id": "1", "text": "回答。", "quote": "原文"}
        payload = {"abstain": False, "sentences": [item]}
        self.assertTrue(restore_lines(payload, [record("a", "原\n文")]))
        self.assertEqual(item["quote"], "原文")
        for text in ("原\n文原\n文", "原 文", "原。文", "原句"):
            self.assertFalse(restore_lines(payload, [record("a", text)]))

    def test_replay_never_moves_a_quote_to_another_source(self):
        item = {"source_id": "1", "text": "回答。", "quote": "原文"}
        payload = {"abstain": False, "sentences": [item]}
        hits = [record("a", "片段"), record("b", "原文")]
        for number, issue in (("1", "原句在其他候选块"), ("3", "编号越界")):
            item["source_id"] = number
            self.assertEqual(diagnose(payload, hits), issue)
            self.assertFalse(restore_lines(payload, hits))


class PreparationTests(unittest.TestCase):
    def test_textbook_cleanup_drops_code_and_exercises(self):
        markdown = "# 标题\n正文 **词元** &lt;unk&gt;。\n\n```python\nraise RuntimeError()\n```\n\n## 练习\n这不是给定的答案"
        text = markdown_to_text(markdown)
        self.assertIn("词元 <unk>", text)
        self.assertNotIn("RuntimeError", text)
        self.assertNotIn("这不是给定的答案", text)

    def test_pinned_textbook_files_match_manifest(self):
        manifest = json.loads((ROOT / "data/course/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["documents"]), 24)
        for item in manifest["documents"]:
            content = (ROOT / "data/course/documents" / item["file"]).read_bytes()
            self.assertEqual(sha256(content), item["text_sha256"])

    def test_coverage_overlap_and_stable_ids(self):
        content = "甲乙丙丁戊己庚辛壬癸子丑寅卯".encode()
        chunks = chunk_document("notes.txt", content, chunk_size=6, overlap=2)
        self.assertEqual([c["start"] for c in chunks], [0, 4, 8])
        text = chunks[0]["text"] + "".join(c["text"][2:] for c in chunks[1:])
        self.assertEqual(text, content.decode())
        self.assertEqual(chunks, chunk_document("notes.txt", content, 6, 2))
        self.assertTrue(all(c["page"] is None for c in chunks))

    def test_paragraph_chunks_cover_text_and_preserve_offsets(self):
        text = "第一段。\n\n第二段比前一段长。\n\n" + "长" * 100 + "。末段。"
        for overlap in (0, 4, 15):
            chunks = chunk_document("a.txt", text.encode(), 20, overlap, "paragraph")
            covered = set()
            for c in chunks:
                self.assertEqual(c["text"], text[c["start"] : c["end"]])
                self.assertLessEqual(len(c["text"]), 20)
                covered.update(range(c["start"], c["end"]))
            self.assertEqual(covered, set(range(len(text))))

    def test_parameter_errors(self):
        for size, overlap in [(0, 0), (10, 10), (10, -1)]:
            with self.assertRaises(ValueError):
                chunk_document("a.txt", b"text", size, overlap)

    def test_utf8_bom_cleaning_and_empty_input(self):
        chunks = chunk_document("a.txt", "\ufeff甲\r\n\r\n乙".encode("utf-8"))
        self.assertEqual(chunks[0]["text"], "甲\n\n乙")
        self.assertEqual(chunk_document("a.txt", b"  \n "), [])
        self.assertEqual(clean_text("  a\t b\r\n\r\n\r\nc  "), "a b\n\nc")

    def test_pdf_keeps_page_numbers_and_warns_about_blank_pages(self):
        writer = PdfWriter()
        for text in ("page one", "page two"):
            page = writer.add_blank_page(width=200, height=200)
            font = DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
            page[NameObject("/Resources")] = DictionaryObject(
                {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
            )
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
            page[NameObject("/Contents")] = stream
        writer.add_blank_page(width=200, height=200)
        buffer = io.BytesIO()
        writer.write(buffer)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            chunks = chunk_document("lecture.pdf", buffer.getvalue())
        self.assertEqual([c["page"] for c in chunks], [1, 2])
        self.assertEqual([c["text"] for c in chunks], ["page one", "page two"])
        self.assertTrue(any("第 3 页" in str(notice.message) for notice in notices))

    def test_nested_sources_and_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for name in ("chapter1", "chapter2"):
                (folder / name).mkdir()
                (folder / name / "same.txt").write_text("课程资料", encoding="utf-8")
            chunks = prepare_folder(folder)
            self.assertEqual(len({c["chunk_id"] for c in chunks}), 2)
            output = folder / "chunks.jsonl"
            save_chunks(chunks, output)
            self.assertEqual(load_chunks(output), chunks)


class RetrievalTests(unittest.TestCase):
    def test_bm25_matches_hand_calculation(self):
        index = BM25([record("1", "apple apple"), record("2", "banana")])
        hits = index.search("apple", 5)
        expected = math.log(2) * 2 * 2.5 / (2 + 1.5 * (0.25 + 0.75 * 2 / 1.5))
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0]["score"], expected)

    def test_no_match_and_blank_query_do_not_fabricate_evidence(self):
        index = Retriever([record("1", "检索增强生成")])
        self.assertEqual(index.search("xyzzynotfound"), [])
        self.assertEqual(index.search("？！"), [])
        self.assertEqual(index.search("  "), [])

    def test_rrf_uses_ranks_and_does_not_count_duplicates_twice(self):
        first, second = record("1", "甲"), record("2", "乙")
        hits = reciprocal_rank_fusion([[first, first], [second, first]], 2)
        self.assertEqual(hits[0]["chunk_id"], "1")
        self.assertAlmostEqual(hits[0]["score"], 1 / 61 + 1 / 62)

    def test_invalid_search_parameters(self):
        index = Retriever([record("1", "abc")])
        with self.assertRaises(ValueError):
            index.search("abc", top_k=0)
        with self.assertRaises(ValueError):
            index.search("abc", method="unknown")

    def test_reranker_receives_fused_candidates_and_preserves_sources(self):
        chunks = [record(str(i), "检索 " + str(i)) for i in range(25)]
        index = Retriever(chunks, candidates=20)
        with (
            patch.object(index, "dense_search", return_value=list(reversed(chunks))[:20]),
            patch.object(index, "rerank", side_effect=lambda q, hits, k: hits[:k]) as call,
        ):
            hits = index.search("检索", "rerank", top_k=5)
        self.assertEqual(len(call.call_args.args[1]), 20)
        self.assertEqual(len(hits), 5)
        self.assertTrue(all(hit["source"] == "notes.txt" for hit in hits))


class EvaluationTests(unittest.TestCase):
    def test_course_annotations_and_chapter_split(self):
        groups = {}
        for size, strategy in ((s, t) for s in (160, 240, 360) for t in ("fixed", "paragraph")):
            chunks = prepare_folder(ROOT / "data/course/documents", size, 40, strategy)
            questions = load_questions(ROOT / "data/course/questions.jsonl", chunks, "all")
            self.assertEqual(len(questions), 120)
            self.assertEqual(sum(q["answerable"] for q in questions), 96)
            for q in questions:
                groups.setdefault(q["group_id"], set()).add(q["split"])
        self.assertTrue(all(len(splits) == 1 for splits in groups.values()))
        self.assertEqual(len({q["question"] for q in questions}), 120)
        with self.assertRaises(ValueError):
            load_questions(ROOT / "data/course/questions.jsonl", chunks)

    def test_checkpoint_resume_and_mismatch(self):
        chunks = [record("1", "apple")]
        questions = [
            {
                "id": "q",
                "question": "apple",
                "answerable": True,
                "evidence": [{"source": "notes.txt", "page": None, "quote": "apple"}],
            }
        ]
        with tempfile.TemporaryDirectory() as temporary:
            checkpoint = Path(temporary) / "progress.json"
            _, first, rows = run_evaluation(
                chunks, questions, ["bm25"], repeats=1, checkpoint=checkpoint, run_key="same"
            )
            _, resumed, reused = run_evaluation(
                chunks, questions, ["bm25"], repeats=1, checkpoint=checkpoint, run_key="same"
            )
            self.assertEqual(first, resumed)
            self.assertEqual(rows, reused)
            with self.assertRaises(ValueError):
                run_evaluation(chunks, questions, ["bm25"], checkpoint=checkpoint, run_key="other")

    def test_evidence_offset_disambiguates_repeated_text(self):
        evidence = {"source": "notes.txt", "page": None, "quote": "甲", "start": 10, "end": 11}
        self.assertFalse(evidence_matches(evidence, record("1", "甲")))
        self.assertTrue(evidence_matches(evidence, dict(record("2", "甲"), start=10, end=11)))

    def test_recall_deduplicates_overlap_and_mrr_uses_first_match(self):
        evidence = [{"source": "notes.txt", "page": None, "quote": text} for text in ("甲", "乙")]
        hits = [record("0", "无关"), record("1", "甲"), record("2", "甲")]
        metrics = retrieval_metrics(hits, evidence)
        self.assertEqual(metrics, {"recall_at_5": 0.5, "mrr_at_10": 0.5})

    def test_demo_annotations_match_default_chunks(self):
        chunks = prepare_folder(ROOT / "data/demo/notes")
        questions = load_questions(ROOT / "data/demo/questions.jsonl", chunks)
        self.assertEqual(sum(q["answerable"] for q in questions), 12)
        self.assertEqual(sum(not q["answerable"] for q in questions), 3)

    def test_failures_are_not_counted_as_correct_abstentions(self):
        rows = [
            {"answerable": False, "retrieval_ms": 1, "generation": {"status": "invalid_output"}},
            {"answerable": False, "retrieval_ms": 2, "generation": {"status": "abstained"}},
        ]
        summary = summarize(rows, generated=True)
        self.assertEqual(summary["unanswerable_abstention_rate"], 0.5)
        self.assertEqual(summary["generation_failure_count"], 1)
        self.assertIsNone(summary["recall_at_5"])


class AnswerTests(unittest.TestCase):
    def setUp(self):
        self.hits = [record("stable-hash-id", "重叠降低句子被截断的风险。")]
        self.payload = {
            "abstain": False,
            "sentences": [
                {
                    "text": "重叠有助于保留完整信息。",
                    "source_id": "1",
                    "quote": "重叠降低句子被截断的风险。",
                }
            ],
        }

    def test_valid_citation_is_traceable(self):
        result = validate_answer(self.payload, self.hits)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["citations"][0]["chunk_id"], "stable-hash-id")

    def test_unknown_citations_and_fabricated_quotes_are_rejected(self):
        for key, value in (("source_id", "missing"), ("quote", "不在原文中的说法")):
            payload = json.loads(json.dumps(self.payload))
            payload["sentences"][0][key] = value
            with self.assertRaises(ValueError):
                validate_answer(payload, self.hits)

    def test_no_evidence_skips_model_call(self):
        with patch("answer.urlopen") as call:
            self.assertEqual(generate_answer("问题", [])["status"], "no_evidence")
            call.assert_not_called()

    def test_malformed_model_output_is_a_failure_not_a_successful_refusal(self):
        response = io.BytesIO(
            json.dumps({"done": True, "message": {"content": "not json"}}).encode()
        )
        with patch("answer.urlopen", return_value=response):
            self.assertEqual(generate_answer("问题", self.hits)["status"], "invalid_output")


class EvidenceTraceTests(unittest.TestCase):
    def test_quote_uses_absolute_offsets_and_rejects_ambiguous_location(self):
        chunk = dict(record("a", "起点原句。"), start=120, end=125)
        span = locate_quote(chunk, "原句")
        self.assertEqual((span["start"], span["end"]), (122, 124))
        self.assertIsNone(locate_quote(record("b", "甲甲甲"), "甲甲"))
        with self.assertRaises(ValueError):
            locate_quote(chunk, "不存在")

    def test_two_spans_and_absent_questions_have_different_denominators(self):
        chunk = record("a", "甲乙丙丁")
        row = {
            "id": "q1",
            "method": "bm25",
            "hits": [chunk],
            "evidence": [
                dict(source="notes.txt", page=None, start=0, end=2, quote="甲乙"),
                dict(source="notes.txt", page=None, start=2, end=4, quote="丙丁"),
            ],
            "generation": {"status": "answered", "citations": [{"chunk_id": "a", "quote": "甲乙"}]},
        }
        saved = trace(row, {"a": chunk})
        stats = count([saved, dict(saved, id="q2", spans=[])])
        self.assertEqual(stats["answerable"], 1)
        self.assertEqual(stats["in_cited_block"], 1)
        self.assertEqual(stats["in_quote"], 0)
        self.assertEqual(stats["full_at_1"], 1)


class InterfaceTests(unittest.TestCase):
    def test_offline_review_switches_version_and_supports_absent_questions(self):
        from streamlit.testing.v1 import AppTest

        with patch("answer.urlopen") as model, patch("retrieve.Retriever.search") as search:
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.radio[0].set_value("实验复盘").run()
            self.assertFalse(app.exception or app.error)
            self.assertEqual(len(app.selectbox[0].options), 60)
            self.assertEqual(app.table[0].value["原句名次"].tolist(), ["3", "前十未见", "8", "3"])
            app.selectbox[0].set_value("glove-01").run()
            app.radio[1].set_value("修订版").run()
            self.assertEqual(app.table[0].value["原句名次"].iloc[3], "7、3")
            app.selectbox[0].set_value("bptt-05").run()
            self.assertIn("资料外", app.info[0].value)
            self.assertFalse(app.exception or app.error)
            model.assert_not_called()
            search.assert_not_called()

    def test_default_ui_and_bm25_submit(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        app.button[0].click().run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertGreater(len(app.expander), 0)
        self.assertTrue(any("词元" in element.value for element in app.text))


if __name__ == "__main__":
    unittest.main()
