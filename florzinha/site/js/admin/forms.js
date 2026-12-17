// Painéis usados por mais de uma tela: produto, movimentação, escolha de produto e venda.
import { html, raw, $, icon, sheet, toast, busy, confirmBox, money, moneyInput, parseMoney, parseQty, thumb, fmtWhen, fmtDate, fmtTime, waLink, debounce, priceOf } from '../lib.js';
import { openScanner } from '../scanner.js';
import { printReceipt } from './print.js';
import { db, q, state, refreshProduct, findByBarcode, searchProducts, stockBadge, fullName, uploadPhoto, removePhotos, MAX_PHOTOS, loadCategories, dataChanged, paymentName, KINDS, isOwner } from './core.js';

// ---------------------------------------------------------------------
// Linha de produto (lista)
// ---------------------------------------------------------------------
export const productRow = (p, { action = 'pick' } = {}) => html`
  <button class="prow" data-action="${action}" data-id="${p.id}">
    ${thumb(p)}
    <span class="grow">
      <strong class="clip">${p.name}${p.shade ? html` <em>· ${p.shade}</em>` : ''}</strong>
      <small class="muted clip">${[p.brand, p.barcode].filter(Boolean).join(' · ') || 'Sem código de barras'}</small>
    </span>
    <span class="right">
      <b class="nowrap">${money(priceOf(p))}</b>
      ${stockBadge(p)}
    </span>
  </button>`;

// ---------------------------------------------------------------------
// Escolher um produto (busca + leitor)
// ---------------------------------------------------------------------
export function pickProduct({ title = 'Escolher produto', allowCreate = true } = {}) {
  const s = sheet({
    title, full: true,
    body: html`<div class="row gap">
        <label class="search grow">${raw(icon.search)}<input type="search" placeholder="Nome, marca ou código" autocomplete="off" enterkeyhint="search"></label>
        <button class="btn primary" data-action="scan" aria-label="Ler código de barras">${raw(icon.scan)}</button>
      </div>
      <div class="plist" data-list></div>`,
  });
  const input = $('input', s.el); const list = $('[data-list]', s.el);
  const draw = () => {
    const found = searchProducts(input.value, { limit: 50 });
    list.innerHTML = found.length
      ? found.map((p) => productRow(p).s).join('')
      : html`<div class="empty"><p>Nenhum produto encontrado.</p>${allowCreate ? html`<button class="btn soft" data-action="new">${raw(icon.plus)} Cadastrar produto</button>` : ''}</div>`.s;
  };
  input.addEventListener('input', debounce(draw, 120));
  input.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    const p = findByBarcode(input.value);
    if (p) s.close(p);
  });
  s.el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-action]'); if (!b) return;
    if (b.dataset.action === 'pick') s.close(state.byId.get(b.dataset.id));
    if (b.dataset.action === 'new') { const p = await openProductForm({ barcode: /^\d{6,}$/.test(input.value.trim()) ? input.value.trim() : '' }); if (p) s.close(p); }
    if (b.dataset.action === 'scan') {
      const code = await openScanner({ title });
      if (!code) return;
      const p = findByBarcode(code);
      if (p) { s.close(p); return; }
      if (allowCreate && await confirmBox(`O código ${code} ainda não está cadastrado.`, { title: 'Produto novo', ok: 'Cadastrar agora' })) {
        const np = await openProductForm({ barcode: code }); if (np) s.close(np);
      }
    }
  });
  draw();
  return s.closed.then((v) => v || null);
}

// ---------------------------------------------------------------------
// Cadastro / edição de produto
// ---------------------------------------------------------------------
async function suggestFromBarcode(code) {
  // Base pública colaborativa de cosméticos; cobre só parte dos produtos.
  if (!/^\d{8,14}$/.test(code)) return null;
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 4500);
  try {
    const r = await fetch(`https://world.openbeautyfacts.org/api/v2/product/${code}.json?fields=product_name,product_name_pt,brands`, { signal: ctl.signal });
    if (!r.ok) return null;
    const j = await r.json(); const pr = j?.product;
    const name = pr?.product_name_pt || pr?.product_name;
    return name ? { name: String(name).slice(0, 120), brand: String(pr.brands || '').split(',')[0].trim() } : null;
  } catch { return null; } finally { clearTimeout(t); }
}

