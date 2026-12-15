// Impressão no balcão: comprovante, fechamento de caixa e etiquetas de preço.
// Usa a impressão do navegador (Windows/Mac/Android ou AirPrint no iPhone).
import { html, raw, money, fmtDate, fmtTime, store, FLOWER, priceOf } from '../lib.js';
import { barcodeSVG } from '../barcode.js';
import { state, paymentName, fullName } from './core.js';

const PREFS_KEY = 'florzinha-impressao';
export const PAPERS = [['58', 'Bobina 58 mm'], ['80', 'Bobina 80 mm'], ['a4', 'Folha A4']];
export const LABELS = [['a4-65', 'Folha A4 · 65 etiquetas (38 × 21 mm)'], ['rolo-40x25', 'Impressora de etiquetas · 40 × 25 mm']];
export const printPrefs = () => ({ paper: '80', auto: false, label: 'a4-65', ...store.get(PREFS_KEY, {}) });
export const setPrintPrefs = (p) => store.set(PREFS_KEY, { ...printPrefs(), ...p });

/** Coloca o conteúdo numa área só de impressão e abre o diálogo do sistema. */
export function printDoc(body, pageCss) {
  let root = document.getElementById('print-root');
  if (!root) { root = document.createElement('div'); root.id = 'print-root'; document.body.append(root); }
  let st = document.getElementById('print-page');
  if (!st) { st = document.createElement('style'); st.id = 'print-page'; document.head.append(st); }
  root.innerHTML = String(body); st.textContent = pageCss;
  document.body.classList.add('is-printing');
  const done = () => { document.body.classList.remove('is-printing'); root.innerHTML = ''; st.textContent = ''; };
  window.addEventListener('afterprint', done, { once: true });
  try { window.print(); } catch (e) { done(); throw new Error('Este aparelho não liberou a impressão.'); }
}

const pageFor = (paper) => (paper === 'a4' ? '@page { size: A4; margin: 12mm; }' : '@page { margin: 0; }');

function head() {
  const st = state.settings || {};
  return html`<div class="c rc-logo">${raw(FLOWER)}</div>
    <div class="c big">${st.name || 'Florzinha'}</div>
    ${st.cnpj ? html`<div class="c">CNPJ ${st.cnpj}</div>` : ''}
    ${st.address ? html`<div class="c">${st.address}</div>` : ''}
    ${st.whatsapp || st.instagram ? html`<div class="c">${[st.whatsapp, st.instagram ? `@${String(st.instagram).replace(/^@/, '')}` : ''].filter(Boolean).join(' · ')}</div>` : ''}`;
}
const line = (a, b, cls = '') => html`<div class="r ${cls}"><span>${a}</span><span>${b}</span></div>`;

export function receiptHTML(sale) {
  const st = state.settings || {};
  const items = sale.sale_items || [];
  const canceled = sale.status === 'cancelada';
  return html`<div class="rc">
    ${head()}
    <hr>
    <div class="c b">${canceled ? 'VENDA CANCELADA' : 'COMPROVANTE DE VENDA'}</div>
    ${line(`Venda nº ${sale.number}`, `${fmtDate(sale.created_at)} ${fmtTime(sale.created_at)}`)}
    ${sale.seller_name ? line('Atendimento', sale.seller_name) : ''}
    ${sale.customer_name ? line('Cliente', sale.customer_name) : ''}
    <hr>
    ${items.map((i) => html`<div class="it"><div>${i.product_name}</div>${line(`${i.qty} × ${money(i.unit_price)}`, money(i.total))}</div>`)}
    <hr>
    ${Number(sale.discount) > 0 ? html`${line('Subtotal', money(sale.subtotal))}${line('Desconto', `- ${money(sale.discount)}`)}` : ''}
    ${line('TOTAL', money(sale.total), 'big')}
    ${line('Pagamento', paymentName(sale.payment_method))}
    ${sale.amount_received ? line('Recebido', money(sale.amount_received)) : ''}
    ${Number(sale.change_due) > 0 ? line('Troco', money(sale.change_due)) : ''}
    <hr>
    ${st.receipt_note ? html`<div class="c">${st.receipt_note}</div>` : ''}
    <div class="c small">Documento sem valor fiscal</div>
  </div>`;
}

export function printReceipt(sale) {
  const { paper } = printPrefs();
  printDoc(html`<div class="paper-${paper}">${receiptHTML(sale)}</div>`, pageFor(paper));
}

