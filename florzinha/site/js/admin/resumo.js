// Tela "Resumo": faturamento, lucro, formas de pagamento, mais vendidos e histórico.
import { html, raw, $, icon, money, num, fmtWhen, dayKey, store } from '../lib.js';
import { db, q, fetchAll, isOwner, PAYMENTS, paymentName } from './core.js';
import { openCash, showClosed } from './caixa.js';
import { openSale } from './forms.js';

let root = null; let period = store.get('florzinha-periodo', 'hoje'); let sales = null; let cashes = null; let token = 0;

const PERIODS = [['hoje', 'Hoje'], ['ontem', 'Ontem'], ['7d', '7 dias'], ['30d', '30 dias'], ['mes', 'Este mês']];
const startOfDay = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };

function range() {
  const today = startOfDay(new Date());
  switch (period) {
    case 'ontem': return { from: addDays(today, -1), to: today, hourly: true };
    case '7d': return { from: addDays(today, -6), to: addDays(today, 1) };
    case '30d': return { from: addDays(today, -29), to: addDays(today, 1) };
    case 'mes': return { from: new Date(today.getFullYear(), today.getMonth(), 1), to: addDays(today, 1) };
    default: return { from: today, to: addDays(today, 1), hourly: true };
  }
}

/** Teto "redondo" para o eixo (1, 2, 2.5, 5 × 10ⁿ). */
function niceMax(v) {
  if (v <= 0) return 10;
  const pow = 10 ** Math.floor(Math.log10(v));
  for (const m of [1, 2, 2.5, 5, 10]) if (v <= m * pow) return m * pow;
  return 10 * pow;
}
const axisMoney = (v) => (v >= 10000 ? `${num(v / 1000)} mil` : `R$ ${num(v)}`);

function buckets(done, r) {
  const out = [];
  if (r.hourly) {
    const hours = done.map((s) => new Date(s.created_at).getHours());
    const lo = Math.min(8, ...hours); const hi = Math.max(19, ...hours);
    for (let h = lo; h <= hi; h++) out.push({ key: h, label: `${h}h`, tip: `${h}h–${h + 1}h`, total: 0, n: 0 });
    done.forEach((s) => { const b = out[new Date(s.created_at).getHours() - lo]; b.total += Number(s.total); b.n += 1; });
  } else {
    const idx = new Map();
    for (let d = new Date(r.from); d < r.to; d = addDays(d, 1)) {
      const b = { key: dayKey(d), label: d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }), tip: d.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' }), total: 0, n: 0 };
      idx.set(b.key, b); out.push(b);
    }
    done.forEach((s) => { const b = idx.get(dayKey(s.created_at)); if (b) { b.total += Number(s.total); b.n += 1; } });
  }
  return out;
}

function chart(bs) {
  const max = niceMax(Math.max(...bs.map((b) => b.total)));
  const every = Math.ceil(bs.length / 6);
  return html`<div class="chart" role="group" aria-label="Faturamento por ${bs.length && String(bs[0].label).endsWith('h') ? 'hora' : 'dia'}">
    <div class="chart-plot">
      <span class="grid" style="bottom:100%"><i>${axisMoney(max)}</i></span>
      <span class="grid" style="bottom:50%"><i>${axisMoney(max / 2)}</i></span>
      <span class="grid base"></span>
      <div class="cols">${bs.map((b, i) => html`<button class="col" data-tip="${b.tip} · ${money(b.total)} · ${b.n} ${b.n === 1 ? 'venda' : 'vendas'}" style="--i:${i}" aria-label="${b.tip}: ${money(b.total)}, ${b.n} ${b.n === 1 ? 'venda' : 'vendas'}">
        <span class="bar" style="height:${b.total > 0 ? Math.max(1.5, (b.total / max) * 100) : 0}%"></span></button>`)}</div>
      <div class="tip" hidden></div>
    </div>
    <div class="xlabels">${bs.map((b, i) => html`<span>${i % every === 0 ? b.label : ''}</span>`)}</div>
  </div>`;
}