export function openProductForm(initial = {}) {
  const isNew = !initial.id;
  const p = { barcode: '', name: '', brand: '', shade: '', description: '', category_id: '', cost_price: 0, sale_price: 0, promo_price: null, min_stock: 1, supplier: '', supplier_code: '', pack_size: 1, image_url: null, show_in_catalog: true, featured: false, active: true, stock_qty: 0, ...initial };
  const original = (p.images?.length ? p.images : [p.image_url]).filter(Boolean);
  // cada foto: { src (para mostrar), url (já enviada) ou file (a enviar) }
  let photos = original.map((url) => ({ src: url, url }));

  const s = sheet({
    title: isNew ? 'Novo produto' : 'Editar produto', full: true,
    body: html`<form class="stack" novalidate>
      <div class="field"><span>Fotos <small class="muted" data-photo-count></small></span>
        <div class="gallery" data-gallery></div>
        <span class="hint" data-photo-hint></span></div>
      <label class="field"><span>Nome do produto *</span><input name="name" required maxlength="120" value="${p.name}" placeholder="Ex.: Batom líquido matte" autocomplete="off"></label>
      <label class="field"><span>Código de barras</span>
        <span class="with-btn"><input name="barcode" inputmode="numeric" maxlength="32" value="${p.barcode || ''}" placeholder="Leia ou digite" autocomplete="off">
        <button type="button" class="btn soft" data-action="scan">${raw(icon.scan)} Ler</button>
        <button type="button" class="btn ghost" data-action="gen" title="Gerar código interno da loja">Gerar</button></span>
        <span class="hint" data-bc-hint></span></label>
      <div class="grid-2">
        <label class="field"><span>Marca</span><input name="brand" maxlength="60" value="${p.brand}" list="brands" autocomplete="off"></label>
        <label class="field"><span>Cor / tom</span><input name="shade" maxlength="60" value="${p.shade}" placeholder="Ex.: 03 Nude" autocomplete="off"></label>
      </div>
      <datalist id="brands">${[...new Set(state.products.map((x) => x.brand).filter(Boolean))].sort().map((b) => html`<option value="${b}">`)}</datalist>
      <label class="field"><span>Categoria</span>
        <span class="with-btn"><select name="category_id" class="grow">
          <option value="">Sem categoria</option>
          ${state.categories.map((c) => html`<option value="${c.id}" ${c.id === p.category_id ? 'selected' : ''}>${c.name}</option>`)}
        </select><button type="button" class="btn soft" data-action="new-cat" aria-label="Nova categoria">${raw(icon.plus)}</button></span></label>
      <div class="grid-3">
        <label class="field"><span>Custo</span><input name="cost_price" inputmode="decimal" value="${moneyInput(p.cost_price || '')}" placeholder="0,00"></label>
        <label class="field"><span>Preço *</span><input name="sale_price" inputmode="decimal" required value="${moneyInput(p.sale_price || '')}" placeholder="0,00"></label>
        <label class="field"><span>Promoção</span><input name="promo_price" inputmode="decimal" value="${moneyInput(p.promo_price)}" placeholder="—"></label>
      </div>
      <p class="small muted" data-margin></p>
      <div class="grid-2">
        ${isNew
          ? html`<label class="field"><span>Estoque inicial</span><input name="initial_stock" inputmode="numeric" value="" placeholder="0"></label>`
          : html`<div class="field"><span>Estoque atual</span><div class="stock-now"><b>${p.stock_qty}</b> un.</div></div>`}
        <label class="field"><span>Avisar quando chegar a</span><input name="min_stock" inputmode="numeric" value="${p.min_stock}"></label>
      </div>
      ${isNew ? '' : html`<div class="row gap wrap">
        <button type="button" class="btn soft sm grow" data-action="mv" data-kind="entrada">${raw(icon.down)} Entrada</button>
        <button type="button" class="btn soft sm grow" data-action="mv" data-kind="saida">${raw(icon.up)} Saída</button>
        <button type="button" class="btn soft sm grow" data-action="mv" data-kind="ajuste">${raw(icon.sliders)} Contagem</button>
        <button type="button" class="btn soft sm grow" data-action="labels">${raw(icon.tag)} Etiqueta</button>
      </div>`}
      <details class="buy-box" ${p.supplier || p.supplier_code || (p.pack_size || 1) > 1 ? 'open' : ''}><summary>Compra e fornecedor <small class="muted">usado nas sugestões de compra</small></summary>
        <div class="grid-2">
          <label class="field"><span>Fornecedor</span><input name="supplier" maxlength="80" value="${p.supplier || ''}" list="suppliers" autocomplete="off" placeholder="Ex.: Tom Vivo"></label>
          <label class="field"><span>Cód. no fornecedor</span><input name="supplier_code" maxlength="40" value="${p.supplier_code || ''}" autocomplete="off"></label>
        </div>
        <label class="field"><span>Vem em caixa/pacote com</span><span class="with-btn"><input name="pack_size" inputmode="numeric" value="${p.pack_size || 1}" class="grow"><span class="unit">un.</span></span>
          <span class="hint">As sugestões de compra arredondam para caixas fechadas.</span></label>
        <datalist id="suppliers">${[...new Set(state.products.map((x) => x.supplier).filter(Boolean))].sort().map((b) => html`<option value="${b}">`)}</datalist>
      </details>
      <label class="field"><span>Descrição (aparece na vitrine)</span><textarea name="description" maxlength="600" placeholder="Acabamento, benefícios, modo de usar…">${p.description}</textarea></label>
      <div class="card pad" style="padding-block:4px">
        <label class="switch"><span>Mostrar na vitrine<small>Aparece no site enquanto houver estoque</small></span><input type="checkbox" name="show_in_catalog" ${p.show_in_catalog ? 'checked' : ''}></label>
        <label class="switch"><span>Destaque<small>Fica na faixa de destaques da vitrine</small></span><input type="checkbox" name="featured" ${p.featured ? 'checked' : ''}></label>
        ${isNew ? '' : html`<label class="switch"><span>Produto ativo<small>Desative para arquivar sem perder o histórico</small></span><input type="checkbox" name="active" ${p.active ? 'checked' : ''}></label>`}
      </div>
      ${isNew ? '' : html`<details class="history"><summary>Histórico de movimentações</summary><div data-history><div class="spinner"></div></div></details>`}
      <div class="sticky-foot"><button class="btn primary lg block" type="submit">${isNew ? 'Cadastrar produto' : 'Salvar alterações'}</button></div>
    </form>`,
  });

  const form = $('form', s.el); const f = form.elements;
  const marginEl = $('[data-margin]', s.el); const bcHint = $('[data-bc-hint]', s.el);
  const drawMargin = () => {
    const cost = parseMoney(f.cost_price.value) || 0; const price = parseMoney(f.sale_price.value) || 0; const promo = parseMoney(f.promo_price.value);
    const eff = promo && promo < price ? promo : price;
    if (!eff || !cost) { marginEl.textContent = ''; return; }
    const profit = eff - cost;
    marginEl.textContent = `Lucro por unidade: ${money(profit)} (${Math.round((profit / eff) * 100)}% do preço${promo && promo < price ? ' em promoção' : ''})`;
  };
  ['cost_price', 'sale_price', 'promo_price'].forEach((n) => f[n].addEventListener('input', drawMargin));
  drawMargin();

  const checkBarcode = async (suggest) => {
    const code = f.barcode.value.trim(); bcHint.textContent = '';
    if (!code) return true;
    const other = findByBarcode(code);
    if (other && other.id !== p.id) { bcHint.textContent = `Já usado em "${fullName(other)}".`; bcHint.style.color = 'var(--bad)'; return false; }
    bcHint.style.color = '';
    if (suggest && isNew && !f.name.value.trim()) {
      bcHint.textContent = 'Procurando dados do produto…';
      const sug = await suggestFromBarcode(code);
      if (sug && !f.name.value.trim()) {
        f.name.value = sug.name; if (!f.brand.value) f.brand.value = sug.brand;
        bcHint.textContent = 'Nome sugerido por base pública — confira antes de salvar.';
      } else bcHint.textContent = '';
    }
    return true;
  };
  f.barcode.addEventListener('change', () => checkBarcode(true));
  if (isNew && p.barcode) checkBarcode(true);

  // ---- Fotos -------------------------------------------------------
  const gallery = $('[data-gallery]', s.el); const photoHint = $('[data-photo-hint]', s.el);
  const drawPhotos = () => {
    $('[data-photo-count]', s.el).textContent = photos.length ? `(${photos.length} de ${MAX_PHOTOS})` : '';
    gallery.innerHTML = photos.map((ph, i) => html`<div class="gtile${i === 0 ? ' cover' : ''}">
        <img src="${ph.src}" alt="Foto ${i + 1}">
        ${i === 0 ? html`<span class="gbadge">Capa</span>` : html`<button type="button" class="gbtn star" data-gact="cover" data-i="${i}" aria-label="Usar a foto ${i + 1} como capa" title="Usar como capa">★</button>`}
        <button type="button" class="gbtn rm" data-gact="rm" data-i="${i}" aria-label="Remover a foto ${i + 1}" title="Remover">×</button>
      </div>`.s).join('')
      + (photos.length < MAX_PHOTOS ? html`<label class="gtile add"><input type="file" accept="image/*" multiple class="sr" data-photo-input aria-label="Adicionar fotos">
          ${raw(icon.camera)}<small>${photos.length ? 'Adicionar' : 'Adicionar fotos'}</small></label>`.s : '');
    if (!photoHint.dataset.busy) photoHint.textContent = photos.length ? 'A capa aparece na vitrine e nas listas. Toque em ★ para trocar.' : 'Tire na hora ou escolha da galeria. Fundo claro e boa luz deixam a vitrine bonita.';
  };
  const addFiles = (files) => {
    const imgs = [...files].filter((x) => !x.type || x.type.startsWith('image/'));
    if (!imgs.length) { if (files.length) toast('Escolha arquivos de imagem', 'err'); return; }
    const room = MAX_PHOTOS - photos.length;
    if (imgs.length > room) toast(room ? `Cabem só mais ${room} ${room === 1 ? 'foto' : 'fotos'} (máx. ${MAX_PHOTOS})` : `Máximo de ${MAX_PHOTOS} fotos`, 'err');
    imgs.slice(0, Math.max(0, room)).forEach((file) => photos.push({ src: URL.createObjectURL(file), file }));
    drawPhotos();
  };
  gallery.addEventListener('change', (e) => { if (e.target.matches('[data-photo-input]')) addFiles(e.target.files); });
  gallery.addEventListener('click', (e) => {
    const b = e.target.closest('[data-gact]'); if (!b) return;
    const i = Number(b.dataset.i); const [ph] = photos.splice(i, 1);
    if (b.dataset.gact === 'cover') { photos.unshift(ph); toast('Capa trocada'); } else if (ph.file) URL.revokeObjectURL(ph.src);
    drawPhotos();
  });
  // computador do balcão: arrastar arquivos ou colar uma imagem copiada
  gallery.addEventListener('dragover', (e) => { e.preventDefault(); gallery.classList.add('drop'); });
  gallery.addEventListener('dragleave', () => gallery.classList.remove('drop'));
  gallery.addEventListener('drop', (e) => { e.preventDefault(); gallery.classList.remove('drop'); addFiles(e.dataTransfer?.files || []); });
  s.el.addEventListener('paste', (e) => { const files = e.clipboardData?.files; if (files?.length) { e.preventDefault(); addFiles(files); } });
  drawPhotos();

  if (!isNew) {
    $('details.history', s.el).addEventListener('toggle', async (e) => {
      if (!e.target.open || e.target.dataset.loaded) return;
      e.target.dataset.loaded = '1';
      try {
        const rows = await q(db.from('stock_movements').select('*').eq('product_id', p.id).order('created_at', { ascending: false }).limit(30));
        $('[data-history]', s.el).innerHTML = rows.length ? rows.map((m) => movementRow(m, false).s).join('') : '<p class="muted small">Sem movimentações ainda.</p>';
      } catch { $('[data-history]', s.el).innerHTML = '<p class="muted small">Não foi possível carregar.</p>'; }
    });
  }

  s.el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-action]'); if (!b) return;
    const act = b.dataset.action;
    if (act === 'scan') { const code = await openScanner({ title: 'Código do produto' }); if (code) { f.barcode.value = code; checkBarcode(true); } }
    if (act === 'gen') {
      if (f.barcode.value.trim() && !(await confirmBox('Substituir o código atual por um código interno da loja?', { ok: 'Substituir' }))) return;
      await busy(b, async () => { f.barcode.value = await q(db.rpc('next_internal_barcode')); bcHint.style.color = ''; bcHint.textContent = 'Código interno gerado. Imprima a etiqueta e cole no produto.'; });
    }
    if (act === 'labels') {
      const { openLabels } = await import('./etiquetas.js');
      const cur = state.byId.get(p.id);
      if (f.barcode.value.trim() !== (cur?.barcode || '')) { toast('Salve o produto antes de imprimir a etiqueta', 'err'); return; }
      openLabels([{ product: cur, qty: Math.max(1, cur.stock_qty) }]);
    }
    if (act === 'new-cat') {
      const name = await askText({ title: 'Nova categoria', label: 'Nome da categoria', ok: 'Criar' });
      if (!name) return;
      await busy(b, async () => {
        const c = await q(db.from('categories').insert({ name, sort: (Math.max(0, ...state.categories.map((x) => x.sort)) + 10) }).select().single());
        await loadCategories();
        f.category_id.innerHTML = '<option value="">Sem categoria</option>' + state.categories.map((x) => html`<option value="${x.id}">${x.name}</option>`.s).join('');
        f.category_id.value = c.id; dataChanged('categories');
      });
    }
    if (act === 'mv') {
      const np = await openMovement({ kind: b.dataset.kind, product: state.byId.get(p.id) });
      if (np) { p.stock_qty = np.stock_qty; $('.stock-now b', s.el).textContent = np.stock_qty; if (b.dataset.kind === 'entrada') { f.cost_price.value = moneyInput(np.cost_price); drawMargin(); } }
    }
  });

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const btn = $('button[type=submit]', form);
    busy(btn, async () => {
      const name = f.name.value.trim(); const price = parseMoney(f.sale_price.value);
      if (!name) { f.name.focus(); throw new Error('Informe o nome do produto.'); }
      if (price === null) { f.sale_price.focus(); throw new Error('Informe o preço de venda.'); }
      if (!(await checkBarcode(false))) { f.barcode.focus(); throw new Error('Este código de barras já está em outro produto.'); }
      const promo = parseMoney(f.promo_price.value);
      if (promo !== null && promo >= price && promo > 0) throw new Error('A promoção precisa ser menor que o preço.');
      const pending = photos.filter((ph) => ph.file);
      try {
        for (const [n, ph] of pending.entries()) {
          photoHint.dataset.busy = '1'; photoHint.textContent = `Enviando foto ${n + 1} de ${pending.length}…`;
          ph.url = await uploadPhoto(ph.file); URL.revokeObjectURL(ph.src); ph.src = ph.url; delete ph.file;
        }
      } finally { delete photoHint.dataset.busy; drawPhotos(); }
      const images = photos.map((ph) => ph.url);
      const row = {
        name, barcode: f.barcode.value.trim() || null, brand: f.brand.value.trim(), shade: f.shade.value.trim(),
        description: f.description.value.trim(), category_id: f.category_id.value || null,
        cost_price: parseMoney(f.cost_price.value) || 0, sale_price: price, promo_price: promo || null,
        min_stock: parseQty(f.min_stock.value) ?? 1,
        supplier: f.supplier.value.trim(), supplier_code: f.supplier_code.value.trim(),
        pack_size: Math.min(1000, Math.max(1, parseQty(f.pack_size.value) || 1)), images, image_url: images[0] || null,
        show_in_catalog: f.show_in_catalog.checked, featured: f.featured.checked, active: isNew ? true : f.active.checked,
      };
      let saved;
      if (isNew) {
        saved = await q(db.from('products').insert(row).select().single());
        const qty = parseQty(f.initial_stock.value) || 0;
        if (qty > 0) await q(db.rpc('stock_move', { p_product_id: saved.id, p_kind: 'entrada', p_qty: qty, p_unit_cost: row.cost_price || null, p_reason: 'Estoque inicial' }));
      } else {
        saved = await q(db.from('products').update(row).eq('id', p.id).select().single());
      }
      const fresh = await refreshProduct(saved.id);
      const gone = original.filter((u) => !images.includes(u));
      if (gone.length) removePhotos(gone);
      dataChanged('products');
      toast(isNew ? 'Produto cadastrado' : 'Produto salvo');
      s.close(fresh);
    });
  });
  if (isNew && !p.barcode) setTimeout(() => f.name.focus(), 250);
  return s.closed.then((v) => { photos.forEach((ph) => ph.file && URL.revokeObjectURL(ph.src)); return v || null; });
}

