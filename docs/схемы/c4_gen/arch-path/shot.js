// Render an HTML diagram to PNG (and optionally PDF) and run layout checks.
// usage: node shot.js <in.html> <out.png> <width> <height> [--check] [--pdf out.pdf] [--scale 2] [--clip x,y,w,h]
const { chromium } = require('playwright');

(async () => {
  const a = process.argv.slice(2);
  const [inp, out, w, h] = a;
  const opt = (k) => { const i = a.indexOf(k); return i >= 0 ? a[i + 1] : null; };
  const scale = +(opt('--scale') || 2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: scale });
  await p.goto('file://' + inp);
  await p.evaluate(() => document.fonts.ready);

  if (a.includes('--check')) {
    const res = await p.evaluate(() => {
      const out = { overflow: [], overlaps: [], fonts: [] };
      const rect = (el) => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; };
      const name = (el) => el.dataset.id || el.dataset.fit || (el.innerText || '').replace(/\s+/g, ' ').slice(0, 40);
      // 1. text must stay inside its box
      document.querySelectorAll('[data-fit]').forEach((el) => {
        const r = el.getBoundingClientRect();
        const rg = document.createRange();
        rg.selectNodeContents(el);
        const c = rg.getBoundingClientRect();
        const m = 1.5;
        if (c.left < r.left - m || c.right > r.right + m || c.top < r.top - m || c.bottom > r.bottom + m) {
          out.overflow.push({ id: el.dataset.fit, box: [Math.round(r.width), Math.round(r.height)],
            content: [Math.round(c.width), Math.round(c.height)], text: (el.innerText || '').replace(/\s+/g, ' ').slice(0, 50) });
        }
      });
      // 2. labels and loose badges must not overlap each other or blocks
      const hit = (p, q, m = 0) => p.x < q.x + q.w - m && q.x < p.x + p.w - m && p.y < q.y + q.h - m && q.y < p.y + p.h - m;
      const labels = [...document.querySelectorAll('.lb, .bdrow, .note, .zt')].map((el) => ({ n: 'label:' + name(el), ...rect(el) }));
      const blocks = [...document.querySelectorAll('.ct, .person .pbody, .person .phead, .chip, .blk')].map((el) => ({ n: 'block:' + name(el), ...rect(el) }));
      for (let i = 0; i < labels.length; i++) {
        for (let j = i + 1; j < labels.length; j++) if (hit(labels[i], labels[j], 1)) out.overlaps.push(labels[i].n + ' × ' + labels[j].n);
        for (const k of blocks) if (hit(labels[i], k, 1)) out.overlaps.push(labels[i].n + ' × ' + k.n);
      }
      // 3. page bounds
      const W = document.body.clientWidth, H = document.body.clientHeight;
      document.querySelectorAll('.lb, .ct, .person, .chip, .zone, .note, .title, .subtitle, .stamp').forEach((el) => {
        const r = el.getBoundingClientRect();
        if (r.left < 0 || r.top < 0 || r.right > W || r.bottom > H) out.overlaps.push('out of page: ' + name(el));
      });
      out.fonts = [...new Set([...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))];
      return out;
    });
    console.log(JSON.stringify(res, null, 1));
  }

  const clip = opt('--clip');
  if (clip) {
    const [x, y, cw, ch] = clip.split(',').map(Number);
    await p.screenshot({ path: out, clip: { x, y, width: cw, height: ch } });
  } else {
    await p.screenshot({ path: out, fullPage: false });
  }
  const pdf = opt('--pdf');
  if (pdf) {
    await p.pdf({ path: pdf, width: w + 'px', height: h + 'px', printBackground: true, pageRanges: '1' });
  }
  await b.close();
})();
