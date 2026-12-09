"""
南路科技 logo 规范化重建

原始 logo 结构 (从位图逆向得到):
    标记  +  竖条分隔  +  南路科技 (中文主标)  +  NANLU TECHNOLOGY (英文副标, 与中文左右对齐)

原图存在的问题:
    1. 内容紧贴画布四边, 没有任何安全留白
    2. 中文字距不一致 (字距 70 / 25 / 59 px)
    3. 标记中心与文字中心错位 (22px)
    4. 英文副标未做光学对齐
    5. 位图分辨率过高却无矢量版本

本脚本流程:
    位图 -> 精细分割(标记/竖条/中文/英文) -> 轮廓矢量化 -> 按统一网格重排 -> SVG/PNG/ICO

单位系统: 中文主标字高 cap height = 100 单位
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "original" / "logo-horizontal.png"
OUT = ROOT / "assets" / "logo"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------- 追踪参数 ----------------
WORK_W = 2400
ALPHA_T = 200
EPS = 0.30
MIN_AREA = 40

# ---------------- 设计规范 (单位: 中文 cap height = 100) ----------------
# 数值均由原图实测比例确定 (原图中文字高 348px)
CAP = 100.0
CN_PITCH = 120.0       # 中文字距(中心距) = 1.20 cap, 实测 119.7
MARK_H = 200.0         # 标记高度        = 2.00 cap, 实测 200.9
SEP_H = 116.0          # 竖条高度        = 1.16 cap, 实测 116.4
GAP_MARK_SEP = 56.0    # 标记 -> 竖条    = 0.56 cap, 实测 54.6
GAP_SEP_TEXT = 56.0    # 竖条 -> 文字    = 0.56 cap, 实测 58.9
LATIN_CAP = 14.0       # 英文副标字高    = 0.14 cap, 实测 13.5
GAP_LINES = 20.0       # 中文 -> 英文    = 0.20 cap, 实测 19.8
GAP_STACK = 40.0       # 叠加版: 标记 -> 文字 = 0.40 cap
CLEAR = 50.0           # 安全留白        = 0.25 x 标记高度


# ================================================================ 基础工具
def load():
    im = Image.open(SRC).convert("RGBA")
    im.thumbnail((WORK_W, WORK_W), Image.LANCZOS)
    a = np.array(im)
    return im, a, (a[:, :, 3] > ALPHA_T)


def col_blocks(mask, tol):
    col = mask.any(axis=0)
    segs, st = [], None
    for i, v in enumerate(col):
        if v and st is None:
            st = i
        if not v and st is not None:
            segs.append([st, i - 1])
            st = None
    if st is not None:
        segs.append([st, len(col) - 1])
    out = []
    for s in segs:
        if out and s[0] - out[-1][1] - 1 <= tol:
            out[-1][1] = s[1]
        else:
            out.append(s)
    return out


def split_bands(mask, x0, x1, min_gap=6):
    """在 [x0,x1] 区间按行方向的最大空白带切分上下两个文本行"""
    sub = mask[:, x0:x1]
    rows = sub.any(axis=1)
    ys = np.where(rows)[0]
    if len(ys) == 0:
        return None
    a, b = ys.min(), ys.max()
    best, cur = None, None
    for y in range(a, b + 1):
        if not rows[y]:
            if cur is None:
                cur = y
        else:
            if cur is not None:
                run = (cur, y - 1)
                if best is None or (run[1] - run[0]) > (best[1] - best[0]):
                    best = run
                cur = None
    if best is None or best[1] - best[0] + 1 < min_gap:
        return None
    return best          # 空白行区间


def trace(mask, x0, x1):
    sub = (mask[:, x0:x1 + 1]).astype(np.uint8) * 255
    cs, _ = cv2.findContours(sub, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    polys = []
    for c in cs:
        if cv2.contourArea(c) < MIN_AREA:
            continue
        ap = cv2.approxPolyDP(c, EPS, True)
        if len(ap) >= 3:
            q = ap.reshape(-1, 2).astype(float)
            q[:, 0] += x0          # 转为全图绝对坐标
            polys.append(q)
    if not polys:
        return [], None
    allp = np.vstack(polys)
    bb = (allp[:, 0].min(), allp[:, 1].min(), allp[:, 0].max(), allp[:, 1].max())
    return polys, bb


def iou(polys, bb, mask):
    x0, y0, x1, y1 = (int(round(v)) for v in bb)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    canvas = np.zeros((h, w), np.uint8)
    for p in polys:
        cv2.fillPoly(canvas, [(p - np.array([x0, y0])).astype(np.int32)], 255)
    ref = (mask[y0:y1 + 1, x0:x1 + 1]).astype(np.uint8) * 255
    r, c = ref > 0, canvas > 0
    u = np.logical_or(r, c).sum()
    return float(np.logical_and(r, c).sum() / u) if u else 0.0


def fmt(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# ================================================================ 主流程
def build():
    im, arr, mask = load()
    W, H = im.size
    tol_x = max(2, int(W * 0.008))

    # ---- 主色 ----
    px = arr[:, :, :3][arr[:, :, 3] > 220]
    cols, cnt = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
    brand_rgb = tuple(int(v) for v in cols[cnt.argmax()])
    BRAND = "#%02X%02X%02X" % brand_rgb

    # ---- 整体列分块: 标记 / 竖条 / 4个汉字区 ----
    blocks = col_blocks(mask, tol_x)
    assert len(blocks) == 6, f"预期 6 块, 实际 {len(blocks)}: {blocks}"
    text_x0, text_x1 = blocks[2][0], blocks[-1][1]

    # ---- 行方向切出中文行 / 英文行 ----
    gap = split_bands(mask, text_x0, text_x1)
    assert gap is not None, "未找到中英文行之间的空白带"
    cn_rows = (0, gap[0] - 1)
    en_rows = (gap[1] + 1, H - 1)

    def band_mask(r0, r1):
        m = np.zeros_like(mask)
        m[r0:r1 + 1, :] = mask[r0:r1 + 1, :]
        return m

    mask_cn = band_mask(*cn_rows)
    mask_en = band_mask(*en_rows)

    # ---- 标记 / 竖条 (整高) ----
    mark_polys, mark_bb = trace(mask, *blocks[0])
    sep_polys, sep_bb = trace(mask, *blocks[1])

    # ---- 中文四字: 用中文行重新分块 ----
    cn_blocks = col_blocks(mask_cn[:, text_x0:text_x1 + 1], tol_x)
    cn_blocks = [[b[0] + text_x0, b[1] + text_x0] for b in cn_blocks]
    assert len(cn_blocks) == 4, f"预期 4 个汉字, 实际 {len(cn_blocks)}: {cn_blocks}"

    cn_glyphs = []
    for b in cn_blocks:
        p, bb = trace(mask_cn, *b)
        cn_glyphs.append({"polys": p, "bb": bb})

    # ---- 英文: 逐字母分块 ----
    en_blocks = col_blocks(mask_en[:, text_x0:text_x1 + 1], max(1, int(W * 0.002)))
    en_blocks = [[b[0] + text_x0, b[1] + text_x0] for b in en_blocks]
    en_glyphs = []
    for b in en_blocks:
        p, bb = trace(mask_en, *b)
        if p:
            en_glyphs.append({"polys": p, "bb": bb})

    # ---- 度量 ----
    cn_top = min(g["bb"][1] for g in cn_glyphs)
    cn_bot = max(g["bb"][3] for g in cn_glyphs)
    CN_H = cn_bot - cn_top + 1
    S = CAP / CN_H

    en_top = min(g["bb"][1] for g in en_glyphs)
    en_bot = max(g["bb"][3] for g in en_glyphs)
    EN_H = en_bot - en_top + 1

    def to_unit(polys, bb, ox, oy, scale=1.0):
        out = []
        for p in polys:
            q = (p - np.array([bb[0], bb[1]], float)) * S * scale
            out.append(q + np.array([ox, oy]))
        return out

    # ---- 中文: 等距槽位 ----
    for i, g in enumerate(cn_glyphs):
        g["w"] = (g["bb"][2] - g["bb"][0] + 1) * S
        g["h"] = (g["bb"][3] - g["bb"][1] + 1) * S
        g["cx"] = i * CN_PITCH + CN_PITCH / 2
        g["x"] = g["cx"] - g["w"] / 2

    cn_left = min(g["x"] for g in cn_glyphs)
    cn_right = max(g["x"] + g["w"] for g in cn_glyphs)
    cn_width = cn_right - cn_left

    # ---- 英文: 两端对齐到中文行宽, 字间等距 ----
    k_en = LATIN_CAP / (EN_H * S)          # 英文再缩放系数
    for g in en_glyphs:
        g["w"] = (g["bb"][2] - g["bb"][0] + 1) * S * k_en
        g["h"] = (g["bb"][3] - g["bb"][1] + 1) * S * k_en
    ink = sum(g["w"] for g in en_glyphs)
    n = len(en_glyphs)
    gap_en = (cn_width - ink) / (n - 1) if n > 1 else 0.0
    cursor = cn_left
    for g in en_glyphs:
        g["x"] = cursor
        cursor += g["w"] + gap_en

    # ---- 垂直位置 ----
    cn_y = 0.0
    en_y = CAP + GAP_LINES
    total_h = en_y + LATIN_CAP

    # ---- 标记 / 竖条缩放 ----
    mark_w0 = (mark_bb[2] - mark_bb[0] + 1) * S
    mark_h0 = (mark_bb[3] - mark_bb[1] + 1) * S
    k_m = MARK_H / mark_h0
    mark_w = mark_w0 * k_m

    sep_w0 = (sep_bb[2] - sep_bb[0] + 1) * S
    sep_h0 = (sep_bb[3] - sep_bb[1] + 1) * S
    k_s = SEP_H / sep_h0
    sep_w = sep_w0 * k_s

    # 标记 / 竖条 垂直中心对齐中文 cap 中心
    mark_y = CAP / 2 - MARK_H / 2
    sep_y = CAP / 2 - SEP_H / 2

    # ---- 横向排版 (按墨迹边缘定位, 保证间隙光学一致) ----
    total_w = mark_w + GAP_MARK_SEP + sep_w + GAP_SEP_TEXT + cn_width
    mark_x = 0.0
    sep_x = mark_x + mark_w + GAP_MARK_SEP
    text_x = sep_x + sep_w + GAP_SEP_TEXT - cn_left

    # ---- 组装各元件 ----
    def cn_shapes(dx=0.0, dy=0.0):
        out = []
        for g in cn_glyphs:
            for q in to_unit(g["polys"], [g["bb"][0], g["bb"][1]], text_x + g["x"], cn_y):
                out.append(q + np.array([dx, dy]))
        return out

    def en_shapes(dx=0.0, dy=0.0):
        out = []
        for g in en_glyphs:
            for p in g["polys"]:
                q = (p - np.array([g["bb"][0], g["bb"][1]], float)) * S * k_en
                out.append(q + np.array([text_x + g["x"] + dx, en_y + dy]))
        return out

    def mark_shapes(dx=0.0, dy=0.0):
        out = []
        for p in mark_polys:
            q = (p - np.array([mark_bb[0], mark_bb[1]], float)) * S * k_m
            out.append(q + np.array([mark_x + dx, mark_y + dy]))
        return out

    def sep_shapes(dx=0.0, dy=0.0):
        out = []
        for p in sep_polys:
            q = (p - np.array([sep_bb[0], sep_bb[1]], float)) * S * k_s
            out.append(q + np.array([sep_x + dx, sep_y + dy]))
        return out

    horizontal = mark_shapes() + sep_shapes() + cn_shapes() + en_shapes()

    # ---- SVG 输出 ----
    def emit(name, polys, pad=CLEAR, title="", desc=""):
        allp = np.vstack(polys)
        minx, miny = allp.min(axis=0)
        maxx, maxy = allp.max(axis=0)
        vw = round(maxx - minx + pad * 2, 1)
        vh = round(maxy - miny + pad * 2, 1)
        ds = []
        for p in polys:
            q = p - np.array([minx - pad, miny - pad])
            pts = " L".join(f"{fmt(x)},{fmt(y)}" for x, y in q)
            ds.append("M" + pts + "Z")
        body = "\n    ".join(ds)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(vw)} {fmt(vh)}" '
            f'width="{fmt(vw)}" height="{fmt(vh)}" role="img" aria-label="{title}">\n'
            f"  <title>{title}</title>\n"
            + (f"  <desc>{desc}</desc>\n" if desc else "")
            + f'  <path fill="{BRAND}" fill-rule="evenodd" d="\n    {body}"/>\n</svg>\n'
        )
        (OUT / name).write_text(svg, encoding="utf-8")
        return {"file": name, "viewBox": [vw, vh], "subpaths": len(polys),
                "kb": round(len(svg.encode()) / 1024, 1)}

    artifacts = []
    artifacts.append(emit("logo-horizontal.svg", horizontal, CLEAR, "南路科技 NanluTech",
                          "横向主锁定组合: 标记 + 竖条 + 中文主标 + 英文副标"))
    artifacts.append(emit("logo-mark.svg", mark_shapes(), CLEAR, "南路科技 标记", "独立图形标记"))
    artifacts.append(emit("logo-wordmark.svg", cn_shapes() + en_shapes(), CLEAR,
                          "南路科技 字标", "中文主标 + 英文副标"))
    artifacts.append(emit("logo-cn-only.svg", cn_shapes(), CLEAR, "南路科技", "仅中文主标"))

    # 上下叠加 (标记在文字正上方, 水平居中)
    mk = mark_shapes(dx=cn_left + (cn_width - mark_w) / 2)
    cn_dx = -text_x
    dy_stack = mark_y + MARK_H + GAP_STACK      # 标记底缘 + 间距
    st = (mk + cn_shapes(dx=cn_dx, dy=dy_stack)
          + en_shapes(dx=cn_dx, dy=dy_stack))
    artifacts.append(emit("logo-stacked.svg", st, CLEAR, "南路科技 NanluTech 竖排",
                          "上下叠加版: 标记在上, 文字在下, 用于窄幅或方形区域"))

    # 反白版 (白色填充, 供深色底使用)
    for name, polys in [("logo-horizontal-white.svg", horizontal), ("logo-mark-white.svg", mark_shapes())]:
        allp = np.vstack(polys)
        minx, miny = allp.min(axis=0)
        maxx, maxy = allp.max(axis=0)
        vw = round(maxx - minx + CLEAR * 2, 1)
        vh = round(maxy - miny + CLEAR * 2, 1)
        ds = []
        for p in polys:
            q = p - np.array([minx - CLEAR, miny - CLEAR])
            ds.append("M" + " L".join(f"{fmt(x)},{fmt(y)}" for x, y in q) + "Z")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(vw)} {fmt(vh)}" '
               f'width="{fmt(vw)}" height="{fmt(vh)}" role="img" aria-label="南路科技 NanluTech 反白">\n'
               f'  <path fill="#FFFFFF" fill-rule="evenodd" d="\n    ' + "\n    ".join(ds) + '"/>\n</svg>\n')
        (OUT / name).write_text(svg, encoding="utf-8")
        artifacts.append({"file": name, "viewBox": [vw, vh], "subpaths": len(polys),
                          "kb": round(len(svg.encode()) / 1024, 1)})

    # ---- 栅格导出 ----
    def raster(polys, px_long, fname, ss=3):
        allp = np.vstack(polys)
        minx, miny = allp.min(axis=0)
        maxx, maxy = allp.max(axis=0)
        w, h = maxx - minx, maxy - miny
        scale = px_long / max(w, h)
        Wp, Hp = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        acc = np.zeros((Hp * ss, Wp * ss), bool)
        for p in polys:
            q = (p - np.array([minx, miny])) * scale * ss
            m = Image.new("1", (Wp * ss, Hp * ss), 0)
            ImageDraw.Draw(m).polygon([tuple(v) for v in q], fill=1)
            acc ^= np.array(m)
        img = np.zeros((Hp * ss, Wp * ss, 4), np.uint8)
        img[acc] = (*brand_rgb, 255)
        im2 = Image.fromarray(img, "RGBA").resize((Wp, Hp), Image.LANCZOS)
        im2.save(OUT / fname)
        return {"file": fname, "size": [Wp, Hp], "kb": round((OUT / fname).stat().st_size / 1024, 1)}

    raster(horizontal, 3200, "logo-horizontal@3200.png")
    raster(horizontal, 1200, "logo-horizontal@1200.png")
    raster(horizontal, 600, "logo-horizontal@600.png")
    raster(mark_shapes(), 1024, "logo-mark@1024.png")
    raster(mark_shapes(), 512, "logo-mark@512.png")
    raster(mark_shapes(), 192, "logo-mark@192.png")

    # ---- 应用图标 / favicon ----
    mk_polys = mark_shapes()
    allp = np.vstack(mk_polys)
    minx, miny = allp.min(axis=0)
    maxx, maxy = allp.max(axis=0)
    w, h = maxx - minx, maxy - miny
    side = max(w, h) * 1.16
    size, ss = 256, 4
    acc = np.zeros((size * ss, size * ss), bool)
    sc = size * ss / side
    for p in mk_polys:
        q = p * sc + np.array([(size * ss - w * sc) / 2 - minx * sc,
                               (size * ss - h * sc) / 2 - miny * sc])
        m = Image.new("1", (size * ss, size * ss), 0)
        ImageDraw.Draw(m).polygon([tuple(v) for v in q], fill=1)
        acc ^= np.array(m)
    canvas = np.zeros((size * ss, size * ss, 4), np.uint8)
    canvas[acc] = (*brand_rgb, 255)
    icon = Image.fromarray(canvas, "RGBA").resize((size, size), Image.LANCZOS)
    icon.save(OUT / "logo-app-256.png")
    icon.save(ROOT / "favicon.ico",
              sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    icon.resize((192, 192), Image.LANCZOS).save(ROOT / "icon-192.png")
    icon.resize((512, 512), Image.LANCZOS).save(ROOT / "icon-512.png")
    icon.resize((180, 180), Image.LANCZOS).save(ROOT / "apple-touch-icon.png")

    # ---- 保真度 ----
    fid = [
        {"part": "标记", "iou": round(iou(mark_polys, mark_bb, mask), 4)},
        {"part": "竖条", "iou": round(iou(sep_polys, sep_bb, mask), 4)},
    ]
    for i, g in enumerate(cn_glyphs):
        fid.append({"part": f"中文{i + 1}", "iou": round(iou(g["polys"], g["bb"], mask_cn), 4)})

    # ---- 规范文档 ----
    spec = f"""# 南路科技 logo 使用规范