// ---------------------------------------------------------------------
// Pergunta simples de texto
// ---------------------------------------------------------------------
export function askText({ title, label, value = '', ok = 'Salvar', type = 'text', inputmode = '', placeholder = '' }) {
  const s = sheet({
    title,
    body: html`<form class="stack"><label class="field"><span>${label}</span><input name="v" type="${type}" ${inputmode ? raw(`inputmode="${inputmode}"`) : ''} value="${value}" placeholder="${placeholder}" autocomplete="off" maxlength="120" required></label>
      <button class="btn primary block" type="submit">${ok}</button></form>`,
  });
  const form = $('form', s.el);
  form.addEventListener('submit', (e) => { e.preventDefault(); s.close(form.elements.v.value.trim()); });
  setTimeout(() => { form.elements.v.focus(); form.elements.v.select(); }, 200);
  return s.closed.then((v) => v || null);
}

// ---------------------------------------------------------------------
// Movimentação de estoque
// ---------------------------------------------------------------------
const REASONS = {
  entrada: ['Compra / reposição', 'Devolução de cliente', 'Bonificação do fornecedor', 'Outro'],
  saida: ['Avaria / quebra', 'Produto vencido', 'Uso próprio / mostruário', 'Brinde / cortesia', 'Outro'],
  ajuste: ['Contagem de estoque'],
};
const KIND_TITLE = { entrada: 'Entrada de estoque', saida: 'Saída de estoque', ajuste: 'Contagem de estoque' };

