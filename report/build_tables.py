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
        "Test retrieval results. R@5 measures annotated evidence recall; Zero@5 counts answerable questions with no evidence in the top five. P50/P95 are latency in milliseconds, excluding initialization.",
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
        "Generation outcomes on 48 answerable (A) and 12 absent-answer (U) test questions. A-Valid passes structural and quotation checks but is not human-rated as correct. U-Answer is an unsupported answer to a question labelled absent from the corpus.",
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