function hbar(label, value, max, sub) {
  return html`<div class="hrow"><div class="row between"><span class="clip">${label}</span><b class="nowrap">${value}</b></div>
    <div class="htrack"><span style="width:${max > 0 ? Math.max(1.5, (sub / max) * 100) : 0}%"></span></div></div>`;
}

function draw() {
  if (!root?.isConnected) return;
  const box = $('[data-body]', root);
  if (sales === null) { box.innerHTML = '<div class="spinner"></div>'; return; }
  const r = range();
  const done = sales.filter((s) => s.status === 'concluida');
  const revenue = done.reduce((a, s) => a + Number(s.total), 0);
  const cost = done.reduce((a, s) => a + Number(s.cost_total), 0);
  const items = done.reduce((a, s) => a + s.sale_items.reduce((x, i) => x + i.qty, 0), 0);
  const discount = done.reduce((a, s) => a + Number(s.discount), 0);

  const byPay = PAYMENTS.map(([k]) => ({ k, total: done.filter((s) => s.payment_method === k).reduce((a, s) => a + Number(s.total), 0) })).filter((p) => p.total > 0).sort((a, b) => b.total - a.total);
  const prodMap = new Map();
  done.forEach((s) => s.sale_items.forEach((i) => {
    const key = i.product_id || i.product_name; const cur = prodMap.get(key) || { name: i.product_name, qty: 0, total: 0 };
    cur.qty += i.qty; cur.total += Number(i.total); prodMap.set(key, cur);
  }));
  const top = [...prodMap.values()].sort((a, b) => b.qty - a.qty || b.total - a.total).slice(0, 8);

  box.innerHTML = html`
    <div class="kpis">
      <div class="kpi hero"><small>Faturamento</small><b>${money(revenue)}</b><span class="muted">${done.length} ${done.length === 1 ? 'venda' : 'vendas'} · ${items} ${items === 1 ? 'item' : 'itens'}</span></div>
      <div class="kpi"><small>Ticket médio</small><b>${money(done.length ? revenue / done.length : 0)}</b><span class="muted">${discount > 0 ? `descontos ${money(discount)}` : 'por venda'}</span></div>
      ${isOwner() ? html`<div class="kpi"><small>Lucro bruto</small><b>${money(revenue - cost)}</b><span class="muted">${revenue > 0 ? `${Math.round(((revenue - cost) / revenue) * 100)}% de margem` : ' '}</span></div>` : ''}
    </div>
    ${done.length ? html`
      <section class="card pad"><h3 class="card-title">Faturamento por ${r.hourly ? 'hora' : 'dia'}</h3>${chart(buckets(done, r))}</section>
      <section class="card pad"><h3 class="card-title">Formas de pagamento</h3><div class="hbars">${byPay.map((p) => hbar(paymentName(p.k), money(p.total), byPay[0].total, p.total))}</div></section>
      <section class="card pad"><h3 class="card-title">Mais vendidos</h3><div class="hbars">${top.map((t) => hbar(t.name, `${t.qty} un.`, top[0].qty, t.qty))}</div></section>` : ''}
    ${cashes && cashes.length ? html`<div class="sec-head"><h3>Caixas</h3></div>
      <div class="card slist">${cashes.map((c) => {
        const diff = c.status === 'fechado' ? Number(c.counted_amount) - Number(c.expected_amount) : null;
        return html`<button class="srow" data-cash-id="${c.id}" data-cash-open="${c.status === 'aberto'}">
          <span class="grow"><strong>Caixa nº ${c.number}</strong>
            <small class="muted clip">${fmtWhen(c.opened_at)}${c.closed_at ? ` → ${fmtWhen(c.closed_at)}` : ''}${c.opened_by_name ? ` · ${c.opened_by_name}` : ''}</small></span>
          <span class="right">${c.status === 'aberto' ? html`<span class="badge ok">Aberto</span>`
            : diff === 0 ? html`<span class="badge grey">Conferido</span>` : html`<span class="badge bad">${diff > 0 ? 'Sobra' : 'Falta'} ${money(Math.abs(diff))}</span>`}</span>
          ${raw(icon.right)}</button>`;
      })}</div>` : ''}
    <div class="sec-head"><h3>Vendas do período</h3></div>
    ${sales.length ? html`<div class="card slist">${sales.map((s) => html`
      <button class="srow ${s.status === 'cancelada' ? 'off' : ''}" data-sale="${s.id}">
        <span class="grow"><strong>Venda nº ${s.number}${s.customer_name ? html` <em>· ${s.customer_name}</em>` : ''}</strong>
          <small class="muted clip">${fmtWhen(s.created_at)} · ${paymentName(s.payment_method)} · ${s.sale_items.reduce((a, i) => a + i.qty, 0)} itens</small></span>
        <span class="right">${s.status === 'cancelada' ? html`<span class="badge bad">Cancelada</span>` : html`<b>${money(s.total)}</b>`}</span>
        ${raw(icon.right)}
      </button>`)}</div>` : html`<div class="empty"><span class="bloom">${raw(icon.chart)}</span><h3>Nenhuma venda neste período</h3><p>As vendas feitas na aba Vender aparecem aqui na hora.</p></div>`}`.s;
}

