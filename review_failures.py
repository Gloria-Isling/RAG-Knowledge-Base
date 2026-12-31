"""第十四步：重放原版引用失败的回答，区分编号、片段选择和摘录问题。"""

import argparse
import copy
import json
from collections import Counter
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.request import urlopen

import answer
from experiment import FROZEN, PUBLIC, fingerprint, save_json
from prepare import ROOT, prepare_folder
from retrieve import corpus_digest

ARCHIVE = PUBLIC / "citation-replay.json"
OUTPUT = ROOT / "outputs" / ARCHIVE.name


def diagnose(payload, hits):
    """每次调用只取第一处不匹配，分母是调用次数，不是引用条数。"""
    sources = {str(i): h["text"] for i, h in enumerate(hits, 1)}
    for item in payload["sentences"]:
        number, quote = item["source_id"], item["quote"]
        if number not in sources:
            return "编号越界"
        if quote not in sources[number]:
            if any(quote in text for text in sources.values()):
                return "原句在其他候选块"
            return "前五块均无逐字匹配"
    return "未发现编号或摘录不匹配"


def restore_lines(payload, hits):
    """只做离线对照。仅在原编号片段内唯一命中时还原换行，再走原版校验。"""
    candidate = copy.deepcopy(payload)
    sources = {str(i): h["text"] for i, h in enumerate(hits, 1)}
    for item in candidate["sentences"]:
        text, quote = sources.get(item["source_id"], ""), item["quote"]
        if quote in text:
            continue
        # positions 把去掉换行后的下标映射回原文，空格、标点、公式都保持不变。
        flat, target = text.replace("\n", ""), quote.replace("\n", "")
        start = flat.find(target)
        if not target or start < 0 or flat.find(target, start + 1) >= 0:
            return False
        positions = [i for i, char in enumerate(text) if char != "\n"]
        item["quote"] = text[positions[start] : positions[start + len(target) - 1] + 1]
    try:
        return answer.validate_answer(candidate, hits)["status"] == "answered"
    except ValueError:
        return False


def run(replay=False):
    test = json.loads((PUBLIC / "course-test.json").read_bytes())
    frozen = json.loads(FROZEN.read_bytes())
    setup = frozen["selected"]
    chunks = prepare_folder(
        ROOT / "data/course/documents", setup["size"], setup["overlap"], setup["strategy"]
    )
    if corpus_digest(chunks) != test["corpus_sha256"] or fingerprint() != frozen["fingerprints"]:
        raise ValueError("请使用原版教材、题库和脚本。")
    index = {c["chunk_id"]: c for c in chunks}
    cases = [r for r in test["records"] if r["generation"]["status"] == "invalid_output"]
    meta = {"original_run_key": test["run_key"], "config": test["config"]}
    if replay:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
            models = json.load(response)["models"]
        if not any(
            m["name"] == answer.DEFAULT_MODEL
            and m["digest"] == test["config"]["generation_model_digest"]
            for m in models
        ):
            raise ValueError("本地模型与正式测试不一致。")
        log = {**meta, "started_at_utc": datetime.now(timezone.utc).isoformat(), "records": []}
    else:
        log = json.loads(ARCHIVE.read_bytes())
        if any(log[k] != v for k, v in meta.items()):
            raise ValueError("重放记录对应的实验版本不一致。")

    counts = Counter()
    restored = Counter()
    for n, case in enumerate(cases):
        hits = [index[h["chunk_id"]] for h in case["hits"][:5]]
        row = {"method": case["method"], "id": case["id"]}
        if replay:
            # 包装函数仍调用原校验逻辑，只在它拒绝显示回答前记录模型返回的内容。
            with patch.object(answer, "validate_answer", wraps=answer.validate_answer) as check:
                result = answer.generate_answer(case["question"], hits)
            if not check.called:
                raise ValueError(f"{row} 未返回可供核对的内容，请检查本地服务。")
            payload = check.call_args.args[0]
        else:
            payload = log["records"][n]["payload"]
        try:
            status = answer.validate_answer(payload, hits)["status"]
        except ValueError:
            status = "invalid_output"
        issue = diagnose(payload, hits) if status == "invalid_output" else "本次未复现"
        row.update(payload=payload, status=status, issue=issue)
        if replay:
            if result["status"] != status:
                raise ValueError(f"{row['id']} 的校验结果不一致。")
            log["records"].append(row)
            print(n + 1, row["method"], row["id"], issue, flush=True)
        elif row != log["records"][n]:
            raise ValueError(f"记录与核验结果不同，请检查 {row['method']} / {row['id']}")
        counts[issue] += 1
        if status == "invalid_output" and restore_lines(payload, hits):
            restored["可答题" if case["answerable"] else "资料外题"] += 1
    if replay:
        log["counts"] = dict(counts)
        save_json(OUTPUT, log)
        print("重放记录已另存至", OUTPUT)
    elif len(log["records"]) != len(cases) or log["counts"] != counts:
        raise ValueError("重放记录数量或分类汇总不一致。")
    print(f"共核对 {len(cases)} 次原版引用失败", dict(counts))
    print("仅还原原文换行后通过引用检查", dict(restored))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="实际调用本机模型，默认只离线核对")
    run(parser.parse_args().replay)