export async function openMovement({ kind = 'entrada', product = null } = {}) {
  const p = product || await pickProduct({ title: KIND_TITLE[kind] });
  if (!p) return null;
  const s = sheet({
    title: KIND_TITLE[kind],
    body: html`<form class="stack" novalidate>
      <div class="row gap mv-prod">${thumb(p)}<span class="grow"><strong>${fullName(p)}</strong><small class="muted" style="display:block">${p.brand || ' '}</small></span>${stockBadge(p)}</div>
      <div class="field"><span>${kind === 'ajuste' ? 'Quantidade contada na prateleira' : 'Quantidade'}</span>
        <div class="stepper big"><button type="button" data-step="-1" aria-label="Menos">${raw(icon.minus)}</button>
          <input name="qty" inputmode="numeric" value="${kind === 'ajuste' ? Math.max(0, p.stock_qty) : 1}" aria-label="Quantidade">
          <button type="button" data-step="1" aria-label="Mais">${raw(icon.plus)}</button></div></div>
      ${kind === 'entrada' ? html`<label class="field"><span>Custo por unidade</span><input name="cost" inputmode="decimal" value="${moneyInput(p.cost_price || '')}" placeholder="0,00"><span class="hint">O custo do produto passa a ser a média do estoque.</span></label>` : ''}
      ${REASONS[kind].length > 1 ? html`<label class="field"><span>Motivo</span><select name="reason">${REASONS[kind].map((r) => html`<option>${r}</option>`)}</select></label>` : ''}
      <label class="field"><span>Observação (opcional)</span><input name="note" maxlength="200" placeholder="${kind === 'entrada' ? 'Fornecedor, nota…' : ''}" autocomplete="off"></label>
      <p class="mv-result" data-result></p>
      <button class="btn primary lg block" type="submit">Confirmar</button>
    </form>`,
  });
  const form = $('form', s.el); const f = form.elements; const out = $('[data-result]', s.el);
  const draw = () => {
    const n = parseQty(f.qty.value);
    if (n === null) { out.textContent = ''; return; }
    const after = kind === 'entrada' ? p.stock_qty + n : kind === 'saida' ? p.stock_qty - n : n;
    const diff = after - p.stock_qty;
    out.innerHTML = html`Estoque: <b>${p.stock_qty}</b> → <b class="${after < 0 ? 'neg' : ''}">${after}</b> ${kind === 'ajuste' && diff ? html`<span class="muted">(${diff > 0 ? '+' : ''}${diff})</span>` : ''}`.s;
  };
  f.qty.addEventListener('input', draw);
  s.el.addEventListener('click', (e) => {
    const b = e.target.closest('[data-step]'); if (!b) return;
    const min = kind === 'ajuste' ? 0 : 1;
    f.qty.value = Math.max(min, (parseQty(f.qty.value) ?? 0) + Number(b.dataset.step)); draw();
  });
  draw();
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const qty = parseQty(f.qty.value);
      if (qty === null || (kind !== 'ajuste' && qty <= 0)) throw new Error('Informe a quantidade.');
      const r = await q(db.rpc('stock_move', {
        p_product_id: p.id, p_kind: kind, p_qty: qty,
        p_unit_cost: kind === 'entrada' ? parseMoney(f.cost.value) : null,
        p_reason: f.reason?.value || REASONS[kind][0], p_note: f.note.value.trim(),
      }));
      const fresh = await refreshProduct(p.id);
      dataChanged('products');
      toast(r.changed === false ? 'A contagem bateu com o sistema' : `Estoque atualizado: ${r.stock_after} un.`);
      s.close(fresh);
    });
  });
  return s.closed.then((v) => v || null);
}

