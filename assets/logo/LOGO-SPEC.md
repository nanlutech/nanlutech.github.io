# 南路科技 logo 使用规范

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
| 中文字高 CAP | 100 | 基准 |
| 中文字距（中心距） | 120 | 1.20 × CAP |
| 标记高度 | 200 | 2.00 × CAP |
| 竖条高度 | 116 | 1.16 × CAP |
| 标记 → 竖条 | 56 | 0.56 × CAP |
| 竖条 → 文字 | 56 | 0.56 × CAP |
| 中文 → 英文 行距 | 20 | 0.20 × CAP |
| 叠加版 标记 → 文字 | 40 | 0.40 × CAP |
| 英文副标字高 | 14 | 0.14 × CAP |
| 安全留白 Clear space | 50 | 0.25 × 标记高度 |

**对齐规则**

- 标记、竖条的**垂直中心**与中文主标 cap 中心对齐
- 英文副标**左右两端**与中文主标首尾对齐（两端对齐）
- 英文副标内部字间距均匀

## 3. 安全区

logo 四周必须保留至少 **50 单位**（= 0.25 × 标记高度）的空白，该区域内不得放置任何文字、图形或裁切边缘。所有导出的 SVG 已内置此留白。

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
| 主色（单色 logo） | `#0D6EA1` |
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
