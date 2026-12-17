// Renders transparent 1080x1920 overlay PNGs (title, location tag, subtitles) for a vertical short.
// Usage: node tools/render_overlays.js <states.json> <outdir>
// states.json: { "title": {jp, kr, chip}, "locs": [{id, jp, kr}], "subs": [{id, who, color, jp, kr}] }
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const CSS = `
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1080px; height: 1920px; background: transparent; overflow: hidden; }
  .jpf { font-family: 'Noto Sans JP', sans-serif; }
  .krf { font-family: 'Noto Sans KR', sans-serif; }
  .band { display: inline; background: rgba(0,0,0,0.6); color: #fff; padding: 4px 20px; border-radius: 12px;
          box-decoration-break: clone; -webkit-box-decoration-break: clone; }
  /* title block above the picture */
  .title { position: absolute; top: 250px; left: 60px; right: 60px; text-align: center; color: #fff;
           text-shadow: 0 3px 14px rgba(0,0,0,.55); }
  .chip { display: inline-block; background: #e8a33d; color: #1d1d1d; font: 900 32px/1 'Noto Sans JP', sans-serif;
          padding: 12px 26px; border-radius: 999px; margin-bottom: 22px; text-shadow: none; }
  .title .jp { font: 900 76px/1.35 'Noto Sans JP', sans-serif; }
  .title .kr { font: 700 44px/1.5 'Noto Sans KR', sans-serif; margin-top: 10px; opacity: .95; }
  /* location tag on the picture's top-left corner (picture: y 600..1208) */
  .loc { position: absolute; top: 622px; left: 22px; }
  .loc .band { font: 700 30px/1.8 'Noto Sans JP', 'Noto Sans KR', sans-serif; padding: 4px 18px; }
  .loc .kr { font-family: 'Noto Sans KR', sans-serif; font-weight: 500; opacity: .9; }
  /* subtitles under the picture, kept clear of the Shorts UI (right buttons, bottom caption) */
  .subs { position: absolute; top: 1250px; left: 90px; width: 900px; text-align: center; }
  .who { display: inline-block; color: #fff; font: 900 30px/1 'Noto Sans JP', sans-serif; padding: 10px 22px;
         border-radius: 999px; margin-bottom: 18px; }
  .subs .jp { font: 700 58px/1.7 'Noto Sans JP', sans-serif; letter-spacing: .02em; word-break: auto-phrase; }
  .subs .kr { font: 500 42px/1.7 'Noto Sans KR', sans-serif; margin-top: 10px; word-break: keep-all; }
  .title .jp { word-break: auto-phrase; }
  .title .kr { word-break: keep-all; }
  .subs .line { display: block; }
`;

const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function page(body) {
  return `<!doctype html><html lang="ja"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@500;700;900&family=Noto+Sans+KR:wght@500;700&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body>${body}
<script>document.fonts.ready.then(() => document.body.dataset.ready = '1');</script></body></html>`;
}

(async () => {
  const [statesFile, outDir] = process.argv.slice(2);
  const st = JSON.parse(fs.readFileSync(statesFile, 'utf8'));
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const pg = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const shots = [];
  shots.push(['title', `<div class="title">${st.title.chip ? `<div class="chip">${esc(st.title.chip)}</div>` : ''}
      <div class="jp">${esc(st.title.jp).split(" ").join("<br>")}</div><div class="kr krf">${esc(st.title.kr)}</div></div>`]);
  for (const l of st.locs)
    shots.push([`loc_${l.id}`, `<div class="loc"><span class="band">${esc(l.jp)}　<span class="kr">${esc(l.kr)}</span></span></div>`]);
  for (const s of st.subs)
    shots.push([`sub_${s.id}`, `<div class="subs"><div class="who" style="background:${s.color}">${esc(s.who)}</div>
      <div class="line jp jpf"><span class="band">${esc(s.jp)}</span></div>
      <div class="line kr krf" lang="ko"><span class="band">${esc(s.kr)}</span></div></div>`]);
  for (const [name, body] of shots) {
    await pg.setContent(page(body));
    await pg.waitForSelector('body[data-ready="1"]');
    await pg.screenshot({ path: path.join(outDir, `${name}.png`), omitBackground: true });
  }
  await browser.close();
  console.log(`overlays: ${shots.length} -> ${outDir}`);
})();