> 由 `tools/logo_build.py` 从原始位图自动重建生成。所有尺寸以 **中文主标字高 = 100 单位** 为基准。

## 1. 结构

logo 由四个元件组成，从左到右：

| 元件 | 说明 |
|---|---|
| 标记 Mark | 抽象图形，独立可用的品牌符号 |
| 竖条 Separator | 分隔条，连接标记与文字 |
| 中文主标 | 南路科技（4 字） |
| 英文副标 | NANLU TECHNOLOGY |

## 2. 间距系统

| 项目 | 数值（单位） | 相对关系 |
|---|---|---|
| 中文字高 CAP | {fmt(CAP)} | 基准 |
| 中文字距（中心距） | {fmt(CN_PITCH)} | {CN_PITCH/CAP:.2f} × CAP |
| 标记高度 | {fmt(MARK_H)} | {MARK_H/CAP:.2f} × CAP |
| 竖条高度 | {fmt(SEP_H)} | {SEP_H/CAP:.2f} × CAP |
| 标记 → 竖条 | {fmt(GAP_MARK_SEP)} | {GAP_MARK_SEP/CAP:.2f} × CAP |
| 竖条 → 文字 | {fmt(GAP_SEP_TEXT)} | {GAP_SEP_TEXT/CAP:.2f} × CAP |
| 中文 → 英文 行距 | {fmt(GAP_LINES)} | {GAP_LINES/CAP:.2f} × CAP |
| 叠加版 标记 → 文字 | {fmt(GAP_STACK)} | {GAP_STACK/CAP:.2f} × CAP |
| 英文副标字高 | {fmt(LATIN_CAP)} | {LATIN_CAP/CAP:.2f} × CAP |
| 安全留白 Clear space | {fmt(CLEAR)} | {CLEAR/MARK_H:.2f} × 标记高度 |

