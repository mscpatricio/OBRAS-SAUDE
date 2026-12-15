// Tela "Estoque": posição, reposição e histórico de movimentações.
import { html, raw, $, icon, money, num } from '../lib.js';
import { db, q, state, stockLevel, isOwner, KINDS } from './core.js';
import { openMovement, movementRow, productRow, openProductForm } from './forms.js';

let root = null; let kind = ''; let moves = null;

async function loadMoves() {
  let query = db.from('stock_movements').select('*').order('created_at', { ascending: false }).limit(80);
  if (kind) query = query.eq('kind', kind);
  moves = await q(query);
}

function drawTop() {
  const act = state.products.filter((p) => p.active);
  const units = act.reduce((a, p) => a + Math.max(0, p.stock_qty), 0);
  const cost = act.reduce((a, p) => a + Math.max(0, p.stock_qty) * p.cost_price, 0);
  const sale = act.reduce((a, p) => a + Math.max(0, p.stock_qty) * p.sale_price, 0);
  const low = act.filter((p) => stockLevel(p) !== 'ok').sort((a, b) => a.stock_qty - b.stock_qty);
  $('[data-kpis]', root).innerHTML = html`
    <div class="kpi"><small>Unidades em estoque</small><b>${num(units)}</b><span class="muted">${act.length} produtos</span></div>
    <div class="kpi"><small>Valor de venda</small><b>${money(sale)}</b><span class="muted">${isOwner() ? `custo ${money(cost)}` : ' '}</span></div>`.s;
  $('[data-low]', root).innerHTML = low.length ? html`
    <div class="sec-head"><h3>Repor <span class="badge warn">${low.length}</span></h3></div>
    <div class="plist card">${low.slice(0, 40).map((p) => productRow(p, { action: 'restock' }))}</div>`.s : '';
}

function drawMoves() {
  const box = $('[data-moves]', root); if (!box) return;
  box.innerHTML = moves === null ? '<div class="spinner"></div>'
    : moves.length ? `<div class="card mlist">${moves.map((m) => movementRow(m).s).join('')}</div>`
      : '<div class="empty"><p>Nenhuma movimentação ainda.</p></div>';
}

async function reload() {
  if (!root?.isConnected) return;
  drawTop();
  try { await loadMoves(); } catch (e) { console.error(e); moves = []; }
  if (root?.isConnected) drawMoves();
}

export function mount(el) {
  root = el; moves = null;
  el.innerHTML = html`
    <div class="kpis two" data-kpis></div>
    <div class="actions-3">
      <button class="act in" data-action="mv" data-kind="entrada">${raw(icon.down)}<b>Entrada</b><small>Chegou mercadoria</small></button>
      <button class="act out" data-action="mv" data-kind="saida">${raw(icon.up)}<b>Saída</b><small>Perda, brinde, uso</small></button>
      <button class="act adj" data-action="mv" data-kind="ajuste">${raw(icon.sliders)}<b>Contagem</b><small>Acertar o saldo</small></button>
    </div>
    <div data-low></div>
    <div class="sec-head"><h3>Movimentações</h3></div>
    <div class="chips" data-kinds>
      <button class="chip" data-kind-filter="" aria-pressed="true">Todas</button>
      ${Object.entries(KINDS).map(([k, n]) => html`<button class="chip" data-kind-filter="${k}" aria-pressed="false">${n}</button>`)}
    </div>
    <div data-moves><div class="spinner"></div></div>`.s;
  el.addEventListener('click', async (e) => {
    const kf = e.target.closest('[data-kind-filter]');
    if (kf) {
      kind = kf.dataset.kindFilter; moves = null; drawMoves();
      el.querySelectorAll('[data-kind-filter]').forEach((b) => b.setAttribute('aria-pressed', b === kf));
      await loadMoves().catch(() => { moves = []; }); drawMoves(); return;
    }
    const b = e.target.closest('[data-action]'); if (!b) return;
    if (b.dataset.action === 'mv') { if (await openMovement({ kind: b.dataset.kind })) reload(); }
    if (b.dataset.action === 'restock') { if (await openMovement({ kind: 'entrada', product: state.byId.get(b.dataset.id) })) reload(); }
    if (b.dataset.action === 'edit') { await openProductForm(state.byId.get(b.dataset.id)); reload(); }
  });
  kind = '';
  reload();
}
export const refresh = () => reload();
