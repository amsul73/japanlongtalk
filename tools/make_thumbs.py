"""A/B thumbnails (1280x720) for a sentence-series longform.
Usage: python tools/make_thumbs.py longform/daily01/thumbs.json
thumbs.json: {"num": "#2",
  "a": {"bg": "bg_cafe.png", "top": "그냥 틀어만 두세요", "mid": "일상 일본어", "bottom": ["필수 ", "100", "문장"]},
  "b": {"bg": "bg_greeting.png", "shift": 260, "bubble": "はじめまして！", "lines": ["매일 쓰는", "일본어 100문장", "틀어만 두세요"], "badge": "틀어두기 · 3단계 반복"}}
A = big text over a dark blurred scene; B = Jun & Misaki scene on the left, text on the right."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1280, 720
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KR, JP = 1, 0
YEL, WHITE, BLACK = (255, 214, 0), (255, 255, 255), (15, 15, 20)


def f(size, face=KR):
    return ImageFont.truetype(BOLD, size, index=face)


def load(base, name, dark=1.0, blur=0, shift=0):
    im = Image.open(base / name).convert("RGB").resize((W, H), Image.LANCZOS)
    if shift:  # move the scene left so the right side is free for text
        moved = Image.new("RGB", (W, H), (10, 10, 16))
        moved.paste(im, (-shift, 0))
        im = moved
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return ImageEnhance.Brightness(im).enhance(dark).convert("RGBA")


def text(d, xy, s, font, fill, stroke):
    d.text(xy, s, font=font, fill=fill, stroke_width=stroke, stroke_fill=BLACK, anchor="mm")


def fit(d, s, size, maxw, face=KR):
    while d.textlength(s, font=f(size, face)) > maxw and size > 40:
        size -= 4
    return f(size, face)


def badge(d, xy, s, font, fg, bgc, anchor="lt"):
    l, t, r, b = d.textbbox(xy, s, font=font, anchor=anchor)
    d.rounded_rectangle([l - 22, t - 10, r + 22, b + 10], radius=18, fill=bgc)
    d.text(xy, s, font=font, fill=fg, anchor=anchor)


def thumb_a(base, c, num):
    im = load(base, c["bg"], dark=0.45, blur=3)
    d = ImageDraw.Draw(im)
    text(d, (W // 2, 150), c["top"], fit(d, c["top"], 116, W - 120), YEL, 11)
    text(d, (W // 2, 360), c["mid"], fit(d, c["mid"], 190, W - 100), WHITE, 15)
    fb = fit(d, "".join(c["bottom"]), 190, W - 100)
    parts = list(zip(c["bottom"], [WHITE, YEL, WHITE]))
    x = W / 2 - sum(d.textlength(t, font=fb) for t, _ in parts) / 2
    for t, col in parts:
        d.text((x, 580), t, font=fb, fill=col, stroke_width=15, stroke_fill=BLACK, anchor="lm")
        x += d.textlength(t, font=fb)
    badge(d, (40, 30), num, f(52), BLACK, YEL)
    return im


def thumb_b(base, c, num):
    im = load(base, c["bg"], dark=0.95, shift=c.get("shift", 0))
    sh = Image.new("L", (W, H))
    sd = ImageDraw.Draw(sh)
    for x in range(W):
        sd.line([(x, 0), (x, H)], fill=int(max(0, min(1, (x - 560) / 260)) * 215))
    im = Image.composite(Image.new("RGBA", (W, H), (10, 10, 16, 255)), im, sh)
    d = ImageDraw.Draw(im)
    if c.get("bubble"):
        bf = f(52, JP)
        bw = d.textlength(c["bubble"], font=bf) + 70
        bx, by, bh = 40, 568, 112
        d.polygon([(bx + 180, by + 3), (bx + 250, by - 50), (bx + 250, by + 3)], fill=WHITE)
        d.line([(bx + 180, by), (bx + 250, by - 50), (bx + 250, by)], fill=BLACK, width=5)
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=40, fill=WHITE, outline=BLACK, width=5)
        d.polygon([(bx + 184, by + 5), (bx + 246, by - 42), (bx + 246, by + 5)], fill=WHITE)
        d.text((bx + bw / 2, by + bh / 2 - 2), c["bubble"], font=bf, fill=BLACK, anchor="mm")
    rx = 970
    cols = [WHITE, YEL, WHITE]
    for i, (line, y) in enumerate(zip(c["lines"], (170, 320, 465))):
        text(d, (rx, y), line, fit(d, line, (124, 150, 104)[i], 580), cols[i], 11)
    badge(d, (rx, 590), c["badge"], f(40), BLACK, YEL, anchor="mt")
    badge(d, (W - 110, 30), num, f(44), BLACK, YEL)
    return im


if __name__ == "__main__":
    cfg_path = Path(sys.argv[1])
    cfg, base = json.load(open(cfg_path, encoding="utf-8")), cfg_path.parent
    out = base / "thumbs"
    out.mkdir(exist_ok=True)
    for name, fn, c in (("thumb_A_text.png", thumb_a, cfg["a"]), ("thumb_B_character.png", thumb_b, cfg["b"])):
        fn(base, c, cfg["num"]).convert("RGB").save(out / name)
        print(out / name)
