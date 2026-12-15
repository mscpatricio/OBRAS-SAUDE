// Vitrine pública: lista o que está em estoque e monta o pedido pelo WhatsApp.
import { CONFIG } from './config.js';
import { html, raw, $, icon, sheet, toast, money, thumb, norm, debounce, priceOf, hasPromo, waLink, store, FLOWER } from './lib.js';

const el = (id) => document.getElementById(id);
const BAG_KEY = 'florzinha-sacola';
const data = { settings: null, categories: [], products: [], byId: new Map() };
const view = { term: '', cat: '', sort: 'novos' };
/** @type {Record<string, number>} */
let bag = store.get(BAG_KEY, {});

const fullName = (p) => (p.shade ? `${p.name} (${p.shade})` : p.name);
const soldOut = (p) => p.availability === 'esgotado';
const showPrices = () => data.settings?.show_prices !== false;

function fail(title, text) {
  el('grade').innerHTML = html`<div class="empty"><span class="bloom">${raw(FLOWER)}</span><h3>${title}</h3><p>${text}</p></div>`.s;
  el('contagem').textContent = '';
}

async function load() {
  if (!CONFIG.supabaseUrl || !CONFIG.supabaseKey) { fail('Vitrine em preparação', 'Em breve os produtos da Florzinha aparecem aqui.'); return; }
  // cliente só de leitura: nunca usa a sessão da gestão
  const db = window.supabase.createClient(CONFIG.supabaseUrl, CONFIG.supabaseKey, { auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false, storageKey: 'florzinha-vitrine' } });
  const cols = 'id,name,brand,shade,description,category_id,sale_price,promo_price,image_url,images,featured,availability,created_at';
  const all = async () => {
    const out = [];
    for (let from = 0; ; from += 1000) {
      const { data: rows, error } = await db.from('products').select(cols).order('created_at', { ascending: false }).order('id').range(from, from + 999);
      if (error) throw error;
      out.push(...rows); if (rows.length < 1000) break;
    }
    return out;
  };
  try {
    const [st, cats, prods] = await Promise.all([db.from('store_settings').select('*').single(), db.from('categories').select('id,name,sort').order('sort').order('name'), all()]);
    if (st.error) throw st.error; if (cats.error) throw cats.error;
    data.settings = st.data; data.categories = cats.data;
    data.products = prods.filter((p) => data.settings.show_sold_out || !soldOut(p));
    data.byId = new Map(data.products.map((p) => [p.id, p]));
  } catch (e) {
    console.error(e); fail('Não foi possível carregar', 'Confira sua conexão e atualize a página.'); return;
  }
  // tira da sacola o que saiu da vitrine
  Object.keys(bag).forEach((id) => { const p = data.byId.get(id); if (!p || soldOut(p)) delete bag[id]; });
  store.set(BAG_KEY, bag);
  drawStore(); drawFilters(); drawGrid(); drawBagCount();
}

function drawStore() {
  const st = data.settings;
  document.title = `${st.name}${st.tagline ? ` · ${st.tagline}` : ''}`;
  if (st.tagline) el('frase').textContent = st.tagline;
  if (st.announcement) { el('aviso').textContent = st.announcement; el('aviso').hidden = false; }
  if (st.whatsapp) { const a = el('hero-whats'); a.href = waLink(st.whatsapp, `Olá, ${st.name}! Vim pela vitrine.`); a.hidden = false; }
  el('contatos').innerHTML = html`
    ${st.whatsapp ? html`<li>${raw(icon.whats)}<a href="${waLink(st.whatsapp)}" target="_blank" rel="noopener">${st.whatsapp}</a></li>` : ''}
    ${st.instagram ? html`<li>${raw(icon.insta)}<a href="https://instagram.com/${encodeURIComponent(st.instagram.replace(/^@/, ''))}" target="_blank" rel="noopener">@${st.instagram.replace(/^@/, '')}</a></li>` : ''}
    ${st.address ? html`<li>${raw(icon.pin)}<span>${st.address}</span></li>` : ''}
    ${st.hours ? html`<li>${raw(icon.clock)}<span>${st.hours}</span></li>` : ''}`.s;
}