**对齐规则**

- 标记、竖条的**垂直中心**与中文主标 cap 中心对齐
- 英文副标**左右两端**与中文主标首尾对齐（两端对齐）
- 英文副标内部字间距均匀

## 3. 安全区

logo 四周必须保留至少 **{fmt(CLEAR)} 单位**（= {CLEAR/MARK_H:.2f} × 标记高度）的空白，该区域内不得放置任何文字、图形或裁切边缘。所有导出的 SVG 已内置此留白。

## 4. 最小尺寸

| 场景 | 最小宽度 | 使用文件 |
|---|---|---|
| 网页页头 | 180 px | `logo-horizontal.svg` |
| 名片 / 印刷 | 30 mm | `logo-horizontal.svg` |
| 方形 / 窄幅 | 64 px | `logo-stacked.svg` |
| 图标 / 头像 | 16 px | `logo-mark.svg`、`favicon.ico` |

## 5. 颜色

| 用途 | 色值 |
|---|---|
| 主色（单色 logo） | `{BRAND}` |
| 反白 | `#FFFFFF`（仅用于深色底） |

深色背景使用 `logo-horizontal-white.svg` / `logo-mark-white.svg`。

## 6. 使用禁忌

- 不得单独拉伸或压缩（等比缩放）
- 不得改变元件顺序或删减竖条
- 不得修改字间距
- 不得在安全区内添加元素
- 不得使用非规范色

