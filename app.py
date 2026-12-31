"""第四步：把同一套检索与回答函数放进一个中文演示界面。"""

import json
import warnings
from time import perf_counter

import streamlit as st

from answer import DEFAULT_MODEL, generate_answer
from prepare import ROOT, chunk_document, prepare_folder
from retrieve import Retriever, format_source
from trace_evidence import METHODS, VERSIONS, load_run

st.set_page_config(page_title="课程资料问答 · RAG 实验", page_icon="📚", layout="wide")
st.title("课程资料问答")
st.caption("先查资料，再根据证据回答。每条结论都应当能够回到原文。")


@st.cache_resource(show_spinner=False)
def get_retriever(serialized_chunks):
    return Retriever(json.loads(serialized_chunks))


@st.cache_data(show_spinner=False)
def saved_results(version):
    # 只从发布的教材和实测文件复算。上传材料不会参与，模型也不会被调用。
    return load_run(version)


def show_review():
    version = st.sidebar.radio("题库版本", list(VERSIONS))
    audit, report, index = saved_results(version)
    questions = {r["id"]: r["question"] for r in report["records"]}
    examples = ["bptt-03", "glove-01", "bptt-05", "rnn-01", "attention-scoring-04"]
    ids = list(dict.fromkeys(examples + list(questions)))
    key = st.sidebar.selectbox("测试题号", ids, help="输入题号可在全部 60 道题中查找")
    selected = st.sidebar.selectbox("展开一组原文", list(METHODS), index=3, format_func=METHODS.get)
    st.sidebar.caption("建议先看 bptt-03 的排名，再切到 glove-01 比较两版标注。")
    st.caption(f"离线复盘  /  {version}  /  已保存的实验记录  /  本页不调用模型")
    st.subheader(questions[key])
    rows = {r["method"]: r for r in report["records"] if r["id"] == key}
    traces = {r["method"]: r for r in audit["records"] if r["id"] == key}
    row = rows[selected]
    if row["answerable"]:
        for i, ev in enumerate(row["evidence"], 1):
            st.write(f"标注 {i}　{ev['quote']}")
            st.caption(format_source(ev))
    else:
        st.info("此题标为资料外问题，预期是拒答。不计算证据召回。")
    statuses = {"answered": "作答通过引用检查", "invalid_output": "引用失败", "abstained": "拒答"}
    comparison = []
    for method, label in METHODS.items():
        detail = traces[method]
        spans = detail["spans"]
        ranks = [str(e["rank"]) if e["rank"] else "前十未见" for e in spans]
        comparison.append(
            {
                "检索方法": label,
                "原句名次": "、".join(ranks) or "—",
                "前五覆盖": f"{rows[method]['recall_at_5']:.0%}" if spans else "—",
                "生成结果": statuses[detail["status"]],
                "摘录覆盖原句": f"{sum(e['in_quote'] for e in spans)} / {len(spans)}"
                if spans
                else "—",
            }
        )
    st.table(comparison)
    st.caption(
        "名次依标注顺序列出。摘录须在来源块内唯一定位并完整覆盖标注区间。语义正确性另行评价。"
    )
    st.subheader(f"{METHODS[selected]} 的保存结果")
    gen = row["generation"]
    st.text(gen["answer"])
    if gen.get("error"):
        st.warning(gen["error"])
    for citation in gen["citations"]:
        st.caption(f"引用 [{citation['number']}]　{citation['source']}")
        st.text(citation["quote"])
    if traces[selected]["ambiguous_quotes"]:
        st.info("同一摘录在该块内出现多次，无法确认具体位置，不计入摘录覆盖。")
    with st.expander("查看参考答案和前十名原文"):
        st.write("参考答案", row["reference_answer"])
        for i, hit in enumerate(row["hits"], 1):
            if i == 6:
                st.divider()
                st.caption("以下片段没有传给生成模型。")
            st.write(f"第 {i} 名　{format_source(hit)}")
            st.text(index[hit["chunk_id"]]["text"])
    st.caption(f"数据文件　experiments/{audit['source']}　题号　{key}")


if st.sidebar.radio("使用方式", ["现场问答", "实验复盘"], horizontal=True) == "实验复盘":
    try:
        show_review()
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        st.error(f"复盘记录无法核对，请检查教材及 experiments 文件。{exc}")
    st.stop()


