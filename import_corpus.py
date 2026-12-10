"""第六步：按固定清单导入公开教材，校验原文和清洗结果的指纹。"""

import argparse
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from prepare import ROOT, clean_text

DEFAULT_MANIFEST = ROOT / "data/course/manifest.json"


def markdown_to_text(markdown):
    """移除代码/展示公式/图片等非自然语言段落，保留正文、标题和行内公式。"""
    # 正文不执行代码；练习和讨论不当作教材给出的答案。
    markdown = re.split(r"(?m)^##\s+(?:练习|讨论)\s*$", markdown)[0]
    markdown = re.sub(r"(?ms)^(`{3,}|~{3,})[^\n]*\n.*?^\1[^\n]*(?:\n|$)", "\n", markdown)
    markdown = re.sub(r"(?s)\$\$.*?\$\$", "\n", markdown)
    markdown = re.sub(r"(?s)<!--.*?-->", "", markdown)
    markdown = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", markdown)
    markdown = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", markdown)
    markdown = re.sub(r"(?m)^\s*:[a-zA-Z_-]+:.*$", "", markdown)
    markdown = re.sub(r":(?:numref|eqref|ref|cite):`([^`]+)`", r"（参考 \1）", markdown)
    markdown = re.sub(r"(?m)^#{1,6}\s+", "", markdown)
    markdown = markdown.replace("**", "").replace("`", "")
    markdown = re.sub(r"\*([^*\n]+)\*", r"\1", markdown)
    # 教材中的 [**强调**]、(**定义**) 是排版标记。
    markdown = re.sub(r"\[([^\]\n]+)\]", r"\1", markdown)
    markdown = "\n".join(line.rstrip() for line in markdown.splitlines())
    return clean_text(html.unescape(markdown)) + "\n"


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def import_corpus(manifest_path=DEFAULT_MANIFEST, verify_only=False):
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    target_dir = manifest_path.parent / "documents"
    raw_dir = ROOT / ".cache/course-source" / manifest["revision"]
    if not verify_only:
        target_dir.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
    for item in manifest["documents"]:
        output = target_dir / item["file"]
        if verify_only:
            content = output.read_bytes()
        else:
            cached = raw_dir / (item["id"] + ".md")
            if cached.exists():
                raw = cached.read_bytes()
            else:
                request = Request(item["url"], headers={"User-Agent": "RAG-course-project/0.1"})
                with urlopen(request, timeout=60) as response:
                    raw = response.read()
            if sha256(raw) != item["source_sha256"]:
                raise ValueError(f"原文指纹不符，停止导入：{item['id']}")
            cached.write_bytes(raw)
            content = markdown_to_text(raw.decode("utf-8")).encode("utf-8")
        if sha256(content) != item["text_sha256"]:
            raise ValueError(f"清洗结果指纹不符，停止导入：{item['id']}")
        if not verify_only:
            output.write_bytes(content)
        print(f"已核对 {item['id']}：{len(content.decode('utf-8'))} 字符")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--verify-only", action="store_true", help="只检查已入库文本，不联网")
    args = parser.parse_args()
    try:
        manifest = import_corpus(args.manifest, args.verify_only)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"教材导入失败：{error}\n")
    print(f"已验证 {len(manifest['documents'])} 章；来源与许可见 data/course/README.md。")


if __name__ == "__main__":
    main()