export function movementRow(m, withProduct = true) {
  const p = state.byId.get(m.product_id);
  const up = m.qty_delta > 0;
  return html`<div class="mrow">
    <span class="mv-ic ${up ? 'up' : 'down'}">${raw(up ? icon.down : icon.up)}</span>
    <span class="grow">
      <strong class="clip">${withProduct ? (p ? fullName(p) : 'Produto removido') : (m.reason || KINDS[m.kind])}</strong>
      <small class="muted clip">${[withProduct ? (m.reason || KINDS[m.kind]) : KINDS[m.kind], m.note, m.author_name].filter(Boolean).join(' · ')}</small>
      <small class="muted">${fmtWhen(m.created_at)}</small>
    </span>
    <span class="right"><b class="${up ? 'pos' : 'neg'}">${up ? '+' : ''}${m.qty_delta}</b><small class="muted" style="display:block">saldo ${m.stock_after}</small></span>
  </div>`;
}

// ---------------------------------------------------------------------
// Venda: detalhe, comprovante e cancelamento
// ---------------------------------------------------------------------
export function receiptText(sale, items) {
  const st = state.settings || {};
  const lines = [
    `*${st.name || 'Florzinha'}* 🌸`,
    `Comprovante da venda nº ${sale.number}`,
    `${fmtDate(sale.created_at)} às ${fmtTime(sale.created_at)}`,
    '',
    ...items.map((i) => `${i.qty}x ${i.product_name} — ${money(i.total)}`),
    '',
  ];
  if (Number(sale.discount) > 0) lines.push(`Subtotal: ${money(sale.subtotal)}`, `Desconto: -${money(sale.discount)}`);
  lines.push(`*Total: ${money(sale.total)}*`, `Pagamento: ${paymentName(sale.payment_method)}`, '', 'Obrigada pela preferência! 💕');
  if (st.instagram) lines.push(`Instagram: @${String(st.instagram).replace(/^@/, '')}`);
  return lines.join('\n');
}