with st.sidebar:
    st.header("1 · 选择资料")
    corpus_label = st.radio("内置资料", ["公开中文教材（24 章）", "自编入门样例（6 份）"])
    frozen_path = ROOT / "experiments/frozen-config.json"
    defaults = (
        json.loads(frozen_path.read_text(encoding="utf-8"))["selected"]
        if frozen_path.exists()
        else {"size": 240, "strategy": "fixed"}
    )
    uploads = st.file_uploader(
        "上传 PDF、TXT 或 Markdown", type=["pdf", "txt", "md"], accept_multiple_files=True
    )
    st.caption("上传文件时优先使用上传资料。内置教材来源和许可见 data/course/README.md。")
    chunk_size = st.slider("每块字符数", 120, 400, defaults["size"], step=20)
    overlap = st.slider("重叠字符数", 0, 80, 40, step=10)
    strategy = st.selectbox(
        "切分策略",
        ["fixed", "paragraph"],
        index=int(defaults["strategy"] == "paragraph"),
        format_func=lambda s: {"fixed": "固定字符窗口", "paragraph": "优先段落与句末"}[s],
    )
    st.header("2 · 选择检索方式")
    labels = {
        "BM25 · 按关键词查找": "bm25",
        "BGE · 按语义查找": "dense",
        "混合检索 · 合并两份排名": "hybrid",
        "混合 + 重排序 · 精读候选片段": "rerank",
    }
    method = labels[st.selectbox("检索方法", list(labels))]
    compare = st.checkbox("同时对比四种检索结果")
    st.header("3 · 是否生成回答")
    use_model = st.checkbox("使用本地 Ollama 组织回答")
    model = st.text_input("本地模型名称", value=DEFAULT_MODEL, disabled=not use_model)
    st.caption("未勾选时只展示检索到的原文，不会调用生成模型。")

try:
    with warnings.catch_warnings(record=True) as extraction_warnings:
        warnings.simplefilter("always")
        if uploads:
            names = [upload.name for upload in uploads]
            if len(names) != len(set(names)):
                raise ValueError("上传文件不能重名，请修改文件名后重新上传。")
            chunks = [
                chunk
                for upload in sorted(uploads, key=lambda item: item.name)
                for chunk in chunk_document(
                    upload.name, upload.getvalue(), chunk_size, overlap, strategy
                )
            ]
        else:
            folder = (
                "data/course/documents" if corpus_label.startswith("公开") else "data/demo/notes"
            )
            chunks = prepare_folder(ROOT / folder, chunk_size, overlap, strategy)
    for notice in extraction_warnings:
        st.warning(str(notice.message))
    if not chunks:
        raise ValueError("没有提取到文字；扫描 PDF 请先做 OCR。")
    retriever = get_retriever(json.dumps(chunks, ensure_ascii=False))
except Exception as error:
    st.error(f"资料处理失败：{error}")
    st.stop()

st.info(
    f"当前资料：{'上传资料' if uploads else corpus_label} · {len({c['source'] for c in chunks})} 份文件 · {len(chunks)} 个文本块"
)
with st.form("question_form"):
    question = st.text_input(
        "你想了解什么？",
        value="词元化的作用是什么？"
        if corpus_label.startswith("公开")
        else "相邻文本块为什么要有重叠？",
    )
    submitted = st.form_submit_button("查找证据并继续", type="primary")


def show_hits(hits):
    if not hits:
        st.warning("没有检索到匹配片段。")
    for rank, hit in enumerate(hits, 1):
        with st.expander(f"{rank}. {format_source(hit)}", expanded=(rank == 1)):
            st.caption(f"编号 {hit['chunk_id']} · 得分 {hit['score']:.4f}（不是可信度概率）")
            st.text(hit["text"])


if submitted:
    if not question.strip():
        st.warning("请先输入问题。")
        st.stop()
    methods = list(labels.values()) if compare else [method]
    results = {}
    for chosen in methods:
        with st.spinner(f"正在运行 {chosen}；首次使用 BGE 需要下载模型……"):
            try:
                started = perf_counter()
                results[chosen] = retriever.search(question, chosen, top_k=5)
                elapsed = perf_counter() - started
            except Exception as error:
                st.error(f"{chosen} 检索失败：{error}")
                continue
        st.subheader(
            {
                "bm25": "关键词检索",
                "dense": "语义检索",
                "hybrid": "混合检索",
                "rerank": "混合检索 + 重排序",
            }[chosen]
        )
        st.caption(
            f"本次用时 {elapsed:.2f} 秒，可能包含首次加载/建索引；正式检索计时请用 evaluate.py。"
        )
        show_hits(results[chosen])

    if use_model and method in results:
        st.subheader("根据证据生成的回答")
        st.caption(
            f"本次使用 {METHODS[method]} 的前 {len(results[method])} 个片段和本地模型 {model}。"
        )
        try:
            with st.spinner("正在请本地模型阅读证据……"):
                response = generate_answer(question, results[method], model)
            st.text(response["answer"])
            for citation in response["citations"]:
                st.markdown(f"**引用 [{citation['number']}]**")
                st.text(citation["source"] + "\n" + citation["quote"])
            if "error" in response:
                st.warning(response["error"])
            st.caption("程序检查了引用编号和逐字摘录；原文是否真正支持结论，仍需人工核对。")
        except (ValueError, RuntimeError) as error:
            st.error(str(error))
    elif not use_model:
        st.caption("以上是检索证据。勾选“使用本地 Ollama 组织回答”后才会执行 RAG 的生成部分。")
