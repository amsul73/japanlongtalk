"""Render a "leave it on" sentence-series longform (1920x1080) from sentences.json + Edge TTS mp3s.

Usage:
  python tools/make_sentence_longform.py longform/sample01/sentences.json             # needs <dir>/tts/*.mp3
  python tools/make_sentence_longform.py longform/sample01/sentences.json --tts dummy # silent timing test
Output: <dir>/out/<name>.mp4 and <name>_description.txt (chapters)

Round modes (per sentence):
  learn  : Korean -> 3,2,1 -> Japanese (Nanami) -> 3 s -> Japanese (Keita -15%) -> 3 s
  shadow : Korean -> Japanese slow (Keita -15%) -> "repeat aloud" pause (scaled to sentence length) -> Japanese (Nanami) -> 2 s
  quiz   : Japanese first (meaning hidden) -> 3,2,1 "what does it mean?" -> Korean -> Japanese again; order shuffled per chapter
  ja_only: Japanese (Nanami) -> 2 s -> Japanese (Keita -15%) -> 2.5 s
"""
import argparse, random, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from longform_lines import VOICE_JA, VOICE_JA2, VOICE_KO, RATE_JA2, key, load, say

W, H, FPS, SR = 1920, 1080, 30, 24000
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
JP, KR = 0, 1  # face index inside the .ttc


def font(size, face, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size, index=face)


# ---------- audio ----------
class Audio:
    def __init__(self, tts_dir, mode):
        self.dir, self.mode = tts_dir, mode

    def line(self, text, voice, rate="+0%"):
        if self.mode == "dummy":
            return silence(0.4 + 0.11 * len(text) * (1.15 if rate != "+0%" else 1))
        mp3 = self.dir / f"{key(text, voice, rate)}.mp3"
        if not mp3.exists():
            raise SystemExit(f"missing TTS: {mp3.name} ({voice} {rate}) {text}")
        return subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(mp3), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                              capture_output=True, check=True).stdout


def silence(sec):
    return b"\x00\x00" * int(round(sec * SR))


def to_frames(pcm):
    """Pad audio so its length is a whole number of video frames (keeps picture and sound in sync)."""
    per = SR // FPS
    n = -(-len(pcm) // 2 // per)
    return pcm + b"\x00\x00" * (n * per - len(pcm) // 2), n / FPS


# ---------- pictures ----------
def cover(path):
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H))
    im = ImageEnhance.Brightness(im).enhance(0.76)
    shade = Image.new("L", (W, H))
    d = ImageDraw.Draw(shade)
    for y in range(H):  # darker toward the bottom, where the text sits
        d.line([(0, y), (W, y)], fill=int(max(0, (y - H * 0.35) / (H * 0.65)) * 150))
    return Image.composite(Image.new("RGB", (W, H)), im, shade)


def band_text(img, cx, y, text, f, fill, pad=(30, 14), alpha=170, maxw=W - 140):
    """Text centered at cx with a tight semi-transparent dark band behind it (same look as the shorts).
    f is (size, face, bold); the size shrinks until the line fits in maxw."""
    ov = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(ov)
    size, face, bold = f
    while True:
        f = font(size, face, bold)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l + 2 * pad[0] <= maxw or size <= 40:
            break
        size -= 4
    w, h = r - l, b - t
    x0 = cx - w / 2
    d.rounded_rectangle([x0 - pad[0], y - pad[1], x0 + w + pad[0], y + h + pad[1]], radius=14, fill=(10, 10, 14, alpha))
    d.text((x0 - l, y - t), text, font=f, fill=fill)
    img.alpha_composite(ov)
    return y + h + pad[1]


def pill(img, xy, text, f, anchor_right=False, fill=(255, 255, 255), bg=(10, 10, 14, 170), center=False):
    ov = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(ov)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l, b - t
    x, y = xy
    if anchor_right:
        x -= w + 44
    if center:
        x -= (w + 44) // 2
    d.rounded_rectangle([x, y, x + w + 44, y + h + 28], radius=(h + 28) // 2, fill=bg)
    d.text((x + 22 - l, y + 14 - t), text, font=f, fill=fill)
    img.alpha_composite(ov)


def progress(img, frac, col=(255, 214, 102)):
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 10, W, H], fill=(0, 0, 0, 120))
    d.rectangle([0, H - 10, int(W * frac), H], fill=tuple(col) + (255,))


