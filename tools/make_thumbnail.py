"""Vertical (1080x1920) Shorts thumbnail: one scene cut, cropped around a character, with a big hook text.
Usage: python3 tools/make_thumbnail.py [episode_dir] [spec.json] [out_name]
Reads <episode>/thumbnail.json, writes <episode>/output/thumbnail.png.
Text stays inside the middle of the frame: feeds and search may crop the top and bottom of a Shorts cover."""
import base64, io, json, subprocess, sys
from html import escape
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
W, H = 1080, 1920

PIC_TOP = 480                                              # picture starts here; the bubble sits above it

def crop_vertical(img_path, center_x, out_h=H):
    im = Image.open(img_path).convert('RGB')
    w, h = im.size
    cw = round(h * W / out_h)                              # widest slice of this aspect at full height
    x0 = min(max(0, round(center_x * w) - cw // 2), w - cw)
    im = im.crop((x0, 0, x0 + cw, h)).resize((W, out_h), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=92)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()

def html(spec, img, bg):
    return f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@700;900&family=Noto+Sans+KR:wght@700;900&display=swap" rel="stylesheet">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ width: {W}px; height: {H}px; overflow: hidden; background: #111; position: relative; }}
.bg {{ position: absolute; inset: -40px; background: url('{bg}') center/cover; filter: blur(28px) brightness(.55); }}
.pic {{ position: absolute; left: 0; top: {PIC_TOP}px; width: {W}px; height: {H - PIC_TOP}px; background: url('{img}') center/cover;
  -webkit-mask-image: linear-gradient(180deg, transparent 0, #000 90px); }}
.shade {{ position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) 58%, rgba(0,0,0,.75) 80%, rgba(0,0,0,.85) 100%); }}
.bubble {{ position: absolute; top: 230px; left: 60px; right: 60px; background: #fff; border-radius: 48px; padding: 34px 30px 38px;
  text-align: center; box-shadow: 0 10px 30px rgba(0,0,0,.35); }}
.bubble:after {{ content: ''; position: absolute; bottom: -46px; right: 170px; border: 26px solid transparent;
  border-top: 30px solid #fff; border-left-width: 10px; }}
.who {{ font: 700 34px 'Noto Sans JP'; color: #3fa66b; margin-bottom: 6px; }}
.jp {{ font: 900 92px/1.15 'Noto Sans JP'; color: #1d1d1d; letter-spacing: -2px; word-break: auto-phrase; }}
.react {{ position: absolute; top: {spec.get('react_pos', [40, 880])[1]}px; left: {spec.get('react_pos', [40, 880])[0]}px;
  font: 900 {spec.get('react_size', 150)}px 'Noto Sans JP'; color: #ffd23f;
  -webkit-text-stroke: 10px #1d1d1d; paint-order: stroke fill; transform: rotate(-8deg); }}
.hook {{ position: absolute; left: 50px; right: 50px; top: 1270px; text-align: center; font: 900 96px/1.2 'Noto Sans KR';
  color: #fff; text-shadow: 0 6px 18px rgba(0,0,0,.6); word-break: keep-all; }}
.hook em {{ font-style: normal; color: #ffd23f; }}
.sub {{ position: absolute; left: 0; right: 0; top: 1540px; text-align: center; font: 700 44px 'Noto Sans KR'; color: #eee; }}
</style></head><body><div class="bg"></div><div class="pic"></div><div class="shade"></div>
<div class="bubble"><div class="who">{escape(spec['who'])}</div><div class="jp">{escape(spec['jp']).replace(chr(10), '<br>')}</div></div>
<div class="react">{escape(spec['react'])}</div>
<div class="hook" lang="ko">{spec['hook_html']}</div>
<div class="sub" lang="ko">{escape(spec['sub'])}</div>
<script>document.fonts.ready.then(() => document.body.dataset.ready = '1');</script></body></html>"""

def main():
    ep = ROOT / (sys.argv[1] if len(sys.argv) > 1 else 'episodes/test01_bento')
    spec_path = Path(sys.argv[2]) if len(sys.argv) > 2 else ep / 'thumbnail.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    work = ep / 'output' / 'work'; work.mkdir(parents=True, exist_ok=True)
    page = work / 'thumbnail.html'
    src = ep / 'images' / spec['image']
    page.write_text(html(spec, crop_vertical(src, spec['center_x'], H - PIC_TOP), crop_vertical(src, spec['center_x'])),
                    encoding='utf-8')
    out = ep / 'output' / (sys.argv[3] if len(sys.argv) > 3 else 'thumbnail.png')
    subprocess.run(['node', str(ROOT / 'tools' / 'html_to_png.js'), str(page), str(out), str(W), str(H)], check=True)

if __name__ == '__main__':
    main()
