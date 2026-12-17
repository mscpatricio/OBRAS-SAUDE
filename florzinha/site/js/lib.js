// Utilitários compartilhados pela vitrine e pela gestão.

// ---------- HTML seguro ----------
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
export const raw = (s) => new Safe(String(s ?? ''));
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const part = (v) => {
  if (v === null || v === undefined || v === false) return '';
  if (v instanceof Safe) return v.s;
  if (Array.isArray(v)) return v.map(part).join('');
  return esc(v);
};
/** Template com escape automático: html`<b>${texto}</b>` */
export const html = (strings, ...vals) => new Safe(strings.reduce((acc, s, i) => acc + s + (i < vals.length ? part(vals[i]) : ''), ''));

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

// ---------- Números, dinheiro e datas ----------
const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
export const money = (n) => brl.format(Number(n) || 0);
export const num = (n) => new Intl.NumberFormat('pt-BR').format(Number(n) || 0);
/** "12,50" | "1.234,5" | "12.5" -> 12.5 (ou null se vazio/inválido) */
export function parseMoney(v) {
  let s = String(v ?? '').trim().replace(/[R$\s]/g, '');
  if (!s) return null;
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
  const n = Number(s);
  return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null;
}
export const moneyInput = (n) => (n === null || n === undefined || n === '' ? '' : Number(n).toFixed(2).replace('.', ','));
export const parseQty = (v) => { const n = parseInt(String(v ?? '').replace(/\D/g, ''), 10); return Number.isFinite(n) ? n : null; };

const dOpt = { day: '2-digit', month: '2-digit' };
export const fmtDate = (d) => new Date(d).toLocaleDateString('pt-BR', { ...dOpt, year: 'numeric' });
export const fmtTime = (d) => new Date(d).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
export function fmtWhen(d) {
  const dt = new Date(d); const today = new Date();
  const same = (a, b) => a.toDateString() === b.toDateString();
  const y = new Date(); y.setDate(y.getDate() - 1);
  if (same(dt, today)) return `Hoje, ${fmtTime(dt)}`;
  if (same(dt, y)) return `Ontem, ${fmtTime(dt)}`;
  return `${dt.toLocaleDateString('pt-BR', dOpt)} · ${fmtTime(dt)}`;
}
export const dayKey = (d) => { const x = new Date(d); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`; };

export const norm = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
export const debounce = (fn, ms = 200) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
export const digits = (s) => String(s ?? '').replace(/\D/g, '');

/** Preço que vale hoje (promoção só conta se for menor que o preço cheio). */
export const priceOf = (p) => (p.promo_price !== null && p.promo_price !== undefined && Number(p.promo_price) > 0 && Number(p.promo_price) < Number(p.sale_price) ? Number(p.promo_price) : Number(p.sale_price));
export const hasPromo = (p) => priceOf(p) < Number(p.sale_price);

/** Link do WhatsApp; aceita número com ou sem DDI (assume Brasil). */
export function waLink(phone, text) {
  let d = digits(phone);
  if (d && d.length <= 11) d = '55' + d;
  return `https://wa.me/${d}${text ? `?text=${encodeURIComponent(text)}` : ''}`;
}

// ---------- Imagem de produto ----------
const TINTS = [['#FFE1EA', '#E8437F'], ['#FFE9DF', '#E9683F'], ['#F3E4F7', '#9B3FB5'], ['#FFF0CC', '#C98A00'], ['#E2F4EC', '#1F9D6B'], ['#E3EEFB', '#3A78C9']];
export function thumb(p, cls = 'thumb') {
  if (p.image_url) return html`<img class="${cls}" src="${p.image_url}" alt="" loading="lazy" decoding="async">`;
  const name = p.name || p.product_name || '?';
  let h = 0; for (const ch of name) h = (h * 31 + ch.codePointAt(0)) % 997;
  const [bg, fg] = TINTS[h % TINTS.length];
  return html`<span class="${cls} ph" style="background:${bg};color:${fg}" aria-hidden="true">${raw(FLOWER)}</span>`;
}
export const FLOWER = '<svg viewBox="-50 -50 100 100" width="100%" height="100%"><g fill="currentColor" fill-opacity=".88">'
  + Array.from({ length: 12 }, (_, i) => `<path transform="rotate(${i * 30})" d="M0-10C-6.5-11-10.5-28-10-36C-9.5-43.5-4.5-47 0-47C4.5-47 9.5-43.5 10-36C10.5-28 6.5-11 0-10Z"/>`).join('')
  + '</g><circle r="13.5" fill="#fff"/></svg>';

