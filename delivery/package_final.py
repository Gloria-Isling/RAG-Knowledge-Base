"""第十九步：核对文件指纹，整理三个阶段并压缩。平时打包不需要 Git 或模型。"""

import argparse
import hashlib
import io
import json
import subprocess
import zipfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "delivery/manifest.json"
NAME = "NLP2026_OurTeam_Demo"
PROPOSAL = (
    "A Lightweight Hybrid Retrieval-Augmented Generation System for Chinese Course Materials.pdf"
)
MATERIALS = {
    "Phase1/OurTeam_Proposal.pdf": PROPOSAL,
    "Phase2/OurTeam_Milestone.pdf": "delivery/midterm/OurTeam_Milestone.pdf",
    "Phase2/OurTeam_Milestone_Slides.pdf": "delivery/midterm/OurTeam_Milestone_Slides.pdf",
    "Phase3/OurTeam_Final_Report.pdf": "report/main.pdf",
    "Phase3/OurTeam_Final_Slides.pdf": "delivery/final/OurTeam_Final_Slides.pdf",
    "Phase3/OurTeam_Contributions.pdf": "delivery/final/OurTeam_Contributions.pdf",
    "Phase3/OurTeam_Demo.mp4": "delivery/demo.mp4",
}


def snapshot(refresh):
    path = ROOT / MANIFEST
    manifest = json.loads(path.read_bytes())
    names = [row["path"] for row in manifest["files"]]
    if refresh:
        # 仅在准备新版本时显式刷新。忽略个人输出、上传目录和未跟踪文件。
        if not (ROOT / ".git").exists():
            raise SystemExit("刷新清单需要在项目仓库中运行。")
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        names = [n for n in tracked.decode().split("\0") if n and n != MANIFEST]
    files = {}
    entries = []
    for name in names:
        file = ROOT / name
        if (
            not file.is_file()
            or file.resolve() != file
            or not file.is_relative_to(ROOT)
            or ".." in Path(name).parts
            or name in files
            or name == MANIFEST
        ):
            raise SystemExit(f"请检查清单中的文件路径 {name}")
        relative = file.relative_to(ROOT).as_posix()
        if relative != name or name.startswith(("outputs/", "data/raw/", "models/", ".cache/")):
            raise SystemExit(f"请检查交付范围 {name}")
        blob = files[name] = file.read_bytes()
        entries.append(
            {"path": name, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
        )
    if refresh:
        manifest.update(files=entries, created_at_utc=datetime.now(UTC).isoformat())
        path.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
    elif entries != manifest["files"]:
        changed = [a["path"] for a, b in zip(entries, manifest["files"], strict=True) if a != b]
        raise SystemExit("文件与清单不符，请先核实改动\n" + "\n".join(changed))
    files[MANIFEST] = path.read_bytes()
    return files


def archive(files):
    """固定时间和顺序。写完后回读每项，保证未丢失文件或改变内容。"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as package:
        for name, data in sorted(files.items()):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            package.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(buf) as package:
        for name, data in files.items():
            if package.read(name) != data:
                raise ValueError(f"压缩包回读不一致 {name}")
    return buf.getvalue()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--refresh", action="store_true", help="在仓库内按已跟踪路径更新清单")
    args.add_argument("--check", action="store_true", help="仅核对文件及两层压缩内容，不输出包")
    args.add_argument("--out", type=Path, default=ROOT / "outputs", help="保存目录")
    options = args.parse_args()
    files = snapshot(options.refresh)
    stages = {dst: files[src] for dst, src in MATERIALS.items()}
    stages["Phase3/OurTeam_Code.zip"] = archive(files)
    for name, content in files.items():
        if name.startswith("experiments/"):
            stages["Phase3/Experimental_Results/" + Path(name).name] = content
    payload = archive({NAME + "/" + key: value for key, value in stages.items()})
    print(f"已核对 {len(files)} 个源码包文件和 {len(stages)} 个分阶段文件。")
    if options.check:
        return
    folder, target = options.out / NAME, options.out / (NAME + ".zip")
    if target.exists() or folder.exists():
        raise SystemExit("目标已存在。请用 --out 指定另一目录，保留先前版本。")
    folder.mkdir(parents=True)
    for name, data in stages.items():
        path = folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    with target.open("xb") as f:
        f.write(payload)
    print(target.resolve())


if __name__ == "__main__":
    main()