export function cashReportHTML(sum) {
  const s = sum.session;
  const sup = sum.movements.filter((m) => m.kind === 'suprimento').reduce((a, m) => a + Number(m.amount), 0);
  const san = sum.movements.filter((m) => m.kind === 'sangria').reduce((a, m) => a + Number(m.amount), 0);
  const expected = s.status === 'fechado' ? Number(s.expected_amount) : Number(sum.expected);
  const diff = s.status === 'fechado' ? Number(s.counted_amount) - expected : null;
  return html`<div class="rc">
    ${head()}
    <hr>
    <div class="c b">${s.status === 'fechado' ? 'FECHAMENTO DE CAIXA' : 'CAIXA (PARCIAL)'} Nº ${s.number}</div>
    ${line('Abertura', `${fmtDate(s.opened_at)} ${fmtTime(s.opened_at)}`)}
    ${line('Aberto por', s.opened_by_name || '-')}
    ${s.closed_at ? html`${line('Fechamento', `${fmtDate(s.closed_at)} ${fmtTime(s.closed_at)}`)}${line('Fechado por', s.closed_by_name || '-')}` : ''}
    <hr>
    <div class="b">Vendas (${sum.sales_count})</div>
    ${sum.payments.map((p) => line(`${paymentName(p.method)} (${p.count})`, money(p.total)))}
    ${line('Total vendido', money(sum.sales_total), 'b')}
    ${Number(sum.discounts) > 0 ? line('Descontos dados', money(sum.discounts)) : ''}
    ${sum.canceled_count ? line('Vendas canceladas', String(sum.canceled_count)) : ''}
    <hr>
    <div class="b">Dinheiro na gaveta</div>
    ${line('Fundo de troco', money(s.opening_amount))}
    ${line('+ Vendas em dinheiro', money((sum.payments.find((p) => p.method === 'dinheiro') || {}).total || 0))}
    ${sup ? line('+ Suprimentos', money(sup)) : ''}
    ${san ? line('- Sangrias', money(san)) : ''}
    ${line('= Esperado', money(expected), 'big')}
    ${diff !== null ? html`${line('Contado', money(s.counted_amount), 'b')}${line(diff === 0 ? 'Conferido' : diff > 0 ? 'Sobra' : 'Falta', money(Math.abs(diff)), 'b')}` : ''}
    ${sum.movements.length ? html`<hr><div class="b">Movimentos</div>${sum.movements.map((m) => line(`${fmtTime(m.created_at)} ${m.kind === 'sangria' ? 'Sangria' : 'Suprimento'}${m.note ? ` · ${m.note}` : ''}`, money(m.amount)))}` : ''}
    ${s.closing_note ? html`<hr><div>Obs.: ${s.closing_note}</div>` : ''}
    <br><br><div class="c">______________________________</div><div class="c small">Assinatura</div>
  </div>`;
}

export function printCashReport(sum) {
  const { paper } = printPrefs();
  printDoc(html`<div class="paper-${paper}">${cashReportHTML(sum)}</div>`, pageFor(paper));
}

// ---------- Etiquetas ----------
function label(p) {
  return html`<div class="lbl">
    <div class="lbl-name">${fullName(p)}</div>
    <div class="lbl-price">${money(priceOf(p))}</div>
    <div class="lbl-code">${raw(barcodeSVG(p.barcode))}<div class="lbl-digits">${p.barcode}</div></div>
  </div>`;
}

/** items: [{ product, qty }]; skip: etiquetas já usadas no início da folha A4. */
export function printLabels(items, { format = printPrefs().label, skip = 0 } = {}) {
  const list = items.flatMap(({ product, qty }) => Array.from({ length: qty }, () => product));
  if (format === 'rolo-40x25') {
    printDoc(html`<div class="lbl-roll">${list.map((p) => label(p))}</div>`, '@page { size: 40mm 25mm; margin: 0; }');
    return;
  }
  const PER = 65; const cells = [...Array(skip).fill(null), ...list]; const sheets = [];
  for (let i = 0; i < cells.length; i += PER) sheets.push(cells.slice(i, i + PER));
  printDoc(html`${sheets.map((sh) => html`<div class="lbl-sheet">${sh.map((p, i) => html`<div class="lbl-cell" style="left:${(4.65 + (i % 5) * 40.6).toFixed(2)}mm;top:${(10.7 + Math.floor(i / 5) * 21.2).toFixed(2)}mm">${p ? label(p) : ''}</div>`)}</div>`)}`,
    '@page { size: A4; margin: 0; }');
}
