// Screenshot an HTML file to PNG once its web fonts are loaded.
// Usage: node tools/html_to_png.js <page.html> <out.png> [width] [height]
// The page must set body[data-ready="1"] when ready (e.g. document.fonts.ready.then(...)).
const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const [src, out, w = '1080', h = '1920'] = process.argv.slice(2);
  const browser = await chromium.launch();
  const pg = await browser.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
  await pg.setContent(fs.readFileSync(src, 'utf8'));
  await pg.waitForSelector('body[data-ready="1"]', { timeout: 30000 });
  await pg.screenshot({ path: out });
  await browser.close();
  console.log('->', out);
})();
