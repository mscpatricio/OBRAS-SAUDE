// Celular como leitor do balcão: o celular lê o código com a câmera e o produto
// entra na venda aberta no computador/tablet do balcão. A ligação usa um canal
// privado do Supabase Realtime ("leitor:<código do balcão>"), liberado só para a equipe.
import { html, raw, $, icon, sheet, toast, store } from '../lib.js';
import { openScanner } from '../scanner.js';
import { qrcode } from '../../vendor/qrcode.js';
import { db, state, dataChanged, onDataChange } from './core.js';

const KEY = 'florzinha-balcao';          // { code, on } deste aparelho como balcão
const LAST = 'florzinha-leitor-ultimo';  // último balcão usado por este celular
const ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const newCode = () => Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => ALPHA[b % 32]).join('');
export const fmtCode = (c) => `${c.slice(0, 4)}-${c.slice(4)}`;
const clean = (s) => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
const topic = (c) => `leitor:${c}`;
const channel = (c) => db.channel(topic(c), { config: { private: true, broadcast: { self: false, ack: false } } });
const pairUrl = (c) => new URL(`./#leitor=${c}`, location.href.split('#')[0]).href;
const isPhone = () => matchMedia('(pointer: coarse) and (max-width: 899px)').matches;

/** Extrai o código do balcão de um QR lido (endereço com #leitor=…) ou de um código digitado. */
export function parsePairing(text) {
  const m = String(text || '').match(/#leitor=([A-Za-z0-9-]+)/);
  const c = clean(m ? m[1] : text);
  return c.length === 8 && [...c].every((ch) => ALPHA.includes(ch)) ? c : null;
}

function qrSvg(text) {
  const qr = qrcode(0, 'M'); qr.addData(text); qr.make();
  const n = qr.getModuleCount(); const m = 4; let d = '';
  for (let y = 0; y < n; y += 1) for (let x = 0; x < n; x += 1) if (qr.isDark(y, x)) d += `M${x + m} ${y + m}h1v1h-1z`;
  return `<svg class="qr" viewBox="0 0 ${n + 2 * m} ${n + 2 * m}" shape-rendering="crispEdges" role="img" aria-label="QR code para parear o celular"><rect width="100%" height="100%" fill="#fff"/><path d="${d}" fill="#2B1624"/></svg>`;
}

// ---------------------------------------------------------------------
// Balcão (computador/tablet): recebe os códigos e responde ao celular
// ---------------------------------------------------------------------
let counter = null;
const changed = () => dataChanged('leitor');
const conf = () => store.get(KEY, {});
export const counterOn = () => Boolean(conf().on && conf().code);

/** Liga o balcão (se estiver ativado neste aparelho). handler(code, phone) → { ok, text, ... } */
export function startCounter(handler) {
  if (counter) { if (handler) counter.handler = handler; return; }
  const c = conf(); if (!c.on || !c.code) return;
  const ch = channel(c.code);
  counter = { code: c.code, ch, phones: new Map(), handler, status: 'conectando' };
  const touch = (pl) => {
    const known = counter.phones.has(pl.from);
    counter.phones.set(pl.from, { name: pl.name || 'Equipe', at: Date.now() });
    if (!known) { toast(`Celular de ${pl.name || 'alguém da equipe'} conectado`); changed(); }
  };
  ch.on('broadcast', { event: 'hello' }, ({ payload }) => {
    touch(payload);
    ch.send({ type: 'broadcast', event: 'welcome', payload: { to: payload.from, store: state.settings?.name || 'Balcão' } });
  });
  ch.on('broadcast', { event: 'ping' }, ({ payload }) => touch(payload));
  ch.on('broadcast', { event: 'bye' }, ({ payload }) => { if (counter.phones.delete(payload.from)) changed(); });
  ch.on('broadcast', { event: 'scan' }, async ({ payload }) => {
    touch(payload);
    let r;
    try { r = (await counter.handler?.(String(payload.code || '').slice(0, 64), counter.phones.get(payload.from))) || { ok: false, text: 'A tela de venda não está pronta' }; } catch (e) { r = { ok: false, text: e.message }; }
    ch.send({ type: 'broadcast', event: 'result', payload: { ...r, to: payload.from, id: payload.id } });
  });
  ch.subscribe((st, err) => {
    counter && (counter.status = { SUBSCRIBED: 'pronto', CHANNEL_ERROR: 'erro', TIMED_OUT: 'erro', CLOSED: 'desligado' }[st] || st);
    if (err) console.warn('leitor (balcão):', err.message || err);
    changed();
  });
  counter.timer = setInterval(() => {
    let gone = false;
    for (const [id, ph] of counter.phones) if (Date.now() - ph.at > 45000) { counter.phones.delete(id); gone = true; }
    if (gone) changed();
  }, 10000);
}

export function stopCounter() {
  if (!counter) return;
  clearInterval(counter.timer); db.removeChannel(counter.ch); counter = null; changed();
}

export function counterInfo() {
  if (!counter) return null;
  return { code: counter.code, status: counter.status, phones: [...counter.phones.values()] };
}

/** Faixa curta para a tela Vender. */
export function remoteStrip() {
  const info = counterInfo(); if (!info) return '';
  const n = info.phones.length;
  const text = info.status === 'erro' ? 'Leitor do celular sem conexão'
    : n ? `${n === 1 ? `Celular de ${info.phones[0].name}` : `${n} celulares`} lendo para este balcão`
      : 'Leitor do celular ligado · aguardando o celular';
  return html`<button class="remote-strip ${n ? 'on' : ''} ${info.status === 'erro' ? 'bad' : ''}" data-action="pair">${raw(icon.phone)}<span>${text}</span><b>${fmtCode(info.code)}</b></button>`;
}

function drawCounterStatus(el) {
  const box = $('[data-pair-status]', el); if (!box) return;
  const info = counterInfo();
  box.innerHTML = !info ? '' : html`<p class="pair-st ${info.phones.length ? 'on' : ''}">${info.status === 'erro' ? 'Sem conexão com o servidor. Confira a internet.'
    : info.phones.length ? `Conectado: ${info.phones.map((p) => p.name).join(', ')}` : info.status === 'pronto' ? 'Aguardando o celular…' : 'Conectando…'}</p>`.s;
}

/** Tela de pareamento: QR do balcão e, para quem está no celular, o atalho para ler. */
export function openPairing({ handler } = {}) {
  const phone = isPhone();
  const counterPart = () => {
    const c = conf();
    return html`<div class="pair">
      <div class="pair-qr">${raw(qrSvg(pairUrl(c.code)))}</div>
      <div class="stack pair-info">
        <ol class="pair-steps">
          <li>No celular, aponte a <b>câmera</b> para este QR e abra o link (ou, no app da Florzinha: <b>Vender › Celular como leitor › Ler QR do balcão</b>).</li>
          <li>Entre com a sua conta da equipe, se pedir.</li>
          <li>Bipe os produtos com o celular: eles entram na venda deste balcão.</li>
        </ol>
        <p class="small muted">Código do balcão <b class="pair-code">${fmtCode(c.code)}</b></p>
        <div data-pair-status></div>
        <div class="row gap wrap"><button class="btn ghost sm" data-pair="new">Trocar código</button><button class="btn ghost sm" data-pair="off">Desligar</button></div>
      </div></div>`;
  };
  const phonePart = html`<div class="pair-phone stack">
      <h3>${phone ? 'Usar este celular como leitor' : 'Este aparelho é o celular?'}</h3>
      <p class="muted small">Leia o QR que aparece no balcão (computador ou tablet, em <b>Vender › Celular como leitor</b>).</p>
      <button class="btn primary block" data-pair="scan">${raw(icon.qr)} Ler QR do balcão</button>
      <button class="btn soft block" data-pair="type">Digitar o código do balcão</button>
      ${store.get(LAST, '') ? html`<button class="link-btn small" data-pair="last">Reconectar ao último balcão (${fmtCode(store.get(LAST, ''))})</button>` : ''}
    </div>`;
  const enableCounter = () => {
    const c = conf(); if (!c.code) c.code = newCode(); c.on = true; store.set(KEY, c);
    startCounter(handler);
  };
  if (!phone) enableCounter();
  const s = sheet({
    title: 'Celular como leitor', full: phone,
    body: phone
      ? html`${phonePart}<details class="pair-more" ${counterOn() ? 'open' : ''}><summary>Usar este aparelho como balcão</summary><div data-counter>${counterOn() ? counterPart() : ''}</div></details>`
      : html`<div data-counter>${counterPart()}</div><hr class="sep">${phonePart}`,
  });
  const drawCounter = () => { const box = $('[data-counter]', s.el); box.innerHTML = counterOn() ? counterPart().s : html`<p class="muted small" style="padding:12px 0">Desligado. <button class="link-btn small" data-pair="on">Ligar de novo</button></p>`.s; drawCounterStatus(s.el); };
  const more = $('details.pair-more', s.el);
  more?.addEventListener('toggle', () => { if (more.open && !counterOn()) { enableCounter(); drawCounter(); } });
  drawCounterStatus(s.el);
  const off = onLeitor(() => { if (!s.el.isConnected) { off(); return; } drawCounterStatus(s.el); });
  s.el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-pair]'); if (!b) return;
    const act = b.dataset.pair;
    if (act === 'new') { stopCounter(); store.set(KEY, { code: newCode(), on: true }); startCounter(handler); drawCounter(); toast('Código trocado: pareie o celular de novo'); }
    if (act === 'off') { stopCounter(); store.set(KEY, { ...conf(), on: false }); drawCounter(); }
    if (act === 'on') { enableCounter(); drawCounter(); }
    if (act === 'scan' || act === 'type' || act === 'last') {
      let code = null;
      if (act === 'last') code = store.get(LAST, '');
      if (act === 'scan') {
        const text = await openScanner({ title: 'QR do balcão', hint: 'Aponte para o QR que aparece no balcão' });
        if (!text) return;
        code = parsePairing(text); if (!code) { toast('Este QR não é de um balcão da Florzinha', 'err'); return; }
      }
      if (act === 'type') {
        const { askText } = await import('./forms.js');
        const t = await askText({ title: 'Código do balcão', label: 'Código (aparece abaixo do QR)', ok: 'Conectar' });
        if (!t) return; code = parsePairing(t); if (!code) { toast('Código inválido: são 8 letras e números', 'err'); return; }
      }
      s.close(); startRemote(code);
    }
  });
  return s.closed;
}

