"""校验导出的 SVG: 解析路径 -> even-odd 回栅格化 -> 输出 PNG 与字符画"""
from pathlib import Path
import gzip
import re

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "logo"
PREVIEW = ROOT / "assets" / "logo" / "_preview"
PREVIEW.mkdir(parents=True, exist_ok=True)


def parse_svg(p):
    txt = p.read_text(encoding="utf-8")
    vb = re.search(r'viewBox="([\d.\- ]+)"', txt).group(1).split()
    d = re.search(r'\sd="([^"]+)"', txt, re.S).group(1)
    fill = re.search(r'fill="([^"]+)"', txt).group(1)
    subs = []
    for seg in d.split("Z"):
        seg = seg.strip()
        if not seg:
            continue
        nums = re.findall(r'-?\d+\.?\d*', seg)
        pts = [(float(nums[i]), float(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
        if len(pts) >= 3:
            subs.append(pts)
    return tuple(float(v) for v in vb), subs, fill


def render(p, target_w=None, ss=3, pad_ratio=0.0):
    vb, subs, fill = parse_svg(p)
    vw, vh = vb[2], vb[3]
    if target_w:
        sc = target_w / vw
        W, H = int(round(vw * sc)), int(round(vh * sc))
    else:
        sc = 1.0
        W, H = int(round(vw)), int(round(vh))
    # even-odd: 每条子路径单独栅格化后异或
    acc = np.zeros((H * ss, W * ss), bool)
    for pts in subs:
        m = Image.new("1", (W * ss, H * ss), 0)
        dr = ImageDraw.Draw(m)
        dr.polygon([(x * sc * ss, y * sc * ss) for x, y in pts], fill=1)
        acc ^= np.array(m)
    rgb = tuple(int(fill.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    img = np.zeros((H * ss, W * ss, 4), np.uint8)
    img[acc] = (*rgb, 255)
    im = Image.fromarray(img, "RGBA").resize((W, H), Image.LANCZOS)
    return im


def ascii_art(img, W=110):
    h = max(1, int(img.height * W / img.width * 0.5))
    small = img.resize((W, h), Image.LANCZOS)
    a = np.array(small).astype(float)
    al = a[:, :, 3] / 255.0
    ch = " .:-=+*#%@"
    lines = []
    for y in range(h):
        lines.append("".join(ch[max(min(int(round(al[y, x] * 9)), 9), 1)] if al[y, x] > 0.28 else " " for x in range(W)))
    return lines


def main():
    report = []
    for name, width in [("logo-horizontal.svg", 1200),
                        ("logo-mark.svg", 500),
                        ("logo-wordmark.svg", 1000),
                        ("logo-stacked.svg", 700)]:
        p = OUT / name
        img = render(p, target_w=width)
        png = PREVIEW / (p.stem + ".png")
        img.save(png)
        gz = len(gzip.compress(p.read_bytes())) / 1024
        vb, subs, fill = parse_svg(p)
        pts_total = sum(len(s) for s in subs)
        report.append({
            "svg": name, "viewBox": [round(vb[2], 1), round(vb[3], 1)],
            "subpaths": len(subs), "points": pts_total,
            "kb": round(p.stat().st_size / 1024, 1), "kb_gzip": round(gz, 1),
            "preview": str(png.relative_to(ROOT)),
        })
        if name == "logo-horizontal.svg":
            print("=== 新 logo (横向) ===")
            for l in ascii_art(img, 108):
                print(l)
        if name == "logo-stacked.svg":
            print("\n=== 新 logo (上下叠加) ===")
            for l in ascii_art(img, 60):
                print(l)
    print()
    for r in report:
        print(f'{r["svg"]:<24} viewBox={r["viewBox"]} subpaths={r["subpaths"]:<3} pts={r["points"]:<5} '
              f'{r["kb"]}KB (gzip {r["kb_gzip"]}KB)')


if __name__ == "__main__":
    main()
