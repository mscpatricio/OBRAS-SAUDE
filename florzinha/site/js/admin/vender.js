// Tela "Vender": carrinho, leitor contínuo e fechamento da venda.
import { html, raw, $, icon, sheet, toast, busy, confirmBox, money, moneyInput, parseMoney, parseQty, thumb, waLink, debounce, priceOf, store, beep, listenWedge } from '../lib.js';
import { openScanner } from '../scanner.js';
import { db, q, state, findByBarcode, searchProducts, fullName, loadProducts, dataChanged, onDataChange, PAYMENTS, paymentName } from './core.js';
import { cashStrip, openCash } from './caixa.js';
import { printReceipt, printPrefs } from './print.js';
import { openProductForm, productRow, receiptText } from './forms.js';
import { openPairing, startCounter, remoteStrip } from './leitor.js';

const CART_KEY = 'florzinha-carrinho';
/** @type {{id:string, qty:number, price:number}[]} */
let cart = store.get(CART_KEY, []);
let root = null;

const save = () => store.set(CART_KEY, cart);
const lines = () => cart.map((l) => ({ ...l, p: state.byId.get(l.id) })).filter((l) => l.p);
const totals = () => { const ls = lines(); return { count: ls.reduce((a, l) => a + l.qty, 0), subtotal: ls.reduce((a, l) => a + l.qty * l.price, 0) }; };

export function addToCart(p, qty = 1) {
  const line = cart.find((l) => l.id === p.id);
  if (line) line.qty += qty; else cart.unshift({ id: p.id, qty, price: priceOf(p) });
  save(); drawCart();
}

function drawCart() {
  if (!root || !root.isConnected) return;
  cart = cart.filter((l) => state.byId.has(l.id));
  const ls = lines(); const t = totals();
  $('[data-cart]', root).innerHTML = ls.length ? ls.map((l) => html`
    <div class="cline" data-id="${l.id}">
      ${thumb(l.p)}
      <div class="grow">
        <strong class="clip">${fullName(l.p)}</strong>
        <button class="price-btn" data-action="price" aria-label="Alterar preço">${money(l.price)}${l.price !== priceOf(l.p) ? html` <s>${money(priceOf(l.p))}</s>` : ''}</button>
        ${l.qty > l.p.stock_qty ? html`<span class="badge warn">${l.p.stock_qty <= 0 ? 'sem estoque no sistema' : `só ${l.p.stock_qty} em estoque`}</span>` : ''}
      </div>
      <div class="cline-side">
        <b>${money(l.qty * l.price)}</b>
        <div class="stepper"><button data-action="dec" aria-label="Diminuir">${raw(l.qty === 1 ? icon.trash : icon.minus)}</button><span aria-label="Quantidade">${l.qty}</span><button data-action="inc" aria-label="Aumentar">${raw(icon.plus)}</button></div>
      </div>
    </div>`.s).join('') : html`
    <div class="empty">
      <span class="bloom">${raw(icon.scan)}</span>
      <h3>Nenhum item na venda</h3>
      <p>Toque em <b>Escanear</b> e aponte a câmera para o código de barras, ou busque pelo nome.</p>
    </div>`.s;
  const bar = $('[data-bar]', root);
  bar.hidden = !ls.length;
  bar.innerHTML = html`
    <div class="grow"><small class="muted">${t.count} ${t.count === 1 ? 'item' : 'itens'}</small><div class="bar-total">${money(t.subtotal)}</div></div>
    <button class="icon-btn" data-action="clear" aria-label="Esvaziar venda">${raw(icon.trash)}</button>
    <button class="btn primary lg" data-action="checkout">Finalizar ${raw(icon.right)}</button>`.s;
}

function drawResults(term) {
  const box = $('[data-results]', root);
  if (!term.trim()) { box.hidden = true; box.innerHTML = ''; return; }
  const found = searchProducts(term, { limit: 12 });
  box.hidden = false;
  box.innerHTML = found.length ? found.map((p) => productRow(p, { action: 'add' }).s).join('')
    : html`<div class="empty" style="padding:18px"><p>Nada encontrado para “${term}”.</p><button class="btn soft sm" data-action="new">${raw(icon.plus)} Cadastrar produto</button></div>`.s;
}

