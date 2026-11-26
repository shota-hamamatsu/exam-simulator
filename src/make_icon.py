# -*- coding: utf-8 -*-
"""アプリアイコン (app.ico) を生成する。要 Pillow。  python src\\make_icon.py"""
import os
from PIL import Image, ImageDraw

S = 1024  # 高解像度で描いて縮小（アンチエイリアス）
BG, BG2 = (43, 108, 176), (30, 78, 135)
PAPER, LINE = (255, 255, 255), (190, 204, 222)
OK = (56, 161, 105)


def _rr(d, box, r, fill=None):
    """角丸四角（古い Pillow には rounded_rectangle がないため自前で描く）"""
    x0, y0, x1, y1 = box
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    d.rectangle((x0 + r, y0, x1 - r, y1), fill=fill)
    d.rectangle((x0, y0 + r, x1, y1 - r), fill=fill)
    for cx, cy in ((x0, y0), (x1 - 2 * r, y0), (x0, y1 - 2 * r), (x1 - 2 * r, y1 - 2 * r)):
        d.ellipse((cx, cy, cx + 2 * r, cy + 2 * r), fill=fill)


def draw():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle = lambda box, r, fill=None: _rr(d, box, r, fill)
    # 背景の角丸四角（下側を少し濃くして立体感）
    d.rounded_rectangle((32, 32, S - 32, S - 32), 200, fill=BG2)
    d.rounded_rectangle((32, 32, S - 32, S - 72), 200, fill=BG)
    # 答案用紙
    px0, py0, px1, py1 = 230, 150, 794, 870
    d.rounded_rectangle((px0 + 16, py0 + 20, px1 + 16, py1 + 20), 48, fill=(0, 0, 0, 60))
    d.rounded_rectangle((px0, py0, px1, py1), 48, fill=PAPER)
    # 設問行：丸（選択肢）＋線
    for i, y in enumerate((300, 450, 600)):
        filled = i == 1
        d.ellipse((310, y - 34, 378, y + 34), outline=BG, width=16, fill=BG if filled else None)
        d.rounded_rectangle((420, y - 14, 700 - (i % 2) * 90, y + 14), 14, fill=LINE)
    # 合格チェック（右下の緑の円＋チェック）
    cx, cy, r = 740, 760, 175
    d.ellipse((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), fill=PAPER)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=OK)
    d.line([(cx - 85, cy + 5), (cx - 25, cy + 68), (cx + 92, cy - 62)], fill=PAPER, width=46, joint="curve")
    for p in ((cx - 85, cy + 5), (cx - 25, cy + 68), (cx + 92, cy - 62)):
        d.ellipse((p[0] - 23, p[1] - 23, p[0] + 23, p[1] + 23), fill=PAPER)
    return im


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    img = draw().resize((256, 256), Image.LANCZOS)
    img.save(os.path.join(here, "app.ico"),
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("saved app.ico")
