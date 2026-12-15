// Leitor de código de barras pela câmera (iPhone/Android/desktop).
// Usa o BarcodeDetector nativo quando ele lê EAN-13; no Safari do iPhone, que
// não tem o nativo, carrega o ZXing em WebAssembly (pasta vendor/).
import { html, raw, $, icon, beep, toast, keepToasts } from './lib.js';

const VENDOR = new URL('../vendor/', import.meta.url);
const FORMATS = ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'itf', 'qr_code'];

let detectorPromise = null;
function loadScript(src) {
  return new Promise((ok, fail) => {
    const s = document.createElement('script'); s.src = src; s.onload = ok;
    s.onerror = () => fail(new Error('Não foi possível carregar o leitor.')); document.head.append(s);
  });
}
export function getDetector() {
  if (!detectorPromise) {
    detectorPromise = (async () => {
      if ('BarcodeDetector' in window) {
        try {
          const sup = await window.BarcodeDetector.getSupportedFormats();
          const f = FORMATS.filter((x) => sup.includes(x));
          if (f.includes('ean_13')) return new window.BarcodeDetector({ formats: f });
        } catch { /* cai no WebAssembly */ }
      }
      await loadScript(new URL('barcode-detector.js', VENDOR).href);
      const api = window.BarcodeDetectionAPI;
      api.prepareZXingModule({
        overrides: { locateFile: (path, prefix) => (path.endsWith('.wasm') ? new URL('zxing_reader.wasm', VENDOR).href : prefix + path) },
      });
      return new api.BarcodeDetector({ formats: FORMATS });
    })();
    detectorPromise.catch(() => { detectorPromise = null; });
  }
  return detectorPromise;
}

function cameraError(e) {
  if (!navigator.mediaDevices?.getUserMedia) return 'Este navegador não liberou a câmera. Abra o endereço com https:// no Safari.';
  if (e?.name === 'NotAllowedError' || e?.name === 'SecurityError') return 'A câmera está bloqueada. No iPhone: Ajustes › Safari › Câmera › Permitir (ou toque em "aA" na barra de endereço › Ajustes do Site).';
  if (e?.name === 'NotFoundError' || e?.name === 'OverconstrainedError') return 'Nenhuma câmera encontrada neste aparelho.';
  if (e?.name === 'NotReadableError') return 'A câmera está em uso por outro app. Feche-o e tente de novo.';
  return e?.message || 'Não foi possível abrir a câmera.';
}

/**
 * Abre o leitor em tela cheia.
 *  - continuous: continua lendo depois de cada código (venda / entrada em lote)
 *  - onCode(code, api): pode ser async; retorne { ok, text } para mostrar o resultado
 *  - footer(): html`` opcional renderizado no rodapé; api.refresh() redesenha
 *  - onOpen(api): chamado ao abrir (para ligar eventos do rodapé em api.el)
 * Retorna Promise que resolve com o código lido (modo único) ou null ao fechar.
 */
