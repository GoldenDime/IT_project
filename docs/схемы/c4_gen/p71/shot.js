const { chromium } = require('playwright');
(async () => {
  const [,, inp, out, w, h] = process.argv;
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 2 });
  await p.goto('file://' + inp);
  await p.screenshot({ path: out, fullPage: false });
  await b.close();
})();