def rcol(rnd):
    return tuple(rnd.get("color", (255, 214, 102)))


class Painter:
    def __init__(self, base_dir, total_sentences):
        self.base_dir, self.total, self.cache = base_dir, total_sentences, {}

    def bg(self, name):
        if name not in self.cache:
            self.cache[name] = cover(self.base_dir / name)
        return self.cache[name].convert("RGBA")

    def header(self, im, ch, idx, n, rnd):
        pill(im, (56, 44), f"{ch['name_ko']} · {ch['name_ja']}   {idx} / {n}", font(42, KR))
        pill(im, (W - 56, 44), rnd["label"], font(42, KR), anchor_right=True, fill=rcol(rnd))

    def sentence(self, ch, idx, n, rnd, s, show, count=None, hint=None, done=0):
        """show: "ko" (Korean only), "ja" (Japanese + reading, meaning hidden) or "all"."""
        im = self.bg(ch["image"])
        self.header(im, ch, idx, n, rnd)
        col = rcol(rnd)
        if show == "ko":
            band_text(im, W // 2, 660, s["ko"], (120, KR, True), (255, 255, 255))
            if count:
                d = ImageDraw.Draw(im)
                cx, cy, r = W // 2, 900, 56
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=6, fill=(10, 10, 14, 170))
                f = font(64, JP)
                l, t, rr, b = d.textbbox((0, 0), str(count), font=f)
                d.text((cx - (rr - l) / 2 - l, cy - (b - t) / 2 - t), str(count), font=f, fill=col)
        else:
            y = band_text(im, W // 2, 590, s["reading"], (60, JP, False), (255, 230, 160), pad=(24, 10))
            y = band_text(im, W // 2, y + 26, s["ja"], (132, JP, True), (255, 255, 255))
            if show == "all":
                band_text(im, W // 2, y + 34, s["ko"], (80, KR, False), (225, 225, 225))
            elif count:
                band_text(im, W // 2, y + 34, f"무슨 뜻일까요?   {count}", (80, KR, True), col)
        if hint:
            pill(im, (W // 2 - 10, 44), hint, font(42, KR), fill=(20, 20, 24), bg=col + (235,), center=True)
        progress(im, done / self.total, col)
        return im

    def card(self, image, big, small=None, top=None, done=0, col=(255, 214, 102)):
        im = self.bg(image)
        ov = Image.new("RGBA", im.size, (0, 0, 0, 90))
        im.alpha_composite(ov)
        y = 560
        if top:
            y = band_text(im, W // 2, y, top, (56, KR, True), col, pad=(24, 10)) + 36
        y = band_text(im, W // 2, y, big, (120, KR, True), (255, 255, 255)) + 36
        if small:
            band_text(im, W // 2, y, small, (68, JP, False), (230, 230, 230))
        progress(im, done / self.total, col)
        return im


# ---------- timeline ----------
def build(data, base, audio, frames_dir):
    total = sum(len(c["sentences"]) for c in data["chapters"]) * len(data["rounds"])
    p = Painter(base, total)
    segs, pcm_all, chapters, t, done = [], [], [], 0.0, 0

    def add(img, pcm):
        nonlocal t
        pcm, dur = to_frames(pcm)
        path = frames_dir / f"{len(segs):04d}.png"
        img.convert("RGB").save(path)
        segs.append((path, dur)); pcm_all.append(pcm); t += dur

    first = data["chapters"][0]
    chapters.append((0.0, "인트로"))
    add(p.card(first["image"], data["title"].split("|")[0].strip(), "|".join(data["title"].split("|")[1:]).strip()),
        silence(0.6) + audio.line(data["intro_ko"], VOICE_KO) + silence(1.2))

    for ri, rnd in enumerate(data["rounds"]):
        for ci, ch in enumerate(data["chapters"]):
            chapters.append((t, f"{rnd['label'].split('·')[0].strip()} {ch['name_ko']}"))
            pre = (silence(0.4) + audio.line(rnd["say_ko"], VOICE_KO) + silence(0.8)) if ci == 0 else b""
            add(p.card(ch["image"], f"{ch['name_ko']}  {ch['name_ja']}", None, top=rnd["label"], done=done, col=rcol(rnd)),
                pre + silence(0.4) + audio.line(ch["name_ko"], VOICE_KO) + silence(1.4))
            order = list(ch["sentences"])
            if rnd["mode"] == "quiz":  # shuffle so the order cannot be memorised
                random.Random(f"{ri}-{ci}-{ch['name_ko']}").shuffle(order)
            n = len(order)
            for si, s in enumerate(order, 1):
                ja1 = audio.line(say(s), VOICE_JA)
                ja2 = audio.line(say(s), VOICE_JA2, RATE_JA2)
                ko = audio.line(s["ko"], VOICE_KO)
                S = lambda show, **k: p.sentence(ch, si, n, rnd, s, show, done=done, **k)
                mode = rnd["mode"]
                if mode in ("learn", "full"):   # KR -> 3,2,1 -> JP -> JP slow
                    add(S("ko"), silence(0.3) + ko)
                    for c in (3, 2, 1):
                        add(S("ko", count=c), silence(1.0))
                    add(S("all"), ja1 + silence(3.0) + ja2 + silence(3.0))
                elif mode == "shadow":          # KR -> JP slow -> time to repeat aloud -> JP natural
                    add(S("ko"), silence(0.3) + ko + silence(0.5))
                    add(S("all"), ja2 + silence(0.3))
                    add(S("all", hint="따라 말해 보세요"), silence(max(2.0, 1.3 * len(ja1) / 2 / SR + 0.5)))
                    add(S("all"), ja1 + silence(2.0))
                elif mode == "quiz":            # JP first -> guess -> KR -> JP again
                    add(S("ja"), silence(0.3) + ja1)
                    for c in (3, 2, 1):
                        add(S("ja", count=c), silence(1.0))
                    add(S("all"), ko + silence(0.6) + ja1 + silence(2.0))
                else:                           # ja_only
                    add(S("all"), silence(0.3) + ja1 + silence(2.0) + ja2 + silence(2.5))
                done += 1
    add(p.card(first["image"], "수고하셨어요!", "お疲れさまでした", done=done), silence(0.5) + silence(3.0))
    return segs, b"".join(pcm_all), chapters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--tts", choices=["edge", "dummy"], default="edge")
    ap.add_argument("--out")
    a = ap.parse_args()
    src = Path(a.json)
    data, base = load(src), src.parent
    out = Path(a.out) if a.out else base / "out"
    out.mkdir(parents=True, exist_ok=True)
    stem = base.name + ("_dummy" if a.tts == "dummy" else "")
    work = Path(tempfile.mkdtemp(prefix="lf_"))
    segs, pcm, chapters = build(data, base, Audio(base / "tts", a.tts), work)

    (work / "a.pcm").write_bytes(pcm)
    with open(work / "list.txt", "w") as f:
        for path, dur in segs:
            f.write(f"file '{path}'\nduration {dur:.6f}\n")
        f.write(f"file '{segs[-1][0]}'\n")
    mp4 = out / f"{stem}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"),
                    "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", str(work / "a.pcm"),
                    "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
                    "-g", "600", "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
                    str(mp4)], check=True)
    total = len(pcm) / 2 / SR

    def ts(x):
        x = int(x)
        return f"{x // 3600}:{x % 3600 // 60:02d}:{x % 60:02d}" if x >= 3600 else f"{x // 60}:{x % 60:02d}"
    desc = [data["title"], "", *(f"{ts(c[0])} {c[1]}" for c in chapters), "",
            "음성: Microsoft Edge TTS (ko-KR-SunHi, ja-JP-Nanami, ja-JP-Keita)"]
    (out / f"{stem}_description.txt").write_text("\n".join(desc), encoding="utf-8")
    shutil.rmtree(work)
    print(f"{mp4}  {ts(total)}  ({total:.1f}s, {len(segs)} segments)")
    for c in chapters:
        print(" ", ts(c[0]), c[1])


if __name__ == "__main__":
    main()