function priceBlock(p) {
  if (!showPrices()) return html`<span class="price"><b>Consulte</b></span>`;
  return html`<span class="price ${hasPromo(p) ? 'promo' : ''}">${hasPromo(p) ? html`<s>${money(p.sale_price)}</s>` : ''}<b>${money(priceOf(p))}</b></span>`;
}
function tags(p) {
  const off = hasPromo(p) ? Math.round((1 - priceOf(p) / p.sale_price) * 100) : 0;
  return html`<span class="tags">
    ${soldOut(p) ? html`<span class="badge grey">Esgotado</span>` : ''}
    ${off >= 5 && showPrices() ? html`<span class="badge dark">-${off}%</span>` : ''}
    ${p.availability === 'ultimas' ? html`<span class="badge warn">Últimas unidades</span>` : ''}</span>`;
}
const card = (p) => html`
  <article class="pcard ${soldOut(p) ? 'off' : ''}" data-id="${p.id}">
    <button class="pcard-open" data-open aria-label="Ver ${fullName(p)}">
      <span class="pic">${thumb(p)}${p.images?.[1] ? html`<img class="thumb alt" src="${p.images[1]}" alt="" loading="lazy" decoding="async">` : ''}${tags(p)}</span>
      <span class="info"><span class="brandname">${p.brand}</span><h3>${p.name}</h3><span class="shade">${p.shade || ' '}</span></span>
    </button>
    <div class="buy">${priceBlock(p)}
      ${soldOut(p) ? '' : html`<button class="add ${bag[p.id] ? 'in' : ''}" data-add aria-label="Adicionar ${fullName(p)} à sacola">${raw(bag[p.id] ? icon.check : icon.plus)}</button>`}</div>
  </article>`;

function drawFilters() {
  const used = data.categories.filter((c) => data.products.some((p) => p.category_id === c.id));
  el('categorias').innerHTML = used.length ? html`<button class="chip" data-cat="" aria-pressed="${!view.cat}">Tudo</button>
    ${used.map((c) => html`<button class="chip" data-cat="${c.id}" aria-pressed="${view.cat === c.id}">${c.name}</button>`)}`.s : '';
}

function drawGrid() {
  let list = data.products;
  if (view.cat) list = list.filter((p) => p.category_id === view.cat);
  const t = norm(view.term).trim();
  if (t) { const words = t.split(/\s+/); list = list.filter((p) => { const hay = norm(`${p.name} ${p.shade} ${p.brand} ${p.description}`); return words.every((w) => hay.includes(w)); }); }
  const sorted = [...list];
  if (view.sort === 'menor') sorted.sort((a, b) => priceOf(a) - priceOf(b));
  if (view.sort === 'maior') sorted.sort((a, b) => priceOf(b) - priceOf(a));
  if (view.sort === 'az') sorted.sort((a, b) => a.name.localeCompare(b.name, 'pt-BR'));
  sorted.sort((a, b) => soldOut(a) - soldOut(b));

  const feat = data.products.filter((p) => p.featured && !soldOut(p));
  el('destaques').hidden = !feat.length || Boolean(t) || Boolean(view.cat);
  el('lista-destaques').innerHTML = feat.map((p) => card(p).s).join('');
  el('contagem').textContent = data.products.length ? `${sorted.length} ${sorted.length === 1 ? 'produto disponível' : 'produtos disponíveis'}` : '';
  if (!data.products.length) { fail('Novidades chegando', 'Estamos repondo o estoque. Volte em breve!'); return; }
  el('grade').innerHTML = sorted.length ? sorted.map((p) => card(p).s).join('')
    : html`<div class="empty"><h3>Nada encontrado</h3><p>Tente outra palavra ou veja todas as categorias.</p><button class="btn soft" data-clear>Limpar filtros</button></div>`.s;
}

function drawBagCount() {
  const n = Object.values(bag).reduce((a, b) => a + b, 0);
  const b = el('sacola-qtd'); b.textContent = n; b.hidden = !n;
}
function setBag(id, qty) {
  if (qty <= 0) delete bag[id]; else bag[id] = Math.min(qty, 20);
  store.set(BAG_KEY, bag); drawBagCount();
  document.querySelectorAll(`.pcard[data-id="${id}"] [data-add]`).forEach((b) => { b.classList.toggle('in', Boolean(bag[id])); b.innerHTML = bag[id] ? icon.check : icon.plus; });
}
function addToBag(p, qty = 1) {
  setBag(p.id, (bag[p.id] || 0) + qty);
  const btn = el('abrir-sacola'); btn.classList.remove('bump'); void btn.offsetWidth; btn.classList.add('bump');
  toast(`${p.name} na sacola`);
}

