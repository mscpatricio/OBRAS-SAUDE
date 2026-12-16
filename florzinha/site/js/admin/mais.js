// Tela "Mais": vitrine, dados da loja, categorias, equipe, exportações e conta.
import { html, raw, $, icon, toast, busy, confirmBox, downloadCSV, fmtDate, fmtTime, dayKey } from '../lib.js';
import { db, q, state, fetchAll, isOwner, loadCategories, loadSettings, dataChanged, storefrontUrl, categoryName, paymentName, KINDS } from './core.js';
import { askText } from './forms.js';
import { PAPERS, printPrefs, setPrintPrefs, printReceipt } from './print.js';

let root = null;

function draw() {
  if (!root?.isConnected) return;
  const st = state.settings; const me = state.me; const owner = isOwner(); const pp = printPrefs();
  root.innerHTML = html`
    <section class="card pad me-card">
      <span class="avatar">${(me.name || me.email || '?').slice(0, 1).toUpperCase()}</span>
      <span class="grow"><strong>${me.name || 'Sem nome'}</strong><small class="muted clip" style="display:block">${me.email} · ${owner ? 'Dona da loja' : 'Equipe'}</small></span>
      <button class="btn ghost sm" data-action="rename">${raw(icon.edit)} Nome</button>
    </section>

    <section class="card pad stack">
      <div class="row gap"><span class="tile-ic">${raw(icon.store)}</span><span class="grow"><strong>Vitrine online</strong><small class="muted" style="display:block">Mostra aos clientes o que está em estoque</small></span></div>
      <div class="row gap wrap">
        <a class="btn soft grow" href="${storefrontUrl()}" target="_blank" rel="noopener">Abrir vitrine</a>
        <button class="btn primary grow" data-action="share">${raw(icon.share)} Compartilhar</button>
      </div>
    </section>

    ${owner ? html`<section class="card pad">
      <h3 class="card-title">Dados da loja</h3>
      <form class="stack" data-form="settings">
        <label class="field"><span>Nome da loja</span><input name="name" maxlength="60" value="${st.name}" required></label>
        <label class="field"><span>Frase de apresentação</span><input name="tagline" maxlength="90" value="${st.tagline}"></label>
        <div class="grid-2">
          <label class="field"><span>WhatsApp (com DDD)</span><input name="whatsapp" inputmode="tel" maxlength="20" value="${st.whatsapp}" placeholder="(85) 99999-0000"></label>
          <label class="field"><span>Instagram</span><input name="instagram" maxlength="40" value="${st.instagram}" placeholder="@florzinha" autocapitalize="off"></label>
        </div>
        <label class="field"><span>Endereço</span><input name="address" maxlength="140" value="${st.address}"></label>
        <label class="field"><span>Horário de atendimento</span><input name="hours" maxlength="90" value="${st.hours}" placeholder="Seg a sáb, 9h às 18h"></label>
        <div class="grid-2">
          <label class="field"><span>CNPJ (no comprovante)</span><input name="cnpj" inputmode="numeric" maxlength="20" value="${st.cnpj || ''}" placeholder="opcional"></label>
          <label class="field"><span>Rodapé do comprovante</span><input name="receipt_note" maxlength="120" value="${st.receipt_note || ''}"></label>
        </div>
        <label class="field"><span>Aviso no topo da vitrine</span><input name="announcement" maxlength="120" value="${st.announcement}" placeholder="Ex.: Frete grátis no bairro"></label>
        <div>
          <label class="switch"><span>Mostrar preços na vitrine</span><input type="checkbox" name="show_prices" ${st.show_prices ? 'checked' : ''}></label>
          <label class="switch"><span>Mostrar esgotados<small>Aparecem com a etiqueta “Esgotado”</small></span><input type="checkbox" name="show_sold_out" ${st.show_sold_out ? 'checked' : ''}></label>
        </div>
        <button class="btn primary block" type="submit">Salvar dados da loja</button>
      </form>
    </section>` : ''}

    <section class="card pad">
      <div class="row between"><h3 class="card-title" style="margin:0">Categorias</h3><button class="btn soft sm" data-action="cat-new">${raw(icon.plus)} Nova</button></div>
      <div class="simple-list">${state.categories.map((c) => html`<div class="row gap" data-id="${c.id}">
        <span class="grow">${c.name} <small class="muted">· ${state.products.filter((p) => p.category_id === c.id).length}</small></span>
        <button class="icon-btn" data-action="cat-edit" aria-label="Renomear ${c.name}">${raw(icon.edit)}</button>
        <button class="icon-btn" data-action="cat-del" aria-label="Excluir ${c.name}">${raw(icon.trash)}</button></div>`)}</div>
    </section>

    ${owner ? html`<section class="card pad">
      <h3 class="card-title">Equipe</h3>
      <div class="simple-list" data-staff><div class="spinner"></div></div>
      <form class="stack" data-form="invite" style="margin-top:12px">
        <label class="field"><span>Convidar por e-mail</span>
          <span class="with-btn"><input name="email" type="email" required placeholder="pessoa@email.com" autocapitalize="off" autocomplete="off"><button class="btn soft" type="submit">Convidar</button></span>
          <span class="hint">A pessoa cria a conta com este e-mail na tela de entrada e já acessa vendas e estoque.</span></label>
      </form>
    </section>` : ''}

    <section class="card pad">
      <h3 class="card-title">Impressão neste aparelho</h3>
      <div class="stack">
        <label class="field"><span>Papel do comprovante</span><select data-pref="paper">${PAPERS.map(([k, n]) => html`<option value="${k}" ${pp.paper === k ? 'selected' : ''}>${n}</option>`)}</select></label>
        <label class="switch" style="padding:4px 0"><span>Imprimir sozinho ao concluir a venda<small>Use no computador ou tablet do balcão</small></span><input type="checkbox" data-pref="auto" ${pp.auto ? 'checked' : ''}></label>
        <button class="btn ghost block" data-action="test-print">${raw(icon.print)} Imprimir teste</button>
        <p class="muted small">Funciona com qualquer impressora instalada no aparelho, inclusive impressoras térmicas de bobina no computador do caixa. No iPhone, a impressão usa o AirPrint.</p>
      </div>
    </section>

    <section class="card pad">
      <h3 class="card-title">Exportar para planilha</h3>
      <div class="stack" style="gap:8px">
        <button class="btn ghost block" data-action="csv-products">${raw(icon.download)} Produtos e estoque</button>
        <button class="btn ghost block" data-action="csv-sales">${raw(icon.download)} Vendas (últimos 12 meses)</button>
        <button class="btn ghost block" data-action="csv-moves">${raw(icon.download)} Movimentações (últimos 12 meses)</button>
      </div>
    </section>

    <section class="card pad">
      <h3 class="card-title">Usar como aplicativo no iPhone</h3>
      <p class="muted">No Safari, toque em <b>Compartilhar</b> ${raw(icon.share)} e depois em <b>Adicionar à Tela de Início</b>. O ícone da Florzinha abre a gestão em tela cheia.</p>
    </section>

    <a class="btn soft block" href="../manual/" target="_blank" rel="noopener">${raw(icon.book)} Manual de uso</a>
    <button class="btn ghost block" data-action="logout">${raw(icon.logout)} Sair</button>
    <p class="muted small" style="text-align:center">Florzinha · gestão</p>`.s;
  if (owner) drawStaff();
}