// pequeno ouvinte só para as mudanças do leitor
const onLeitor = (fn) => onDataChange((what) => { if (what === 'leitor') fn(); });

// ---------------------------------------------------------------------
// Celular: leitor contínuo que envia ao balcão
// ---------------------------------------------------------------------
let remoteBusy = false;
export async function startRemote(code) {
  code = parsePairing(code);
  if (!code) { toast('Código do balcão inválido', 'err'); return; }
  if (remoteBusy) return; remoteBusy = true;
  store.set(LAST, code);
  const me = { from: crypto.randomUUID(), name: state.me?.name || 'Equipe' };
  const ch = channel(code); const waiting = new Map();
  let status = 'conectando'; let linked = false; let storeName = ''; let sale = null; let sent = 0; const recent = []; let api = null;
  const send = (event, payload = {}) => ch.send({ type: 'broadcast', event, payload: { ...me, ...payload } });
  ch.on('broadcast', { event: 'welcome' }, ({ payload }) => {
    if (payload.to !== me.from) return;
    if (!linked) { linked = true; storeName = payload.store || ''; }
    api?.refresh();
  });
  ch.on('broadcast', { event: 'result' }, ({ payload }) => { if (payload.to === me.from) waiting.get(payload.id)?.(payload); });
  ch.subscribe((st, err) => {
    status = { SUBSCRIBED: 'pronto', CHANNEL_ERROR: 'erro', TIMED_OUT: 'erro', CLOSED: 'desligado' }[st] || st;
    if (err) console.warn('leitor (celular):', err.message || err);
    if (st === 'SUBSCRIBED') send('hello');
    api?.refresh();
  });
  // repete o "olá" até o balcão responder; depois só um sinal de vida
  let lastBeat = 0;
  const beat = setInterval(() => {
    if (status !== 'pronto' || (linked && Date.now() - lastBeat < 15000)) return;
    lastBeat = Date.now(); send(linked ? 'ping' : 'hello');
  }, 3000);
  const statusText = () => (status === 'erro' ? 'Sem conexão. Confira a internet e se você está na equipe.'
    : status !== 'pronto' ? 'Conectando…'
      : linked ? `Conectado ao balcão${storeName ? ` · ${storeName}` : ''}` : 'Procurando o balcão… deixe a tela Vender aberta lá');
  try {
    await openScanner({
      title: 'Leitor do balcão', continuous: true, hint: 'Aponte para o código do produto',
      footer: () => html`<div class="remote-foot">
          <p class="remote-st ${linked ? 'on' : ''} ${status === 'erro' ? 'bad' : ''}">${raw(icon.phone)} <span>${statusText()}</span> <b>${fmtCode(code)}</b></p>
          ${recent.length ? html`<ul class="remote-list">${recent.slice(0, 3).map((r) => html`<li class="${r.ok ? '' : 'bad'}">${r.text}</li>`)}</ul>` : ''}
          <div class="row gap"><div class="grow">${sale ? html`<small class="muted">Venda no balcão · ${sale.count} ${sale.count === 1 ? 'item' : 'itens'}</small><div class="bar-total">${sale.total}</div>` : html`<small class="muted">${sent ? `${sent} enviados` : 'Os produtos entram na venda do balcão'}</small>`}</div>
          <button class="btn primary" data-remote="done">Encerrar ${raw(icon.check)}</button></div></div>`,
      onOpen: (a) => { api = a; a.refresh(); a.el.addEventListener('click', (e) => { if (e.target.closest('[data-remote=done]')) a.close(); }); },
      onCode: async (scanned) => {
        if (parsePairing(scanned) && /#leitor=/.test(scanned)) return { ok: false, text: 'Este é o QR do balcão: agora leia os produtos' };
        if (status !== 'pronto') return { ok: false, text: 'Sem conexão com o balcão' };
        const id = crypto.randomUUID();
        const r = await new Promise((done) => {
          const t = setTimeout(() => { waiting.delete(id); done({ ok: false, text: 'O balcão não respondeu. A tela Vender está aberta lá?' }); }, 6000);
          waiting.set(id, (res) => { clearTimeout(t); waiting.delete(id); done(res); });
          send('scan', { id, code: scanned });
        });
        if (r.ok) { linked = true; sent += 1; }
        if (r.sale) sale = r.sale;
        recent.unshift({ ok: r.ok, text: r.text }); recent.length = Math.min(recent.length, 3);
        api?.refresh();
        return { ok: r.ok, text: r.text };
      },
    });
  } finally {
    clearInterval(beat);
    try { await send('bye'); } catch { /* sem conexão */ }
    db.removeChannel(ch); remoteBusy = false;
  }
}
