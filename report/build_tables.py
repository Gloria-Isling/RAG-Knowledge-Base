"""从公开逐题记录生成论文表格；先核对计数和指标，再写入数值。"""

import json
import math
from collections import Counter
from pathlib import Path
from random import Random
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"


def write(name, text):
    (REPORT / name).write_text(text + "\n", encoding="utf-8", newline="\n")


def table(name, columns, header, rows, caption, label, resize=False):
    tabular = [
        r"\begin{tabular}{" + columns + "}",
        r"\toprule",
        header + r"\\",
        r"\midrule",
        *[r + r"\\" for r in rows],
        r"\bottomrule",
        r"\end{tabular}",
    ]
    if resize:
        tabular = [r"\resizebox{\columnwidth}{!}{", *tabular, r"}"]
    write(
        name,
        "\n".join(
            [
                r"\begin{table}[t]",
                r"\centering\small",
                *tabular,
                r"\caption{" + caption + "}",
                r"\label{" + label + "}",
                r"\end{table}",
            ]
        ),
    )


def followup_tables(result, names):
    """复测沿用原有题号。每个版本单列指标，不能把两次运行算成两套独立样本。"""
    folder = ROOT / "experiments"
    followup = json.loads((folder / "course-v2-followup.json").read_bytes())
    trace = json.loads((folder / "evidence-trace.json").read_bytes())
    rows = []
    for version, records in (("原版", result), ("修订版", followup)):
        assert trace[version]["run_key"] == records["run_key"]
        assert len(records["records"]) == len(trace[version]["records"]) == 240
    # 问题、标注均未变的记录逐项比较。失败记录只含状态和错误信息。
    after = {(r["method"], r["id"]): r for r in followup["records"]}
    stable = []
    for old in result["records"]:
        new = after[old["method"], old["id"]]
        if old["question"] == new["question"] and old["evidence"] == new["evidence"]:
            assert old["generation"] == new["generation"]
            stable.append(old["generation"]["status"])
    assert Counter(stable) == {"answered": 140, "invalid_output": 56, "abstained": 36}
    keys = (
        "full_at_1",
        "full_at_3",
        "full_at_5",
        "full_at_10",
        "answered",
        "in_cited_block",
        "in_quote",
    )
    for method, name in names.items():
        counts = trace["原版"]["summary"][method]
        assert counts["answerable"] == 48
        rows.append(name.split()[0] + " & " + " & ".join(str(counts[k]) for k in keys))
    table(
        "trace-table.tex",
        "lrrrrrrr",
        r"ID & @1 & @3 & @5 & @10 & A & C & Q",
        rows,
        "Original test set, 48 answerable questions. The first four counts require all "
        "spans by rank $k$. A counts accepted answers. C and Q require complete coverage "
        "by cited passages and by uniquely located quotations, respectively.",
        "tab:trace",
        resize=True,
    )
    # 同一道题在两种检索方法下的摘录有无覆盖全部标注，四列互斥。
    matched = {}
    for m in names:
        matched[m] = {
            r["id"]
            for r in trace["原版"]["records"]
            if r["method"] == m and r["spans"] and all(e["in_quote"] for e in r["spans"])
        }
        assert len(matched[m]) == trace["原版"]["summary"][m]["in_quote"]
    rows = []
    right = matched["rerank"]
    for m in ("bm25", "dense", "hybrid"):
        left = matched[m]
        rows.append(
            f"{names[m].split()[0]} & {len(left & right)} & {len(left - right)} & "
            f"{len(right - left)} & {48 - len(left | right)}"
        )
    table(
        "pairs-table.tex",
        "lrrrr",
        "X & Both & X only & H2 only & Neither",
        rows,
        "Complete quotation coverage by method X and H2 for the same 48 original questions. "
        "Each row partitions the questions into four disjoint sets.",
        "tab:pairs",
        resize=True,
    )
    rows = []
    for method, name in names.items():
        s = followup["summary"][method]
        c = trace["修订版"]["summary"][method]
        rows.append(
            f"{name.split()[0]} & {s['recall_at_5']:.4f} & {s['mrr_at_10']:.4f} & "
            f"{c['full_at_5']} & {c['answered']} & {c['in_cited_block']} & {c['in_quote']}"
        )
    table(
        "followup-table.tex",
        "lrrrrrr",
        "ID & R@5 & MRR@10 & @5 & A & C & Q",
        rows,
        r"Revised annotations on the same test IDs. The last four columns count questions "
        r"as in Table~\ref{tab:trace}. R@5 also credits partial coverage.",
        "tab:followup",
        resize=True,
    )