async function load() {
  const my = ++token; sales = null; draw();
  const r = range();
  try {
    const rows = await fetchAll(() => db.from('sales').select('*, sale_items(product_id, product_name, qty, total)')
      .gte('created_at', r.from.toISOString()).lt('created_at', r.to.toISOString()).order('created_at', { ascending: false }));
    const cs = await q(db.from('cash_sessions').select('*').lt('opened_at', r.to.toISOString())
      .or(`closed_at.gte."${r.from.toISOString()}",status.eq.aberto`).order('opened_at', { ascending: false }).limit(30)).catch(() => []);
    if (my !== token) return;
    sales = rows; cashes = cs;
  } catch (e) { console.error(e); if (my !== token) return; sales = []; }
  draw();
}

export function mount(el) {
  root = el;
  el.innerHTML = html`<div class="chips" data-periods>${PERIODS.map(([k, n]) => html`<button class="chip" data-period="${k}" aria-pressed="${k === period}">${n}</button>`)}</div><div data-body class="stack"></div>`.s;
  const showTip = (col) => {
    const tip = $('.tip', el); if (!tip) return;
    if (!col) { tip.hidden = true; el.querySelectorAll('.col.on').forEach((c) => c.classList.remove('on')); return; }
    el.querySelectorAll('.col.on').forEach((c) => c.classList.remove('on')); col.classList.add('on');
    tip.textContent = col.dataset.tip; tip.hidden = false;
    const plot = col.closest('.chart-plot').getBoundingClientRect(); const c = col.getBoundingClientRect();
    const half = tip.offsetWidth / 2; const x = Math.min(plot.width - half, Math.max(half, c.left - plot.left + c.width / 2));
    tip.style.left = `${x}px`;
  };
  el.addEventListener('pointerover', (e) => { const c = e.target.closest('.col'); if (c) showTip(c); });
  el.addEventListener('focusin', (e) => { const c = e.target.closest('.col'); if (c) showTip(c); });
  el.addEventListener('pointerleave', () => showTip(null), true);
  el.addEventListener('click', async (e) => {
    const p = e.target.closest('[data-period]');
    if (p) { period = p.dataset.period; store.set('florzinha-periodo', period); el.querySelectorAll('[data-period]').forEach((b) => b.setAttribute('aria-pressed', b === p)); load(); return; }
    const c = e.target.closest('.col'); if (c) { showTip(c); return; }
    const s = e.target.closest('[data-sale]'); if (s) { await openSale(s.dataset.sale); load(); return; }
    const cx = e.target.closest('[data-cash-id]');
    if (cx) { if (cx.dataset.cashOpen === 'true') await openCash(); else await showClosed(cx.dataset.cashId); load(); return; }
    showTip(null);
  });
  load();
}
export const refresh = () => load();
