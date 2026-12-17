// Pedidos de compra: montar, mandar ao fornecedor (WhatsApp/impressão) e receber (entrada no estoque com o custo pago).
import { html, raw, $, $$, icon, toast, busy, sheet, confirmBox, money, fmtDate, fmtWhen, parseMoney, moneyInput, parseQty, waLink, thumb, FLOWER } from '../lib.js';
import { db, q, state, fullName, loadProducts, dataChanged } from './core.js';
import { pickProduct } from './forms.js';
import { printDoc } from './print.js';

export const ORDER_STATUS = {
  rascunho: ['Rascunho', 'grey'], enviado: ['Enviado', 'warn'], recebido: ['Recebido', 'ok'], cancelado: ['Cancelado', 'bad'],
};
const statusBadge = (st) => html`<span class="badge ${ORDER_STATUS[st][1]}">${ORDER_STATUS[st][0]}</span>`;
export const orderTotal = (o) => (o.purchase_order_items || []).reduce((a, i) => a + i.qty * Number(i.unit_cost), 0);
export const orderUnits = (o) => (o.purchase_order_items || []).reduce((a, i) => a + i.qty, 0);

export function ordersList(orders) {
  if (!orders.length) return html`<div class="card pad muted small">Nenhum pedido de compra ainda. Monte o primeiro pela sugestão acima ou em “Novo pedido”.</div>`;
  return html`<div class="card slist">${orders.map((o) => html`
    <button class="srow ${o.status === 'cancelado' ? 'off' : ''}" data-order="${o.id}">
      <span class="grow"><strong>Pedido nº ${o.number}${o.supplier ? html` <em>· ${o.supplier}</em>` : ''}</strong>
        <small class="muted clip">${fmtWhen(o.created_at)} · ${(o.purchase_order_items || []).length} itens · ${orderUnits(o)} un.</small></span>
      <span class="right" style="display:grid;justify-items:end;gap:4px">${statusBadge(o.status)}<b class="small">${money(orderTotal(o))}</b></span>
      ${raw(icon.right)}
    </button>`)}</div>`;
}

const qtyText = (i) => {
  const p = state.byId.get(i.product_id); const pack = Math.max(1, p?.pack_size || 1);
  return pack > 1 && i.qty % pack === 0 ? `${i.qty / pack} cx c/${pack} (${i.qty} un.)` : `${i.qty} un.`;
};

/** Texto do pedido para mandar ao fornecedor. */
export function orderText(o) {
  const st = state.settings || {};
  const lines = (o.purchase_order_items || []).map((i) => {
    const p = state.byId.get(i.product_id);
    return `• ${qtyText(i)} — ${i.product_name}${p?.supplier_code ? ` (cód. ${p.supplier_code})` : ''}`;
  });
  return [
    `*Pedido de compra nº ${o.number} — ${st.name || 'Florzinha'}*`,
    o.supplier ? `Fornecedor: ${o.supplier}` : '',
    `Data: ${fmtDate(o.created_at)}`, '',
    ...lines, '',
    `Total estimado: ${money(orderTotal(o))}`,
    o.note ? `Obs.: ${o.note}` : '',
    st.cnpj ? `CNPJ: ${st.cnpj}` : '',
  ].filter((l, n, arr) => l !== '' || (arr[n - 1] !== '' && n > 0)).join('\n').trim();
}

function printOrder(o) {
  const st = state.settings || {};
  const body = html`<div class="rc">
    <div class="c rc-logo">${raw(FLOWER)}</div><div class="c big">${st.name || 'Florzinha'}</div>
    ${st.cnpj ? html`<div class="c">CNPJ ${st.cnpj}</div>` : ''}${st.address ? html`<div class="c">${st.address}</div>` : ''}
    <hr><div class="c b">PEDIDO DE COMPRA Nº ${o.number}</div>
    ${o.supplier ? html`<div class="c">Fornecedor: ${o.supplier}</div>` : ''}<div class="c">${fmtDate(o.created_at)}</div><hr>
    ${(o.purchase_order_items || []).map((i) => { const p = state.byId.get(i.product_id); return html`<div class="it"><div>${i.product_name}${p?.supplier_code ? ` · cód. ${p.supplier_code}` : ''}</div>
      <div class="r"><span>${qtyText(i)} × ${money(i.unit_cost)}</span><span>${money(i.qty * Number(i.unit_cost))}</span></div></div>`; })}
    <hr><div class="r b big"><span>TOTAL</span><span>${money(orderTotal(o))}</span></div>
    <div class="r"><span>Unidades</span><span>${orderUnits(o)}</span></div>
    ${o.note ? html`<hr><div>Obs.: ${o.note}</div>` : ''}</div>`;
  printDoc(html`<div class="paper-a4">${body}</div>`, '@page { size: A4; margin: 14mm; }');
}

