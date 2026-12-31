# 中文课程资料问答系统的项目讲解与报告译本

第一次接触检索增强生成（RAG），请从[项目导读](notes/00-guide.md)开始。四章用同一组教材和问题解释程序怎样找原文、写回答、检查引用，并把逐题记录还原为期末报告里的表格。每章包含实际操作、源码讲解、自编练习和完整解析。

## 阅读与导入

| 文件 | 使用方式 |
|---|---|
| [单文件离线书](RAG-Guide.html) | 在 GitHub 文件页点击 **Download raw file**，保存后用浏览器打开。正文、搜索、两张原图和下载附件均可离线使用。 |
| [Trilium 导入包](RAG-Trilium.zip) | 在目标父笔记上选择“导入”，直接选择整个 ZIP，保留压缩包格式。导入后新增一个根笔记和六篇子笔记。 |
| [讲解源稿与练习代码](RAG-Sources.zip) | 解压后先读 `README.md`。包含可编辑的笔记和译稿、截图、课程实验代码、8 段运行示例、解答及核对记录。 |
| [整理与复核记录](Review.md) | 包含实验版本、图表来源、两轮校对范围及导入验证结果。 |

在 Trilium 里可以直接阅读七篇笔记。根笔记还挂有 `RAG-Guide.html`，用外部浏览器打开即可。如客户端只显示附件，先保存到本机后再打开。单独下载的 HTML 和附件内容相同，导入一次 ZIP 即可。

在浏览器中按 **Ctrl+K** 搜索 `bptt-03`。手机上点击放大镜，在宽表格内左右滑动。点击截图可放大，代码框可以切换换行并复制。离线书的导读中有练习包和上传样例，每篇译稿开头都有对应的中英文 PDF。第一次安装程序依赖和下载模型可能需要联网。

## 四章讲解

1. [从上传文件到可定位的文本块](notes/01-documents.md)　用 155 个字符的资料完成第一次提问，按清洗后的坐标找到原文。
2. [BM25、向量检索、排名融合与重排](notes/02-retrieval.md)　手算同一段原文的分数，对照[四路前二十名补测](bptt-ranks.json)，解释 3、19、8、3 的名次变化。
3. [从模型输入到回答、引用和拒答](notes/03-generation.md)　用一条真实回答复现来源编号与引用序号的对应关系，再检查引用失败原因。
4. [复算实验、核对报告与准备答辩](notes/04-evaluation.md)　从原始文件复算表 7，对照两版 GloVe 标注，练习回答课堂提问。

## 英文报告与中文全译

| 材料 | 英文提交稿 | 中文阅读版 | 可编辑的中文稿 |
|---|---|---|---|
| 立项书 | [英文 PDF](../A%20Lightweight%20Hybrid%20Retrieval-Augmented%20Generation%20System%20for%20Chinese%20Course%20Materials.pdf) | [中文 PDF](reports/OurTeam_Proposal_ZH.pdf) | [中文 Markdown](reports/Proposal.zh.md) |
| 期末技术报告 | [英文 PDF](../report/main.pdf) | [中文 PDF](reports/OurTeam_Final_Report_ZH.pdf) | [中文 Markdown](reports/Final_Report.zh.md) |

[中期报告](../delivery/midterm/OurTeam_Milestone.pdf)、[中期答辩](../delivery/midterm/OurTeam_Milestone_Slides.pdf)、[期末答辩](../delivery/final/OurTeam_Final_Slides.pdf)和[成员贡献说明](../delivery/final/OurTeam_Contributions.pdf)已有中文。立项书的任务和时间表保留原定计划，期末报告按实际实验记录翻译。

## 实验依据

讲解对应[课程提交版本 5dc9dbf](https://github.com/Gloria-Isling/RAG-Knowledge-Base/tree/5dc9dbf1a319505cef213403755743450e4ea9c6)。[实验目录](../experiments/README.md)列出每张表的数据来源。原版 H2 的 48 道可答题全部在前五块检索到标注，32 题作答通过，29 题引用的块找全标注，22 题实际摘录找全标注。回答语义正确性仍待独立人工评价。

`study/` 下的学习资料独立于三阶段课程交付包，保留原英文提交稿、冻结参数和实验成绩。
