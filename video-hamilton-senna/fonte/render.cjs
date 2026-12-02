// node render.cjs stills t1,t2,... | node render.cjs full <from> <to> <outdir>   (540x960 @2x = 1080x1920, 30 fps)
const { chromium } = require('playwright'); const path = require('path'), fs = require('fs');
(async () => {
  const [mode, a, b, c] = process.argv.slice(2);
  const br = await chromium.launch();
  const pg = await br.newPage({ viewport: { width: 540, height: 960 }, deviceScaleFactor: mode === 'stills' ? 1 : 2 });
  pg.on('pageerror', e => console.log('PAGEERR', e.message));
  await pg.goto('file://' + path.join(__dirname, 'out.html')); await pg.evaluate(() => document.fonts.load('900 20px Mont').then(()=>document.fonts.load('20px Anton')).then(()=>document.fonts.ready));
  const total = await pg.evaluate(() => window.TOTAL);
  if (mode === 'stills') { fs.mkdirSync(path.join(__dirname, 'stills'), { recursive: true });
    for (const t of a.split(',')) { await pg.evaluate(ms => window.seek(ms), +t * 1000); await pg.screenshot({ path: path.join(__dirname, 'stills', `s${t}.jpg`), type: 'jpeg', quality: 80 }); }
  } else { const fps = 30, from = +a, to = Math.min(+b, Math.ceil(total * fps)); fs.mkdirSync(c, { recursive: true });
    for (let f = from; f < to; f++) { await pg.evaluate(ms => window.seek(ms), f * 1000 / fps); await pg.screenshot({ path: path.join(c, `f${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 93 }); }
    console.log('done', from, to); }
  await br.close();
})();
