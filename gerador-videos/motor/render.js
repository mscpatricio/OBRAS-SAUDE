// node render.js <dados.js> quadros <t1,t2,...> <pasta>        -> JPEGs de conferência
// node render.js <dados.js> video <de> <ate> <saida.mp4>        -> trecho [de,ate) em quadros, direto para o ffmpeg
const { chromium } = require('playwright'); const path = require('path'), fs = require('fs'), { spawn } = require('child_process');
(async () => {
  const [dados, modo, a, b, c] = process.argv.slice(2);
  const D = JSON.parse(fs.readFileSync(dados, 'utf8').replace(/^window\.DADOS=/, '').replace(/;\s*$/, ''));
  const br = await chromium.launch({ args: ['--disable-web-security', '--allow-file-access-from-files'] });
  const pg = await br.newPage({ viewport: { width: D.W, height: D.H }, deviceScaleFactor: modo === 'quadros' ? 1 : D.escala });
  pg.on('pageerror', e => console.log('ERRO_PAGINA', e.message));
  await pg.route('**/dados.js', r => r.fulfill({ path: dados, contentType: 'text/javascript' }));
  await pg.goto('file://' + path.join(__dirname, 'palco', 'palco.html'));
  await pg.evaluate(async lista => { await window.pronto; await Promise.all(lista.map(e => { const i = new Image(); i.src = emojiSrc(e); (window._pre = window._pre || []).push(i); return i.decode().catch(() => console.log('emoji sem arquivo: ' + e)); })); }, D.emojis);
  const ir = ms => pg.evaluate(async ms => { const antes = window.atualCena; window.seek(ms); await Promise.all([...document.images].filter(i => !i.complete).map(i => i.decode().catch(() => { }))); await new Promise(r => requestAnimationFrame(() => r())); }, ms);
  if (modo === 'quadros') {
    fs.mkdirSync(b, { recursive: true });
    for (const t of a.split(',')) { await ir(+t * 1000); await pg.screenshot({ path: path.join(b, `q${String(t).padStart(7, '0')}.jpg`), type: 'jpeg', quality: 82 }); }
  } else {
    const de = +a, ate = +b;
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(D.fps), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', String(D.fps), c], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = de; f < ate; f++) { await ir(f * 1000 / D.fps); const buf = await pg.screenshot({ type: 'jpeg', quality: 93 }); if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); }
    ff.stdin.end(); await new Promise(r => ff.on('close', r)); console.log('ok', de, ate);
  }
  await br.close();
})();