async function drawStaff() {
  const box = $('[data-staff]', root); if (!box) return;
  try {
    const [staff, invites] = await Promise.all([q(db.from('staff').select('*').order('created_at')), q(db.from('staff_invites').select('*').order('created_at'))]);
    if (!box.isConnected) return;
    box.innerHTML = html`${staff.map((m) => html`<div class="row gap" data-uid="${m.user_id}">
        <span class="grow"><span class="clip" style="display:block">${m.name || m.email}</span><small class="muted clip" style="display:block">${m.email}</small></span>
        <span class="badge ${m.role === 'dono' ? 'dark' : ''}">${m.role === 'dono' ? 'Dona' : 'Equipe'}</span>
        ${m.email === state.me.email ? '' : html`<button class="icon-btn" data-action="staff-del" aria-label="Remover ${m.email}">${raw(icon.trash)}</button>`}</div>`)}
      ${invites.map((i) => html`<div class="row gap" data-email="${i.email}">
        <span class="grow clip">${i.email}</span><span class="badge warn">Convite pendente</span>
        <button class="icon-btn" data-action="invite-del" aria-label="Cancelar convite de ${i.email}">${raw(icon.trash)}</button></div>`)}`.s;
  } catch (e) { console.error(e); box.innerHTML = '<p class="muted small">Não foi possível carregar a equipe.</p>'; }
}