async function scan() {
  let unknown = null;
  await openScanner({
    title: 'Venda · leitor', continuous: true,
    footer: () => {
      const t = totals();
      return html`${unknown ? html`<button class="btn soft block" data-scan="register" style="margin-bottom:8px">${raw(icon.plus)} Cadastrar ${unknown}</button>` : ''}
        <div class="row gap"><div class="grow"><small class="muted">${t.count} ${t.count === 1 ? 'item' : 'itens'}</small><div class="bar-total">${money(t.subtotal)}</div></div>
        <button class="btn primary" data-scan="done">Concluir ${raw(icon.check)}</button></div>`;
    },
    onOpen: (api) => api.el.addEventListener('click', async (e) => {
      const b = e.target.closest('[data-scan]'); if (!b) return;
      if (b.dataset.scan === 'done') api.close();
      if (b.dataset.scan === 'register') {
        const code = unknown; api.close();
        const p = await openProductForm({ barcode: code });
        if (p) { addToCart(p); toast(`${p.name} adicionado à venda`); }
      }
    }),
    onCode: (code) => {
      const p = findByBarcode(code);
      if (!p) { unknown = code; return { ok: false, text: `Código ${code} não cadastrado` }; }
      if (!p.active) return { ok: false, text: `${p.name} está arquivado` };
      unknown = null; addToCart(p);
      const n = cart.find((l) => l.id === p.id)?.qty || 1;
      return { ok: true, text: `${n > 1 ? `${n}× ` : ''}${fullName(p)} · ${money(priceOf(p))}` };
    },
  });
  drawCart();
}

function editPrice(id) {
  const line = cart.find((l) => l.id === id); const p = state.byId.get(id); if (!line || !p) return;
  const s = sheet({
    title: 'Preço nesta venda',
    body: html`<form class="stack"><p class="muted">${fullName(p)} · preço de tabela ${money(priceOf(p))}</p>
      <label class="field"><span>Preço unitário</span><input name="v" inputmode="decimal" value="${moneyInput(line.price)}"></label>
      <label class="field"><span>Quantidade</span><input name="q" inputmode="numeric" value="${line.qty}"></label>
      <button class="btn primary block" type="submit">Aplicar</button></form>`,
  });
  const form = $('form', s.el);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const v = parseMoney(form.elements.v.value); const n = parseQty(form.elements.q.value);
    if (v === null || !n) { toast('Confira o preço e a quantidade', 'err'); return; }
    line.price = v; line.qty = n; save(); drawCart(); s.close();
  });
}

