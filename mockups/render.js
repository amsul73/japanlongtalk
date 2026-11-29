// Renders each mockup frame of frame.html to a 1920x1080 PNG.
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const file = 'file://' + path.join(__dirname, 'frame.html');
  for (const [i, frame] of ['opening', 'clerk', 'hero'].entries()) {
    await page.goto(`${file}?frame=${frame}`);
    await page.waitForSelector('body[data-ready="1"]');
    await page.waitForTimeout(300);
    const out = path.join(__dirname, `sample_${i + 1}_${frame}.png`);
    await page.screenshot({ path: out });
    console.log('wrote', out);
  }
  await browser.close();
})();
