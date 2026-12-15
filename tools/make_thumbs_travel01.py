"""Two thumbnail variants for A/B testing (1280x720). Usage: python tools/make_thumbs_travel01.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parents[1] / "longform/travel01"
OUT = BASE / "thumbs"
W, H = 1280, 720
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KR, JP = 1, 0
YEL, WHITE, BLACK = (255, 214, 0), (255, 255, 255), (15, 15, 20)


def f(size, face=KR):
    return ImageFont.truetype(BOLD, size, index=face)


def bg(name, dark=1.0, blur=0):
    im = Image.open(BASE / name).convert("RGB").resize((W, H), Image.LANCZOS)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return ImageEnhance.Brightness(im).enhance(dark).convert("RGBA")


def text(d, xy, s, font, fill, stroke=10, anchor="mm"):
    d.text(xy, s, font=font, fill=fill, stroke_width=stroke, stroke_fill=BLACK, anchor=anchor)


def runs(d, x, y, parts, font, stroke=10, anchor_center=True):
    """Draw [(text, colour), ...] on one line, centred on x."""
    widths = [d.textlength(t, font=font) for t, _ in parts]
    cx = x - sum(widths) / 2 if anchor_center else x
    for (t, c), w in zip(parts, widths):
        d.text((cx, y), t, font=font, fill=c, stroke_width=stroke, stroke_fill=BLACK, anchor="lm")
        cx += w


def badge(d, xy, s, font, fg, bgc, r=18, pad=(22, 10)):
    l, t, rr, b = d.textbbox(xy, s, font=font, anchor="lt")
    d.rounded_rectangle([l - pad[0], t - pad[1], rr + pad[0], b + pad[1]], radius=r, fill=bgc)
    d.text(xy, s, font=font, fill=fg, anchor="lt")


def thumb_a():
    """A: big-text style (the format competitors use), dark blurred scene behind."""
    im = bg("bg_airport.png", dark=0.45, blur=3)
    d = ImageDraw.Draw(im)
    text(d, (W // 2, 170), "그냥 틀어만 두세요", f(92), YEL, 9)
    text(d, (W // 2, 330), "여행 일본어", f(150), WHITE, 12)
    runs(d, W // 2, 500, [("필수 ", WHITE), ("100", YEL), ("문장", WHITE)], f(150), 12)
    badge(d, (40, 30), "#1", f(52), BLACK, YEL)
    badge(d, (W - 300, 34), "3단계 반복", f(44), WHITE, (220, 40, 50))
    d.rectangle([0, H - 86, W, H], fill=(0, 0, 0, 170))
    text(d, (W // 2, H - 44), "공항 · 전철 · 호텔 · 편의점 · 식당 · 쇼핑", f(40), WHITE, 0)
    return im


def thumb_b():
    """B: character scene style (our difference): Jun & Misaki large, speech bubble, short text."""
    im = bg("bg_sightseeing.png", dark=0.95)
    # dark gradient on the right for the text
    sh = Image.new("L", (W, H))
    sd = ImageDraw.Draw(sh)
    for x in range(W):
        sd.line([(x, 0), (x, H)], fill=int(max(0, min(1, (x - 520) / 300)) * 200))
    im = Image.composite(Image.new("RGBA", (W, H), (10, 10, 16, 255)), im, sh)
    d = ImageDraw.Draw(im)
    # speech bubble near the characters
    bx, by, bw, bh = 40, 568, 430, 112   # lower left, tail pointing up to Jun, faces stay clear
    d.polygon([(bx + 230, by + 3), (bx + 300, by - 50), (bx + 300, by + 3)], fill=WHITE)
    d.line([(bx + 230, by), (bx + 300, by - 50), (bx + 300, by)], fill=BLACK, width=5)
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=40, fill=WHITE, outline=BLACK, width=5)
    d.polygon([(bx + 234, by + 5), (bx + 296, by - 42), (bx + 296, by + 5)], fill=WHITE)
    d.text((bx + bw / 2, by + bh / 2 - 2), "駅はどこですか？", font=f(52, JP), fill=BLACK, anchor="mm")
    rx = 1000
    text(d, (rx, 170), "일본 여행", f(116), WHITE, 11)
    text(d, (rx, 320), "이 100문장", f(116), YEL, 11)
    text(d, (rx, 465), "이면 충분해요", f(96), WHITE, 10)
    badge(d, (rx - 230, 575), "틀어두기 · 3단계 반복", f(40), BLACK, YEL)
    badge(d, (W - 110, 30), "#1", f(44), BLACK, YEL)
    return im


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, fn in (("thumb_A_text.png", thumb_a), ("thumb_B_character.png", thumb_b)):
        fn().convert("RGB").save(OUT / name)
        print(OUT / name)
