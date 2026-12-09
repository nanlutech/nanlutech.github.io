"""生成 logo 间距规范标注图: 在 logo 上叠加辅助线、尺寸线与数值"""
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "assets" / "logo"
PREV = LOGO / "_preview"
PREV.mkdir(parents=True, exist_ok=True)

FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_B = "C:/Windows/Fonts/msyhbd.ttc"

CAP, CN_PITCH = 100.0, 120.0
MARK_H, SEP_H = 200.0, 116.0
GAP_MARK_SEP, GAP_SEP_TEXT = 56.0, 56.0
LATIN_CAP, GAP_LINES, CLEAR = 14.0, 20.0, 50.0


def parse_svg(p):
    txt = p.read_text(encoding="utf-8")
    vb = [float(v) for v in re.search(r'viewBox="([\d.\- ]+)"', txt).group(1).split()]
    d = re.search(r'\sd="([^"]+)"', txt, re.S).group(1)
    fill = re.search(r'fill="([^"]+)"', txt).group(1)
    subs = []
    for seg in d.split("Z"):
        nums = re.findall(r'-?\d+\.?\d*', seg)
        pts = [(float(nums[i]), float(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
        if len(pts) >= 3:
            subs.append(pts)
    return vb, subs, fill


def merge_boxes(subs, tol):
    boxes = []
    for s in subs:
        a = np.array(s)
        boxes.append([a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()])
    boxes.sort()
    out = []
    for b in boxes:
        if out and b[0] <= out[-1][2] + tol:
            o = out[-1]
            out[-1] = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
        else:
            out.append(list(b))
    return out


def main():
    vb, subs, fill = parse_svg(LOGO / "logo-horizontal.svg")
    rgb = tuple(int(fill.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))

    S, SS = 3.2, 2
    W, H = int(vb[2] * S) + 240, int(vb[3] * S)
    canvas = Image.new("RGBA", (W * SS, H * SS), (255, 255, 255, 255))
    acc = np.zeros((H * SS, W * SS), bool)
    for pts in subs:
        m = Image.new("1", (W * SS, H * SS), 0)
        ImageDraw.Draw(m).polygon([(x * S * SS, y * S * SS) for x, y in pts], fill=1)
        acc ^= np.array(m)
    arr = np.array(canvas)
    arr[acc] = (*rgb, 255)
    base = Image.fromarray(arr, "RGBA").resize((W, H), Image.LANCZOS)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    f_s = ImageFont.truetype(FONT, 15)
    f_n = ImageFont.truetype(FONT_B, 17)
    f_l = ImageFont.truetype(FONT_B, 23)
    ACC = (226, 96, 32, 255)
    GUIDE = (150, 162, 178, 210)
    TXT = (55, 65, 82, 255)

    def px(v):
        return v * S

    def dashed(p0, p1, dash=7, gap=5, fill=GUIDE, w=1):
        (x0, y0), (x1, y1) = p0, p1
        L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if L < 1:
            return
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        t = 0.0
        while t < L:
            e = min(t + dash, L)
            d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)], fill=fill, width=w)
            t = e + gap

    RECTS: list[tuple[str, list[float]]] = []

    def label(x, y, text, anchor="c"):
        tw = d.textlength(text, font=f_n)
        if anchor == "c":
            x -= tw / 2
        elif anchor == "r":
            x -= tw
        rect = [x - 6, y - 2, x + tw + 6, y + 21]
        d.rectangle(rect, fill=(255, 255, 255, 240))
        d.text((x, y), text, font=f_n, fill=ACC)
        RECTS.append((text, rect))

    def dim_h(x0, x1, y, text, side="below"):
        d.line([(x0, y), (x1, y)], fill=ACC, width=2)
        for x in (x0, x1):
            d.line([(x, y - 7), (x, y + 7)], fill=ACC, width=2)
        label((x0 + x1) / 2, y - 26 if side == "above" else y + 6, text)

    def dim_v(y0, y1, x, text, side="left"):
        d.line([(x, y0), (x, y1)], fill=ACC, width=2)
        for y in (y0, y1):
            d.line([(x - 7, y), (x + 7, y)], fill=ACC, width=2)
        tw = d.textlength(text, font=f_n)
        tx = x - tw - 14 if side == "left" else x + 12
        label(tx, (y0 + y1) / 2 - 11, text, anchor="l")

    fine = merge_boxes(subs, 1.5)      # 标记 / 竖条 级别
    mark_b, sep_b = fine[0], fine[1]
    allp = np.array([p for s in subs for p in s])
    minx, maxx = allp[:, 0].min(), allp[:, 0].max()
    miny, maxy = allp[:, 1].min(), allp[:, 1].max()

    def sbox(s):
        a = np.array(s)
        return a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()

    # 先按行带把中文行 / 英文行分开, 再各自按列合并
    cn_subs = [s for s in subs if sbox(s)[3] < 212 and sbox(s)[0] > sep_b[2] + 2]
    en_subs = [s for s in subs if sbox(s)[1] > 214 and sbox(s)[0] > sep_b[2] + 2]
    cn = merge_boxes(cn_subs, 34)
    en = merge_boxes(en_subs, 6)
    cn_top = min(b[1] for b in cn)
    cn_bot = max(b[3] for b in cn)
    en_top = min(b[1] for b in en)
    en_bot = max(b[3] for b in en)

    # 安全区外框
    d.rectangle([1, 1, W - 2, H - 2], outline=(205, 210, 220, 255), width=2)
    d.text((12, 10), f"安全留白 {CLEAR:g} 单位 (0.25 × 标记高度)", font=f_s, fill=TXT)

    # cap 高度框
    d.rectangle([px(minx), px(cn_top), px(maxx), px(cn_bot)],
                outline=(120, 175, 225, 235), width=1)
    d.text((px(minx) + 4, px(cn_top) + 3), "汉字 cap 高度框", font=f_s, fill=(90, 140, 195, 255))

    # 水平: 两个间隙
    y_gap = px(maxy) + 40
    dim_h(px(mark_b[2]), px(sep_b[0]), y_gap, f"{GAP_MARK_SEP:g}")
    dim_h(px(sep_b[2]), px(minx), y_gap, f"{GAP_SEP_TEXT:g}")

    # 水平: 标记宽 / 竖条宽
    y_top = px(miny) - 46
    dim_h(px(mark_b[0]), px(mark_b[2]), y_top, f"{mark_b[2]-mark_b[0]:.0f}", side="above")
    dim_h(px(sep_b[0]), px(sep_b[2]), y_top, f"{(sep_b[2]-sep_b[0]):.0f}", side="above")

    # 水平: 字距
    centers = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in cn]
    if len(centers) >= 2:
        dim_h(px(centers[0][0]), px(centers[1][0]), px(cn_top) - 22, f"字距 {CN_PITCH:g}", side="above")
        for c in centers:
            dashed((px(c[0]), px(cn_top) - 14), (px(c[0]), px(cn_bot) + 6), dash=4, gap=6)

    # 英文两端对齐
    if en:
        dashed((px(en[0][0]), px(max(maxy, en_bot)) + 8), (px(en[0][0]), px(en_top) - 8), dash=4, gap=5)
        dashed((px(en[-1][2]), px(max(maxy, en_bot)) + 8), (px(en[-1][2]), px(en_top) - 8), dash=4, gap=5)
        d.text((px(en[0][0]), px(en_bot) + 12), "英文与中文左右两端对齐", font=f_s, fill=TXT)

    # 垂直: 标记高 / cap 高 / 行距 / 英文字高
    dim_v(px(mark_b[1]), px(mark_b[3]), px(mark_b[0]) - 46, f"标记 {MARK_H:g}")
    dim_v(px(cn_top), px(cn_bot), px(maxx) + 34, f"cap {CAP:g}", side="right")
    dim_v(px(cn_bot), px(en_top), px(maxx) + 96, f"行距 {GAP_LINES:g}", side="right")
    dim_v(px(en_top), px(en_bot), px(maxx) + 156, f"英文 {LATIN_CAP:g}", side="right")

    # 中心对齐线
    cy = (px(cn_top) + px(cn_bot)) / 2
    d.line([(px(mark_b[0]) - 6, cy), (W - 8, cy)], fill=(255, 150, 60, 150), width=1)

    out = Image.alpha_composite(base, layer).convert("RGB")
    top = Image.new("RGB", (W, H + 60), (255, 255, 255))
    top.paste(out, (0, 60))
    dt = ImageDraw.Draw(top)
    dt.text((18, 12), "南路科技 logo 间距规范", font=f_l, fill=(20, 30, 48))
    t2 = "基准: 中文 cap height = 100 单位"
    dt.text((W - dt.textlength(t2, font=f_s) - 18, 26), t2, font=f_s, fill=(115, 125, 145))
    p = PREV / "logo-spec-sheet.png"
    top.save(p)

    # 标签碰撞 / 越界自检
    bad = []
    for i in range(len(RECTS)):
        for j in range(i + 1, len(RECTS)):
            a, b = RECTS[i][1], RECTS[j][1]
            if not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]):
                bad.append((RECTS[i][0], RECTS[j][0]))
    outb = [t for t, r in RECTS if r[0] < 0 or r[1] < 0 or r[2] > W or r[3] > H]
    print("saved", p.relative_to(ROOT), top.size,
          "| 标签", len(RECTS), "| 重叠", bad or "无", "| 越界", outb or "无")


if __name__ == "__main__":
    main()