const since = () => { const d = new Date(); d.setFullYear(d.getFullYear() - 1); return d.toISOString(); };
const br = (n) => String(Number(n ?? 0).toFixed(2)).replace('.', ',');

async function exportCsv(what) {
  const stamp = dayKey(new Date());
  if (what === 'products') {
    downloadCSV(`florzinha-produtos-${stamp}.csv`,
      ['Código de barras', 'Nome', 'Cor/tom', 'Marca', 'Categoria', 'Custo', 'Preço', 'Promoção', 'Estoque', 'Estoque mínimo', 'Na vitrine', 'Ativo'],
      state.products.map((p) => [p.barcode || '', p.name, p.shade, p.brand, categoryName(p.category_id), br(p.cost_price), br(p.sale_price), p.promo_price ? br(p.promo_price) : '', p.stock_qty, p.min_stock, p.show_in_catalog ? 'sim' : 'não', p.active ? 'sim' : 'não']));
  } else if (what === 'sales') {
    const rows = await fetchAll(() => db.from('sales').select('*, sale_items(product_name, barcode, qty, unit_price, total)').gte('created_at', since()).order('created_at', { ascending: false }));
    downloadCSV(`florzinha-vendas-${stamp}.csv`,
      ['Venda', 'Data', 'Hora', 'Situação', 'Vendedor', 'Cliente', 'Telefone', 'Pagamento', 'Produto', 'Código de barras', 'Qtd', 'Preço unit.', 'Total do item', 'Desconto da venda', 'Total da venda'],
      rows.flatMap((s) => s.sale_items.map((i) => [s.number, fmtDate(s.created_at), fmtTime(s.created_at), s.status, s.seller_name, s.customer_name, s.customer_phone, paymentName(s.payment_method), i.product_name, i.barcode || '', i.qty, br(i.unit_price), br(i.total), br(s.discount), br(s.total)])));
  } else {
    const rows = await fetchAll(() => db.from('stock_movements').select('*').gte('created_at', since()).order('created_at', { ascending: false }));
    downloadCSV(`florzinha-movimentacoes-${stamp}.csv`,
      ['Data', 'Hora', 'Tipo', 'Produto', 'Código de barras', 'Quantidade', 'Saldo após', 'Custo unit.', 'Motivo', 'Observação', 'Responsável'],
      rows.map((m) => { const p = state.byId.get(m.product_id); return [fmtDate(m.created_at), fmtTime(m.created_at), KINDS[m.kind], p ? `${p.name} ${p.shade}`.trim() : '', p?.barcode || '', m.qty_delta, m.stock_after, m.unit_cost === null ? '' : br(m.unit_cost), m.reason, m.note, m.author_name]; }));
  }
  toast('Planilha gerada');
}

