// Caixa da loja física: abertura com fundo de troco, sangria, suprimento e fechamento.
import { html, raw, $, icon, sheet, toast, busy, confirmBox, money, parseMoney, fmtTime, fmtWhen } from '../lib.js';
import { db, q, state, loadCash, paymentName, dataChanged } from './core.js';
import { printCashReport } from './print.js';

export const summary = (id = null) => q(db.rpc('cash_summary', { p_session: id }));

/** Faixa de status mostrada no topo da tela de venda. */
export function cashStrip() {
  const c = state.cash;
  return c
    ? html`<button class="cash-strip open" data-action="cash"><span class="dot"></span><span class="grow">Caixa aberto · desde ${fmtTime(c.opened_at)}${c.opened_by_name ? ` · ${c.opened_by_name}` : ''}</span><b>Ver caixa</b>${raw(icon.right)}</button>`
    : html`<button class="cash-strip closed" data-action="cash"><span class="dot"></span><span class="grow">Caixa fechado</span><b>Abrir caixa</b>${raw(icon.right)}</button>`;
}

function moneyForm({ label, ok, note = 'Observação (opcional)', value = '', hint = '' }) {
  return html`<form class="stack" novalidate>
    <label class="field"><span>${label}</span><input name="amount" inputmode="decimal" value="${value}" placeholder="0,00" autocomplete="off" required>${hint ? html`<span class="hint" data-hint>${hint}</span>` : html`<span class="hint" data-hint></span>`}</label>
    <label class="field"><span>${note}</span><input name="note" maxlength="200" autocomplete="off"></label>
    <button class="btn primary lg block" type="submit">${ok}</button></form>`;
}

async function openRegister() {
  const s = sheet({ title: 'Abrir caixa', body: moneyForm({ label: 'Fundo de troco (dinheiro na gaveta agora)', ok: 'Abrir caixa', hint: 'Conte as notas e moedas que ficam para troco.' }) });
  const form = $('form', s.el);
  setTimeout(() => form.elements.amount.focus(), 200);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const v = parseMoney(form.elements.amount.value);
      if (v === null) throw new Error('Informe o fundo de troco (pode ser 0).');
      await q(db.rpc('cash_open', { p_amount: v, p_note: form.elements.note.value.trim() }));
      await loadCash(); dataChanged('cash'); toast('Caixa aberto. Boas vendas!'); s.close(true);
    });
  });
  return s.closed;
}

async function moveRegister(kind, expected) {
  const title = kind === 'sangria' ? 'Sangria (retirada)' : 'Suprimento (reforço de troco)';
  const s = sheet({
    title,
    body: moneyForm({
      label: kind === 'sangria' ? 'Valor retirado da gaveta' : 'Valor colocado na gaveta', ok: 'Registrar',
      note: kind === 'sangria' ? 'Motivo (ex.: depósito, pagamento)' : 'Origem do dinheiro',
      hint: kind === 'sangria' ? `Esperado na gaveta agora: ${money(expected)}` : '',
    }),
  });
  const form = $('form', s.el);
  setTimeout(() => form.elements.amount.focus(), 200);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const v = parseMoney(form.elements.amount.value);
      if (!v) throw new Error('Informe o valor.');
      await q(db.rpc('cash_move', { p_kind: kind, p_amount: v, p_note: form.elements.note.value.trim() }));
      toast(kind === 'sangria' ? 'Sangria registrada' : 'Suprimento registrado'); s.close(true);
    });
  });
  return s.closed;
}

async function closeRegister(sum) {
  const expected = Number(sum.expected);
  const s = sheet({
    title: 'Fechar caixa',
    body: html`<form class="stack" novalidate>
      <div class="cash-expected"><small>Dinheiro esperado na gaveta</small><b>${money(expected)}</b></div>
      <label class="field"><span>Dinheiro contado na gaveta</span><input name="counted" inputmode="decimal" placeholder="0,00" autocomplete="off" required>
        <span class="hint diff" data-diff>Conte notas e moedas e digite o total.</span></label>
      <label class="field"><span>Observação (opcional)</span><input name="note" maxlength="200" autocomplete="off" placeholder="Ex.: falta de R$ 2 no troco"></label>
      <button class="btn primary lg block" type="submit">Fechar caixa</button></form>`,
  });
  const form = $('form', s.el); const out = $('[data-diff]', s.el);
  setTimeout(() => form.elements.counted.focus(), 200);
  form.elements.counted.addEventListener('input', () => {
    const v = parseMoney(form.elements.counted.value);
    if (v === null) { out.textContent = 'Conte notas e moedas e digite o total.'; out.className = 'hint diff'; return; }
    const d = Math.round((v - expected) * 100) / 100;
    out.textContent = d === 0 ? 'Confere certinho ✓' : d > 0 ? `Sobra de ${money(d)}` : `Falta de ${money(-d)}`;
    out.className = `hint diff ${d === 0 ? 'ok' : 'bad'}`;
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const v = parseMoney(form.elements.counted.value);
      if (v === null) throw new Error('Informe o dinheiro contado.');
      const d = Math.round((v - expected) * 100) / 100;
      if (d !== 0 && !(await confirmBox(`O caixa vai fechar com ${d > 0 ? 'sobra' : 'falta'} de ${money(Math.abs(d))}.\nConferiu a contagem?`, { title: 'Diferença no caixa', ok: 'Fechar assim mesmo', cancel: 'Contar de novo' }))) return;
      const r = await q(db.rpc('cash_close', { p_counted: v, p_note: form.elements.note.value.trim() }));
      await loadCash(); dataChanged('cash'); s.close(r.id);
    });
  });
  return s.closed;
}