def main():
    result = json.loads((ROOT / "experiments/course-test.json").read_text(encoding="utf-8"))
    ablations = json.loads(
        (ROOT / "experiments/validation-ablation.json").read_text(encoding="utf-8")
    )
    names = {"bm25": "B1 BM25", "dense": "B2 BGE", "hybrid": "H1 RRF", "rerank": "H2 Rerank"}
    assert len(result["records"]) == 240
    statuses = {}
    for method in names:
        rows = [r for r in result["records"] if r["method"] == method]
        assert len(rows) == len({r["id"] for r in rows}) == 60
        answerable = [r for r in rows if r["answerable"]]
        assert len(answerable) == 48
        for key in ("recall_at_5", "mrr_at_10"):
            assert math.isclose(mean(r[key] for r in answerable), result["summary"][method][key])
        statuses[method] = dict(Counter(r["generation"]["status"] for r in rows))
    s = result["summary"]
    followup_tables(result, names)
    write(
        "result-comparison.tex",
        (
            "On this provisional question set, H1 changes evidence Recall@5 by "
            f"{s['hybrid']['recall_at_5'] - s['bm25']['recall_at_5']:+.3f} relative to BM25 and by "
            f"{s['hybrid']['recall_at_5'] - s['dense']['recall_at_5']:+.3f} relative to dense retrieval. "
            f"Adding reranking changes Recall@5 by {s['rerank']['recall_at_5'] - s['hybrid']['recall_at_5']:+.3f} "
            f"and MRR@10 by {s['rerank']['mrr_at_10'] - s['hybrid']['mrr_at_10']:+.3f}. "
            f"Its median query time is {s['rerank']['retrieval_ms_median'] / s['hybrid']['retrieval_ms_median']:.1f} times the H1 median."
        ),
    )
    write(
        "metrics.tex",
        "\n".join(
            [
                r"\newcommand{\BMRecall}{" + f"{s['bm25']['recall_at_5']:.3f}" + "}",
                r"\newcommand{\RerankRecall}{" + f"{s['rerank']['recall_at_5']:.3f}" + "}",
            ]
        ),
    )
    answerable_by_method = {
        method: {
            row["id"]: row
            for row in result["records"]
            if row["method"] == method and row["answerable"]
        }
        for method in names
    }
    zero_recall = {
        method: sum(row["recall_at_5"] == 0 for row in rows.values())
        for method, rows in answerable_by_method.items()
    }
    table(
        "retrieval-table.tex",
        "lrrrrr",
        "Method & R@5 & MRR@10 & Zero@5 & P50 & P95",
        [
            f"{name} & {s[m]['recall_at_5']:.3f} & {s[m]['mrr_at_10']:.3f} & "
            f"{zero_recall[m]}/48 & {s[m]['retrieval_ms_median']:.1f} & "
            f"{s[m]['retrieval_ms_p95']:.1f}"
            for m, name in names.items()
        ],
        "Retrieval on the original test set. Zero@5 counts queries with no annotated span in the first five passages. Latency percentiles are in ms after warm-up.",
        "tab:retrieval",
        resize=True,
    )

    outcome_rows = []
    for method, name in names.items():
        rows = [row for row in result["records"] if row["method"] == method]
        answerable = [row for row in rows if row["answerable"]]
        absent = [row for row in rows if not row["answerable"]]
        answerable_status = Counter(row["generation"]["status"] for row in answerable)
        absent_status = Counter(row["generation"]["status"] for row in absent)
        outcome_rows.append(
            f"{name} & {answerable_status['answered']} & "
            f"{answerable_status['invalid_output'] + answerable_status['error']} & "
            f"{absent_status['abstained'] + absent_status['no_evidence']} & "
            f"{absent_status['answered']} & "
            f"{absent_status['invalid_output'] + absent_status['error']}"
        )
    table(
        "generation-outcomes.tex",
        "lrrrrr",
        "Method & A-Valid & A-Invalid & U-Abstain & U-Answer & U-Invalid",
        outcome_rows,
        "Output counts for 48 answerable (A) and 12 absent (U) questions. Valid denotes an accepted answer. Invalid denotes a suppressed output.",
        "tab:outcomes",
        resize=True,
    )

    question_ids = sorted(answerable_by_method["bm25"])
    rng = Random(42)
    bootstrap_samples = 10_000

    def paired_interval(first, second, metric):
        deltas = [
            answerable_by_method[first][question_id][metric]
            - answerable_by_method[second][question_id][metric]
            for question_id in question_ids
        ]
        estimates = []
        for _ in range(bootstrap_samples):
            sample = [deltas[rng.randrange(len(deltas))] for _ in deltas]
            estimates.append(mean(sample))
        estimates.sort()
        return mean(deltas), estimates[249], estimates[9749]

    uncertainty_rows = []
    for label, first, second in (
        ("H1 - B1", "hybrid", "bm25"),
        ("H2 - H1", "rerank", "hybrid"),
        ("H2 - B1", "rerank", "bm25"),
        ("B2 - B1", "dense", "bm25"),
    ):
        recall_mean, recall_low, recall_high = paired_interval(first, second, "recall_at_5")
        mrr_mean, mrr_low, mrr_high = paired_interval(first, second, "mrr_at_10")
        uncertainty_rows.append(
            f"{label} & {recall_mean:+.3f} & [{recall_low:+.3f}, {recall_high:+.3f}] & "
            f"{mrr_mean:+.3f} & [{mrr_low:+.3f}, {mrr_high:+.3f}]"
        )
    table(
        "uncertainty-table.tex",
        "lrrrr",
        r"Comparison & $\Delta$R@5 & 95\% CI & $\Delta$MRR & 95\% CI",
        uncertainty_rows,
        "Paired bootstrap sensitivity analysis over 48 answerable test questions. Intervals use 10,000 fixed-seed resamples and describe only this provisional question set.",
        "tab:uncertainty",
        resize=True,
    )
    table(
        "ablation-table.tex",
        "lrrrr",
        "Strategy & Size & Chunks & R@5 & MRR",
        [
            f"{r['chunking']['strategy'].capitalize()} & {r['chunking']['size']} & {r['chunk_count']} & "
            f"{r['summary']['hybrid']['recall_at_5']:.3f} & {r['summary']['hybrid']['mrr_at_10']:.3f}"
            for r in ablations
        ],
        "H1 validation ablation on 24 answerable questions. Size and overlap are measured in characters. Overlap is 40 throughout.",
        "tab:ablation",
    )
    table(
        "generation-table.tex",
        "lrrrr",
        "Method & Abst. & False & Fail & Gen.",
        [
            f"{name} & {s[m]['unanswerable_abstention_rate']:.3f} & "
            f"{s[m]['answerable_false_abstention_rate']:.3f} & {s[m]['generation_failure_count']} & "
            f"{s[m]['generation_ms_median'] / 1000:.2f}"
            for m, name in names.items()
        ],
        "Abstention rates on 12 absent and 48 answerable questions, failures across all 60 calls and median generation time in seconds.",
        "tab:generation",
    )
    failures = [
        r for r in result["records"] if r["generation"]["status"] in {"error", "invalid_output"}
    ]
    misses = [r for r in result["records"] if r.get("recall_at_5") == 0]
    # 同一题的多个方法可能得到不同结果，按“方法 × 问题”计次。
    missed_but_accepted = sum(r["generation"]["status"] == "answered" for r in misses)
    valid = [r for r in result["records"] if r["answerable"]]
    failed_with_all = sum(
        r["recall_at_5"] == 1 and r["generation"]["status"] == "invalid_output" for r in valid
    )
    write(
        "error-analysis.tex",
        f"Of the {len(misses)} runs with no reference in the top five, {missed_but_accepted} "
        f"still produced an accepted answer. Conversely, {failed_with_all} runs failed "
        "validation despite retrieving every reference span. The two checks therefore "
        "identify different sets of cases for inspection.",
    )
    delivery = ROOT / "delivery"
    delivery.mkdir(exist_ok=True)
    (delivery / "results-summary.json").write_text(
        json.dumps(
            {
                "summary": s,
                "statuses": statuses,
                "ablation": [
                    {
                        "chunking": r["chunking"],
                        "chunk_count": r["chunk_count"],
                        "summary": r["summary"]["hybrid"],
                    }
                    for r in ablations
                ],
                "failure_count": len(failures),
                "zero_recall_count": len(misses),
                "run_key": result["run_key"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("已核对两版各 240 条记录的运行标识并生成论文表格。")


if __name__ == "__main__":
    main()