async function share(o) {
  const text = orderText(o);
  if (navigator.share) {
    try { await navigator.share({ text }); return true; } catch (e) { if (e?.name === 'AbortError') return false; }
  }
  window.open(waLink('', text), '_blank', 'noopener');
  return true;
}

/**
 * Monta ou edita um pedido. lines: [{ product_id, qty, unit_cost }].
 * Resolve com o pedido salvo (id) ou null.
 */
export function editOrder({ id = null, supplier = '', note = '', lines = [] } = {}) {
  let rows = lines.map((l) => ({ ...l }));
  const suppliers = [...new Set(state.products.map((p) => p.supplier).filter(Boolean))].sort();
  const s = sheet({
    title: id ? 'Editar pedido' : 'Novo pedido de compra', full: true,
    body: html`<form class="stack" novalidate>
      <label class="field"><span>Fornecedor</span><input name="supplier" maxlength="80" value="${supplier}" list="po-suppliers" autocomplete="off" placeholder="Ex.: Tom Vivo"></label>
      <datalist id="po-suppliers">${suppliers.map((x) => html`<option value="${x}">`)}</datalist>
      <div class="sec-head"><h3>Itens</h3><button type="button" class="btn soft sm" data-add>${raw(icon.plus)} Produto</button></div>
      <div class="card po-lines" data-lines></div>
      <div class="row between total-line"><span>Total estimado</span><b data-total></b></div>
      <label class="field"><span>Observação</span><textarea name="note" maxlength="500" placeholder="Prazo combinado, forma de pagamento…">${note}</textarea></label>
      <button class="btn primary lg block" type="submit">${id ? 'Salvar pedido' : 'Criar pedido'}</button>
    </form>`,
  });
  const form = $('form', s.el); const box = $('[data-lines]', s.el);
  const draw = () => {
    box.innerHTML = rows.length ? rows.map((r, n) => {
      const p = state.byId.get(r.product_id) || { name: r.product_name || 'Produto removido', shade: '' };
      const pack = Math.max(1, p.pack_size || 1);
      return html`<div class="po-line" data-n="${n}">
        ${thumb(p)}
        <div class="grow"><strong class="clip">${fullName(p)}</strong>
          <small class="muted">${p.stock_qty !== undefined ? `Estoque ${p.stock_qty}` : ''}${pack > 1 ? ` · caixa c/${pack}` : ''}${p.supplier_code ? ` · cód. ${p.supplier_code}` : ''}</small>
          <div class="po-inputs">
            <label><span>Qtd.</span><input data-f="qty" inputmode="numeric" value="${r.qty}" aria-label="Quantidade"></label>
            <label><span>Custo un.</span><input data-f="cost" inputmode="decimal" value="${moneyInput(r.unit_cost)}" aria-label="Custo unitário"></label>
            <b class="po-sub">${money(r.qty * r.unit_cost)}</b>
          </div></div>
        <button type="button" class="icon-btn" data-rm aria-label="Tirar do pedido">${raw(icon.trash)}</button></div>`.s;
    }).join('') : '<p class="muted small" style="padding:14px">Nenhum item. Toque em “Produto” para adicionar.</p>';
    $('[data-total]', s.el).textContent = money(rows.reduce((a, r) => a + r.qty * r.unit_cost, 0));
  };
  box.addEventListener('input', (e) => {
    const line = e.target.closest('[data-n]'); if (!line) return; const r = rows[+line.dataset.n];
    if (e.target.dataset.f === 'qty') r.qty = parseQty(e.target.value) || 0; else r.unit_cost = parseMoney(e.target.value) || 0;
    $('.po-sub', line).textContent = money(r.qty * r.unit_cost);
    $('[data-total]', s.el).textContent = money(rows.reduce((a, x) => a + x.qty * x.unit_cost, 0));
  });
  box.addEventListener('click', (e) => { const b = e.target.closest('[data-rm]'); if (b) { rows.splice(+b.closest('[data-n]').dataset.n, 1); draw(); } });
  $('[data-add]', s.el).addEventListener('click', async () => {
    const p = await pickProduct({ title: 'Adicionar ao pedido', allowCreate: true }); if (!p) return;
    const have = rows.find((r) => r.product_id === p.id);
    if (have) have.qty += Math.max(1, p.pack_size || 1);
    else rows.push({ product_id: p.id, qty: Math.max(1, p.pack_size || 1), unit_cost: Number(p.cost_price) || 0 });
    if (!form.elements.supplier.value && p.supplier) form.elements.supplier.value = p.supplier;
    draw();
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const items = rows.filter((r) => r.qty > 0).map((r) => ({ product_id: r.product_id, qty: r.qty, unit_cost: r.unit_cost }));
      if (!items.length) throw new Error('Coloque pelo menos um item com quantidade.');
      const r = await q(db.rpc('purchase_save', { p_id: id, p_supplier: form.elements.supplier.value, p_note: form.elements.note.value, p_items: items }));
      toast(id ? 'Pedido salvo' : `Pedido nº ${r.number} criado`);
      dataChanged('orders');
      s.close(r.id);
    });
  });
  draw();
  return s.closed.then((v) => v || null);
}

