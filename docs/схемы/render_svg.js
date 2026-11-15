// usage: node render.js in.svg out.png width height scale
const { chromium } = require('playwright');
(async () => {
  const [svg, png, w, h, sc] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: +sc });
  await p.goto('file://' + require('path').resolve(svg));
  await p.screenshot({ path: png });
  await b.close();
})();
