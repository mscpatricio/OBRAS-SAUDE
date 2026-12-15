// Tela "Produtos": catálogo interno com busca, filtros e cadastro.
import { html, raw, $, icon, toast, confirmBox, debounce } from '../lib.js';
import { openScanner } from '../scanner.js';
import { state, findByBarcode, searchProducts, stockLevel } from './core.js';
import { openProductForm, productRow } from './forms.js';

let root = null;
const view = { term: '', cat: '', status: 'ativos' };

const STATUS = [['ativos', 'Ativos'], ['baixo', 'Estoque baixo'], ['esgotados', 'Esgotados'], ['oculto', 'Fora da vitrine'], ['semfoto', 'Sem foto'], ['arquivados', 'Arquivados']];

function filtered() {
  let list = searchProducts(view.term, { includeArchived: true, limit: 0 });
  if (view.cat) list = list.filter((p) => p.category_id === view.cat);
  switch (view.status) {
    case 'baixo': return list.filter((p) => p.active && stockLevel(p) === 'low');
    case 'esgotados': return list.filter((p) => p.active && stockLevel(p) === 'out');
    case 'oculto': return list.filter((p) => p.active && !p.show_in_catalog);
    case 'semfoto': return list.filter((p) => p.active && !p.image_url);
    case 'arquivados': return list.filter((p) => !p.active);
    default: return list.filter((p) => p.active);
  }
}

function draw() {
  if (!root?.isConnected) return;
  const list = filtered();
  $('[data-cats]', root).innerHTML = html`<button class="chip" data-cat="" aria-pressed="${!view.cat}">Todas</button>
    ${state.categories.filter((c) => state.products.some((p) => p.category_id === c.id)).map((c) => html`<button class="chip" data-cat="${c.id}" aria-pressed="${view.cat === c.id}">${c.name}</button>`)}`.s;
  const noPhoto = state.products.filter((p) => p.active && p.show_in_catalog && !p.image_url).length;
  $('[data-tip]', root).innerHTML = noPhoto && view.status !== 'semfoto'
    ? html`<div class="photo-tip">${raw(icon.camera)}<span><b>${noPhoto}</b> ${noPhoto === 1 ? 'produto da vitrine está' : 'produtos da vitrine estão'} sem foto</span><button class="btn soft sm" data-action="nophoto">Ver</button></div>`.s : '';
  $('[data-count]', root).textContent = `${list.length} ${list.length === 1 ? 'produto' : 'produtos'}`;
  const shown = list.slice(0, 300);
  $('[data-list]', root).innerHTML = shown.length
    ? shown.map((p) => productRow(p, { action: 'edit' }).s).join('') + (list.length > shown.length ? `<p class="muted small" style="text-align:center;padding:12px">Mostrando 300 de ${list.length}. Use a busca para refinar.</p>` : '')
    : state.products.length ? html`<div class="empty"><p>Nenhum produto com estes filtros.</p></div>`.s
      : html`<div class="empty"><span class="bloom">${raw(icon.tag)}</span><h3>Cadastre o primeiro produto</h3><p>Toque em <b>Novo</b>, leia o código de barras da embalagem e informe preço e quantidade.</p></div>`.s;
}

export function mount(el) {
  root = el;
  el.innerHTML = html`
    <div class="view-head">
      <div class="row gap">
        <label class="search grow">${raw(icon.search)}<input type="search" data-search value="${view.term}" placeholder="Buscar produto" autocomplete="off" enterkeyhint="search"></label>
        <button class="btn soft" data-action="scan" aria-label="Localizar pelo código de barras">${raw(icon.scan)}</button>
        <button class="btn primary" data-action="new">${raw(icon.plus)} Novo</button>
      </div>
      <div class="chips" data-cats></div>
      <div data-tip></div>
      <div class="row between">
        <small class="muted" data-count></small>
        <span class="row gap"><button class="btn ghost sm" data-action="labels">${raw(icon.tag)} Etiquetas</button>
        <label class="mini-select"><span class="sr">Situação</span><select data-status>${STATUS.map(([k, n]) => html`<option value="${k}" ${view.status === k ? 'selected' : ''}>${n}</option>`)}</select></label></span>
      </div>
    </div>
    <div class="plist card" data-list></div>`.s;
  const input = $('[data-search]', el);
  input.addEventListener('input', debounce(() => { view.term = input.value; draw(); }, 120));
  $('[data-status]', el).addEventListener('change', (e) => { view.status = e.target.value; draw(); });
  el.addEventListener('click', async (e) => {
    const c = e.target.closest('[data-cat]'); if (c) { view.cat = c.dataset.cat; draw(); return; }
    const b = e.target.closest('[data-action]'); if (!b) return;
    if (b.dataset.action === 'nophoto') { view.status = 'semfoto'; $('[data-status]', el).value = 'semfoto'; draw(); return; }
    if (b.dataset.action === 'new') { await openProductForm({}); draw(); }
    if (b.dataset.action === 'labels') { const { openLabels } = await import('./etiquetas.js'); await openLabels(); draw(); }
    if (b.dataset.action === 'edit') { await openProductForm(state.byId.get(b.dataset.id)); draw(); }
    if (b.dataset.action === 'scan') {
      const code = await openScanner({ title: 'Localizar produto' });
      if (!code) return;
      const p = findByBarcode(code);
      if (p) { await openProductForm(p); } else if (await confirmBox(`O código ${code} ainda não está cadastrado.`, { title: 'Produto novo', ok: 'Cadastrar agora' })) { await openProductForm({ barcode: code }); } else toast('Código não cadastrado', 'err');
      draw();
    }
  });
  draw();
}
export const refresh = () => draw();
