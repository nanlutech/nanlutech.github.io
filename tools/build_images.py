"""生成网页用图片：原图归档 + 多尺寸压缩版 + WebP + favicon"""
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent.parent
orig_dir = root / "assets" / "original"
img_dir = root / "assets" / "images"
orig_dir.mkdir(parents=True, exist_ok=True)
img_dir.mkdir(parents=True, exist_ok=True)


def flatten_check(im):
    """返回是否含透明通道及其范围"""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        alpha = rgba.getchannel("A")
        lo, hi = alpha.getextrema()
        return True, (lo, hi)
    return False, None


def resize_keep(im, target_w=None, target_h=None):
    w, h = im.size
    if target_w:
        ratio = target_w / w
    else:
        ratio = target_h / h
    return im.resize((max(1, round(w * ratio)), max(1, round(h * ratio))), Image.LANCZOS)


def kb(p):
    return round(p.stat().st_size / 1024, 1)


report = []
for name in ("logo-icon.png", "logo-horizontal.png"):
    src = root / name
    im = Image.open(src)
    im.load()
    has_a, a_range = flatten_check(im)
    mode = "RGBA" if has_a else "RGB"
    im = im.convert(mode)

    # 1. 归档原图
    dst_orig = orig_dir / name
    src.replace(dst_orig)

    # 2. 目标宽度
    target_w = 512 if name == "logo-icon.png" else 1200
    small = resize_keep(im, target_w=target_w)

    # 3. PNG 优化（真彩 + 最大压缩）
    dst_png = img_dir / name
    small.save(dst_png, "PNG", optimize=True, compress_level=9)

    # 4. WebP —— 透明用无损，不透明用高质量有损
    dst_webp = img_dir / (dst_png.stem + ".webp")
    if has_a:
        small.save(dst_webp, "WEBP", lossless=True, method=6)
    else:
        small.save(dst_webp, "WEBP", quality=88, method=6)

    report.append({
        "file": name,
        "orig_size": f"{im.width}x{im.height}",
        "orig_kb": kb(dst_orig),
        "new_size": f"{small.width}x{small.height}",
        "png_kb": kb(dst_png),
        "webp_kb": kb(dst_webp),
        "alpha": f"{has_a} {a_range}" if has_a else "no",
    })

# 5. favicon（基于正方形图标）
icon = Image.open(img_dir / "logo-icon.png").convert("RGBA")
# 透明边裁剪，让 favicon 更饱满
bbox = icon.getchannel("A").getbbox()
if bbox:
    icon = icon.crop(bbox)
side = max(icon.size)
canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
canvas.paste(icon, ((side - icon.width) // 2, (side - icon.height) // 2), icon)

ico_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
ico_path = root / "favicon.ico"
canvas.save(ico_path, "ICO", sizes=ico_sizes)

apple = canvas.resize((180, 180), Image.LANCZOS)
apple_path = root / "apple-touch-icon.png"
apple.save(apple_path, "PNG", optimize=True)

icon192 = canvas.resize((192, 192), Image.LANCZOS)
p192 = root / "icon-192.png"
icon192.save(p192, "PNG", optimize=True)

icon512 = canvas.resize((512, 512), Image.LANCZOS)
p512 = root / "icon-512.png"
icon512.save(p512, "PNG", optimize=True)

print(f"{'file':<22}{'orig':<14}{'origKB':>8}{'new':<14}{'pngKB':>8}{'webpKB':>9}  alpha")
for r in report:
    print(f"{r['file']:<22}{r['orig_size']:<14}{r['orig_kb']:>8}{r['new_size']:<14}{r['png_kb']:>8}{r['webp_kb']:>9}  {r['alpha']}")
print()
print(f"favicon.ico          {kb(ico_path)} KB  sizes={ico_sizes}")
print(f"apple-touch-icon.png {kb(apple_path)} KB  180x180")
print(f"icon-192.png         {kb(p192)} KB  192x192")
print(f"icon-512.png         {kb(p512)} KB  512x512")