export async function openSale(saleId) {
  const s = sheet({ title: 'Venda', full: true, body: html`<div class="spinner"></div>` });
  let sale;
  const load = async () => {
    sale = await q(db.from('sales').select('*, sale_items(*)').eq('id', saleId).single());
    const items = sale.sale_items;
    const canceled = sale.status === 'cancelada';
    s.setTitle(`Venda nº ${sale.number}`);
    s.body.innerHTML = html`<div class="stack">
      <div class="row between"><span class="muted">${fmtDate(sale.created_at)} às ${fmtTime(sale.created_at)}${sale.seller_name ? ` · ${sale.seller_name}` : ''}</span>
        ${canceled ? html`<span class="badge bad">Cancelada</span>` : html`<span class="badge ok">Concluída</span>`}</div>
      <div class="card pad stack" style="gap:10px">
        ${items.map((i) => html`<div class="row gap"><span class="qty-pill">${i.qty}×</span><span class="grow">${i.product_name}<small class="muted" style="display:block">${money(i.unit_price)} cada</small></span><b>${money(i.total)}</b></div>`)}
        <hr>
        ${Number(sale.discount) > 0 ? html`<div class="row between muted"><span>Subtotal</span><span>${money(sale.subtotal)}</span></div><div class="row between muted"><span>Desconto</span><span>-${money(sale.discount)}</span></div>` : ''}
        <div class="row between total-line"><span>Total</span><b>${money(sale.total)}</b></div>
        <div class="row between muted"><span>Pagamento</span><span>${paymentName(sale.payment_method)}${sale.change_due > 0 ? ` · troco ${money(sale.change_due)}` : ''}</span></div>
        ${isOwner() ? html`<div class="row between muted"><span>Lucro bruto</span><span>${money(sale.total - sale.cost_total)}</span></div>` : ''}
      </div>
      ${sale.customer_name || sale.customer_phone ? html`<div class="card pad"><span class="label">Cliente</span><div>${[sale.customer_name, sale.customer_phone].filter(Boolean).join(' · ')}</div></div>` : ''}
      ${sale.note ? html`<div class="card pad"><span class="label">Observação</span><div>${sale.note}</div></div>` : ''}
      ${canceled ? html`<div class="card pad"><span class="label">Cancelamento</span><div>${[sale.canceled_by, sale.canceled_at ? fmtWhen(sale.canceled_at) : '', sale.cancel_reason].filter(Boolean).join(' · ')}</div></div>` : ''}
      ${canceled ? '' : html`<div class="row gap"><button class="btn soft grow" data-action="print">${raw(icon.print)} Imprimir</button><a class="btn whats grow" target="_blank" rel="noopener" href="${waLink(sale.customer_phone, receiptText(sale, items))}">${raw(icon.whats)} WhatsApp</a></div>
        <button class="btn danger-soft block" data-action="cancel">Cancelar venda e devolver ao estoque</button>`}
    </div>`.s;
  };
  s.el.addEventListener('click', async (e) => {
    if (e.target.closest('[data-action=print]') && sale) { try { printReceipt(sale); } catch (err) { toast(err.message, 'err'); } return; }
    const b = e.target.closest('[data-action=cancel]'); if (!b) return;
    const reason = await askText({ title: `Cancelar venda nº ${sale.number}`, label: 'Motivo do cancelamento', ok: 'Cancelar a venda', placeholder: 'Ex.: cliente desistiu' });
    if (reason === null) return;
    await busy(b, async () => {
      await q(db.rpc('cancel_sale', { p_sale_id: saleId, p_reason: reason }));
      await Promise.all(sale.sale_items.filter((i) => i.product_id).map((i) => refreshProduct(i.product_id)));
      dataChanged('sales'); toast('Venda cancelada; itens devolvidos ao estoque');
      await load();
    });
  });
  try { await load(); } catch (e) { s.body.innerHTML = '<p class="muted">Não foi possível carregar a venda.</p>'; console.error(e); }
  return s.closed;
}

