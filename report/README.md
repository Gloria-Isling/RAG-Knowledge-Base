# 英文技术报告

`main.tex` 是可编辑源稿，`main.pdf` 是编译版本。当前正文 8 页，参考文献另占 1 页。模板文件 `acl.sty`、`acl_natbib.bst` 来自 [ACL 官方样式仓库](https://github.com/acl-org/acl-style-files)，固定提交 `d5adc823ff0f80f98c80405ca0ab66c68e684409`，保留原文件内的版权和许可声明。报告使用 preprint 双栏样式，不冒充正式发表论文。

结果表格由 `build_tables.py` 读取实际 JSON 生成，避免手抄数字。编译需要 Python 3.12、LaTeX（如 MiKTeX/TeX Live）和 BibTeX：

```powershell
uv run --no-sync python report/build_tables.py
Set-Location report
pdflatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

## 第十七步　复核英文报告

正文第 4–5 页列出切分对照、检索耗时和输出统计。第 6 页的表 7、表 8 追踪到模型实际摘录的区间，并按题号比较两种方法的交集。第 7 页的表 9 单列修订版复测。第 8 页说明界面、复现步骤和 AI 辅助范围。表 7 的 A 列与前五块是否找全分别统计。

重新编译前可在仓库根目录执行 `uv run --no-sync python trace_evidence.py`。持续集成会重建表格并核对版本。作者栏暂用项目名称，个人贡献另见[贡献记录](../docs/12-review-and-contributions.md)。报告未把自动引用检查写成人工正确率。

中文讲解见[逐题复盘](../docs/17-evidence-trace.md)和[答辩讲稿](../delivery/talk.md)。
