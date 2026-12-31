# 第十五步　中文课程资料问答系统中期检查

本目录对应自然语言处理课程大作业的系统演示方向（Track B）。先读 [3 页中期报告](OurTeam_Milestone.pdf)，再看 [5 页进展幻灯片](OurTeam_Milestone_Slides.pdf)。幻灯片首页计入 5 页。

| 用途 | PDF | 可编辑文件 |
|---|---|---|
| 中期报告 | [OurTeam_Milestone.pdf](OurTeam_Milestone.pdf) | [Word 源稿](OurTeam_Milestone.docx) |
| 进展幻灯片 | [OurTeam_Milestone_Slides.pdf](OurTeam_Milestone_Slides.pdf) | [PowerPoint 源稿和逐页讲者备注](OurTeam_Milestone_Slides.pptx) |

课程中期每组提交一套 **两份 PDF**。`OurTeam` 暂代组号，正文不填组号。正式编号确定后，把两份 PDF 名称和团队目录 `NLP2026_OurTeam_Demo` 中的 `OurTeam` 换成课程分配的团队标识。中期与期末文件分开放，仓库上一层的 9 页答辩稿供期末使用。

## 报告内容与证据

| 课程要求 | 页码 | 可以核对的内容 |
|---|---|---|
| 项目进展 | 1 | [上传样例](../demo-upload.txt)、[实机操作视频](../demo.mp4)、[运行步骤](../../docs/10-reproduce.md) |
| 初步结果 | 2 | [六组切分参数](../../experiments/validation-ablation.json)、[原版 240 条结果](../../experiments/course-test.json) |
| 主要问题 | 2–3 | [证据名次变化](../../docs/11-results.md)、[58 次引用失败重放](../../docs/16-citation-replay.md) |
| 计划调整 | 3 | [立项书](../../A%20Lightweight%20Hybrid%20Retrieval-Augmented%20Generation%20System%20for%20Chinese%20Course%20Materials.pdf)、[两版题库对照](../../docs/15-version-comparison.md) |
| 后续工作 | 3 | [待复核题目](../../docs/14-evidence-review.md)、[正确性与引用支持量表](../../docs/12-review-and-contributions.md) |
| 个人贡献 | 3 | [建库](https://github.com/Gloria-Isling/RAG-Knowledge-Base/commit/8843904)、[立项提交](https://github.com/Gloria-Isling/RAG-Knowledge-Base/commit/16edb57)、[切分复核草稿](../../docs/13-document-processing.md)和各模块成果 |

成员表按立项分工列出已完成的模块工作。仓库记录能证明对应功能已经实现。除有据可查的个人记录外，各成员实际承担的工作仍待本人核对。人工评分尚未开展，评分栏保持空白。课程正式提交前应按实际工作补齐个人贡献。

## 五页讲解提纲

**第 1 页　带出处的回答。** RAG 可以分成两步。程序先在资料里找与问题相关的原句，语言模型再阅读这些片段组织回答。首页右侧是本地页面实测。回答后的 `[1]` 对应文件名和原文，读者可以检查模型引用了什么。再问这份资料没有写的考试日期，演示中系统选择了拒答。

**第 2 页　同一句话的四种排名。** 教材说保存中间梯度值能避免重复计算。包含这段标注原句的块在关键词检索中排第 3，在向量检索中排第 19。RRF 给它的分数约为 `1/(60+3) + 1/(60+19) = 0.02853`，在融合结果中排第 8。重排器把问题和候选文本放在一起重新打分，这段原文回到第 3 名。模型每次最多读前 5 块，所以名次直接影响可用证据。

**第 3 页　切分参数。** 用验证集比较六组配置，先看前 5 块能覆盖多少标注证据，再看第一条证据出现得早不早。例如第一条排第 2 名，倒数排名就是 1/2。三组全部覆盖的配置中，固定 240 字符的平均倒数排名最高。选定后才运行测试集。

**第 4 页　区分检索和回答。** 每种方法都做 60 题。原版 H2 在 48 道可答题上找全了标注证据，但仍有 16 次生成未通过引用检查。四种方法共出现 58 次失败。再次生成时，其中 43 次的摘录无法在前五块逐字找到，10 次指错了片段，5 次没有复现。还原换行后有 21 次能通过格式检查，里面却有两次在回答资料外的问题。

**第 5 页　引用支持与题库复核。** 教材解释了如何截断梯度，无法证明某次作业要求多少步。原版 12 道资料外题乘以四种方法，共 48 次提问，9 次仍作答。修订题库后沿用同一配置重跑，GloVe 题需要两段证据，前五块中只找到一段。H2 的平均召回变为 `47.5 / 48 ≈ 0.9896`。这是同一测试划分上的复测。后续还需逐项判断结论是否正确，以及引文是否足够支持结论。

## 快速演示

在仓库根目录打开 PowerShell。准备 Python 3.12、uv 和本地 Ollama。先启动 Ollama，首次使用时获取模型。[复现说明](../../docs/10-reproduce.md)列出三个模型的来源和固定版本。

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
.\start.ps1 -Full
```

打开终端显示的地址，默认通常为 `http://127.0.0.1:8501`。若受 PowerShell 执行策略限制，按[逐行启动命令](../../docs/10-reproduce.md)运行。

1. 先选公开中文教材和“同时对比四种检索结果”，输入“BPTT 把中间梯度计算值存起来有什么用途？”。四组结果对应同一份教材。
2. 关闭对比，选择 BM25，上传 `delivery/demo-upload.txt`，确认页面显示“上传资料”，再勾选“使用本地 Ollama 组织回答”。
3. 依次输入“每个文本块保留哪些信息？”和“本校期末考试具体是哪一天？”。第一次查看回答下的引用与来源，第二次检查系统是否拒答。生成文字可能随运行环境变化。
4. 若课堂设备没有模型，直接播放[实机视频](../demo.mp4)。只看检索结果也可以用 `.\start.ps1` 启动基础版本。

## 数字复算与来源

安装依赖后可离线核对下列记录。两条核对命令都不会调用大模型。

```powershell
uv sync --locked
uv run --no-sync python compare_versions.py
uv run --no-sync python review_failures.py
uv run --no-sync python -m unittest discover -s tests
```

正式记录每次保存前十名。第 2 页的向量名次另用前 20 名复查。准备完整依赖后运行下列命令，查找块编号 `58de54c30627c01a`，来自 `bptt.txt` 的字符 5600–5840，其中标注原句位于 5754–5774。

```powershell
uv sync --locked --extra dense
uv run --no-sync python prepare.py --input data/course/documents --chunk-size 240 --overlap 40 --strategy fixed --output outputs/midterm-check/chunks.jsonl
uv run --no-sync python retrieve.py "BPTT 把中间梯度计算值存起来有什么用途？" --chunks outputs/midterm-check/chunks.jsonl --method dense --top-k 20
```

本次沿用原版冻结配置。两版检索与生成记录分开保存，重放只用于分析失败原因。教材取自 Zhang、Lipton、Li、Smola 等人的《动手学深度学习》中文版，教材正文和派生题库沿用 CC BY-SA 4.0，版本与清洗过程见[资料来源](../../data/course/README.md)。程序使用 BGE、FAISS、Qwen、Ollama、pypdf、jieba 和 Streamlit。项目代码、题目草稿、检查脚本和交付材料含 Codex 辅助。

## 修改与导出

用 Word 打开报告，用 PowerPoint 打开幻灯片，建议安装微软雅黑。修改后在两个应用内分别导出 PDF，幻灯片只导出幻灯片页面。检查报告第 3 页的个人贡献、幻灯片第 4 页的数字和第 5 页的复测说明。讲者备注保留在 PowerPoint 源文件中。
