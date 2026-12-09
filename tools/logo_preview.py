"""生成用于查看的预览图: 浅底 / 深底 / 标记 / 叠加版, 并做几何自检"""
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "assets" / "logo"
PREV = LOGO / "_preview"
PREV.mkdir(parents=True, exist_ok=True)


def parse_svg(p):
    txt = p.read_text(encoding="utf-8")
    vb = [float(v) for v in re.search(r'viewBox="([\d.\- ]+)"', txt).group(1).split()]
    d = re.search(r'\sd="([^"]+)"', txt, re.S).group(1)
    subs = []
    for seg in d.split("Z"):
        nums = re.findall(r'-?\d+\.?\d*', seg)
        pts = [(float(nums[i]), float(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
        if len(pts) >= 3:
            subs.append(pts)
    return vb, subs


def render(path, px_w, color, bg=None, ss=3):
    vb, subs = parse_svg(path)
    sc = px_w / vb[2]
    W, H = int(round(vb[2] * sc)), int(round(vb[3] * sc))
    acc = np.zeros((H * ss, W * ss), bool)
    for pts in subs:
        m = Image.new("1", (W * ss, H * ss), 0)
        ImageDraw.Draw(m).polygon([(x * sc * ss, y * sc * ss) for x, y in pts], fill=1)
        acc ^= np.array(m)
    img = np.zeros((H * ss, W * ss, 4), np.uint8)
    if bg:
        img[:, :] = (*bg, 255)
    img[acc] = (*color, 255)
    return Image.fromarray(img, "RGBA").resize((W, H), Image.LANCZOS)


def bbox_of(path, px_w):
    vb, subs = parse_svg(path)
    a = np.array([p for s in subs for p in s])
    sc = px_w / vb[2]
    return a.min(axis=0) * sc, a.max(axis=0) * sc, vb


def main():
    BLUE = (13, 110, 161)
    WHITE = (255, 255, 255)
    BG_DARK = (11, 22, 32)

    jobs = [
        ("logo-horizontal.svg", 1600, BLUE, (255, 255, 255), "01-horizontal-light.png"),
        ("logo-horizontal-white.svg", 1600, WHITE, BG_DARK, "02-horizontal-dark.png"),
        ("logo-stacked.svg", 900, BLUE, (255, 255, 255), "03-stacked-light.png"),
        ("logo-mark.svg", 520, BLUE, (255, 255, 255), "04-mark-light.png"),
        ("logo-mark-white.svg", 520, WHITE, BG_DARK, "05-mark-dark.png"),
        ("logo-wordmark.svg", 1300, BLUE, (255, 255, 255), "06-wordmark-light.png"),
    ]
    for svg, w, color, bg, out in jobs:
        img = render(LOGO / svg, w, color, bg)
        img.convert("RGB").save(PREV / out)
        print(f"{out:<26} {img.size}")

    # 几何自检: 叠加版标记是否水平居中于文字
    vb, subs = parse_svg(LOGO / "logo-stacked.svg")
    boxes = []
    for s in subs:
        a = np.array(s)
        boxes.append([a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()])
    top = np.array([b for b in boxes if b[3] < 260])
    bot = np.array([b for b in boxes if b[1] >= 260])
    mc = (top[:, 0].min() + top[:, 2].max()) / 2
    tc = (bot[:, 0].min() + bot[:, 2].max()) / 2
    print("\n[自检] 叠加版:")
    print("  标记中心 %.1f  文字中心 %.1f  偏差 %.2f" % (mc, tc, abs(mc - tc)))
    print("  标记底 %.1f  文字顶 %.1f  间距 %.1f" % (top[:, 3].max(), bot[:, 1].min(),
                                                    bot[:, 1].min() - top[:, 3].max()))


if __name__ == "__main__":
    main()
