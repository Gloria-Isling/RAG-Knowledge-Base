"""第一步：读取 PDF/TXT/MD，切成带来源的文本块。"""

import argparse
import hashlib
import json
import re
import warnings
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_CHUNKS = ROOT / "data/processed/chunks.jsonl"
SUPPORTED = {".txt", ".md", ".pdf"}


def clean_text(text):
    """统一空格和换行；后面的字符位置均针对这个清洗后的文本。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def read_pages(name, content):
    """文本文件没有页码；PDF 保留从 1 开始的真实页码。"""
    suffix = Path(name).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"不支持的文件类型：{name}")
    if suffix != ".pdf":
        return [(None, clean_text(content.decode("utf-8-sig")))]

    from pypdf import PdfReader

    reader = PdfReader(BytesIO(content))
    pages = []
    for number, page in enumerate(reader.pages, 1):
        text = clean_text(page.extract_text() or "")
        if not text:
            warnings.warn(f"{name} 第 {number} 页没有可提取文字；扫描件需要先做 OCR。")
        pages.append((number, text))
    return pages


def chunk_document(name, content, chunk_size=240, overlap=40, strategy="fixed"):
    """固定窗口或优先在段落/句末结束；均保留原文坐标与字符重叠。"""
    if not 0 <= overlap < chunk_size or strategy not in {"fixed", "paragraph"}:
        raise ValueError("需要 0 <= overlap < chunk_size，strategy 为 fixed 或 paragraph。")
    chunks = []
    source_hash = hashlib.sha256(content).hexdigest()
    for page, text in read_pages(name, content):
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if strategy == "paragraph" and end < len(text):
                # 只在窗口后半部寻找边界；找不到时退回固定窗口，不丢弃长段落。
                lower = start + max(chunk_size // 2, overlap + 1)
                for boundary in (r"\n\n", r"[。！？]\s*|\n"):
                    matches = list(re.finditer(boundary, text[lower:end]))
                    if matches:
                        end = lower + matches[-1].end()
                        break
            passage = text[start:end]
            # 编号包含来源、页码、位置和文本。输入不变时编号不变。
            identity = f"{name}\0{page}\0{start}\0{passage}"
            if passage.strip():
                chunks.append(
                    {
                        "chunk_id": hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16],
                        "source": name,
                        "source_sha256": source_hash,
                        "page": page,
                        "start": start,
                        "end": end,
                        "text": passage,
                    }
                )
            if end == len(text):
                break
            start = end - overlap
    return chunks


def prepare_folder(folder, chunk_size=240, overlap=40, strategy="fixed"):
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f"资料目录不存在：{folder}")
    chunks = []
    # 排序保证每次运行顺序相同；子目录写入 source，避免同名文件冲突。
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED:
            name = path.relative_to(folder).as_posix()
            chunks.extend(chunk_document(name, path.read_bytes(), chunk_size, overlap, strategy))
    if not chunks:
        raise ValueError("没有可用文本。请检查资料类型、UTF-8 编码，或先对扫描 PDF 做 OCR。")
    return chunks


def save_chunks(chunks, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # 先完整写入临时文件，避免异常时留下半份索引输入。
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8"
    )
    temporary.replace(path)


def load_chunks(path=DEFAULT_CHUNKS):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"还没有文本块：{path}。请先运行 uv run python prepare.py。")
    chunks = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    ids = [c["chunk_id"] for c in chunks]
    if not chunks or len(ids) != len(set(ids)) or any(not c["text"].strip() for c in chunks):
        raise ValueError("文本块不能为空、编号不能重复。请重新运行 prepare.py。")
    return chunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/demo/notes")
    parser.add_argument("--output", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument(
        "--chunk-size", type=int, default=240, help="每块最多多少个字符（不是模型 token 数）"
    )
    parser.add_argument("--overlap", type=int, default=40, help="相邻块共享的字符数")
    parser.add_argument("--strategy", choices=("fixed", "paragraph"), default="fixed")
    args = parser.parse_args()
    try:
        chunks = prepare_folder(args.input, args.chunk_size, args.overlap, args.strategy)
        save_chunks(chunks, args.output)
    except (ValueError, OSError, UnicodeError) as error:
        parser.exit(1, f"资料处理失败：{error}\n")
    print(f"已处理 {len({c['source'] for c in chunks})} 份资料，生成 {len(chunks)} 个文本块。")
    print(f"输出位置：{args.output}")


if __name__ == "__main__":
    main()