function checkout() {
  const ls = lines(); if (!ls.length) return;
  const { subtotal, count } = totals();
  let pay = store.get('florzinha-pagamento', 'pix'); let mode = 'R$';
  const s = sheet({
    title: 'Finalizar venda', full: true,
    body: html`<form class="stack" novalidate>
      <div class="row between"><span class="muted">${count} ${count === 1 ? 'item' : 'itens'}</span><span>Subtotal <b>${money(subtotal)}</b></span></div>
      <div class="field"><span>Forma de pagamento</span>
        <div class="pay-grid">${PAYMENTS.map(([k, n]) => html`<button type="button" class="chip pay" data-pay="${k}" aria-pressed="${k === pay}">${n}</button>`)}</div></div>
      <div class="field"><span>Desconto</span>
        <div class="with-btn"><input name="discount" inputmode="decimal" placeholder="0" autocomplete="off">
          <div class="seg" role="group" aria-label="Tipo de desconto"><button type="button" data-mode="R$" aria-pressed="true">R$</button><button type="button" data-mode="%" aria-pressed="false">%</button></div></div></div>
      <div class="field" data-cash><span>Valor recebido em dinheiro</span><input name="received" inputmode="decimal" placeholder="${moneyInput(subtotal)}" autocomplete="off">
        <span class="hint change" data-change></span></div>
      ${state.cash ? '' : html`<p class="cash-warn" data-cash-warn hidden>${raw(icon.alert)} O caixa está fechado: esta venda em dinheiro não vai entrar em nenhum caixa.</p>`}
      <details class="extra"><summary>Cliente e observação (opcional)</summary><div class="stack" style="padding-top:12px">
        <div class="grid-2"><label class="field"><span>Nome da cliente</span><input name="cname" maxlength="80" autocomplete="off"></label>
        <label class="field"><span>WhatsApp</span><input name="cphone" inputmode="tel" maxlength="20" placeholder="(00) 00000-0000" autocomplete="off"></label></div>
        <label class="field"><span>Observação</span><input name="note" maxlength="200" autocomplete="off"></label></div></details>
      <div class="sticky-foot">
        <div class="row between total-line big"><span>Total</span><b data-total>${money(subtotal)}</b></div>
        <button class="btn primary lg block" type="submit">Concluir venda</button>
      </div>
    </form>`,
  });
  const form = $('form', s.el); const f = form.elements;
  const calc = () => {
    const d = parseMoney(f.discount.value) || 0;
    const discount = Math.min(subtotal, Math.round((mode === '%' ? subtotal * Math.min(d, 100) / 100 : d) * 100) / 100);
    const total = Math.round((subtotal - discount) * 100) / 100;
    const received = parseMoney(f.received.value);
    return { discount, total, received, change: received !== null ? Math.round((received - total) * 100) / 100 : null };
  };
  const draw = () => {
    const c = calc();
    $('[data-total]', s.el).textContent = money(c.total);
    $('[data-cash]', s.el).hidden = pay !== 'dinheiro';
    const cw = $('[data-cash-warn]', s.el); if (cw) cw.hidden = pay !== 'dinheiro';
    f.received.placeholder = moneyInput(c.total);
    const ch = $('[data-change]', s.el);
    ch.textContent = c.change === null ? '' : c.change >= 0 ? `Troco: ${money(c.change)}` : `Faltam ${money(-c.change)}`;
    ch.classList.toggle('neg', c.change !== null && c.change < 0);
    s.el.querySelectorAll('[data-pay]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.pay === pay));
    s.el.querySelectorAll('[data-mode]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.mode === mode));
  };
  form.addEventListener('input', draw);
  s.el.addEventListener('click', (e) => {
    const p = e.target.closest('[data-pay]'); if (p) { pay = p.dataset.pay; store.set('florzinha-pagamento', pay); draw(); }
    const m = e.target.closest('[data-mode]'); if (m) { mode = m.dataset.mode; draw(); }
  });
  draw();

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const c = calc();
      if (pay === 'dinheiro' && c.change !== null && c.change < 0) throw new Error('O valor recebido é menor que o total.');
      const args = {
        p_items: ls.map((l) => ({ product_id: l.id, qty: l.qty, unit_price: l.price })),
        p_payment_method: pay, p_discount: c.discount,
        p_amount_received: pay === 'dinheiro' ? c.received : null,
        p_customer_name: f.cname.value.trim(), p_customer_phone: f.cphone.value.trim(), p_note: f.note.value.trim(),
        p_allow_negative: false,
      };
      let r = await q(db.rpc('create_sale', args));
      if (!r.ok && r.error === 'estoque_insuficiente') {
        const msg = `O sistema mostra estoque menor que o vendido:\n\n${r.items.map((i) => `• ${i.name}: ${i.stock} em estoque, ${i.wanted} na venda`).join('\n')}\n\nSe o produto está na sua mão, pode vender assim mesmo e ajustar a contagem depois.`;
        if (!(await confirmBox(msg, { title: 'Estoque insuficiente', ok: 'Vender assim mesmo', cancel: 'Voltar' }))) return;
        r = await q(db.rpc('create_sale', { ...args, p_allow_negative: true }));
      }
      if (!r.ok) throw new Error('Não foi possível concluir a venda.');
      const fallback = {
        id: r.sale_id, number: r.number, created_at: new Date().toISOString(), status: 'concluida', seller_name: state.me?.name || '',
        subtotal, discount: c.discount, total: c.total, payment_method: pay, customer_name: args.p_customer_name, customer_phone: args.p_customer_phone,
        amount_received: args.p_amount_received, change_due: pay === 'dinheiro' && c.change > 0 ? c.change : null,
        sale_items: ls.map((l) => ({ qty: l.qty, product_name: fullName(l.p), unit_price: l.price, total: Math.round(l.qty * l.price * 100) / 100 })),
      };
      cart = []; save(); beep(true);
      const sale = await q(db.from('sales').select('*, sale_items(*)').eq('id', r.sale_id).single()).catch(() => fallback);
      s.close();
      loadProducts().then(() => { dataChanged('products'); drawCart(); }).catch(console.error);
      dataChanged('sales');
      done(sale);
    });
  });
}

function done(sale) {
  const change = Number(sale.change_due) || 0;
  const s = sheet({
    title: '', cls: 'done',
    body: html`<div class="done-box">
      <span class="done-ic">${raw(icon.check)}</span>
      <h2>Venda nº ${sale.number} concluída</h2>
      <p class="done-total">${money(sale.total)}</p>
      <p class="muted">${paymentName(sale.payment_method)}</p>
      ${change ? html`<p class="done-change">Troco: <b>${money(change)}</b></p>` : ''}
      <div class="row gap" style="width:100%">
        <button class="btn soft grow" data-print>${raw(icon.print)} Imprimir</button>
        <a class="btn whats grow" target="_blank" rel="noopener" href="${waLink(sale.customer_phone, receiptText(sale, sale.sale_items))}">${raw(icon.whats)} WhatsApp</a>
      </div>
      <button class="btn primary block" data-close>Nova venda</button>
    </div>`,
  });
  $('[data-print]', s.el).addEventListener('click', () => { try { printReceipt(sale); } catch (e) { toast(e.message, 'err'); } });
  if (printPrefs().auto) setTimeout(() => { try { printReceipt(sale); } catch (e) { toast(e.message, 'err'); } }, 300);
  return s.closed;
}

