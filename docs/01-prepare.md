# 第一步：让资料变成可追溯的文本块

本步只看 `prepare.py`。目标是把资料变成统一输入，暂时不回答问题。

## 运行

在仓库根目录执行：

```powershell
uv sync --locked
uv run python prepare.py
```

默认读取 `data/demo/notes/` 中六份自编的中文教学笔记，输出到 `data/processed/chunks.jsonl`。这些笔记是 AI 辅助编写的流程演示材料，不是老师的课件，也不是正式实验语料。

TXT 和 MD 使用 UTF-8 编码。PDF 使用文字提取器，不带 OCR。某页没有提取到文字时会显示警告；如果所有资料都没有文字，程序报错，不生成一份看似成功的空结果。

## 怎么读输出

JSONL 的意思是“一行一个 JSON 对象”。每行就是一张小卡片：

```json
{
  "chunk_id": "由内容计算出的编号",
  "source": "02_chunking.txt",
  "source_sha256": "原文件内容的指纹",
  "page": null,
  "start": 0,
  "end": 240,
  "text": "这里是从资料中截取的原文……"
}
```

`source` 保存相对文件名，包括子目录。`page` 对 PDF 从 1 开始，对普通文本为 `null`。`start` 从 0 开始，`end` 不包含在片段内，均对应**清洗后的页内文本**，不是 PDF 文件字节位置。编号由来源、位置和内容计算，内容不变时编号不变；修改资料后不要沿用旧编号做标注。

## 切分规则

默认每块最多 240 个字符，相邻窗口重叠 40 个字符，所以窗口起点是 0、200、400……。最后一个窗口允许不足 240 字。PDF 不跨页切块，以便引用页码明确。

这是按字符的固定窗口，可能截断句子。它的优点是规则清楚，便于先建立基线。重叠能降低断句影响，但不能保证完整保留每个句子。字符数和模型 token 数不是同一回事；BGE 超过模型长度限制时会明确报错，要求重新切分。

## 换成自己的资料

把有权用于课程实验的资料放进 `data/raw/`，然后运行：

```powershell
uv run python prepare.py --input data/raw --output data/processed/course-chunks.jsonl
uv run python retrieve.py "你的课程问题" --chunks data/processed/course-chunks.jsonl
```

`data/raw/`、`data/processed/` 均已被 Git 忽略。不要把课程原件直接放进演示目录；正式数据能否共享，需要按资料授权情况决定。

准备正式数据时，要人工检查几页 PDF：页眉页脚是否混入正文、表格顺序是否错乱、公式是否丢失。当前实现只做基础空白清理，不宣称解决复杂排版。

## 改变块大小

```powershell
uv run python prepare.py --chunk-size 160 --overlap 40 --output data/processed/chunks-160.jsonl
```

为不同设置保留不同文件名，方便回头比较。每次实验记录块大小和重叠量。后面的评测会检查标注摘录能否完整出现在某个块中；若刚好被切断，会报错，不能把失效标注当成检索失败。