## 7. 文件清单

| 文件 | 用途 |
|---|---|
| `logo-horizontal.svg` | 主用横向组合 |
| `logo-horizontal-white.svg` | 深色底反白 |
| `logo-stacked.svg` | 上下叠加 |
| `logo-mark.svg` / `logo-mark-white.svg` | 标记 |
| `logo-wordmark.svg` | 中英文字标 |
| `logo-cn-only.svg` | 仅中文 |
| `logo-horizontal@3200/1200/600.png` | 位图导出 |
| `logo-app-256.png`、`favicon.ico` | 应用图标 |

---
© 南路科技 NanluTech
"""
    (OUT / "LOGO-SPEC.md").write_text(spec, encoding="utf-8")

    metrics = {
        "brandColor": BRAND,
        "sourceSize": [int(W), int(H)],
        "measured": {
            "中文字高": int(CN_H), "英文字高": int(EN_H),
            "标记尺寸": [int(mark_bb[2] - mark_bb[0] + 1), int(mark_bb[3] - mark_bb[1] + 1)],
            "竖条尺寸": [int(sep_bb[2] - sep_bb[0] + 1), int(sep_bb[3] - sep_bb[1] + 1)],
            "英文分块数": len(en_glyphs),
            "行间空白带": list(gap),
        },
        "fidelity": fid,
        "svg": artifacts,
    }
    (OUT / "logo-metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()
