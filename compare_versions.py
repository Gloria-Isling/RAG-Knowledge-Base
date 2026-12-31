"""第十三步：用已保存的排名和教材原文复算两版结果，无需下载模型。"""

import hashlib
import json
from collections import Counter
from statistics import median

from evaluate import load_questions, retrieval_metrics, summarize
from experiment import FROZEN, PUBLIC, QUESTIONS, fingerprint
from prepare import ROOT, prepare_folder
from retrieve import corpus_digest, format_source


def check(condition, context):
    if not condition:
        raise ValueError(f"核对失败，请检查 {context}")


def verify_hit(hit, index):
    """记录中只存位置。重新取出原文前，先确认文件、页码和起止位置一致。"""
    chunk = index[hit["chunk_id"]]
    check(all(hit[k] == v for k, v in chunk.items() if k != "text"), hit["chunk_id"])
    return chunk


def verify_version(report, path, chunks, frozen):
    questions = load_questions(path, chunks, "all")
    test = {q["id"]: q for q in questions if q["split"] == "test"}
    index = {c["chunk_id"]: c for c in chunks}
    methods = frozen["methods"]
    check(report["split"] == "test" and report["chunking"] == frozen["selected"], path)
    check(
        len(chunks) == report["chunk_count"] and corpus_digest(chunks) == report["corpus_sha256"],
        path,
    )
    # 原版在 Windows 上保存了 CRLF 文件的指纹。仅允许换行符不同，题目也要逐条核对。
    text = path.read_text(encoding="utf-8")
    hashes = {hashlib.sha256(s.encode()).hexdigest() for s in (text, text.replace("\n", "\r\n"))}
    check(report["questions_sha256"] in hashes, path)

    rows = report["records"]
    pairs = Counter((r["method"], r["id"]) for r in rows)
    check(pairs == Counter((m, q) for m in methods for q in test), f"{path.name} 题号与方法")
    for row in rows:
        label = f"{path.name} {row['method']} {row['id']}"
        question = test[row["id"]]
        check(all(row[k] == v for k, v in question.items()), label)
        hits = [verify_hit(h, index) for h in row["hits"]]
        check(len({h["chunk_id"] for h in hits}) == len(hits) == 10, label)
        if question["answerable"]:
            scores = retrieval_metrics(hits, question["evidence"])
            check(all(row[k] == v for k, v in scores.items()), label)
        else:
            check("recall_at_5" not in row and "mrr_at_10" not in row, label)

        # 模型只看到前五块。检查可展示答案的引用，不为答案正确性打分。
        gen = row["generation"]
        check(gen["status"] in {"answered", "invalid_output", "abstained"}, label)
        check(bool(gen["citations"]) == (gen["status"] == "answered"), label)
        for i, citation in enumerate(gen["citations"], 1):
            check(citation["number"] == i and f"[{i}]" in gen["answer"], label)
            hit = next(h for h in hits[:5] if h["chunk_id"] == citation["chunk_id"])
            check(citation["source"] == format_source(hit), label)
            check(citation["quote"] and citation["quote"] in hit["text"], label)
        samples = row["retrieval_ms_samples"]
        check(len(samples) == 3 and median(samples) == row["retrieval_ms"], label)

    summary = {m: summarize([r for r in rows if r["method"] == m], True) for m in methods}
    check(summary == report["summary"], f"{path.name} 汇总")
    print(f"{path.name} 通过，共 {len(rows)} 条。以下依次为 Recall@5 和 MRR@10")
    for method, metrics in summary.items():
        print(f"  {method:8} {metrics['recall_at_5']:.4f}  {metrics['mrr_at_10']:.4f}")
    return {q["id"]: q for q in questions}


def main():
    frozen = json.loads(FROZEN.read_bytes())
    check(fingerprint() == frozen["fingerprints"], "冻结脚本、题库及教材指纹")
    setup = frozen["selected"]
    chunks = prepare_folder(
        ROOT / "data/course/documents", setup["size"], setup["overlap"], setup["strategy"]
    )
    original = json.loads((PUBLIC / "course-test.json").read_bytes())
    revised = json.loads((PUBLIC / "course-v2-followup.json").read_bytes())
    check(original["frozen_config"] == frozen, "原版冻结配置")
    core = ("prepare.py", "retrieve.py", "answer.py", "evaluate.py")
    check(original["code_sha256"] == {k: frozen["fingerprints"][k] for k in core}, "代码版本")
    for key in ("config", "code_sha256", "packages", "python", "metric_definition"):
        check(original[key] == revised[key], key)

    old = verify_version(original, QUESTIONS, chunks, frozen)
    new = verify_version(revised, QUESTIONS.with_name("questions-v2.jsonl"), chunks, frozen)
    check(old.keys() == new.keys(), "两版题号")
    check(all(old[q]["split"] == new[q]["split"] for q in old), "题目划分")
    changed = [q for q in old if old[q] != new[q]]
    print(
        f"共修订 {len(changed)} 题。测试集变更", [q for q in changed if old[q]["split"] == "test"]
    )
    # 题面相同，即使参考证据有改动，检索器收到的输入也应相同。
    before = {(r["method"], r["id"]): r for r in original["records"]}
    same = 0
    for row in revised["records"]:
        prev = before[row["method"], row["id"]]
        if prev["question"] == row["question"]:
            check(
                [h["chunk_id"] for h in prev["hits"]] == [h["chunk_id"] for h in row["hits"]],
                row["id"],
            )
            same += 1
    print(f"题面相同的 {same} 次检索，前十名文本块及顺序均一致。")


if __name__ == "__main__":
    main()