/** Painel do caixa (aberto) ou abertura (fechado). */
export async function openCash() {
  if (!state.cash) { await loadCash().catch(() => {}); }
  if (!state.cash) return openRegister();
  const s = sheet({ title: 'Caixa', full: true, body: html`<div class="spinner"></div>` });
  let sum = null;
  const draw = async () => {
    sum = await summary();
    if (!sum) { s.close(); await loadCash(); dataChanged('cash'); toast('O caixa foi fechado em outro aparelho'); return; }
    s.setTitle(`Caixa nº ${sum.session.number}`);
    s.body.innerHTML = cashPanel(sum, true).s;
  };
  s.el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-cash]'); if (!b || !sum) return;
    const act = b.dataset.cash;
    if (act === 'sangria' || act === 'suprimento') { if (await moveRegister(act, Number(sum.expected))) await draw(); }
    if (act === 'print') printCashReport(sum);
    if (act === 'close') {
      const id = await closeRegister(sum);
      if (id) { s.close(); await showClosed(id, true); }
    }
  });
  try { await draw(); } catch (e) { console.error(e); s.body.innerHTML = '<p class="muted">Não foi possível carregar o caixa.</p>'; }
  return s.closed;
}

function cashPanel(sum, actions) {
  const ses = sum.session; const closed = ses.status === 'fechado';
  const expected = closed ? Number(ses.expected_amount) : Number(sum.expected);
  const diff = closed ? Number(ses.counted_amount) - expected : null;
  return html`<div class="stack">
    <p class="muted">Aberto ${fmtWhen(ses.opened_at)}${ses.opened_by_name ? ` por ${ses.opened_by_name}` : ''}${closed ? ` · fechado ${fmtWhen(ses.closed_at)}${ses.closed_by_name ? ` por ${ses.closed_by_name}` : ''}` : ''}</p>
    <div class="cash-expected"><small>${closed ? 'Dinheiro esperado no fechamento' : 'Dinheiro esperado na gaveta'}</small><b>${money(expected)}</b>
      ${closed ? html`<span class="badge ${diff === 0 ? 'ok' : 'bad'}">${diff === 0 ? 'Conferido' : `${diff > 0 ? 'Sobra' : 'Falta'} ${money(Math.abs(diff))}`} · contado ${money(ses.counted_amount)}</span>` : ''}</div>
    ${actions && !closed ? html`<div class="actions-3">
      <button class="act out" data-cash="sangria">${raw(icon.up)}<b>Sangria</b><small>Retirar dinheiro</small></button>
      <button class="act in" data-cash="suprimento">${raw(icon.down)}<b>Suprimento</b><small>Reforçar troco</small></button>
      <button class="act adj" data-cash="close">${raw(icon.check)}<b>Fechar</b><small>Contar e fechar</small></button></div>` : ''}
    <section class="card pad stack" style="gap:8px">
      <h3 class="card-title" style="margin:0">Vendas · ${sum.sales_count}</h3>
      ${sum.payments.length ? sum.payments.map((p) => html`<div class="row between"><span>${paymentName(p.method)} <small class="muted">(${p.count})</small></span><b>${money(p.total)}</b></div>`) : html`<p class="muted small">Nenhuma venda neste caixa ainda.</p>`}
      <hr><div class="row between"><span>Total vendido</span><b>${money(sum.sales_total)}</b></div>
      ${Number(sum.discounts) > 0 ? html`<div class="row between muted small"><span>Descontos</span><span>${money(sum.discounts)}</span></div>` : ''}
      ${sum.canceled_count ? html`<div class="row between muted small"><span>Canceladas</span><span>${sum.canceled_count}</span></div>` : ''}
    </section>
    <section class="card pad stack" style="gap:8px">
      <h3 class="card-title" style="margin:0">Gaveta</h3>
      <div class="row between"><span>Fundo de troco</span><span>${money(ses.opening_amount)}</span></div>
      ${sum.movements.map((m) => html`<div class="row between"><span>${m.kind === 'sangria' ? 'Sangria' : 'Suprimento'} <small class="muted">${fmtTime(m.created_at)}${m.note ? ` · ${m.note}` : ''}${m.author_name ? ` · ${m.author_name}` : ''}</small></span><b class="${m.kind === 'sangria' ? 'neg' : 'pos'}">${m.kind === 'sangria' ? '−' : '+'} ${money(m.amount)}</b></div>`)}
    </section>
    <button class="btn ghost block" data-cash="print">${raw(icon.print)} Imprimir ${closed ? 'fechamento' : 'parcial'}</button>
  </div>`;
}

/** Mostra um caixa já fechado (histórico ou logo após o fechamento). */
export async function showClosed(id, justClosed = false) {
  const s = sheet({ title: 'Fechamento de caixa', full: true, body: html`<div class="spinner"></div>` });
  let sum = null;
  s.el.addEventListener('click', (e) => { if (e.target.closest('[data-cash=print]') && sum) printCashReport(sum); });
  try {
    sum = await summary(id);
    s.setTitle(`Caixa nº ${sum.session.number}${justClosed ? ' fechado' : ''}`);
    s.body.innerHTML = cashPanel(sum, false).s;
  } catch (e) { console.error(e); s.body.innerHTML = '<p class="muted">Não foi possível carregar.</p>'; }
  return s.closed;
}