/** Conferência da mercadoria que chegou. */
function receive(o) {
  const items = o.purchase_order_items || [];
  const s = sheet({
    title: `Receber pedido nº ${o.number}`, full: true,
    body: html`<form class="stack" novalidate>
      <p class="muted small">Confira o que chegou. Ajuste a quantidade (0 se não veio) e o custo que está na nota. Ao confirmar, tudo entra no estoque e o custo médio dos produtos é atualizado.</p>
      <div class="card po-lines">${items.map((i) => { const p = state.byId.get(i.product_id) || { name: i.product_name, shade: '' }; return html`
        <div class="po-line" data-item="${i.id}">${thumb(p)}<div class="grow"><strong class="clip">${i.product_name}</strong><small class="muted">Pedido: ${qtyText(i)}</small>
          <div class="po-inputs"><label><span>Chegou</span><input data-f="qty" inputmode="numeric" value="${i.qty}"></label>
          <label><span>Custo un.</span><input data-f="cost" inputmode="decimal" value="${moneyInput(i.unit_cost)}"></label></div></div></div>`; })}</div>
      <button class="btn primary lg block" type="submit">${raw(icon.check)} Confirmar entrada no estoque</button></form>`,
  });
  const form = $('form', s.el);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const lines = $$('[data-item]', form).map((el) => ({ item_id: el.dataset.item, qty: parseQty($('[data-f=qty]', el).value) ?? 0, unit_cost: parseMoney($('[data-f=cost]', el).value) ?? 0 }));
      if (!lines.some((l) => l.qty > 0) && !await confirmBox('Nada chegou? O pedido será fechado sem entrada no estoque.', { ok: 'Fechar assim' })) return;
      const r = await q(db.rpc('purchase_receive', { p_id: o.id, p_items: lines }));
      await loadProducts(); dataChanged('products');
      toast(`Entrada de ${r.units} un. no estoque (${money(r.total)})`, 'ok', 4000);
      s.close(true);
    });
  });
  return s.closed;
}

