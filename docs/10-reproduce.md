# 第八步：把实验变成别人能重复运行的步骤

## 先启动最简单的版本

安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后，在仓库目录打开 PowerShell：

```powershell
.\start.ps1
```

这会启动 BM25 检索界面，不要求 GPU、生成模型或 API Key。完整的四种检索方式使用 `./start.ps1 -Full`。第一次下载模型需要网络和额外磁盘空间。启动器不更改全局 PowerShell 执行策略；若系统不允许脚本，使用下面的逐行命令。

```powershell
uv sync --locked --extra dense
uv run --no-sync python import_corpus.py --verify-only
uv run --no-sync streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
```

启动后手动打开终端显示的地址，通常为 `http://127.0.0.1:8501`。保持终端开启，按 `Ctrl+C` 可停止服务。启动命令会跳过 Streamlit 首次运行的邮箱询问。

生成回答另需本机安装 Ollama，并执行 `ollama pull qwen3:4b-instruct-2507-q4_K_M`。检索模型使用 CPU，Ollama 是否使用 GPU 由本机配置决定。生成结果不保证在不同硬件、Ollama 版本上逐字相同。

## 模型版本与获取方式

实验程序固定了下列版本。完整依赖由 `uv sync --locked --extra dense` 安装。两个 BGE 模型在首次使用对应方法时从 Hugging Face 获取，本地已有缓存时复用。权重无需放进 Git 仓库。

| 用途 | 模型及来源 | 实验版本 |
|---|---|---|
| 中文向量编码 | [BAAI/bge-small-zh-v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5) | `7999e1d3359715c523056ef9478215996d62a620` |
| 问题与片段成对打分 | [BAAI/bge-reranker-base](https://huggingface.co/BAAI/bge-reranker-base) | `2cfc18c9415c912f9d8155881c133215df768a70` |
| 本地生成 | [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | 由 Ollama 拉取 `qwen3:4b-instruct-2507-q4_K_M`，本次模型指纹以 `0edcdef34593` 开头 |

完整模型指纹、检索参数、提示词指纹和包版本见[原版结果](../experiments/course-test.json)的 `config` 与 `packages`。向量索引使用 FAISS 的 `IndexFlatIP`，归一化后按内积计算相似度。题库辅助起草、程序、结果核对与材料整理使用 Codex，实验中的问答模型为本地 Qwen。

## 实验顺序

```powershell
# 回归检查不下载 BGE，也不调用生成模型。
uv run --no-sync python -m unittest discover -s tests -v

# 已发布的 experiments 文件是本次实测记录，请先阅读，避免覆盖。
# 开发题用于调试。
uv run --no-sync python prepare.py --input data/course/documents
uv run --no-sync python evaluate.py --questions data/course/questions.jsonl --split dev --methods bm25 dense hybrid rerank --output outputs/my-dev.json
```

`experiment.py validation` 会对 H1 比较 2 种切分策略 × 3 种块大小。选择规则事先写在脚本中：先比较验证集证据 Recall@5，再比较 MRR@10，再选较小的块，最后偏好 fixed。之后保存 `experiments/frozen-config.json`，`experiment.py test` 才允许运行测试题，且会核对代码、题库、正文指纹。

仓库已经包含本次冻结记录，因此验证阶段不会直接覆盖它。要从零重复整个流程，在独立副本中把 `experiments/frozen-config.json` 和原结果改名存档，再依次运行这两个命令。重复实验不能称为新的独立测试。

同一 `evaluate.py --output` 会读取旁边的 `.progress.json` 断点。代码、资料或模型变了，程序会拒绝继续使用旧断点；此时指定新的输出路径。断点在每题结束后原子写入，已完成的模型调用不必重跑。

## 怎样理解数字

Recall@5 的分母是每题标注的原文证据，按题取平均；重叠块不重复计分。MRR@10 只看第一个含任一证据的结果。不可回答题不进入这两个指标的分母。两者都不是“答案正确率”。

每个检索方法先预热，每题计时 3 次取中位数，然后在题目之间报告均值、中位数和 P95。模型加载与建索引另记。生成只调用 1 次，温度为 0、seed 为 42。方法按固定顺序运行，因此延迟仅代表这台机器的实验观察，不能视为严格的硬件基准。

题库与参考证据由 AI 起草。`answer_correctness_human` 和 `citation_support_human` 暂为 null。代码检查引用是否存在，无法证明语义支持；输出格式错误单独计为失败，不冒充拒答。