/** Fotos do produto: uma só, ou galeria deslizável com pontinhos. */
function gallery(p) {
  const imgs = (p.images?.length ? p.images : [p.image_url]).filter(Boolean);
  if (imgs.length < 2) return html`<div class="pic">${thumb(p)}${tags(p)}</div>`;
  return html`<div class="pic gal">
    <div class="gal-track" data-track tabindex="0" aria-label="Fotos de ${p.name}">${imgs.map((u, i) => html`<img class="thumb" src="${u}" alt="${p.name} — foto ${i + 1} de ${imgs.length}" ${i ? 'loading=lazy' : ''} decoding="async">`)}</div>
    ${tags(p)}
    <button class="gal-nav prev" data-nav="-1" aria-label="Foto anterior">‹</button><button class="gal-nav next" data-nav="1" aria-label="Próxima foto">›</button>
    <div class="dots">${imgs.map((_, i) => html`<button data-dot="${i}" aria-label="Foto ${i + 1}" aria-current="${i === 0}"></button>`)}</div>
  </div>`;
}

function openProduct(p) {
  let qty = 1; const st = data.settings;
  const s = sheet({
    title: p.brand || st.name, cls: 'pview', full: true,
    body: html`${gallery(p)}
      <div class="stack">
        <div><h3>${p.name}</h3>${p.shade ? html`<p class="muted">Cor / tom: ${p.shade}</p>` : ''}</div>
        ${priceBlock(p)}
        ${p.description ? html`<p class="desc">${p.description}</p>` : ''}
        ${soldOut(p) ? html`<p class="badge grey" style="justify-self:start">Esgotado no momento</p>
          ${st.whatsapp ? html`<a class="btn whats block" target="_blank" rel="noopener" href="${waLink(st.whatsapp, `Olá! O produto "${fullName(p)}" vai voltar ao estoque?`)}">${raw(icon.whats)} Avise-me quando chegar</a>` : ''}`
          : html`<div class="row gap"><div class="qty"><button data-q="-1" aria-label="Menos">${raw(icon.minus)}</button><span data-qty>1</span><button data-q="1" aria-label="Mais">${raw(icon.plus)}</button></div>
            <button class="btn primary lg grow" data-buy>Adicionar à sacola</button></div>
          ${st.whatsapp ? html`<a class="btn ghost block" target="_blank" rel="noopener" href="${waLink(st.whatsapp, `Olá! Tenho uma dúvida sobre "${fullName(p)}".`)}">${raw(icon.whats)} Tirar dúvida no WhatsApp</a>` : ''}`}
      </div>`,
  });
  const track = $('[data-track]', s.el);
  if (track) {
    const dots = [...s.el.querySelectorAll('[data-dot]')];
    const at = () => Math.round(track.scrollLeft / track.clientWidth);
    const go = (i) => track.scrollTo({ left: Math.max(0, Math.min(dots.length - 1, i)) * track.clientWidth, behavior: 'smooth' });
    track.addEventListener('scroll', () => { const i = at(); dots.forEach((d, n) => d.setAttribute('aria-current', String(n === i))); }, { passive: true });
    s.el.addEventListener('click', (e) => {
      const d = e.target.closest('[data-dot]'); if (d) go(Number(d.dataset.dot));
      const n = e.target.closest('[data-nav]'); if (n) go(at() + Number(n.dataset.nav));
    });
    track.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); go(at() + (e.key === 'ArrowRight' ? 1 : -1)); } });
  }
  s.el.addEventListener('click', (e) => {
    const q = e.target.closest('[data-q]');
    if (q) { qty = Math.max(1, Math.min(20, qty + Number(q.dataset.q))); $('[data-qty]', s.el).textContent = qty; }
    if (e.target.closest('[data-buy]')) { s.close(); addToBag(p, qty); }
  });
}

function orderText(lines, total, name) {
  const out = [`Olá, ${data.settings.name}! 🌸 Quero fazer um pedido:`, '',
    ...lines.map((l) => `• ${l.qty}x ${fullName(l.p)}${showPrices() ? ` — ${money(l.qty * priceOf(l.p))}` : ''}`)];
  const tail = [showPrices() ? `Total: ${money(total)}` : '', name ? `Nome: ${name}` : ''].filter(Boolean);
  if (tail.length) out.push('', ...tail);
  return out.join('\n');
}