/** Código lido no celular-leitor: entra na venda deste balcão. */
function remoteHandler(code, phone) {
  const p = findByBarcode(code);
  const sale = () => { const t = totals(); return { count: t.count, total: money(t.subtotal) }; };
  if (!p) { beep(false); toast(`Código ${code} lido no celular não está cadastrado`, 'err'); return { ok: false, text: `Código ${code} não cadastrado`, sale: sale() }; }
  if (!p.active) return { ok: false, text: `${p.name} está arquivado`, sale: sale() };
  addToCart(p); beep(true);
  const n = cart.find((l) => l.id === p.id)?.qty || 1;
  toast(`${phone?.name ? `${phone.name}: ` : ''}${fullName(p)} · ${money(priceOf(p))}`, 'ok', 1400);
  return { ok: true, text: `${n > 1 ? `${n}× ` : ''}${fullName(p)} · ${money(priceOf(p))}`, sale: sale() };
}
export const startRemoteCounter = () => startCounter(remoteHandler);

export function mount(el) {
  root = el;
  el.innerHTML = html`
    <div class="sell-left">
      <div data-cash-strip>${cashStrip()}</div>
      <div data-remote-strip>${remoteStrip()}</div>
      <div class="sell-top">
        <button class="btn primary lg block scan-cta" data-action="scan">${raw(icon.scan)} Escanear produto</button>
        <label class="search">${raw(icon.search)}<input type="search" data-search placeholder="Buscar por nome, marca ou código" autocomplete="off" enterkeyhint="search"></label>
        <div class="plist results card" data-results hidden></div>
        <div class="row between gap wrap readers">
          <p class="wedge-hint muted small">${raw(icon.scan)} Leitor USB ou Bluetooth: é só bipar, sem clicar em nada.</p>
          <button class="btn ghost sm" data-action="pair">${raw(icon.phone)} Celular como leitor</button>
        </div>
      </div>
    </div>
    <div class="cart-col">
      <div class="cart" data-cart></div>
      <div class="cart-bar" data-bar hidden></div>
    </div>`.s;
  // leitor de balcão (teclado): bipou, entrou na venda
  const stopWedge = listenWedge((code) => {
    if (!el.isConnected) { stopWedge(); return; }
    const p = findByBarcode(code);
    if (p && p.active) { addToCart(p); beep(true); toast(`${fullName(p)} · ${money(priceOf(p))}`, 'ok', 1400); return; }
    beep(false);
    confirmBox(`O código ${code} ainda não está cadastrado.`, { title: 'Produto novo', ok: 'Cadastrar agora' })
      .then(async (yes) => { if (!yes) return; const np = await openProductForm({ barcode: code }); if (np) addToCart(np); });
  });
  const stopData = onDataChange((what) => {
    if (!el.isConnected) { stopData(); stopWedge(); return; }
    if (what === 'cash') $('[data-cash-strip]', el).innerHTML = cashStrip().s;
    if (what === 'leitor') $('[data-remote-strip]', el).innerHTML = remoteStrip().s || '';
  });
  const input = $('[data-search]', el);
  input.addEventListener('input', debounce(() => drawResults(input.value), 120));
  input.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    // leitor USB/Bluetooth: digita o código e manda Enter
    const p = findByBarcode(input.value) || (searchProducts(input.value, { limit: 2 }).length === 1 ? searchProducts(input.value, { limit: 1 })[0] : null);
    if (p) { addToCart(p); beep(true); input.value = ''; drawResults(''); } else if (/^\d{8,14}$/.test(input.value.trim())) { beep(false); toast('Código não cadastrado', 'err'); }
  });
  el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-action]'); if (!b) return;
    const id = b.closest('[data-id]')?.dataset.id; const line = cart.find((l) => l.id === id);
    switch (b.dataset.action) {
      case 'scan': scan(); break;
      case 'add': addToCart(state.byId.get(b.dataset.id)); input.value = ''; drawResults(''); break;
      case 'new': { const p = await openProductForm({ barcode: /^\d{6,}$/.test(input.value.trim()) ? input.value.trim() : '', name: /^\d{6,}$/.test(input.value.trim()) ? '' : input.value.trim() }); if (p) { addToCart(p); input.value = ''; drawResults(''); } break; }
      case 'inc': line.qty += 1; save(); drawCart(); break;
      case 'dec': if (line.qty > 1) line.qty -= 1; else cart = cart.filter((l) => l.id !== id); save(); drawCart(); break;
      case 'price': editPrice(id); break;
      case 'clear': if (await confirmBox('Remover todos os itens desta venda?', { ok: 'Esvaziar', danger: true })) { cart = []; save(); drawCart(); } break;
      case 'checkout': checkout(); break;
      case 'cash': openCash(); break;
      case 'pair': openPairing({ handler: remoteHandler }); break;
      default:
    }
  });
  startRemoteCounter();
  drawCart();
}
export const refresh = () => drawCart();