export function mount(el, { logout }) {
  root = el;
  el.addEventListener('change', (e) => {
    const k = e.target.dataset.pref; if (!k) return;
    setPrintPrefs({ [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
    toast('Preferência salva neste aparelho');
  });
  el.addEventListener('submit', (e) => {
    e.preventDefault();
    const form = e.target; const f = form.elements; const btn = $('button[type=submit]', form);
    if (form.dataset.form === 'settings') {
      busy(btn, async () => {
        await q(db.from('store_settings').update({
          name: f.name.value.trim() || 'Florzinha', tagline: f.tagline.value.trim(), whatsapp: f.whatsapp.value.trim(),
          instagram: f.instagram.value.trim().replace(/^@/, ''), address: f.address.value.trim(), hours: f.hours.value.trim(),
          announcement: f.announcement.value.trim(), show_prices: f.show_prices.checked, show_sold_out: f.show_sold_out.checked,
          cnpj: f.cnpj.value.trim(), receipt_note: f.receipt_note.value.trim(),
        }).eq('id', true));
        await loadSettings(); toast('Dados da loja salvos');
      });
    }
    if (form.dataset.form === 'invite') {
      busy(btn, async () => {
        const email = f.email.value.trim().toLowerCase();
        if (!/^\S+@\S+\.\S+$/.test(email)) throw new Error('Informe um e-mail válido.');
        await q(db.from('staff_invites').insert({ email, role: 'equipe' }));
        f.email.value = ''; toast('Convite registrado'); drawStaff();
      });
    }
  });
  el.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-action]'); if (!b) return;
    const id = b.closest('[data-id]')?.dataset.id; const cat = state.categories.find((c) => c.id === id);
    switch (b.dataset.action) {
      case 'rename': {
        const name = await askText({ title: 'Seu nome', label: 'Como aparece nas vendas', value: state.me.name });
        if (name) await busy(b, async () => { await q(db.rpc('set_my_name', { p_name: name })); state.me.name = name; draw(); });
        break;
      }
      case 'share': {
        const url = storefrontUrl(); const data = { title: state.settings.name, text: `${state.settings.name} · ${state.settings.tagline}`, url };
        try { if (navigator.share) await navigator.share(data); else { await navigator.clipboard.writeText(url); toast('Link copiado'); } } catch { /* cancelado */ }
        break;
      }
      case 'cat-new': {
        const name = await askText({ title: 'Nova categoria', label: 'Nome da categoria', ok: 'Criar' });
        if (name) await busy(b, async () => { await q(db.from('categories').insert({ name, sort: Math.max(0, ...state.categories.map((c) => c.sort)) + 10 })); await loadCategories(); dataChanged('categories'); draw(); });
        break;
      }
      case 'cat-edit': {
        const name = await askText({ title: 'Renomear categoria', label: 'Nome da categoria', value: cat.name });
        if (name && name !== cat.name) await busy(b, async () => { await q(db.from('categories').update({ name }).eq('id', id)); await loadCategories(); dataChanged('categories'); draw(); });
        break;
      }
      case 'cat-del': {
        const n = state.products.filter((p) => p.category_id === id).length;
        if (await confirmBox(`Excluir a categoria “${cat.name}”?${n ? `\n${n} produto(s) ficarão sem categoria.` : ''}`, { ok: 'Excluir', danger: true })) {
          await busy(b, async () => { await q(db.from('categories').delete().eq('id', id)); await loadCategories(); state.products.forEach((p) => { if (p.category_id === id) p.category_id = null; }); dataChanged('categories'); draw(); });
        }
        break;
      }
      case 'staff-del': {
        const uid = b.closest('[data-uid]').dataset.uid;
        if (await confirmBox('Remover o acesso desta pessoa?', { ok: 'Remover', danger: true })) await busy(b, async () => { await q(db.from('staff').delete().eq('user_id', uid)); drawStaff(); });
        break;
      }
      case 'invite-del': await busy(b, async () => { await q(db.from('staff_invites').delete().eq('email', b.closest('[data-email]').dataset.email)); drawStaff(); }); break;
      case 'csv-products': await busy(b, () => exportCsv('products')); break;
      case 'csv-sales': await busy(b, () => exportCsv('sales')); break;
      case 'csv-moves': await busy(b, () => exportCsv('moves')); break;
      case 'test-print': try {
        printReceipt({ number: 0, created_at: new Date().toISOString(), status: 'concluida', seller_name: state.me.name, subtotal: 24.9, discount: 0, total: 24.9, payment_method: 'pix',
          sale_items: [{ qty: 1, product_name: 'Teste de impressão', unit_price: 24.9, total: 24.9 }] });
      } catch (err) { toast(err.message, 'err'); } break;
      case 'logout': if (await confirmBox('Sair da gestão neste aparelho?', { ok: 'Sair' })) logout(); break;
      default:
    }
  });
  draw();
}
export const refresh = () => {};
