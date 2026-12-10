"""第八步：先比较验证集切分，再冻结配置，最后运行测试集。"""

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone

from prepare import ROOT, prepare_folder, save_chunks

OUT = ROOT / "outputs/course"
PUBLIC = ROOT / "experiments"
FROZEN = PUBLIC / "frozen-config.json"
QUESTIONS = ROOT / "data/course/questions.jsonl"


def fingerprint():
    """使用统一换行的文本指纹，Windows 和 Linux 检出结果一致。"""
    paths = [ROOT / name for name in ("prepare.py", "retrieve.py", "answer.py", "evaluate.py")]
    paths += [QUESTIONS, ROOT / "data/course/manifest.json"]
    paths += sorted((ROOT / "data/course/documents").glob("*.txt"))
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(
            p.read_text(encoding="utf-8").encode("utf-8")
        ).hexdigest()
        for p in paths
    }


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def evaluate(split, size, strategy, methods, generate=False):
    name = f"{split}-{strategy}-{size}"
    chunks_path, output = OUT / f"{name}.jsonl", OUT / f"{name}.json"
    chunks = prepare_folder(ROOT / "data/course/documents", size, 40, strategy)
    save_chunks(chunks, chunks_path)
    command = [
        sys.executable,
        str(ROOT / "evaluate.py"),
        "--chunks",
        str(chunks_path),
        "--questions",
        str(QUESTIONS),
        "--split",
        split,
        "--methods",
        *methods,
        "--output",
        str(output),
        "--repeats",
        "3",
    ]
    if generate:
        command.append("--generate")
    subprocess.run(command, check=True, cwd=ROOT)
    report = json.loads(output.read_text(encoding="utf-8"))
    report["chunking"] = {"strategy": strategy, "size": size, "overlap": 40}
    # 公开记录保留全部排名、分数和生成结果；正文由坐标在已发布教材中重建。
    for row in report["records"]:
        for hit in row["hits"]:
            hit.pop("text", None)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("validation", "test"))
    args = parser.parse_args()
    if args.stage == "validation":
        if FROZEN.exists():
            raise SystemExit("已存在冻结配置。请保留原实验记录；新实验使用独立目录。")
        reports = [
            evaluate("validation", size, strategy, ["hybrid"])
            for strategy in ("fixed", "paragraph")
            for size in (160, 240, 360)
        ]
        # 事先确定规则：优先证据 Recall，再 MRR，再较小块，最后 fixed。
        selected = max(
            reports,
            key=lambda r: (
                r["summary"]["hybrid"]["recall_at_5"],
                r["summary"]["hybrid"]["mrr_at_10"],
                -r["chunking"]["size"],
                r["chunking"]["strategy"] == "fixed",
            ),
        )
        save_json(PUBLIC / "validation-ablation.json", reports)
        save_json(
            FROZEN,
            {
                "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                "selection_rule": "H1 validation evidence Recall@5 > MRR@10 > smaller size > fixed",
                "selected": selected["chunking"],
                "fingerprints": fingerprint(),
                "methods": ["bm25", "dense", "hybrid", "rerank"],
                "annotation_status": "AI drafted; human review pending by user decision",
                "test_used_for_selection": False,
            },
        )
        print("已冻结配置：", selected["chunking"], flush=True)
    else:
        if not FROZEN.exists():
            raise SystemExit("请先完成 validation 阶段，不能直接用测试题选择参数。")
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
        if frozen["fingerprints"] != fingerprint():
            raise SystemExit("代码或资料在冻结后发生变化，不能把新运行当作原冻结配置的测试。")
        c = frozen["selected"]
        report = evaluate("test", c["size"], c["strategy"], frozen["methods"], generate=True)
        report["frozen_config"] = frozen
        save_json(PUBLIC / "course-test.json", report)
        print("测试结果已保存：experiments/course-test.json", flush=True)


if __name__ == "__main__":
    main()
