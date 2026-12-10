"""从公开逐题记录生成论文表格；先核对计数和指标，再写入数值。"""

import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"


def write(name, text):
    (REPORT / name).write_text(text + "\n", encoding="utf-8", newline="\n")


def table(name, columns, header, rows, caption, label):
    write(
        name,
        "\n".join(
            [
                r"\begin{table}[t]",
                r"\centering\small",
                r"\begin{tabular}{" + columns + "}",
                r"\toprule",
                header + r"\\",
                r"\midrule",
                *[r + r"\\" for r in rows],
                r"\bottomrule",
                r"\end{tabular}",
                r"\caption{" + caption + "}",
                r"\label{" + label + "}",
                r"\end{table}",
            ]
        ),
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
    write(
        "result-comparison.tex",
        (
            "On this provisional question set, H1 changes evidence Recall@5 by "
            f"{s['hybrid']['recall_at_5'] - s['bm25']['recall_at_5']:+.3f} relative to BM25 and by "
            f"{s['hybrid']['recall_at_5'] - s['dense']['recall_at_5']:+.3f} relative to dense retrieval. "
            f"Adding reranking changes Recall@5 by {s['rerank']['recall_at_5'] - s['hybrid']['recall_at_5']:+.3f} "
            f"and MRR@10 by {s['rerank']['mrr_at_10'] - s['hybrid']['mrr_at_10']:+.3f}. "
            f"Its median query time is {s['rerank']['retrieval_ms_median'] / s['hybrid']['retrieval_ms_median']:.1f} times the H1 median. "
            "These point estimates do not establish statistical significance or a general advantage across courses."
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
    table(
        "retrieval-table.tex",
        "lrrrr",
        "Method & R@5 & MRR@10 & P50 & P95",
        [
            f"{name} & {s[m]['recall_at_5']:.3f} & {s[m]['mrr_at_10']:.3f} & "
            f"{s[m]['retrieval_ms_median']:.1f} & {s[m]['retrieval_ms_p95']:.1f}"
            for m, name in names.items()
        ],
        "Test retrieval results. R@5 measures annotated evidence recall. P50/P95 are retrieval latency in milliseconds, excluding initialization.",
        "tab:retrieval",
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
        "H1 validation ablation on 24 answerable questions. Size and overlap are measured in characters; overlap is 40 throughout.",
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
        "Generation behavior: valid abstention rate on 12 absent-answer questions; false abstention rate on 48 answerable questions; failed outputs among all 60; median generation time in seconds. Semantic correctness is not measured.",
        "tab:generation",
    )
    failures = [
        r for r in result["records"] if r["generation"]["status"] in {"error", "invalid_output"}
    ]
    misses = [r for r in result["records"] if r.get("recall_at_5") == 0]
    write(
        "error-analysis.tex",
        (
            f"Across the four methods, {len(failures)} of 240 generation calls fail structural or citation checks. "
            f"There are {len(misses)} answerable method--question pairs with zero annotated evidence recall in the top five. "
            "These events represent different failure stages: retrieval can miss the reference span, while a model can also alter a quotation despite retrieving relevant text. "
            "The validator suppresses invalid answers without replacing them with fabricated evidence. "
            + (
                "For example, "
                + ", ".join(
                    r"\texttt{" + r["id"] + "}" + " under " + names[r["method"]]
                    for r in failures[:3]
                )
                + " fail citation/output validation. "
                if failures
                else ""
            )
            + (
                "A retrieval miss occurs for "
                + r"\texttt{"
                + misses[0]["id"]
                + "}"
                + " under "
                + names[misses[0]["method"]]
                + ". "
                if misses
                else ""
            )
            + "All cases, including successful outputs and refusals, remain available in the per-question release."
        ),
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
    print("已核对 240 条测试记录并生成报告表格。")


if __name__ == "__main__":
    main()
