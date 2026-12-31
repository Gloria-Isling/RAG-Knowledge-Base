"""第十六步：从保存的排名追踪每条标注证据，离线复算回答实际引用了哪些原文。"""

import argparse
import json
from pathlib import Path

from compare_versions import check, verify_version
from evaluate import evidence_matches
from experiment import FROZEN, PUBLIC, QUESTIONS, save_json
from prepare import ROOT, prepare_folder

VERSIONS = {
    "原版": ("course-test.json", QUESTIONS),
    "修订版": ("course-v2-followup.json", QUESTIONS.with_name("questions-v2.jsonl")),
}
METHODS = {"bm25": "B1 关键词", "dense": "B2 向量", "hybrid": "H1 融合", "rerank": "H2 重排"}
ARCHIVE = PUBLIC / "evidence-trace.json"


def locate_quote(chunk, quote):
    """同一摘录在块内出现多次时，无法断定模型引用了哪一次。"""
    start = chunk["text"].find(quote)
    if not quote or start < 0:
        raise ValueError("引用原文不在指定文本块中。")
    if chunk["text"].find(quote, start + 1) >= 0:
        return None
    start += chunk["start"]
    return dict(chunk, start=start, end=start + len(quote), text=quote)


def trace(row, index):
    """每条标注各算一次。排名从 1 开始，None 表示保存的前十块里找不到。"""
    hits = [index[h["chunk_id"]] for h in row["hits"]]
    citations = row["generation"]["citations"]
    cited = [index[c["chunk_id"]] for c in citations]
    quotes = [locate_quote(h, c["quote"]) for h, c in zip(cited, citations, strict=True)]
    spans = []
    for ev in row["evidence"]:
        rank = next((i for i, h in enumerate(hits, 1) if evidence_matches(ev, h)), None)
        spans.append(
            {
                "rank": rank,
                "in_cited_block": any(evidence_matches(ev, h) for h in cited),
                "in_quote": any(evidence_matches(ev, q) for q in quotes if q is not None),
            }
        )
    return {
        "id": row["id"],
        "method": row["method"],
        "status": row["generation"]["status"],
        "spans": spans,
        "ambiguous_quotes": quotes.count(None),
    }


def count(rows):
    # 资料外题没有标注原句。不要让 all([]) 把它们算作证据全覆盖。
    valid = [r for r in rows if r["spans"]]
    result = {"answerable": len(valid)}
    for k in (1, 3, 5, 10):
        result[f"full_at_{k}"] = sum(
            all(e["rank"] is not None and e["rank"] <= k for e in r["spans"]) for r in valid
        )
    result["answered"] = sum(r["status"] == "answered" for r in valid)
    for key in ("in_cited_block", "in_quote"):
        result[key] = sum(all(e[key] for e in r["spans"]) for r in valid)
    result["ambiguous_quotes"] = sum(r["ambiguous_quotes"] for r in valid)
    return result


def load_run(version):
    file, questions = VERSIONS[version]
    report = json.loads((PUBLIC / file).read_bytes())
    frozen = json.loads(FROZEN.read_bytes())
    setup = frozen["selected"]
    chunks = prepare_folder(
        ROOT / "data/course/documents", setup["size"], setup["overlap"], setup["strategy"]
    )
    verify_version(report, questions, chunks, frozen)
    index = {c["chunk_id"]: c for c in chunks}
    rows = [trace(r, index) for r in report["records"]]
    summary = {m: count([r for r in rows if r["method"] == m]) for m in METHODS}
    return (
        {"source": file, "run_key": report["run_key"], "summary": summary, "records": rows},
        report,
        index,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="另存复算结果，默认核对发布记录")
    args = parser.parse_args()
    result = {}
    for version in VERSIONS:
        result[version], _, _ = load_run(version)
        print(version, "前五块找全 / 通过检查的作答 / 引用块找全 / 摘录找全")
        for method, s in result[version]["summary"].items():
            print(
                METHODS[method], s["full_at_5"], s["answered"], s["in_cited_block"], s["in_quote"]
            )
    if args.output:
        save_json(args.output, result)
    else:
        check(result == json.loads(ARCHIVE.read_bytes()), "两版逐题追踪记录")
        print("两版追踪结果与发布文件一致。")


if __name__ == "__main__":
    main()