/** Abre um pedido com as ações da situação dele. Resolve true se algo mudou. */
export async function openOrder(id) {
  const o = await q(db.from('purchase_orders').select('*, purchase_order_items(*)').eq('id', id).single());
  const items = o.purchase_order_items.sort((a, b) => a.product_name.localeCompare(b.product_name, 'pt-BR'));
  const open = o.status === 'rascunho' || o.status === 'enviado';
  const s = sheet({
    title: `Pedido nº ${o.number}`, full: true,
    body: html`<div class="stack">
      <div class="row between"><span><b>${o.supplier || 'Sem fornecedor'}</b><br><small class="muted">Criado ${fmtWhen(o.created_at)}${o.author_name ? ` por ${o.author_name}` : ''}</small></span>${statusBadge(o.status)}</div>
      ${o.sent_at ? html`<small class="muted">Enviado ${fmtWhen(o.sent_at)}</small>` : ''}
      ${o.received_at ? html`<small class="muted">Recebido ${fmtWhen(o.received_at)}${o.received_by_name ? ` por ${o.received_by_name}` : ''}</small>` : ''}
      <div class="card slist">${items.map((i) => html`<div class="mrow"><span class="grow"><strong class="clip">${i.product_name}</strong>
        <small class="muted">${qtyText(i)} × ${money(i.unit_cost)}${i.received_qty !== null && i.received_qty !== i.qty ? ` · chegou ${i.received_qty}` : ''}</small></span>
        <b class="right">${money(i.qty * Number(i.unit_cost))}</b></div>`)}</div>
      <div class="row between total-line"><span>Total · ${orderUnits(o)} un.</span><b>${money(orderTotal(o))}</b></div>
      ${o.note ? html`<p class="small"><b>Obs.:</b> ${o.note}</p>` : ''}
      ${o.status === 'enviado' ? html`<button class="btn primary lg block" data-act="receive">${raw(icon.down)} Receber mercadoria</button>` : ''}
      ${o.status === 'rascunho' ? html`<button class="btn primary lg block" data-act="send">${raw(icon.whats)} Enviar ao fornecedor</button>` : ''}
      <div class="row gap wrap">
        ${o.status === 'enviado' ? html`<button class="btn soft grow" data-act="share">${raw(icon.share)} Reenviar</button>` : ''}
        <button class="btn soft grow" data-act="print">${raw(icon.print)} Imprimir</button>
        ${open ? html`<button class="btn soft grow" data-act="edit">${raw(icon.edit)} Editar</button>` : ''}
        ${o.status === 'rascunho' ? html`<button class="btn ghost grow" data-act="mark">${raw(icon.check)} Já enviei</button>` : ''}
      </div>
      ${open ? html`<button class="link-btn danger-link" data-act="cancel">Cancelar pedido</button>` : ''}
    </div>`,
  });
  let changed = false; let pending = null;
  const setStatus = async (st) => { await q(db.rpc('purchase_set_status', { p_id: o.id, p_status: st })); changed = true; dataChanged('orders'); };
  s.el.addEventListener('click', (e) => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    busy(b, async () => {
      switch (b.dataset.act) {
        case 'send': if (await share(o)) { await setStatus('enviado'); toast('Pedido marcado como enviado'); s.close(); } break;
        case 'share': await share(o); break;
        case 'mark': await setStatus('enviado'); toast('Pedido marcado como enviado'); s.close(); break;
        case 'print': printOrder(o); break;
        case 'edit':
          pending = editOrder({ id: o.id, supplier: o.supplier, note: o.note, lines: items.filter((i) => i.product_id).map((i) => ({ product_id: i.product_id, qty: i.qty, unit_cost: Number(i.unit_cost) })) })
            .then((r) => { if (r) changed = true; });
          s.close(); break;
        case 'receive': pending = receive(o).then((r) => { if (r) changed = true; }); s.close(); break;
        case 'cancel':
          if (await confirmBox(`Cancelar o pedido nº ${o.number}? Nada entra no estoque.`, { ok: 'Cancelar pedido', cancel: 'Voltar', danger: true })) { await setStatus('cancelado'); toast('Pedido cancelado'); s.close(); }
          break;
        default:
      }
    });
  });
  await s.closed;
  await new Promise((r) => setTimeout(r, 0));
  if (pending) await pending; // editar/receber abrem outra folha
  return changed;
}
