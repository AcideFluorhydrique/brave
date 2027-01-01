#!/usr/bin/env python3
"""把 Android 版的品牌從 Brave Origin 換成 Timid：名稱、字串、獅子圖示 → 小貓。

用法：brand-timid.py <Chromium src 目錄>   （要在 pnpm run init 之後、編譯之前跑）
需要：pip install pillow fonttools

圖示全部由下面的 CAT 向量資料產生，尺寸照原檔，所以 repo 裡不用放圖檔。
找不到預期的檔案或內容就直接失敗，不要編出半套品牌。

刻意不改的：
- 版權聲明、Brave Software、授權條款連結（MPL 要求保留，事實上也是他們的程式）。
- Brave 的線上服務名稱（Brave Search、Brave Wallet…）和「資料會送到 Brave」這類說明，改了就不是事實。
- User agent / Client Hints，改了會讓使用者更容易被辨識。
- brave:// 網址。
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path
from PIL import Image, ImageChops, ImageDraw

NAME = "Timid"
src = Path(sys.argv[1]).resolve()
core = src / "brave"
nala = core / "node_modules/@brave/nala"

A = "{http://schemas.android.com/apk/res/android}"
AAPT = "{http://schemas.android.com/aapt}"
TOOLS = "{http://schemas.android.com/tools}"
for p, u in (("android", A), ("aapt", AAPT), ("tools", TOOLS)):
    ET.register_namespace(p, u[1:-1])


# ---------- 小貓 ----------
# 100x100 的座標，只用絕對座標的 M / L / C / Z，方便縮放。

def ell(cx, cy, rx, ry):
    kx, ky = rx * 0.5523, ry * 0.5523
    return (f"M{cx - rx} {cy}C{cx - rx} {cy - ky} {cx - kx} {cy - ry} {cx} {cy - ry}"
            f"C{cx + kx} {cy - ry} {cx + rx} {cy - ky} {cx + rx} {cy}"
            f"C{cx + rx} {cy + ky} {cx + kx} {cy + ry} {cx} {cy + ry}"
            f"C{cx - kx} {cy + ry} {cx - rx} {cy + ky} {cx - rx} {cy}Z")


HEAD = ("M33 32C38 30 44 29 50 29C56 29 62 30 67 32C71 24 76 16 81 11C84 8 88 10 89 14"
        "C92 27 93 39 92 49C95 54 96 58 96 63C96 82 76 92 50 92C24 92 4 82 4 63"
        "C4 58 5 54 8 49C7 39 8 27 11 14C12 10 16 8 19 11C24 16 29 24 33 32Z")
EARS = ("M17 22C16 28 16 34 17 40C20 37 24 35 27 34C24 29 21 25 17 22Z"
        "M83 22C84 28 84 34 83 40C80 37 76 35 73 34C76 29 79 25 83 22Z")
NOSE = "M45.5 71C45.5 69 54.5 69 54.5 71C54.5 73.5 51.5 76 50 76C48.5 76 45.5 73.5 45.5 71Z"
MOUTH = ("M50 75C50 80 46 82 42.5 80C41.5 79.4 40.4 80.9 41.6 81.8C45 84 48.5 83 50 80.6"
         "C51.5 83 55 84 58.4 81.8C59.6 80.9 58.5 79.4 57.5 80C54 82 50 80 50 75Z")
# 往中間上揚的眉毛 + 往旁邊看的眼睛：害羞的表情
BROW_L = ("M22 44.5C26 42.5 30 40 33 37C34.5 35.6 36.6 37.6 35.2 39.2C32 42.6 28 45.4 23.4 47.4"
          "C21.4 48.2 20.2 45.4 22 44.5Z")
BROW_R = ("M78 44.5C74 42.5 70 40 67 37C65.5 35.6 63.4 37.6 64.8 39.2C68 42.6 72 45.4 76.6 47.4"
         "C78.6 48.2 79.8 45.4 78 44.5Z")
EYES = ell(31, 60, 10.5, 12) + ell(69, 60, 10.5, 12)
PUPILS = ell(34, 62, 6.8, 8.6) + ell(72, 62, 6.8, 8.6)
SHINE = ell(36, 58.5, 2.3, 2.6) + ell(74, 58.5, 2.3, 2.6)
BLUSH = ell(18, 75, 6, 3.4) + ell(82, 75, 6, 3.4)

INK = "#2E2850"
FUR = "#9A8CF2"
CAT = [(HEAD, FUR), (EARS, "#FFB8CF"), (BLUSH, "#FFA6C4"), (BROW_L, INK), (BROW_R, INK), (EYES, "#FFFFFF"),
       (PUPILS, INK), (SHINE, "#FFFFFF"), (NOSE, "#FF7FA8"), (MOUTH, INK)]


def mono(color):
    """單色剪影：眼白和鼻子挖空，瞳孔留實心。"""
    return [(HEAD + EYES + NOSE, color), (PUPILS, color)]


def outline(color):
    """線框版：用在沒選中的分頁，要跟實心的看得出差別。"""
    inner = place(HEAD, 0.83, 8.5, 10.5)
    return [(HEAD + inner, color), (PUPILS, color), (NOSE, color)]


def gray():
    return [(HEAD, "#6B6B73"), (EARS, "#9A9AA3"), (BROW_L, "#2B2B30"), (BROW_R, "#2B2B30"), (EYES, "#FFFFFF"),
            (PUPILS, "#2B2B30"), (SHINE, "#FFFFFF"), (NOSE, "#C9C9D0"), (MOUTH, "#2B2B30")]


# "timid" 五個字母的外框，取自 Baloo 2 Bold（SIL Open Font License 1.1）。
WORD_W, WORD_H = 229.2, 71.5
WORD = ("M5.9 43.6L5.9 10.2C6.6 10.0 7.5 9.8 8.7 9.6C9.9 9.3 11.2 9.2 12.5 9.2C15.4 9.2 17.4 9.7 18.7 10.7"
        "C20.0 11.7 20.6 13.5 20.6 16.2L20.6 23.1L34.5 23.1C34.8 23.6 35.2 24.4 35.5 25.4C35.8 26.4 36.0 27.5"
        " 36.0 28.7C36.0 30.7 35.5 32.2 34.6 33.1C33.8 34.0 32.5 34.5 31.0 34.5L20.6 34.5L20.6 54.3C20.6 56.2"
        " 21.2 57.5 22.4 58.4C23.6 59.3 25.3 59.7 27.5 59.7C28.5 59.7 29.6 59.6 30.8 59.4C31.9 59.1 32.9 58.8"
        " 33.7 58.5C34.2 59.1 34.7 59.8 35.1 60.7C35.6 61.6 35.8 62.6 35.8 63.7C35.8 66.0 34.9 67.8 33.0 69.3"
        "C31.1 70.8 28.0 71.5 23.6 71.5C18.0 71.5 13.7 70.2 10.6 67.7C7.5 65.2 5.9 61.0 5.9 55.3ZM45.3 43.6"
        "L45.3 22.6C45.9 22.4 46.8 22.2 48.0 22.0C49.3 21.8 50.6 21.7 52.0 21.7C54.9 21.7 56.9 22.2 58.2 23.1"
        "C59.5 24.1 60.1 26.0 60.1 28.7L60.1 69.9C59.5 70.1 58.6 70.3 57.4 70.5C56.2 70.6 54.9 70.7 53.5 70.7"
        "C50.6 70.7 48.5 70.2 47.2 69.2C46.0 68.2 45.3 66.4 45.3 63.8ZM44.4 8.2C44.4 5.9 45.2 4.0 46.8 2.5"
        "C48.3 1.0 50.3 0.2 52.7 0.2C55.2 0.2 57.2 1.0 58.7 2.5C60.2 4.0 61.0 5.9 61.0 8.2C61.0 10.4 60.2"
        " 12.3 58.7 13.9C57.2 15.5 55.2 16.3 52.7 16.3C50.3 16.3 48.3 15.5 46.8 13.9C45.2 12.3 44.4 10.4 44.4"
        " 8.2ZM115.7 36.9L115.7 69.9C115.0 70.1 114.1 70.3 112.9 70.5C111.7 70.6 110.4 70.7 109.0 70.7C106.1"
        " 70.7 104.0 70.2 102.8 69.2C101.5 68.2 100.8 66.4 100.8 63.8L100.8 38.8C100.8 36.5 100.1 34.9 98.8"
        " 33.8C97.5 32.7 95.8 32.2 93.8 32.2C92.3 32.2 91.0 32.4 89.8 32.9C88.7 33.3 87.7 33.7 86.9 34.2L86.9"
        " 69.9C86.2 70.1 85.3 70.3 84.1 70.5C82.9 70.6 81.6 70.7 80.2 70.7C77.4 70.7 75.3 70.2 74.0 69.2C72.8"
        " 68.2 72.1 66.4 72.1 63.8L72.1 32.7C72.1 31.0 72.5 29.6 73.2 28.6C73.8 27.4 74.9 26.5 76.2 25.6C78.4"
        " 24.1 81.1 22.8 84.3 21.9C87.5 21.0 90.8 20.5 94.3 20.5C97.5 20.5 100.5 21.0 103.3 22.0C105.4 22.8"
        " 107.4 23.9 109.1 25.3C110.8 24.2 112.6 23.2 114.5 22.3C117.3 21.1 120.7 20.5 124.8 20.5C128.3 20.5"
        " 131.5 21.1 134.5 22.3C137.5 23.5 139.9 25.4 141.7 28.0C143.5 30.6 144.4 34.1 144.4 38.4L144.4 69.9"
        "C143.8 70.1 142.9 70.3 141.7 70.5C140.5 70.6 139.2 70.7 137.8 70.7C134.9 70.7 132.8 70.2 131.6 69.2"
        "C130.2 68.2 129.6 66.4 129.6 63.8L129.6 38.8C129.6 36.5 129.0 34.9 127.7 33.8C126.4 32.7 124.8 32.2"
        " 122.7 32.2C121.2 32.2 119.7 32.5 118.4 33.1C117.3 33.6 116.4 34.2 115.5 34.8C115.6 35.5 115.7 36.2"
        " 115.7 36.9ZM156.5 43.6L156.5 22.6C157.1 22.4 158.0 22.2 159.2 22.0C160.5 21.8 161.8 21.7 163.2 21.7"
        "C166.1 21.7 168.1 22.2 169.4 23.1C170.7 24.1 171.3 26.0 171.3 28.7L171.3 69.9C170.7 70.1 169.8 70.3"
        " 168.6 70.5C167.4 70.6 166.1 70.7 164.7 70.7C161.8 70.7 159.8 70.2 158.4 69.2C157.2 68.2 156.5 66.4"
        " 156.5 63.8ZM155.6 8.2C155.6 5.9 156.4 4.0 157.9 2.5C159.5 1.0 161.5 0.2 163.9 0.2C166.4 0.2 168.4"
        " 1.0 169.9 2.5C171.4 4.0 172.2 5.9 172.2 8.2C172.2 10.4 171.4 12.3 169.9 13.9C168.4 15.5 166.4 16.3"
        " 163.9 16.3C161.5 16.3 159.5 15.5 157.9 13.9C156.4 12.3 155.6 10.4 155.6 8.2ZM214.4 22.0L214.4 4.9"
        "C215.0 4.7 215.9 4.5 217.1 4.3C218.3 4.1 219.6 4.0 221.0 4.0C223.9 4.0 226.0 4.5 227.3 5.5C228.6 6.5"
        " 229.2 8.3 229.2 11.0L229.2 60.0C229.2 61.6 228.9 63.0 228.2 64.0C227.5 65.2 226.5 66.1 225.0 67.0"
        "C223.2 68.2 220.8 69.2 217.9 70.2C215.1 71.0 211.7 71.5 207.9 71.5C202.4 71.5 197.6 70.6 193.6 68.7"
        "C189.5 66.8 186.4 64.0 184.2 60.2C182.1 56.5 181.0 51.8 181.0 46.2C181.0 40.3 182.1 35.5 184.3 31.8"
        "C186.6 28.0 189.6 25.2 193.4 23.3C197.2 21.4 201.4 20.5 206.0 20.5C208.4 20.5 210.5 20.8 212.4 21.3"
        "C213.1 21.5 213.8 21.7 214.4 22.0ZM214.4 58.1L214.4 33.7C214.1 33.6 213.7 33.4 213.3 33.2C211.8 32.5"
        " 210.0 32.2 208.0 32.2C205.7 32.2 203.6 32.7 201.8 33.7C200.0 34.7 198.6 36.2 197.6 38.3C196.6 40.4"
        " 196.1 43.0 196.1 46.2C196.1 50.9 197.2 54.3 199.2 56.5C201.3 58.7 204.2 59.8 207.8 59.8C209.3 59.8"
        " 210.6 59.6 211.7 59.2C212.8 58.9 213.7 58.5 214.4 58.1Z")



def letters_of(word):
    """拆成一個一個字母；i 的點、d 的洞要跟本體同一條 path。"""
    out = []
    for sp in re.findall(r"M[^Z]*Z", word):
        x = float(re.match(r"M(-?[\d.]+)", sp)[1])
        if out and x < out[-1][1]:
            out[-1][0] += sp
        else:
            xs = [float(v) for v in NUM.findall(sp)][::2]
            out.append([sp, max(xs)])
    return [d for d, _ in out]


NUM = re.compile(r"-?\d+(?:\.\d+)?")


def place(d, s, dx, dy):
    """座標縮放並平移。所有路徑都是 x y 成對的絕對座標。"""
    i = iter(range(10**6))
    nd = 2 if s < 0.5 else 1            # 大畫布用不到兩位小數，路徑才不會太長
    return NUM.sub(lambda m: f"{float(m[0]) * s + (dy if next(i) % 2 else dx):.{nd}f}".rstrip("0").rstrip("."), d)


def fit(shapes, x, y, size):
    return [(place(d, size / 100, x, y), c) for d, c in shapes]


# ---------- 點陣圖 ----------

def subpaths(d):
    out, cur = [], []
    for op, args in re.findall(r"([MLCZ])([^MLCZ]*)", d):
        n = [float(v) for v in NUM.findall(args)]
        if op == "M":
            cur = [(n[0], n[1])]
        elif op == "L":
            cur.append((n[0], n[1]))
        elif op == "C":
            for k in range(0, len(n), 6):
                (x0, y0), (x1, y1, x2, y2, x3, y3) = cur[-1], n[k:k + 6]
                for j in range(1, 17):
                    t = j / 16
                    u = 1 - t
                    cur.append((u**3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t**3 * x3,
                                u**3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y3))
        else:
            out.append(cur)
    return out


def raster(shapes, w, h, bg=None):
    ss = max(4, min(16, 2048 // max(w, h)))
    img = Image.new("RGBA", (w, h), bg or (0, 0, 0, 0))
    for d, c in shapes:
        mask = Image.new("1", (w * ss, h * ss))
        for sp in subpaths(d):          # XOR = evenOdd
            one = Image.new("1", mask.size)
            ImageDraw.Draw(one).polygon([(x * ss, y * ss) for x, y in sp], fill=1)
            mask = ImageChops.logical_xor(mask, one)
        cov = mask.convert("L").resize((w, h), Image.BOX)
        layer = Image.new("RGBA", (w, h), c)
        layer.putalpha(cov)
        img = Image.alpha_composite(img, layer)
    return img


count = 0
written = []


def save(img, path):
    global count
    img.save(path)
    written.append(path)
    count += 1


def redraw(path, shapes_fn, bg=None):
    with Image.open(path) as im:
        w, h = im.size
    save(raster(shapes_fn(w, h), w, h, bg), path)


def centered(shapes, ratio=1.0):
    def f(w, h):
        s = min(w, h) * ratio
        return fit(shapes, (w - s) / 2, (h - s) / 2, s)
    return f


def logo_with_name(color):
    def f(w, h):
        ws = min(h * 0.72 / WORD_H, (w - h * 1.1) / WORD_W)
        return fit(CAT, 0, 0, h) + [(place(WORD, ws, h * 1.1, (h - WORD_H * ws) / 2), color)]
    return f


def replace_orange_lion(path):
    """預覽圖裡的小獅子：找出最左邊那塊橘色，用旁邊的底色蓋掉，再畫上小貓。"""
    with Image.open(path) as im:
        img = im.convert("RGBA")
    px = img.load()
    w, h = img.size
    hot = {(x, y) for y in range(h) for x in range(w)
           if px[x, y][3] > 200 and px[x, y][0] > 225 and 25 < px[x, y][1] < 125 and px[x, y][2] < 60}
    best = None
    while hot:
        stack = [hot.pop()]
        blob = list(stack)
        while stack:
            x, y = stack.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in hot:
                    hot.remove(q)
                    stack.append(q)
                    blob.append(q)
        xs, ys = [b[0] for b in blob], [b[1] for b in blob]
        box = (min(xs), min(ys), max(xs) + 1, max(ys) + 1)
        if len(blob) >= 40 and (best is None or box[0] < best[0]):
            best = box
    if best is None:
        raise SystemExit(f"{path}: 找不到橘色獅子")
    x0, y0, x1, y1 = best
    pad = 2
    ImageDraw.Draw(img).rectangle((x0 - pad, y0 - pad, x1 + pad - 1, y1 + pad - 1),
                                  fill=px[max(0, x0 - pad - 1), (y0 + y1) // 2])
    s = max(x1 - x0, y1 - y0)
    cat = raster(fit(CAT, 0, 0, s), s, s)
    img.alpha_composite(cat, ((x0 + x1 - s) // 2, (y0 + y1 - s) // 2))
    save(img, path)


# ---------- Android 向量圖 ----------

def vd_paths(shapes):
    for d, c in shapes:
        e = ET.Element("path", {A + "pathData": d, A + "fillColor": c, A + "fillType": "evenOdd"})
        if len(d) > 800:                # lint 會抱怨太長，而警告會讓編譯失敗。上游也是這樣標。
            e.set(TOOLS + "ignore", "VectorPath")
        yield e


def write_xml(tree, path):
    global count
    tree.write(path, encoding="utf-8", xml_declaration=True)
    count += 1


def redraw_vd(path, shapes_fn):
    """保留根元素（尺寸、tools:ignore 等），內容整個換掉。"""
    tree = ET.parse(path)
    root = tree.getroot()
    for c in list(root):
        root.remove(c)
    root.extend(vd_paths(shapes_fn(float(root.get(A + "viewportWidth")), float(root.get(A + "viewportHeight")))))
    write_xml(tree, path)


def bounds(d):
    pen = BoundsPen(None)
    parse_path(d, pen)
    return pen.bounds


def is_lion(p):
    items = [(float(i.get(A + "offset", 0)), i.get(A + "color", "").upper()) for i in p.iter("item")]
    return any(o == 0 and c in ("#FFFF5500", "#FFFF5601") for o, c in items) and \
        any(0.4 < o < 0.51 and c in ("#FFFF5500", "#FFFF4000") for o, c in items)


def replace_vd_lions(path, expect, word=False):
    """獅子 = 特定橘色漸層的 path；它範圍內、排在後面的 path 是臉，一起換成小貓。"""
    tree = ET.parse(path)
    found = 0
    for parent in list(tree.getroot().iter()):
        while True:
            kids = list(parent)
            i = next((k for k, e in enumerate(kids) if e.tag == "path" and is_lion(e)), None)
            if i is None:
                break
            x0, y0, x1, y1 = bounds(kids[i].get(A + "pathData"))
            m = (y1 - y0) * 0.03
            for e in kids[i + 1:]:
                if e.tag != "path":
                    break
                a, b, c, d = bounds(e.get(A + "pathData"))
                if not (a >= x0 - m and b >= y0 - m and c <= x1 + m and d <= y1 + m):
                    break
                parent.remove(e)
            parent.remove(kids[i])
            s = max(x1 - x0, y1 - y0)
            new = fit(CAT, (x0 + x1 - s) / 2, (y0 + y1 - s) / 2, s)
            for k, e in enumerate(vd_paths(new)):
                parent.insert(i + k, e)
            found += 1
    if found != expect:
        raise SystemExit(f"{path}: 預期 {expect} 隻獅子，找到 {found}")
    if word:
        root = tree.getroot()
        letters = [e for e in root if e.get(A + "fillColor") == "@color/brave_brand_text_color"]
        if len(letters) != 5:
            raise SystemExit(f"{path}: brave 字樣不是 5 個 path")
        for e in letters:
            root.remove(e)
        h = float(root.get(A + "viewportHeight"))
        s = (float(root.get(A + "viewportWidth")) - h * 1.12) / WORD_W
        root.extend(vd_paths([(place(d, s, h * 1.12, (h - WORD_H * s) / 2), "@color/brave_brand_text_color")
                              for d in letters_of(WORD)]))
    write_xml(tree, path)


# ---------- 其他向量格式 ----------

def write_svg(path, shapes, size=24):
    global count
    if not path.exists():
        raise SystemExit(f"沒有 {path}")
    body = "".join(f'<path fill="{c}" fill-rule="evenodd" d="{d}"/>' for d, c in fit(shapes, 0, 0, size))
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}">{body}</svg>\n')
    count += 1


def write_skia_icon(path):
    global count
    if not path.exists():
        raise SystemExit(f"沒有 {path}")
    out = ["// Generated by brand-timid.py.", "CANVAS_DIMENSIONS, 24,"]
    for n, (d, c) in enumerate(fit(CAT, 0, 0, 24)):
        if n:
            out.append("NEW_PATH,")
        out.append("PATH_COLOR_ARGB, 0xFF, " + ", ".join("0x" + c[k:k + 2] for k in (1, 3, 5)) + ",")
        for op, args in re.findall(r"([MLCZ])([^MLCZ]*)", d):
            v = [f"{x}f" if "." in x else x for x in NUM.findall(args)]
            out.append(", ".join([{"M": "MOVE_TO", "L": "LINE_TO", "C": "CUBIC_TO", "Z": "CLOSE"}[op], *v]) + ",")
    path.write_text("\n".join(out)[:-1] + "\n")
    count += 1


def sub(path, *pairs):
    t = path.read_text()
    for a, b in pairs:
        if t.count(a) != 1:
            raise SystemExit(f"{path}: 預期剛好 1 處 {a!r}，找到 {t.count(a)}")
        t = t.replace(a, b)
    path.write_text(t)
    print("patched", path.relative_to(src))


# 1. App 圖示、名稱（patch-android-origin.py 已經把圖示來源指到 brave_origin）
theme = core / "app/theme"
for d in ("res_brave", "res_brave_default"):
    for p in sorted((theme / "brave_origin/android" / d).glob("drawable-*/fre_product_logo.png")):
        redraw(p, centered(CAT))
for d in ("res_brave_base", "res_brave_default_base"):
    base = theme / "brave_origin/android" / d
    for p in sorted(base.glob("mipmap-*/app_icon.png")):
        redraw(p, centered(CAT, 0.96))
    # 自適應圖示 108dp，只有中間 66dp 保證看得到
    for p in sorted(base.glob("mipmap-*/layered_app_icon.png")):
        redraw(p, centered(CAT, 0.52))
    for p in sorted(base.glob("mipmap-*/layered_app_icon_background.png")):
        # 圓形圖示（多數桌面用這個）的前景是空的，圖案要直接畫在底圖上。
        redraw(p, centered(CAT, 0.52), "#FFF3E2")
    for p in sorted(base.glob("drawable*/themed_app_icon.xml")):
        redraw_vd(p, centered(mono("#000000"), 0.5))
    sub(base / "values/channel_constants.xml",
        ('name="app_name" translatable="false">Brave Origin<', f'name="app_name" translatable="false">{NAME}<'),
        (">Brave bookmarks<", f">{NAME} bookmarks<"),
        (">Brave search<", f">{NAME} search<"),
        (">Brave quick action search<", f">{NAME} quick action search<"))

# 2. 網頁裡的 logo（brave://version 等）。Android 用的是 brave 這套，不是 brave_origin。
for scale in ("default_100_percent", "default_200_percent"):
    d = theme / scale / "brave"
    for n in ("16", "32"):
        redraw(d / f"product_logo_{n}.png", centered(CAT))
    for n, c in (("name_22", INK), ("name_48", INK), ("name_22_white", "#FFFFFF"), ("white", "#FFFFFF")):
        redraw(d / f"product_logo_{n}.png", logo_with_name(c))
for n in ("24", "48", "64", "128", "256"):
    redraw(theme / f"brave/product_logo_{n}.png", centered(CAT))
redraw(theme / "brave/product_logo_22_mono.png", centered(mono("#333333")))
write_svg(theme / "brave/product_logo.svg", CAT, 64)
for n in ("product", "product_refresh"):
    write_skia_icon(core / f"components/vector_icons/brave/{n}.icon")

# 3. Android 介面上的獅子
res = core / "android/java/brave-res"
for n, k in (("ic_brave", 1), ("ic_brave_36", 1), ("ic_brave_logo", 1), ("ic_brave_notification", 1)):
    replace_vd_lions(res / f"drawable/{n}.xml", k)
replace_vd_lions(core / "android/java/res/drawable/chrome_logo_on_circular_background.xml", 1)
fre = core / "browser/first_run/android/java/res/drawable"
replace_vd_lions(fre / "ic_brave_splash.xml", 1)
replace_vd_lions(fre / "ic_brave_brand.xml", 1, word=True)
redraw_vd(fre / "onboarding_p3a_illustration.xml", centered(CAT, 0.8))
redraw_vd(res / "drawable/brave_icon_search.xml", centered(mono("#FF6B6B73")))
replace_vd_lions(res / "drawable/brave_sync.xml", 3)
replace_vd_lions(res / "drawable/brave_sync_btn_mobile.xml", 2)
# 狀態列通知圖示，系統只看透明度。顏色跟上游一樣一深藍一黑：內容相同的話 lint 會報 IconDuplicates。
for n, c in (("chromelogo16", "#23253F"), ("ic_chrome", "#000000")):
    for p in sorted((core / "android/java/res").glob(f"drawable-*/{n}.png")):
        redraw(p, centered(mono(c)))
for pat in ("drawable*-nodpi/widget_preview.png",
            "drawable*-nodpi/ic_quick_action_search_and_bookmark_widget_preview.png",
            "drawable-*/brave_sync_btn_laptop.png"):
    hits = sorted(res.glob(pat))
    if not hits:
        raise SystemExit(f"沒有 {pat}")
    for p in hits:
        replace_orange_lion(p)

# 分享統計用的背景圖，上游從 v1.103 起刪掉了；舊版還有就換
for p in sorted(res.glob("drawable-*/share_activity_background.png")):
    replace_orange_lion(p)

# 4. nala 圖示庫：網址列的盾牌按鈕、分頁圖示、設定頁
nd = nala / "tokens/android/drawable"
for n, shapes in (("release_favicon_fullheight_color", CAT), ("monochrome_favicon_fullheight_color", gray()),
                  ("outline_favicon_fullheight", outline("#FF5E5E62")), ("carved_favicon_fullheight", mono("#FF464649"))):
    redraw_vd(nd / f"ic_social_brave_{n}.xml", centered(shapes))
    web = [(d, "currentColor") for d, _ in shapes] if "color" not in n else shapes
    write_svg(nala / f"icons/social-brave-{n.replace('_', '-')}.svg", web)
# 設定頁「Timid」（原本的 Brave Origin）那一項
redraw_vd(nd / "ic_product_origin.xml", centered(outline("@color/icon_default")))
write_svg(nala / "icons/product-origin.svg", [(d, "currentColor") for d, _ in outline("#000000")])
# 上面那張圖同時被拿來代表 Brave Search，那是 Brave 的服務，不該掛小貓，改用放大鏡。
quick = core / "browser/quick_search_engines/android/java/src/org/chromium/brave/browser/quick_search_engines"
for f in ("settings/QuickSearchEnginesAdapter.java", "views/QuickSearchEnginesViewAdapter.java"):
    sub(quick / f, ("R.drawable.ic_social_brave_release_favicon_fullheight_color", "R.drawable.ic_search"))
print("icons written:", count)

# lint 的 IconDuplicates：不同名稱的圖示內容不能相同，跨密度也算。
# lint 要編好幾個小時才會跑到，先在這裡擋下。
seen = {}
for p in written:
    if p.parent.name.startswith(("drawable", "mipmap")):
        key = p.read_bytes()
        if seen.setdefault(key, p).name != p.name:
            raise SystemExit(f"內容相同的圖示：{seen[key]} 和 {p}")

# 5. 字串：改 grit 的輸出，不改原文。翻譯是用英文原文的雜湊對應的，改原文會讓所有語言退回英文。
branding = Path(__file__).with_name("timid_strings.py").read_text()
grit = src / "tools/grit/grit/node"
(grit / "timid_strings.py").write_text(branding)
sub(grit / "message.py",
    ("    msg = msg.replace('\\ufeff', '')\n",
     "    msg = msg.replace('\\ufeff', '')\n"
     "    msg = timid_strings.rebrand(self.attrs.get('name', ''),\n"
     "                                self.clique.GetMessage().GetRealContent(), msg)\n"),
    ("from grit.node import base\n", "from grit.node import base\nfrom grit.node import timid_strings\n"))