function openBag() {
  const st = data.settings;
  const s = sheet({ title: 'Sua sacola', full: true, body: '' });
  const draw = () => {
    const lines = Object.entries(bag).map(([id, qty]) => ({ p: data.byId.get(id), qty })).filter((l) => l.p);
    const total = lines.reduce((a, l) => a + l.qty * priceOf(l.p), 0);
    const name = $('[name=cliente]', s.el)?.value || store.get('florzinha-nome', '');
    s.body.innerHTML = lines.length ? html`
      <div>${lines.map((l) => html`<div class="bline" data-id="${l.p.id}">${thumb(l.p)}
        <span class="grow"><strong class="clip">${l.p.name}</strong><small class="muted clip">${[l.p.shade, showPrices() ? money(priceOf(l.p)) : ''].filter(Boolean).join(' · ')}</small></span>
        <div class="qty"><button data-q="-1" aria-label="Menos">${raw(l.qty === 1 ? icon.trash : icon.minus)}</button><span>${l.qty}</span><button data-q="1" aria-label="Mais">${raw(icon.plus)}</button></div></div>`)}</div>
      ${showPrices() ? html`<div class="bag-total"><span>Total</span><b>${money(total)}</b></div>` : ''}
      <div class="stack" style="margin-top:12px">
        <label class="field"><span>Seu nome (opcional)</span><input name="cliente" maxlength="60" autocomplete="given-name" value="${name}"></label>
        ${st?.whatsapp ? html`<a class="btn whats lg block" data-send target="_blank" rel="noopener" href="${waLink(st.whatsapp, orderText(lines, total, name))}">${raw(icon.whats)} Enviar pedido pelo WhatsApp</a>
          <p class="muted small" style="text-align:center">A loja confirma a disponibilidade e combina pagamento e entrega com você.</p>`
          : html`<p class="muted" style="text-align:center">Mostre esta lista na loja para separar seus produtos.</p>`}
        <button class="link-btn" data-empty style="justify-self:center">Esvaziar sacola</button>
      </div>`.s : html`<div class="empty"><span class="bloom">${raw(FLOWER)}</span><h3>Sua sacola está vazia</h3><p>Toque no <b>+</b> dos produtos para montar seu pedido.</p><button class="btn primary" data-close>Ver produtos</button></div>`.s;
  };
  s.el.addEventListener('click', (e) => {
    const q = e.target.closest('[data-q]');
    if (q) { const id = q.closest('[data-id]').dataset.id; setBag(id, (bag[id] || 0) + Number(q.dataset.q)); draw(); }
    if (e.target.closest('[data-empty]')) { Object.keys(bag).forEach((id) => setBag(id, 0)); draw(); }
  });
  s.el.addEventListener('input', (e) => {
    if (e.target.name !== 'cliente') return;
    store.set('florzinha-nome', e.target.value.trim());
    const a = $('[data-send]', s.el); if (!a) return;
    const lines = Object.entries(bag).map(([id, qty]) => ({ p: data.byId.get(id), qty })).filter((l) => l.p);
    a.href = waLink(st.whatsapp, orderText(lines, lines.reduce((x, l) => x + l.qty * priceOf(l.p), 0), e.target.value.trim()));
  });
  draw();
}

document.addEventListener('click', (e) => {
  const cardEl = e.target.closest('.pcard'); const p = cardEl && data.byId.get(cardEl.dataset.id);
  if (p && e.target.closest('[data-add]')) { addToBag(p); return; }
  if (p && e.target.closest('[data-open]')) { openProduct(p); return; }
  const c = e.target.closest('[data-cat]');
  if (c) { view.cat = c.dataset.cat; drawFilters(); drawGrid(); return; }
  if (e.target.closest('[data-clear]')) { view.cat = ''; view.term = ''; el('busca').value = ''; drawFilters(); drawGrid(); }
});
el('abrir-sacola').addEventListener('click', openBag);
el('busca').addEventListener('input', debounce(() => { view.term = el('busca').value; drawGrid(); }, 140));
el('ordem').addEventListener('change', (e) => { view.sort = e.target.value; drawGrid(); });
load();
