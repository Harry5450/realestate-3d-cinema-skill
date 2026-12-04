"""Package the local production scripts in a portable Colab notebook."""

import argparse
import base64
import io
import json
import zipfile
from pathlib import Path


def cell(kind, text, number):
    result = {
        "cell_type": kind,
        "id": f"cinema-{number}",
        "metadata": {},
        "source": text.splitlines(keepends=True),
    }
    if kind == "code":
        result.update(execution_count=None, outputs=[])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="9:16")
    parser.add_argument("--bearing", type=float, default=57)
    parser.add_argument("--agent-info", default="")
    parser.add_argument("--pin-label", default="本案")
    parser.add_argument("--street-desc", help=argparse.SUPPRESS)
    parser.add_argument("--pois", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    buf = io.BytesIO()
    here = Path(__file__).resolve().parent
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as package:
        for name in (
            "produce.py",
            "film_edit.py",
            "capture_realestate3d.py",
            "viewer_template.html",
            "render_checks.py",
            "avi_writer.py",
            "compose_overlays.py",
            "overlay_utils.py",
            "legacy_frame.py",
            "fetch_tw_property.py",
        ):
            package.write(here / name, name)
        if args.pois:
            package.write(args.pois, "site.json")
    archive = base64.b64encode(buf.getvalue()).decode("ascii")
    setup = f"""import base64, io, os, subprocess, sys, tempfile, zipfile
from pathlib import Path
root = Path(tempfile.mkdtemp(prefix='realestate-'))
zipfile.ZipFile(io.BytesIO(base64.b64decode({archive!r}))).extractall(root)
def run(*args):
    subprocess.run([str(x) for x in args], cwd=root, check=True)
run(sys.executable, '-m', 'pip', '-q', 'install', 'playwright', 'Pillow')
run(sys.executable, '-m', 'playwright', 'install', '--with-deps', 'chromium')
run('apt-get', '-qq', 'install', '-y', 'ffmpeg', 'fonts-noto-cjk')
site = root / 'site.json'
if not site.exists():
    run(sys.executable, 'fetch_tw_property.py', '--address', {args.address!r}, '--title',
        {args.title or args.address!r}, '--out', site)
print(site.read_text()[:8000])
"""
    capture = f"""from google.colab import userdata
from IPython.display import display, Image, Video
ground_h = float(input('物件地面 WGS84 橢球高（公尺）'))
rights = input('已確認可用於此物件影片的授權文件編號（非機密）').strip()
if not rights:
    raise ValueError('請先確認適用授權')
# Credential retrieval takes place only inside the operator's Colab runtime.
os.environ['GOOGLE_MAPS_API_KEY'] = userdata.get('GOOGLE_MAPS_API_KEY')
run_dir = Path(tempfile.mkdtemp(dir=root)) / 'render'
run(sys.executable, 'produce.py', 'capture', '--pois', site, '--run', run_dir,
    '--aspect', {args.aspect!r}, '--bearing', {args.bearing!r}, '--ground-h', ground_h,
    '--contact', {args.agent_info!r}, '--pin-label', {args.pin_label!r}, '--rights-reference', rights)
display(Image(filename=str(run_dir/'review.jpg')))
display(Video(str(run_dir/'candidate.mp4'), embed=True))
"""
    publish = """review_id = input('貼上已檢視成片的 Review ID').strip()
note = input('記錄立面、前後景視差、地標和署名的檢視結果').strip()
delivery = run_dir.parent / 'delivery'
run(sys.executable, 'produce.py', 'publish', '--run', run_dir, '--delivery', delivery,
    '--review-id', review_id, '--review-note', note)
import shutil
from google.colab import files
files.download(shutil.make_archive(str(run_dir.parent/'delivery'), 'zip', delivery))
"""
    parts = [
        ("markdown", "# 物件 3D 空拍\n使用 Google 寫實 3D 圖磚。請先確認用途授權與門牌、周邊地點。"),
        ("code", setup),
        ("markdown", "## 渲染 30 秒並檢視候選影片"),
        ("code", capture),
        ("markdown", "## 通過目視驗收後交付"),
        ("code", publish),
    ]
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}
        },
        "cells": [cell(kind, text, i) for i, (kind, text) in enumerate(parts)],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(notebook, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
