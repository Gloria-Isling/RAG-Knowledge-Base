"""第五步：固定问题和资料，保存检索指标及可供人工复核的逐题结果。"""

import argparse
import hashlib
import importlib.metadata
import json
import math
import platform
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from urllib.request import urlopen

from answer import ANSWER_SCHEMA, DEFAULT_MODEL, GENERATION_OPTIONS, SYSTEM_PROMPT, generate_answer
from prepare import DEFAULT_CHUNKS, ROOT, load_chunks
from retrieve import (
    CPU_THREADS,
    METHODS,
    MODEL_NAME,
    MODEL_REVISION,
    QUERY_PREFIX,
    RERANKER_NAME,
    RERANKER_REVISION,
    Retriever,
    corpus_digest,
)


def evidence_matches(evidence, hit):
    matches = (
        evidence["source"] == hit["source"]
        and evidence["page"] == hit["page"]
        and evidence["quote"] in hit["text"]
    )
    if matches and "start" in evidence:
        # 同一句话可能重复出现；有坐标时必须命中标注的那一次。
        start, end = evidence["start"], evidence["end"]
        matches = (
            hit["start"] <= start < end <= hit["end"]
            and hit["text"][start - hit["start"] : end - hit["start"]] == evidence["quote"]
        )
    return matches


def retrieval_metrics(hits, evidence):
    """按原文证据计召回；重叠块包含同一证据时只计算一次。"""
    if not evidence:
        raise ValueError("不可回答问题不能混入检索 Recall/MRR 的分母。")
    recall = sum(any(evidence_matches(item, hit) for hit in hits[:5]) for item in evidence) / len(
        evidence
    )
    first_rank = next(
        (
            rank
            for rank, hit in enumerate(hits[:10], 1)
            if any(evidence_matches(item, hit) for item in evidence)
        ),
        None,
    )
    return {"recall_at_5": recall, "mrr_at_10": 1 / first_rank if first_rank else 0.0}


def load_questions(path, chunks, split=None):
    questions = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not questions or len({q["id"] for q in questions}) != len(questions):
        raise ValueError("问题不能为空，id 不能重复。")
    if any("split" in q for q in questions) and split is None:
        raise ValueError("此题库有数据划分，请显式指定 --split dev、validation、test 或 all。")
    if split and split != "all":
        questions = [q for q in questions if q.get("split") == split]
    if not questions:
        raise ValueError("所选划分中没有问题。")
    for question in questions:
        if (
            type(question.get("answerable")) is not bool
            or not question.get("question", "").strip()
            or not question.get("reference_answer", "").strip()
            or not isinstance(question.get("evidence"), list)
        ):
            raise ValueError(f"问题 {question.get('id')} 的格式不完整。")
        if bool(question["evidence"]) != question["answerable"]:
            raise ValueError(f"问题 {question['id']} 的 answerable 和 evidence 不一致。")
        for evidence in question["evidence"]:
            if not evidence.get("quote", "").strip() or not any(
                evidence_matches(evidence, c) for c in chunks
            ):
                raise ValueError(
                    f"问题 {question['id']} 的标注证据无法在文本块中找到。请检查资料版本、切分边界或缩短标注摘录。"
                )
    return questions


def summarize(rows, generated):
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    times = sorted(row["retrieval_ms"] for row in rows)
    summary = {
        "answerable_count": len(answerable),
        "unanswerable_count": len(unanswerable),
        "recall_at_5": mean(row["recall_at_5"] for row in answerable) if answerable else None,
        "mrr_at_10": mean(row["mrr_at_10"] for row in answerable) if answerable else None,
        "retrieval_ms_mean": mean(times),
        "retrieval_ms_median": median(times),
        "retrieval_ms_p95": times[math.ceil(0.95 * len(times)) - 1],
    }
    if generated:
        # 调用失败或引用格式错误，不算“成功识别出无法回答”。
        refusals = {"abstained", "no_evidence"}
        summary["unanswerable_abstention_rate"] = (
            sum(row["generation"]["status"] in refusals for row in unanswerable) / len(unanswerable)
            if unanswerable
            else None
        )
        summary["answerable_false_abstention_rate"] = (
            sum(row["generation"]["status"] in refusals for row in answerable) / len(answerable)
            if answerable
            else None
        )
        summary["generation_failure_count"] = sum(
            row["generation"]["status"] in {"invalid_output", "error"} for row in rows
        )
        generation_times = sorted(row.get("generation_ms", 0) for row in rows)
        summary["generation_ms_median"] = median(generation_times)
        summary["generation_ms_p95"] = generation_times[math.ceil(0.95 * len(rows)) - 1]
        # 正确性与语义引用支持留给人工打分，不能用程序格式检查冒充。
        summary["answer_correctness_human"] = None
        summary["citation_support_human"] = None
    return summary


