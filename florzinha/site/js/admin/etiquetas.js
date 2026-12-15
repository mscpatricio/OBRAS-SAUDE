// Etiquetas de preço com código de barras (folha A4 ou impressora de etiquetas).
import { html, raw, $, icon, sheet, toast, busy, confirmBox, money, parseQty, thumb, priceOf } from '../lib.js';
import { barcodeSVG } from '../barcode.js';
import { db, q, state, refreshProduct, fullName, dataChanged } from './core.js';
import { pickProduct } from './forms.js';
import { LABELS, printLabels, printPrefs, setPrintPrefs } from './print.js';

export function openLabels(initial = []) {
  /** @type {{product: any, qty: number}[]} */
  let items = initial.filter((i) => i.product);
  let format = printPrefs().label; let skip = 0;
  const s = sheet({ title: 'Etiquetas', full: true, body: '' });

  const draw = () => {
    const total = items.reduce((a, i) => a + i.qty, 0);
    const noCode = items.filter((i) => !i.product.barcode).length;
    const sheets = format === 'a4-65' ? Math.ceil((total + skip) / 65) : 0;
    const first = items[0]?.product;
    s.body.innerHTML = html`<div class="stack">
      <div class="row gap wrap">
        <button class="btn soft grow" data-l="add">${raw(icon.plus)} Adicionar produto</button>
        <button class="btn ghost grow" data-l="all">Todos com estoque</button>
      </div>
      ${items.length ? html`<div class="card lbl-list">${items.map((i, n) => html`<div class="row gap lbl-item" data-n="${n}">
          ${thumb(i.product)}
          <span class="grow"><strong class="clip" style="display:block">${fullName(i.product)}</strong>
            <small class="muted">${money(priceOf(i.product))} · ${i.product.barcode || html`<span class="neg">sem código</span>`}</small></span>
          <div class="stepper"><button data-l="dec" aria-label="Menos">${raw(i.qty === 1 ? icon.trash : icon.minus)}</button><span>${i.qty}</span><button data-l="inc" aria-label="Mais">${raw(icon.plus)}</button></div>
        </div>`)}</div>`
        : html`<div class="empty"><span class="bloom">${raw(icon.tag)}</span><p>Adicione os produtos que vão receber etiqueta.</p></div>`}
      <label class="field"><span>Formato</span><select data-l="format">${LABELS.map(([k, n]) => html`<option value="${k}" ${k === format ? 'selected' : ''}>${n}</option>`)}</select></label>
      ${format === 'a4-65' ? html`<label class="field"><span>Começar na etiqueta nº</span><input data-l="skip" inputmode="numeric" value="${skip + 1}">
        <span class="hint">Para reaproveitar uma folha já usada: conte da esquerda para a direita, de cima para baixo.</span></label>` : ''}
      ${noCode ? html`<p class="cash-warn">${raw(icon.alert)} ${noCode} produto(s) sem código de barras vão receber um código interno da loja ao imprimir.</p>` : ''}
      ${first?.barcode ? html`<div class="lbl-preview"><small class="muted">Prévia</small><div class="lbl">
        <div class="lbl-name">${fullName(first)}</div><div class="lbl-price">${money(priceOf(first))}</div>
        <div class="lbl-code">${raw(barcodeSVG(first.barcode))}<div class="lbl-digits">${first.barcode}</div></div></div></div>` : ''}
      <div class="sticky-foot"><button class="btn primary lg block" data-l="print" ${total ? '' : 'disabled'}>${raw(icon.print)} Imprimir ${total} ${total === 1 ? 'etiqueta' : 'etiquetas'}${sheets ? ` · ${sheets} ${sheets === 1 ? 'folha' : 'folhas'}` : ''}</button></div>
    </div>`.s;
  };

  const add = (product, qty = 1) => {
    const it = items.find((i) => i.product.id === product.id);
    if (it) it.qty += qty; else items.push({ product, qty });
  };

  s.el.addEventListener('change', (e) => {
    if (e.target.dataset.l === 'format') { format = e.target.value; setPrintPrefs({ label: format }); draw(); }
    if (e.target.dataset.l === 'skip') { skip = Math.min(64, Math.max(0, (parseQty(e.target.value) || 1) - 1)); draw(); }
  });
  s.el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-l]'); if (!b || b.tagName === 'SELECT' || b.tagName === 'INPUT') return;
    const n = Number(b.closest('[data-n]')?.dataset.n);
    switch (b.dataset.l) {
      case 'add': { const p = await pickProduct({ title: 'Produto para etiqueta' }); if (p) { add(p, Math.max(1, p.stock_qty)); draw(); } break; }
      case 'all': {
        const list = state.products.filter((p) => p.active && p.stock_qty > 0);
        if (!list.length) { toast('Nenhum produto com estoque', 'err'); break; }
        const totalQty = list.reduce((a, p) => a + p.stock_qty, 0);
        if (await confirmBox(`Adicionar ${list.length} produtos, uma etiqueta por unidade em estoque (${totalQty} etiquetas)?`, { ok: 'Adicionar' })) { items = []; list.forEach((p) => add(p, p.stock_qty)); draw(); }
        break;
      }
      case 'inc': items[n].qty += 1; draw(); break;
      case 'dec': if (items[n].qty > 1) items[n].qty -= 1; else items.splice(n, 1); draw(); break;
      case 'print': await busy(b, async () => {
        const missing = items.filter((i) => !i.product.barcode);
        for (const it of missing) {
          const code = await q(db.rpc('next_internal_barcode'));
          await q(db.from('products').update({ barcode: code }).eq('id', it.product.id));
          it.product = await refreshProduct(it.product.id);
        }
        if (missing.length) { dataChanged('products'); draw(); }
        printLabels(items, { format, skip: format === 'a4-65' ? skip : 0 });
      }); break;
      default:
    }
  });
  draw();
  return s.closed;
}
