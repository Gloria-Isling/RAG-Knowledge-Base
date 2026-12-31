# 中文课程资料问答项目交付目录

## 期末答辩材料

| 材料 | 使用方式 |
|---|---|
| [中文幻灯片 PDF](final/OurTeam_Final_Slides.pdf) · [PowerPoint](rag-presentation.pptx) | 共 11 页。第 2 页配合视频，第 6–9 页解释证据、引用和两版复测。源稿含 7 张可编辑表格及逐页讲者备注。 |
| [中文讲稿](talk.md) | 8 分钟计时包含录屏，另附 3 分钟问答准备。 |
| [实机演示](demo.mp4) · [字幕](demo.srt) · [上传样例](demo-upload.txt) | 47.84 秒，内嵌中文字幕、无配音。演示比较检索、上传资料、带引用作答与资料不足时的拒答。 |
| [英文报告 PDF](../report/main.pdf) · [LaTeX 源稿与编译](../report/README.md) | ACL 双栏，正文 8 页，参考文献 1 页。 |
| [贡献说明 PDF](final/OurTeam_Contributions.pdf) · [Word 源稿](final/OurTeam_Contributions.docx) | 区分立项分工、模块成果和已有个人记录，核对进度见[贡献记录](../docs/12-review-and-contributions.md)。 |
| [中期材料](midterm/README.md) | 3 页报告、5 页幻灯片、可编辑文件、讲解与复算说明。 |

## 第十八步　现场展示和核对

提前打开 PDF 与视频。第 2 页播放视频，播放后切回第 3 页。演示视频保存了之前真实调用本机模型的结果。第 7 页展示新增的[实验复盘界面](review-demo.png)，从已保存记录还原结果，不需要生成服务。

要现场查询，先按[启动说明](../README.md)安装依赖。默认模式直接查教材。左侧选“实验复盘”可逐题检查排名与摘录。试看原版 `bptt-03`，再选 `glove-01`，切换原版和修订版。两版题面相同的 59 题共 236 组检索，保存的前十名顺序一致。

讲稿与幻灯片用相同的页码。用 PowerPoint 编辑后重新导出 PDF，贡献说明改动后同步导出对应 PDF。技术报告在 `report/` 编译。组号暂用 OurTeam。按课程原要求，最终幻灯片须在所属汇报日期前一天 23:59 前提交。汇报时间和最终截止日期以课程通知为准。

## 第十九步　核对交付包

在仓库根目录或解压后的源码根目录执行，打包程序只用 Python 标准库。

```powershell
uv run --no-sync python delivery/package_final.py --check
uv run --no-sync python delivery/package_final.py
```

第一条核对[文件清单](manifest.json)与内外两层 ZIP。第二条在 `outputs/` 下同时输出 `NLP2026_OurTeam_Demo/` 和同名 ZIP。已有同名文件时，使用 `--out outputs/review-2` 指定新目录。打包程序不上传文件。

| 阶段 | 目录内容 |
|---|---|
| Phase1 | 按课程文件名复制原始立项书，保留原文件内容 |
| Phase2 | 中期报告与进展幻灯片 PDF |
| Phase3 | 期末报告、幻灯片、贡献说明、源码 ZIP、实机视频和独立的 [Experimental_Results](../experiments/README.md) 目录 |

源码包内保留可编辑文件、说明、依赖锁、教材、实验记录和复算代码。默认以清单中的路径与指纹核对，未收录的本地文件不会进入包。维护者发布新版时，先检查 Git 已跟踪的路径及文件内容，把新增交付文件纳入版本管理，再执行 `uv run --no-sync python delivery/package_final.py --refresh --check` 更新清单。该选项只供仓库维护使用。

## 材料来源与编辑

[演示稿构建脚本](build_slides.mjs)读取实验 JSON 和真实界面截图。它使用 Codex 的 `@oai/artifact-tool`，依赖环境变量 `RUNTIME_NODE_MODULES`、`RUNTIME_PYTHON`、`SLIDES_SKILL_DIR`。构建结果保存在项目内 `outputs/final-build/` 下的新目录。日常编辑可直接使用 PowerPoint。

[录制脚本](record_demo.cjs)使用 Playwright 控制已在本机运行的 Streamlit 页面。重新录制实时生成需要先准备本机 Ollama、Qwen 和检索模型。成片可独立播放。正式结果见[证据追踪](../docs/17-evidence-trace.md)、[版本对照](../docs/15-version-comparison.md)与[失败重放](../docs/16-citation-replay.md)。
