// Núcleo da gestão: conexão, dados em memória e regras compartilhadas.
import { CONFIG } from '../config.js';
import { norm, html } from '../lib.js';

export const configured = Boolean(CONFIG.supabaseUrl && CONFIG.supabaseKey);
export const db = configured
  ? window.supabase.createClient(CONFIG.supabaseUrl, CONFIG.supabaseKey, { auth: { storageKey: 'florzinha-gestao' } })
  : null;

export const state = {
  me: null,            // { role, name, email }
  settings: null,
  cash: null,         // caixa aberto (ou null)
  categories: [],
  products: [],
  byId: new Map(),
  byBarcode: new Map(),
};
export const isOwner = () => state.me?.role === 'dono';

/** Desembrulha a resposta do Supabase, lançando o erro se houver. */
export async function q(promise) {
  const { data, error } = await promise;
  if (error) throw error;
  return data;
}
/** Busca todas as linhas, paginando de 1000 em 1000 (limite da API). */
export async function fetchAll(build) {
  const out = []; const size = 1000;
  for (let from = 0; ; from += size) {
    const rows = await q(build().range(from, from + size - 1));
    out.push(...rows);
    if (rows.length < size) break;
  }
  return out;
}

function indexProducts() {
  state.products.sort((a, b) => a.name.localeCompare(b.name, 'pt-BR') || a.shade.localeCompare(b.shade, 'pt-BR'));
  state.byId = new Map(state.products.map((p) => [p.id, p]));
  state.byBarcode = new Map(state.products.filter((p) => p.barcode).map((p) => [p.barcode, p]));
}
export async function loadProducts() {
  state.products = await fetchAll(() => db.from('products').select('*').order('id'));
  indexProducts();
}
export async function loadCategories() {
  state.categories = await q(db.from('categories').select('*').order('sort').order('name'));
}
export async function loadSettings() {
  state.settings = await q(db.from('store_settings').select('*').single());
}
export async function loadCash() {
  state.cash = await q(db.from('cash_sessions').select('*').eq('status', 'aberto').maybeSingle());
  return state.cash;
}
export const loadBase = () => Promise.all([loadProducts(), loadCategories(), loadSettings(), loadCash()]);

/** Recarrega um produto só (depois de venda/movimentação/edição). */
export async function refreshProduct(id) {
  const p = await q(db.from('products').select('*').eq('id', id).maybeSingle());
  state.products = state.products.filter((x) => x.id !== id);
  if (p) state.products.push(p);
  indexProducts();
  return p;
}

export const categoryName = (id) => state.categories.find((c) => c.id === id)?.name || '';
export const fullName = (p) => (p.shade ? `${p.name} · ${p.shade}` : p.name);

/** Acha produto pelo código lido; tolera zero à esquerda (UPC-A lido como EAN-13). */
export function findByBarcode(code) {
  const c = String(code || '').trim();
  if (!c) return null;
  return state.byBarcode.get(c) || state.byBarcode.get(c.replace(/^0+/, '')) || state.byBarcode.get('0' + c) || null;
}

export function searchProducts(term, { includeArchived = false, limit = 60 } = {}) {
  const t = norm(term).trim();
  let list = includeArchived ? state.products : state.products.filter((p) => p.active);
  if (t) {
    const words = t.split(/\s+/);
    list = list.filter((p) => {
      const hay = norm(`${p.name} ${p.shade} ${p.brand} ${p.barcode || ''}`);
      return words.every((w) => hay.includes(w));
    });
  }
  return limit ? list.slice(0, limit) : list;
}

export const stockLevel = (p) => (p.stock_qty <= 0 ? 'out' : p.stock_qty <= p.min_stock ? 'low' : 'ok');
export function stockBadge(p) {
  const lv = stockLevel(p);
  if (lv === 'out') return html`<span class="badge bad">${p.stock_qty < 0 ? `${p.stock_qty} un.` : 'Esgotado'}</span>`;
  if (lv === 'low') return html`<span class="badge warn">${p.stock_qty} un. · baixo</span>`;
  return html`<span class="badge ok">${p.stock_qty} un.</span>`;
}

export const PAYMENTS = [['pix', 'Pix'], ['dinheiro', 'Dinheiro'], ['debito', 'Débito'], ['credito', 'Crédito'], ['outro', 'Outro']];
export const paymentName = (k) => PAYMENTS.find(([key]) => key === k)?.[1] || k;

export const KINDS = { entrada: 'Entrada', saida: 'Saída', ajuste: 'Ajuste', venda: 'Venda', cancelamento: 'Cancelamento' };

export const MAX_PHOTOS = 6;

/** Reduz a foto (máx. 1200 px) e envia ao bucket público; devolve a URL. */
export async function uploadPhoto(file) {
  if (file.type && !file.type.startsWith('image/')) throw new Error(`"${file.name}" não é uma imagem.`);
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((ok, fail) => {
      const im = new Image(); im.onload = () => ok(im);
      im.onerror = () => fail(new Error('Não consegui ler esta imagem. Tente outra foto.')); im.src = url;
    });
    const scale = Math.min(1, 1200 / Math.max(img.naturalWidth, img.naturalHeight));
    const cv = document.createElement('canvas');
    cv.width = Math.round(img.naturalWidth * scale); cv.height = Math.round(img.naturalHeight * scale);
    const cx = cv.getContext('2d'); cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
    cx.drawImage(img, 0, 0, cv.width, cv.height);
    const blob = await new Promise((ok) => cv.toBlob(ok, 'image/jpeg', 0.84));
    if (!blob) throw new Error('Não consegui preparar a imagem.');
    const path = `${new Date().getFullYear()}/${crypto.randomUUID()}.jpg`;
    await q(db.storage.from('produtos').upload(path, blob, { contentType: 'image/jpeg', cacheControl: '31536000' }));
    return db.storage.from('produtos').getPublicUrl(path).data.publicUrl;
  } finally { URL.revokeObjectURL(url); }
}

/** Apaga do armazenamento fotos que deixaram de ser usadas (melhor esforço). */
export async function removePhotos(urls) {
  const mark = '/storage/v1/object/public/produtos/';
  const paths = urls.map((u) => (u || '').split(mark)[1]).filter(Boolean).map((x) => decodeURIComponent(x.split('?')[0]));
  if (!paths.length) return;
  const { error } = await db.storage.from('produtos').remove(paths);
  if (error) console.warn('fotos não apagadas', error);
}

/** Endereço da vitrine (a gestão fica em /admin/). */
export const storefrontUrl = () => new URL('../', location.href.split('#')[0]).href;

// Pequeno barramento para as telas saberem quando os dados mudaram.
const listeners = new Set();
export const onDataChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
export const dataChanged = (what = 'products') => listeners.forEach((fn) => { try { fn(what); } catch (e) { console.error(e); } });