export function openScanner({ title = 'Ler código de barras', continuous = false, onCode, onOpen, footer, hint = 'Aponte a câmera para o código de barras' } = {}) {
  return new Promise((resolve) => {
    const dlg = document.createElement('dialog');
    dlg.className = 'scanner';
    dlg.innerHTML = html`
      <div class="scan-stage">
        <video playsinline muted autoplay></video>
        <div class="scan-frame"><i></i></div>
        <header class="scan-top">
          <button class="icon-btn glass" data-act="close" aria-label="Fechar leitor">${raw(icon.x)}</button>
          <strong>${title}</strong>
          <span class="scan-tools">
            <button class="icon-btn glass" data-act="zoom" hidden aria-label="Zoom">2×</button>
            <button class="icon-btn glass" data-act="torch" hidden aria-label="Lanterna">${raw(icon.flash)}</button>
          </span>
        </header>
        <div class="scan-msg" role="status"><span>${hint}</span></div>
      </div>
      <div class="scan-panel">
        <form class="scan-manual">
          <input name="code" inputmode="numeric" autocomplete="off" placeholder="ou digite o código" aria-label="Digitar código de barras">
          <button class="btn soft" type="submit">OK</button>
        </form>
        <div class="scan-footer"></div>
      </div>`.s;
    document.body.append(dlg);

    const video = $('video', dlg); const msg = $('.scan-msg', dlg); const foot = $('.scan-footer', dlg);
    const canvas = document.createElement('canvas'); const ctx = canvas.getContext('2d', { willReadFrequently: true });
    let stream = null; let track = null; let running = true; let working = false; let handling = false;
    let last = { code: '', at: 0 }; let result = null; let zoomOn = false; let torchOn = false; let timer = null;

    const api = {
      close: (v = null) => { result = v; if (dlg.open) dlg.close(); },
      refresh: () => { foot.innerHTML = footer ? footer().s : ''; },
      say: (text, kind = '') => { msg.className = `scan-msg ${kind}`; msg.firstElementChild.textContent = text; },
      el: dlg,
    };
    api.refresh();
    onOpen?.(api);

    async function handle(code) {
      if (handling) return;
      const now = Date.now();
      // o mesmo código só vale de novo depois de sair da frente da câmera
      if (code === last.code && now - last.at < 1500) { last.at = now; return; }
      last = { code, at: now };
      if (!continuous) { beep(true); api.close(code); if (onCode) onCode(code, api); return; }
      handling = true;
      try {
        const r = (await onCode?.(code, api)) || { ok: true, text: code };
        beep(r.ok !== false);
        api.say(r.text || code, r.ok === false ? 'bad' : 'good');
        dlg.classList.remove('hit'); void dlg.offsetWidth; dlg.classList.add('hit');
        api.refresh();
      } catch (e) { beep(false); api.say(e.message || 'Erro ao processar o código', 'bad'); } finally { handling = false; last.at = Date.now(); }
    }

    async function tick() {
      if (!running) return;
      if (!working && !handling && video.readyState >= 2 && video.videoWidth) {
        working = true;
        try {
          const det = await getDetector();
          const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight));
          const w = Math.round(video.videoWidth * scale); const h = Math.round(video.videoHeight * scale);
          if (canvas.width !== w) { canvas.width = w; canvas.height = h; }
          ctx.drawImage(video, 0, 0, w, h);
          const found = await det.detect(ctx.getImageData(0, 0, w, h));
          const hit = found.find((b) => b.rawValue);
          if (hit && running) await handle(hit.rawValue.trim());
        } catch (e) {
          if (!tick.warned) { tick.warned = true; console.error(e); api.say(e.message || 'Leitor indisponível. Digite o código abaixo.', 'bad'); }
        } finally { working = false; }
      }
      timer = setTimeout(tick, 110);
    }

    async function start() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error('sem câmera');
        stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        });
        if (!running) { stream.getTracks().forEach((t) => t.stop()); return; }
        video.srcObject = stream; await video.play().catch(() => {});
        track = stream.getVideoTracks()[0];
        const caps = track.getCapabilities?.() || {};
        if (caps.zoom && caps.zoom.max >= 2) $('[data-act=zoom]', dlg).hidden = false;
        if (caps.torch) $('[data-act=torch]', dlg).hidden = false;
        getDetector().catch(() => {});
        tick();
      } catch (e) { api.say(cameraError(e), 'bad'); $('.scan-manual input', dlg).focus(); }
    }

    dlg.addEventListener('click', async (e) => {
      const act = e.target.closest('[data-act]')?.dataset.act;
      if (act === 'close') api.close();
      if (act === 'zoom' && track) {
        zoomOn = !zoomOn;
        try { await track.applyConstraints({ advanced: [{ zoom: zoomOn ? 2 : 1 }] }); e.target.closest('button').classList.toggle('on', zoomOn); } catch { toast('Zoom indisponível', 'err'); }
      }
      if (act === 'torch' && track) {
        torchOn = !torchOn;
        try { await track.applyConstraints({ advanced: [{ torch: torchOn }] }); e.target.closest('button').classList.toggle('on', torchOn); } catch { toast('Lanterna indisponível', 'err'); }
      }
    });
    $('.scan-manual', dlg).addEventListener('submit', (e) => {
      e.preventDefault();
      const inp = e.target.elements.code; const code = inp.value.trim();
      if (!code) return;
      inp.value = ''; last = { code: '', at: 0 }; handle(code);
    });
    dlg.addEventListener('close', () => {
      running = false; clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop()); video.srcObject = null;
      keepToasts(dlg); dlg.remove(); resolve(result);
    });
    dlg.showModal();
    start();
  });
}