// ---------- Ícones (traço) ----------
const I = (d, extra = '') => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${d}</svg>`;
export const icon = {
  phone: I('<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>'),
  qr: I('<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4z"/><path d="M14 14h2v2h-2zM18 14h2M14 18v2M17 17h3v3"/>'),
  scan: I('<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"/><path d="M8 8v8M12 8v8M16 8v8"/>'),
  bag: I('<path d="M6 8h12l1 12H5L6 8Z"/><path d="M9 8V7a3 3 0 0 1 6 0v1"/>'),
  box: I('<path d="m3 8 9-5 9 5v8l-9 5-9-5V8Z"/><path d="m3 8 9 5 9-5M12 13v8"/>'),
  tag: I('<path d="M3 12V4h8l10 10-8 8L3 12Z"/><circle cx="7.5" cy="8.5" r="1.2" fill="currentColor"/>'),
  chart: I('<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>'),
  more: I('<circle cx="5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="19" cy="12" r="1.3" fill="currentColor"/>'),
  plus: I('<path d="M12 5v14M5 12h14"/>'),
  minus: I('<path d="M5 12h14"/>'),
  x: I('<path d="M6 6l12 12M18 6 6 18"/>'),
  search: I('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
  trash: I('<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>'),
  check: I('<path d="m5 12 5 5 9-10"/>'),
  camera: I('<path d="M4 8h3l2-3h6l2 3h3v11H4V8Z"/><circle cx="12" cy="13" r="3.5"/>'),
  right: I('<path d="m9 5 7 7-7 7"/>'),
  left: I('<path d="m15 5-7 7 7 7"/>'),
  up: I('<path d="M12 19V5M5 12l7-7 7 7"/>'),
  down: I('<path d="M12 5v14M5 12l7 7 7-7"/>'),
  sliders: I('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>'),
  alert: I('<path d="M12 4 2.5 20h19L12 4Z"/><path d="M12 10v4M12 17.2v.3"/>'),
  whats: I('<path d="M4 20l1.3-4.2A8 8 0 1 1 8.4 19L4 20Z"/><path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1-1.6-2-1-.8.8c-.9-.4-1.6-1.1-2-2l.8-.8-1-2L9 9.5Z" fill="currentColor" stroke="none"/>'),
  insta: I('<rect x="4" y="4" width="16" height="16" rx="5"/><circle cx="12" cy="12" r="3.6"/><circle cx="16.8" cy="7.2" r=".9" fill="currentColor"/>'),
  pin: I('<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.800 12 21 12 21Z"/><circle cx="12" cy="9.500" r="2.5"/>'),
  clock: I('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.500V12l3 2"/>'),
  user: I('<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4.200-6 8-6s7 2 8 6"/>'),
  store: I('<path d="M4 10v10h16V10M3 10l2-6h14l2 6a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0Z"/>'),
  download: I('<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>'),
  flash: I('<path d="M13 3 5 14h6l-1 7 8-11h-6l1-7Z"/>'),
  edit: I('<path d="M4 20h4L20 8l-4-4L4 16v4Z"/>'),
  star: I('<path d="m12 3.500 2.600 5.400 5.900.800-4.300 4.100 1 5.800L12 16.900l-5.200 2.700 1-5.800L3.500 9.700l5.900-.8L12 3.500Z"/>'),
  share: I('<path d="M12 15V4M8 8l4-4 4 4M5 13v6h14v-6"/>'),
  refresh: I('<path d="M20 11a8 8 0 0 0-14.500-4M4 5v4h4M4 13a8 8 0 0 0 14.500 4M20 19v-4h-4"/>'),
  print: I('<path d="M7 8V3h10v5M7 17H4v-7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v7h-3"/><path d="M7 14h10v7H7z"/>'),
  wifi: I('<path d="M2 9a15 15 0 0 1 20 0M5.500 12.500a10 10 0 0 1 13 0M9 16a5 5 0 0 1 6 0"/><circle cx="12" cy="19.500" r="1" fill="currentColor"/>'),
  book: I('<path d="M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2V5Z"/><path d="M4 20a2 2 0 0 0 2 2h13v-4"/>'),
  spark: I('<path d="M11 3.500 12.900 9.100 18.500 11l-5.600 1.900L11 18.500 9.100 12.900 3.500 11l5.600-1.900L11 3.500Z"/><path d="M18.500 15.500l.800 2.200 2.200.800-2.200.800-.800 2.200-.800-2.200-2.200-.800 2.200-.800.800-2.200Z"/>'),
  bell: I('<path d="M6 16.500V11a6 6 0 1 1 12 0v5.500l1.500 1.500h-15L6 16.500Z"/><path d="M10 20.500a2.100 2.100 0 0 0 4 0"/>'),
  logout: I('<path d="M10 4H5v16h5M15 8l4 4-4 4M19 12H9"/>'),
};

// ---------- Avisos ----------
let toastBox;
export function toast(msg, type = 'ok', ms = 2600) {
  if (!toastBox) { toastBox = document.createElement('div'); toastBox.className = 'toasts'; toastBox.setAttribute('aria-live', 'polite'); document.body.append(toastBox); }
  const openDialogs = $$('dialog[open]');
  (openDialogs.length ? openDialogs[openDialogs.length - 1] : document.body).append(toastBox);
  while (toastBox.children.length >= 2) toastBox.firstElementChild.remove();
  const el = document.createElement('div'); el.className = `toast ${type}`; el.textContent = msg; toastBox.append(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 250); }, ms);
}

/** Antes de um diálogo sumir, leva os avisos para o que continua visível. */
export function keepToasts(dlg) {
  if (!toastBox || !dlg.contains(toastBox)) return;
  const rest = $$('dialog[open]').filter((d) => d !== dlg);
  (rest.length ? rest[rest.length - 1] : document.body).append(toastBox);
}

// ---------- Folhas (painéis que sobem da base) ----------
/**
 * Abre um painel modal. `body` é html``; retorna { el, close, closed }.
 * `closed` resolve com o valor passado em close(valor).
 */
export function sheet({ title = '', body = '', full = false, cls = '', onClose } = {}) {
  const dlg = document.createElement('dialog');
  dlg.className = `sheet ${full ? 'full' : ''} ${cls}`;
  dlg.innerHTML = html`<div class="sheet-card" role="document">
    <header class="sheet-head"><h2>${title}</h2><button class="icon-btn" data-close aria-label="Fechar">${raw(icon.x)}</button></header>
    <div class="sheet-body">${body}</div></div>`.s;
  document.body.append(dlg);
  let done; const closed = new Promise((r) => { done = r; });
  let result;
  const close = (v) => { result = v; if (dlg.open) dlg.close(); };
  dlg.addEventListener('close', () => { try { onClose?.(result); } finally { keepToasts(dlg); dlg.remove(); done(result); } });
  dlg.addEventListener('click', (e) => { if (e.target === dlg || e.target.closest('[data-close]')) close(); });
  dlg.showModal();
  return { el: dlg, body: $('.sheet-body', dlg), close, closed, setTitle: (t) => { $('.sheet-head h2', dlg).textContent = t; } };
}

export function confirmBox(message, { ok = 'Confirmar', cancel = 'Cancelar', danger = false, title = '' } = {}) {
  const s = sheet({
    title: title || 'Confirmar',
    cls: 'confirm',
    body: html`<p class="confirm-msg">${message}</p>
      <div class="row gap"><button class="btn ghost grow" data-close>${cancel}</button>
      <button class="btn ${danger ? 'danger' : 'primary'} grow" data-ok>${ok}</button></div>`,
  });
  $('[data-ok]', s.el).addEventListener('click', () => s.close(true));
  return s.closed.then((v) => v === true);
}

/** Trava o botão e mostra "aguarde" enquanto a promessa roda; avisa erros. */
export async function busy(btn, fn) {
  if (btn?.disabled) return undefined;
  const label = btn?.innerHTML;
  if (btn) { btn.disabled = true; btn.classList.add('loading'); }
  try { return await fn(); } catch (e) { console.error(e); toast(errMsg(e), 'err', 4500); return undefined; } finally {
    if (btn) { btn.disabled = false; btn.classList.remove('loading'); btn.innerHTML = label; }
  }
}

export function errMsg(e) {
  const m = e?.message || String(e);
  if (/Failed to fetch|NetworkError|Load failed/i.test(m)) return 'Sem conexão. Confira a internet e tente de novo.';
  if (/duplicate key.*barcode/i.test(m)) return 'Já existe um produto com este código de barras.';
  if (/duplicate key.*categories/i.test(m)) return 'Já existe uma categoria com este nome.';
  if (/duplicate key.*staff_invites/i.test(m)) return 'Este e-mail já foi convidado.';
  if (/Invalid login credentials/i.test(m)) return 'E-mail ou senha incorretos.';
  if (/Email not confirmed/i.test(m)) return 'Confirme seu e-mail pelo link que enviamos e tente de novo.';
  if (/already registered/i.test(m)) return 'Este e-mail já tem conta. Use "Entrar".';
  if (/Password should be/i.test(m)) return 'A senha precisa ter pelo menos 6 caracteres.';
  if (/rate limit/i.test(m)) return 'Muitas tentativas. Aguarde alguns minutos.';
  if (/row-level security|permission denied/i.test(m)) return 'Você não tem permissão para isso.';
  return m;
}

// ---------- Leitor USB/Bluetooth (funciona como teclado) ----------
/**
 * Escuta códigos digitados muito rápido e terminados em Enter, fora de campos de texto.
 * Retorna uma função que desliga a escuta.
 */
export function listenWedge(onCode, { minLength = 4, maxGap = 60 } = {}) {
  let buf = ''; let last = 0;
  const onKey = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) { buf = ''; return; }
    if (document.querySelector('dialog[open]')) { buf = ''; return; }
    const now = performance.now();
    if (now - last > maxGap) buf = '';
    last = now;
    if (e.key === 'Enter') {
      if (buf.length >= minLength) { e.preventDefault(); const code = buf; buf = ''; onCode(code); }
      buf = ''; return;
    }
    if (e.key.length === 1) buf += e.key;
  };
  document.addEventListener('keydown', onKey, true);
  return () => document.removeEventListener('keydown', onKey, true);
}

// ---------- Som do leitor ----------
let actx;
export function beep(ok = true) {
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    if (actx.state === 'suspended') actx.resume();
    const o = actx.createOscillator(); const g = actx.createGain();
    o.type = ok ? 'sine' : 'square'; o.frequency.value = ok ? 1250 : 240;
    g.gain.setValueAtTime(0.0001, actx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.25, actx.currentTime + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, actx.currentTime + (ok ? 0.12 : 0.28));
    o.connect(g).connect(actx.destination); o.start(); o.stop(actx.currentTime + 0.3);
    if (navigator.vibrate) navigator.vibrate(ok ? 40 : [60, 40, 60]);
  } catch { /* sem áudio, sem problema */ }
}

// ---------- Exportação ----------
export function downloadCSV(filename, header, rows) {
  const cell = (v) => { const s = String(v ?? ''); return /[";\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = '﻿' + [header, ...rows].map((r) => r.map(cell).join(';')).join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  a.download = filename; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}

export const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* cheio ou bloqueado */ } },
};
