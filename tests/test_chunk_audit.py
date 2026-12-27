"""Replay validation metrics from saved rankings without loading the models."""
import json
import statistics
import unittest

from evaluate import load_questions, retrieval_metrics
from experiment import FROZEN, PUBLIC, QUESTIONS, fingerprint
from prepare import ROOT, clean_text, prepare_folder


class ChunkAudit(unittest.TestCase):
    def test_validation_replay(self):
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
        self.assertEqual(fingerprint(), frozen["fingerprints"])
        folder = ROOT / "data/course/documents"
        texts = {p.name: clean_text(p.read_text(encoding="utf-8")) for p in folder.glob("*.txt")}
        questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
        val = {q["id"]: q for q in questions if q["split"] == "validation"}
        runs = json.loads((PUBLIC / "validation-ablation.json").read_text(encoding="utf-8"))
        expected = {(s, n, 40) for s in ("fixed", "paragraph") for n in (160, 240, 360)}
        scores = {}
        for run in runs:
            c = run["chunking"]
            strategy, size, overlap = c["strategy"], c["size"], c["overlap"]
            expected.remove((strategy, size, overlap))
            chunks = prepare_folder(folder, size, overlap, strategy)
            revised = load_questions(QUESTIONS.with_name("questions-v2.jsonl"), chunks, "all")
            self.assertEqual([(q["id"], q["split"]) for q in revised],
                             [(q["id"], q["split"]) for q in questions])
            self.assertEqual(sum(a != b for a, b in zip(questions, revised)), 10)
            index = {x["chunk_id"]: x for x in chunks}
            self.assertEqual(len(index), len(chunks))
            self.assertEqual(len(chunks), run["chunk_count"])
            ends = {}
            for x in chunks:
                src, start, end = x["source"], x["start"], x["end"]
                self.assertEqual(start, ends.get(src, overlap) - overlap)
                self.assertLessEqual(end - start, size)
                self.assertEqual(x["text"], texts[src][start:end])
                ends[src] = end
            self.assertEqual(ends, {k: len(v) for k, v in texts.items()})
            rows = run["records"]
            self.assertCountEqual([r["id"] for r in rows], list(val))
            metrics, times = [], []
            for r in rows:
                q = val[r["id"]]
                self.assertEqual(r["method"], "hybrid")
                for key in ("question", "answerable", "evidence"):
                    self.assertEqual(r[key], q[key])
                hits = []
                for h in r["hits"]:
                    chunk = index[h["chunk_id"]]
                    for key in ("source", "source_sha256", "page", "start", "end"):
                        self.assertEqual(h[key], chunk[key])
                    hits.append(chunk)
                times.append(statistics.median(r["retrieval_ms_samples"]))
                if q["answerable"]:
                    result = retrieval_metrics(hits, q["evidence"])
                    for key, value in result.items():
                        self.assertAlmostEqual(value, r[key])
                    metrics.append(result)
            summary = run["summary"]["hybrid"]
            self.assertEqual(len(metrics), 24)
            self.assertAlmostEqual(statistics.median(times), summary["retrieval_ms_median"])
            score = []
            for key in ("recall_at_5", "mrr_at_10"):
                value = statistics.mean(m[key] for m in metrics)
                self.assertAlmostEqual(value, summary[key])
                score.append(value)
            scores[(*score, -size, strategy == "fixed")] = c
        self.assertFalse(expected)
        self.assertEqual(scores[max(scores)], frozen["selected"])
