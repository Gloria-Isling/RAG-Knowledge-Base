# RAG-Knowledge-Base：中文课程资料问答

面向中文课程材料的轻量混合 RAG 实验，按照仓库中的 Track B 立项逐步推进。

**RAG 可以先理解成：先从讲义里找证据，再让模型根据证据回答，并标出来源。** 不需要从头训练一个大模型。本项目重点是资料处理、检索、排名融合、引用和实验比较。

如果你刚接触 RAG，先读 [从零认识这个项目](docs/00-start-here.md)，再运行下面两条 Python 命令。

## 目前做到了哪里

第一版已跑通：PDF/TXT/MD → 带来源的文本块 → BM25 / BGE / RRF 混合检索 → 本地模型回答与引用检查 → 中文演示界面 → 逐题评测。

目前使用六份自编笔记和 15 道配套开发题。这是用来理解代码和验证流程的演示数据，**不是正式课程数据集，不能用演示分数代替最终实验结论**。真实资料、100–150 道人工标注问题、H2 重排序和最终报告仍待后续完成。

## 先运行最简单的两步

需要 Python 3.12 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。uv 负责建立项目独立环境和安装依赖，依赖版本记录在 `uv.lock`。这台开发电脑已经有 uv；其他 Windows 电脑可以用 `winget install --id=astral-sh.uv -e` 安装后重新打开终端。

在仓库根目录执行：

```powershell
uv sync --locked

# 1. 把演示资料切成小块
uv run python prepare.py

# 2. 输入问题，先只看 BM25 找到的原文
uv run python retrieve.py "相邻文本块为什么要有重叠？" --method bm25
```

第一条命令生成 `data/processed/chunks.jsonl`。第二条命令会显示相关片段、文件名、页码（PDF 才有）和分数。**这两步不需要生成模型。**

## 再尝试语义和混合检索

```powershell
uv sync --locked --extra dense
uv run --extra dense python retrieve.py "怎样减轻片段边界造成的信息丢失？" --method dense
uv run --extra dense python retrieve.py "怎样减轻片段边界造成的信息丢失？" --method hybrid
```

首次使用会下载 `BAAI/bge-small-zh-v1.5`。BGE 在 CPU 上运行，生成的文档向量只缓存在本机。网络无法下载模型时，仍可以使用 BM25。

## 打开中文演示页面

```powershell
uv run --extra dense streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

打开终端显示的地址，通常是 `http://127.0.0.1:8501`。可以上传资料、查看证据、切换检索方法。不上传时使用演示材料；默认只查资料。

如果要生成回答，先准备本地 Ollama 模型 `qwen3:4b-instruct-2507-q4_K_M`，再勾选“使用本地 Ollama 组织回答”。安装和命令行问答见 [回答与界面说明](docs/03-answer-and-demo.md)。

## 五个核心脚本，按顺序阅读

| 步骤 | 脚本 | 作用 | 中文说明 |
|---|---|---|---|
| 1 | `prepare.py` | 读取资料、切块、保存来源 | [资料处理](docs/01-prepare.md) |
| 2 | `retrieve.py` | BM25、BGE + FAISS、RRF | [三种检索](docs/02-retrieval.md) |
| 3 | `answer.py` | 本地回答、拒答与引用检查 | [回答流程](docs/03-answer-and-demo.md) |
| 4 | `app.py` | 中文交互演示 | [界面使用](docs/03-answer-and-demo.md) |
| 5 | `evaluate.py` | 指标和逐题实验记录 | [评测与后续计划](docs/04-evaluation.md) |

代码、注释、README、步骤说明和提交信息尽量保持清楚简短；最后的 ACL 报告按课程要求使用英文。

## 验证与实验

```powershell
# 自动检查，不下载 BGE，不调用 Ollama
uv run python -m unittest discover -s tests -v

# 先做 BM25 检索评测
uv run python evaluate.py --methods bm25 --output outputs/bm25.json

# 比较三种检索；增加 --generate 可额外记录模型回答和拒答
uv run --extra dense python evaluate.py --methods bm25 dense hybrid --output outputs/retrieval.json
```

本轮已通过 17 项自动检查，并实际运行 BGE、FAISS 和本地 Qwen。45 次开发题问答复跑仍有 1 次引用检查失败，已阻止展示该答案。人工答案正确性与语义引用支持尚未评分，程序检查通过不等于答案正确。

具体结果、限制和下一步安排见 [开发记录](docs/05-progress.md)，可复核数据见 [演示运行记录](experiments/demo-smoke.json)。

## 文件怎么放

- `data/demo/`：明确可共享的自编演示材料和题目。
- `data/raw/`：自己的课程资料，默认不提交。
- `data/processed/`、`.cache/`、`outputs/`：可重建的文本块、缓存、个人实验输出，默认不提交。
- `experiments/`：人工选择保留的演示实验记录，清楚注明数据性质与限制。
- `docs/`：按步骤的中文教程和开发记录。

下一步优先准备真实课程资料和第一批人工标注问题，再扩充比较实验。小规模演示中混合检索并未超过 BM25，我们会以实际证据决定后续改进方向。