def run_evaluation(
    chunks,
    questions,
    methods,
    generate=False,
    model=DEFAULT_MODEL,
    repeats=3,
    checkpoint=None,
    run_key=None,
):
    if repeats < 1:
        raise ValueError("计时重复次数至少为 1。")
    saved = []
    if checkpoint and checkpoint.exists():
        progress = json.loads(checkpoint.read_text(encoding="utf-8"))
        if progress["run_key"] != run_key:
            raise ValueError("断点与当前代码/数据/配置不一致。请换 --output 路径，保留旧结果。")
        saved = progress["rows"]
    completed = {(row["method"], row["id"]): row for row in saved}
    started = perf_counter()
    retriever = Retriever(chunks)
    setup_seconds = {"bm25_index": perf_counter() - started}
    if any(method != "bm25" for method in methods):
        started = perf_counter()
        retriever.ensure_dense()
        setup_seconds["dense_load_and_index"] = perf_counter() - started
    if "rerank" in methods:
        started = perf_counter()
        retriever.ensure_reranker()
        setup_seconds["reranker_load"] = perf_counter() - started
    records, summaries = [], {}
    for method in methods:
        # 将一次预热和模型加载移出检索计时；混合检索包含两个检索器和融合本身。
        retriever.search("检索资料", method, top_k=10)
        rows = []
        for question in questions:
            if (method, question["id"]) in completed:
                rows.append(completed[(method, question["id"])])
                continue
            samples = []
            for _ in range(repeats):
                started = perf_counter()
                hits = retriever.search(question["question"], method, top_k=10)
                samples.append((perf_counter() - started) * 1000)
            row = dict(
                question,
                method=method,
                retrieval_ms=median(samples),
                retrieval_ms_samples=samples,
                hits=hits,
            )
            if question["answerable"]:
                row.update(retrieval_metrics(hits, question["evidence"]))
            if generate:
                started = perf_counter()
                try:
                    row["generation"] = generate_answer(question["question"], hits[:5], model)
                except (ValueError, RuntimeError, OSError) as error:
                    row["generation"] = {"status": "error", "error": str(error)}
                row["generation_ms"] = (perf_counter() - started) * 1000
                row["answer_human_review"] = {
                    "correctness_0_to_2": None,
                    "citation_support_0_to_2": None,
                    "notes": "",
                }
            rows.append(row)
            saved.append(row)
            if checkpoint:
                checkpoint.parent.mkdir(parents=True, exist_ok=True)
                temporary = checkpoint.with_suffix(".tmp")
                temporary.write_text(
                    json.dumps({"run_key": run_key, "rows": saved}, ensure_ascii=False),
                    encoding="utf-8",
                )
                temporary.replace(checkpoint)
            print(f"已完成 {method} / {question['id']}", flush=True)
        summaries[method] = summarize(rows, generate)
        records.extend(rows)
    return setup_seconds, summaries, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--questions", type=Path, default=ROOT / "data/demo/questions.jsonl")
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=["bm25"])
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/evaluation.json")
    parser.add_argument("--split", choices=("dev", "validation", "test", "all"))
    parser.add_argument("--repeats", type=int, default=3, help="预热后每题检索重复次数，报告中位数")
    parser.add_argument(
        "--generate", action="store_true", help="额外调用本地生成模型；默认只评测检索"
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    try:
        chunks = load_chunks(args.chunks)
        questions = load_questions(args.questions, chunks, args.split)
        model_digest = None
        if args.generate:
            with urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
                installed = json.load(response)["models"]
            model_digest = next((m["digest"] for m in installed if m["name"] == args.model), None)
            if model_digest is None:
                raise ValueError(
                    f"本地没有模型 {args.model}，请先安装或通过 --model 指定已安装模型。"
                )
        code_hashes = {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in ("prepare.py", "retrieve.py", "answer.py", "evaluate.py")
        }
        identity = {
            "code": code_hashes,
            "corpus": corpus_digest(chunks),
            "questions": questions,
            "methods": args.methods,
            "split": args.split,
            "generate": args.generate,
            "model": args.model,
            "digest": model_digest,
            "repeats": args.repeats,
        }
        run_key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        setup, summaries, records = run_evaluation(
            chunks,
            questions,
            list(dict.fromkeys(args.methods)),
            args.generate,
            args.model,
            args.repeats,
            args.output.with_suffix(".progress.json"),
            run_key,
        )
        package_names = (
            "pypdf",
            "jieba",
            "streamlit",
            "sentence-transformers",
            "transformers",
            "faiss-cpu",
            "numpy",
            "torch",
        )
        versions = {}
        for name in package_names:
            try:
                versions[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                pass
        report = {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "data_role": "自编教学演示，不是独立测试集"
            if args.questions.resolve() == (ROOT / "data/demo/questions.jsonl").resolve()
            else "AI 起草课程题库；人工复核待完成"
            if args.split
            else "用户提供；须自行确认数据划分",
            "split": args.split,
            "corpus_sha256": corpus_digest(chunks),
            "questions_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
            "chunk_count": len(chunks),
            "code_sha256": code_hashes,
            "run_key": run_key,
            "python": platform.python_version(),
            "packages": versions,
            "config": {
                "bm25_k1": 1.5,
                "bm25_b": 0.75,
                "rrf_k": 60,
                "candidates": 20,
                "embedding_model": MODEL_NAME,
                "embedding_revision": MODEL_REVISION,
                "query_prefix": QUERY_PREFIX,
                "device": "cpu",
                "cpu_threads": CPU_THREADS,
                "retrieval_repeats": args.repeats,
                "reranker_model": RERANKER_NAME,
                "reranker_revision": RERANKER_REVISION,
                "generation_enabled": args.generate,
                "generation_model": args.model if args.generate else None,
                "generation_model_digest": model_digest,
                "generation_options": GENERATION_OPTIONS,
                "generation_context_top_k": 5,
                "prompt_sha256": hashlib.sha256(
                    (SYSTEM_PROMPT + json.dumps(ANSWER_SCHEMA, sort_keys=True)).encode()
                ).hexdigest(),
            },
            "metric_definition": "Recall@5 按标注原文证据计召回；同一证据出现在多个重叠块只算一次。MRR@10 取第一个包含任一证据的结果。",
            "setup_seconds": setup,
            "summary": summaries,
            "records": records,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        parser.exit(1, f"评测失败：{error}\n")
    print(json.dumps(summaries, ensure_ascii=False, indent=2))
    print(f"逐题记录已保存到：{args.output}")


if __name__ == "__main__":
    main()
