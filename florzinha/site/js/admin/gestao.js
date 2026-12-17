// Aba "Gestão" (só a dona): lucro, alertas, compras inteligentes, análise dos produtos, consultora com IA e ajustes.
import { html, raw, $, icon, toast, busy, money, num, store, thumb, parseQty, parseMoney, confirmBox } from '../lib.js';
import { db, q, state, fetchAll, refreshProduct, dataChanged, onDataChange } from './core.js';
import { analyze, bySupplier, fitBudget, snapshot, STATUS } from './analise.js';
import { openProductForm } from './forms.js';
import { ordersList, openOrder, editOrder } from './compras.js';
import { mountIA } from './ia.js';

const DAY = 86400000;
const SECTIONS = [['painel', 'Painel'], ['alertas', 'Alertas'], ['compras', 'Compras'], ['produtos', 'Produtos'], ['ia', 'Consultora IA'], ['ajustes', 'Ajustes']];
const SUBS = [['abc', 'Curva ABC'], ['margens', 'Margens'], ['encalhados', 'Encalhados'], ['excesso', 'Excesso'], ['kits', 'Kits']];
const KIND = {
  ruptura: 'Esgotados que vendem', sem_preco: 'Sem preço', abaixo_custo: 'Vendendo abaixo do custo', urgente: 'Vão acabar antes da reposição',
  repor: 'Hora de repor', minimo: 'Abaixo do mínimo', pedido_atrasado: 'Pedidos atrasados', custo_subiu: 'Custo de compra subiu',
  margem: 'Margem abaixo da meta', encalhado: 'Encalhados', excesso: 'Estoque em excesso', sem_custo: 'Sem custo cadastrado',
  sem_foto: 'Na vitrine sem foto', subindo: 'Vendas subindo',
};
const LEVEL = { critico: ['Crítico', 'bad'], atencao: ['Atenção', 'warn'], info: ['Info', 'grey'] };
const WD = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];

let root = null; let section = store.get('florzinha-gestao-aba', 'painel'); let sub = 'abc';
let raw0 = null; // { sales, entries, orders, settings }
let an = null; let loading = null; let alertFilter = 'todos';
const edits = new Map(); const skip = new Set(); let budget = null;

// ---------------------------------------------------------------------
// Dados
// ---------------------------------------------------------------------
async function fetchData() {
  const since = new Date(Date.now() - 180 * DAY).toISOString();
  const since365 = new Date(Date.now() - 365 * DAY).toISOString();
  const [sales, entries, orders, settings] = await Promise.all([
    fetchAll(() => db.from('sales').select('id, created_at, status, total, cost_total, discount, sale_items(product_id, product_name, qty, total, unit_cost)').gte('created_at', since).order('created_at').order('id')),
    fetchAll(() => db.from('stock_movements').select('product_id, unit_cost, created_at').eq('kind', 'entrada').gte('created_at', since365).order('created_at').order('id')),
    q(db.from('purchase_orders').select('*, purchase_order_items(*)').order('created_at', { ascending: false }).limit(60)),
    q(db.from('analysis_settings').select('*').maybeSingle()),
  ]);
  raw0 = { sales, entries, orders, settings: settings || {} };
  recompute();
}
function recompute() {
  if (!raw0) return;
  an = analyze({ products: state.products, ...raw0 });
  badge();
}
/** Carrega (uma vez por vez) e atualiza o selo da aba. */
export function prefetch() {
  if (!loading) loading = fetchData().catch((e) => { console.warn('gestão', e); throw e; }).finally(() => { loading = null; });
  return loading;
}
function badge() {
  const n = an ? an.counts.critico + an.counts.atencao : 0;
  document.querySelectorAll('[data-tab=gestao] .tab-badge').forEach((b) => { b.hidden = !n; b.textContent = n > 99 ? '99+' : String(n); });
}
onDataChange((what) => {
  if (what === 'products' && raw0) { recompute(); if (root?.isConnected && !document.querySelector('dialog[open]')) draw(); }
});

// ---------------------------------------------------------------------
// Pedaços de tela
// ---------------------------------------------------------------------
const pct = (n) => (n === null || n === undefined || !Number.isFinite(n) ? '—' : `${Math.round(n * 100)}%`);
const perWeek = (v) => (v * 7 >= 10 ? Math.round(v * 7) : Math.round(v * 70) / 10).toLocaleString('pt-BR');
const daysTxt = (d) => (!Number.isFinite(d) ? 'sem giro' : d < 1 ? 'menos de 1 dia' : Math.round(d) === 1 ? '1 dia' : `${Math.round(d)} dias`);
const pl = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const kpi = (label, value, sub, cls = '') => html`<div class="kpi ${cls}"><small>${label}</small><b>${value}</b><span class="muted">${sub || ' '}</span></div>`;
const abcTag = (x) => (x.abc ? html`<span class="abc abc-${x.abc}" title="Curva ${x.abc}">${x.abc}</span>` : '');
const bars = (rows, fmt) => {
  const max = Math.max(...rows.map((r) => r.v), 0);
  return html`<div class="hbars">${rows.map((r) => html`<div class="hrow"><div class="row between"><span class="clip">${r.label}</span><b class="nowrap">${fmt(r.v)}</b></div>
    <div class="htrack"><span style="width:${max > 0 ? Math.max(1.5, (r.v / max) * 100) : 0}%"></span></div></div>`)}</div>`;
};
function prodRow(x, right, extra = '') {
  return html`<button class="srow g-prod" data-prod="${x.id}">${thumb(x.p)}
    <span class="grow"><strong class="two">${x.name} ${abcTag(x)}</strong>${extra}</span>
    <span class="right">${right}</span></button>`;
}

function painel() {
  const k = an.kpis; const o = an.opportunities; const l = k.last30;
  const growth = k.growth === null ? 'sem base para comparar' : `${k.growth >= 0 ? '▲' : '▼'} ${pct(Math.abs(k.growth))} vs. 30 dias antes`;
  const top = an.alerts.filter((a) => a.level !== 'info').slice(0, 4);
  const wd = k.weekday.map((w) => ({ label: WD[w.d], v: w.revenue })).filter((w) => w.v > 0).sort((a, b) => b.v - a.v);
  const hrs = [...k.hours].sort((a, b) => b.revenue - a.revenue).slice(0, 5).map((h) => ({ label: `${h.h}h às ${h.h + 1}h`, v: h.revenue }));
  const opp = [
    ['margens', icon.tag, 'Ajustar preços abaixo da meta', `${pl(an.margins.length, 'produto', 'produtos')} com margem menor que ${an.cfg.target_margin}%`, o.repricing, '/mês a mais', 'pos'],
    ['compras', icon.alert, 'Lucro em risco por falta de produto', `${pl(an.suggestions.filter((x) => x.status === 'ruptura' || x.status === 'urgente').length, 'produto que vende está', 'produtos que vendem estão')} acabando`, o.lostProfit, '/mês em risco', 'neg'],
    ['encalhados', icon.clock, 'Dinheiro parado em encalhados', `${pl(an.stale.length, 'produto', 'produtos')} sem venda há ${an.cfg.stale_days}+ dias`, o.staleCapital, 'parado', ''],
    ['excesso', icon.box, 'Estoque acima do necessário', `${pl(an.excess.length, 'produto', 'produtos')} com estoque para mais de 3 meses`, o.excessCapital, 'parado', ''],
  ].filter((r) => r[4] > 0.5);
  return html`
    <div class="kpis">
      ${kpi('Lucro bruto · 30 dias', money(l.profit), `faturou ${money(l.revenue)} · margem ${pct(l.margin)}`, 'hero')}
      ${kpi('Faturamento · 30 dias', money(l.revenue), growth)}
      ${kpi('Projeção do mês', money(k.projection), `lucro ~${money(k.projectionProfit)}`)}
      ${kpi('Ticket médio', money(l.ticket), `${pl(l.n, 'venda', 'vendas')} em 30 dias`)}
      ${kpi('Estoque (custo)', money(k.stockCost), `na venda: ${money(k.stockPrice)}`)}
      ${kpi('Estoque dura', k.daysOfStock === null ? '—' : `${Math.round(k.daysOfStock)} dias`, k.turnoverYear ? `gira ${k.turnoverYear.toFixed(1).replace('.', ',')}× por ano` : 'sem vendas para medir')}
      ${kpi('Compra sugerida', money(o.purchaseTotal), `${pl(an.suggestions.length, 'produto', 'produtos')} para repor`)}
    </div>
    ${opp.length ? html`<section class="card pad"><h3 class="card-title">${raw(icon.spark)} Dinheiro na mesa</h3><div class="opps">${opp.map(([go, ic, t, d, v, suf, cls]) => html`
      <button class="opp" data-go="${go}"><span class="tile-ic">${raw(ic)}</span><span class="grow"><strong>${t}</strong><small class="muted">${d}</small></span>
        <b class="nowrap ${cls}">${money(v)}<small>${suf}</small></b>${raw(icon.right)}</button>`)}</div></section>` : ''}
    <section class="card pad"><div class="row between"><h3 class="card-title" style="margin:0">${raw(icon.bell)} Alertas</h3>
      <span class="row gap">${an.counts.critico ? html`<span class="badge bad">${an.counts.critico} crítico${an.counts.critico > 1 ? 's' : ''}</span>` : ''}${an.counts.atencao ? html`<span class="badge warn">${an.counts.atencao} atenção</span>` : ''}</span></div>
      ${top.length ? html`<div class="alist">${top.map(alertRow)}</div><button class="btn soft block sm" data-go="alertas" style="margin-top:10px">Ver todos os alertas (${an.alerts.length})</button>`
        : html`<p class="muted small" style="margin-top:8px">Nada urgente. Tudo em dia por aqui 🌸</p>`}</section>
    <button class="ai-cta" data-go="ia"><span class="tile-ic">${raw(icon.spark)}</span><span class="grow"><strong>Pedir um plano à Consultora IA</strong><small>Ela lê estes números e diz o que fazer primeiro</small></span>${raw(icon.right)}</button>
    ${wd.length ? html`<section class="card pad"><h3 class="card-title">Melhores dias · 90 dias</h3>${bars(wd, money)}
      ${hrs.length ? html`<h3 class="card-title" style="margin-top:18px">Horários que mais vendem</h3>${bars(hrs, money)}` : ''}
      <p class="tiny muted" style="margin-top:10px">Use os dias e horários fortes para escala da equipe, reposição da vitrine e posts.</p></section>` : ''}
    <p class="tiny muted">Base: ${Math.round(k.span)} dias de vendas registradas. Quanto mais vendas, mais certeiras ficam as sugestões.</p>`;
}

function alertRow(a) {
  return html`<button class="arow lv-${a.level}" ${a.x ? raw(`data-prod="${a.x.id}"`) : ''} ${a.order ? raw(`data-order="${a.order.id}"`) : ''}>
    <span class="adot"></span><span class="grow"><strong class="clip">${a.title}</strong><small>${a.text}</small></span></button>`;
}

function alertas() {
  const list = alertFilter === 'todos' ? an.alerts : an.alerts.filter((a) => a.level === alertFilter);
  const groups = new Map();
  for (const a of list) { if (!groups.has(a.kind)) groups.set(a.kind, []); groups.get(a.kind).push(a); }
  return html`<div class="chips">${[['todos', `Todos (${an.alerts.length})`], ['critico', `Críticos (${an.counts.critico})`], ['atencao', `Atenção (${an.counts.atencao})`], ['info', `Info (${an.counts.info})`]]
      .map(([k, n]) => html`<button class="chip" data-af="${k}" aria-pressed="${k === alertFilter}">${n}</button>`)}</div>
    ${groups.size ? [...groups.entries()].map(([kind, arr]) => html`<section class="card">
      <div class="agroup-head"><span class="badge ${LEVEL[arr[0].level][1]}">${LEVEL[arr[0].level][0]}</span><h3>${KIND[kind] || kind}</h3><span class="muted">${arr.length}</span></div>
      <div class="alist">${arr.slice(0, 30).map(alertRow)}</div>
      ${['ruptura', 'urgente', 'repor', 'minimo'].includes(kind) ? html`<button class="btn soft sm block g-foot" data-go="compras">${raw(icon.box)} Ver sugestão de compra</button>` : ''}
      ${kind === 'margem' ? html`<button class="btn soft sm block g-foot" data-go="margens">${raw(icon.tag)} Ajustar preços</button>` : ''}
      ${kind === 'encalhado' ? html`<button class="btn soft sm block g-foot" data-go="encalhados">${raw(icon.star)} Criar promoções</button>` : ''}
    </section>`) : html`<div class="empty"><span class="bloom">${raw(icon.bell)}</span><h3>Nenhum alerta aqui</h3><p>Quando algo precisar da sua atenção, aparece nesta lista.</p></div>`}`;
}

function buyLines() {
  return an.suggestions.map((x) => ({ ...x, qty: edits.has(x.id) ? edits.get(x.id) : x.suggestQty, unitCost: x.lastCost }));
}
function compras() {
  const all = buyLines();
  const chosenAll = all.filter((l) => !skip.has(l.id) && l.qty > 0);
  const fit = budget ? fitBudget(chosenAll, budget) : null;
  const finalQty = new Map((fit ? fit.lines : chosenAll).map((l) => [l.id, l]));
  const groups = bySupplier(all);
  const total = [...finalQty.values()].reduce((a, l) => a + l.qty * l.unitCost, 0);
  const orders = raw0.orders;
  return html`
    <section class="card pad stack">
      <h3 class="card-title" style="margin:0">${raw(icon.box)} Sugestão de compra</h3>
      <p class="small muted">Calculada pelo giro de cada produto (pesando mais as vendas recentes), com entrega em ${an.cfg.lead_time_days} dias e estoque para ${an.cfg.cover_days} dias. Arredonda para caixas fechadas e desconta o que já está em pedido enviado.</p>
      <label class="field"><span>Quanto você pode gastar agora? <small class="muted">(opcional)</small></span>
        <input data-budget inputmode="decimal" placeholder="Ex.: 1.000,00" value="${budget ? String(budget).replace('.', ',') : ''}"></label>
      ${fit ? html`<p class="small">Com ${money(budget)} dá para levar <b>${fit.lines.length} de ${chosenAll.length}</b> produtos (${money(fit.total)}), começando pelos esgotados e pelos que mais dão lucro.${fit.lines.some((l) => l.cut) ? ' Alguns vão em menos caixas.' : ''}</p>` : ''}
      <div class="row between total-line"><span>Total selecionado</span><b>${money(total)}</b></div>
    </section>
    ${groups.length ? groups.map((g) => {
      const sel = g.rows.filter((l) => finalQty.has(l.id));
      const gTotal = sel.reduce((a, l) => a + finalQty.get(l.id).qty * l.unitCost, 0);
      return html`<section class="card sug-group" data-supplier="${g.supplier}">
        <div class="agroup-head"><h3>${g.supplier}</h3><span class="muted">${sel.length}/${g.rows.length} · ${money(gTotal)}</span></div>
        ${g.rows.map((l) => {
          const f = finalQty.get(l.id); const off = !f;
          const why = `Estoque ${l.stock}${l.onOrder ? ` (+${l.onOrder} a caminho)` : ''} · vende ~${perWeek(l.velocity)}/sem · dá para ${daysTxt(l.coverDays)}${l.pack > 1 ? ` · cx c/${l.pack}` : ''}`;
          return html`<div class="sug-row ${off ? 'off' : ''}" data-sug="${l.id}">
            <input type="checkbox" class="sug-check" data-skip ${skip.has(l.id) ? '' : 'checked'} aria-label="Incluir ${l.name}">
            ${thumb(l.p)}
            <div class="grow"><strong class="two">${l.name} ${abcTag(l)}</strong><small class="muted">${why}</small>
              <span class="row gap wrap"><span class="badge ${l.status === 'ruptura' ? 'bad' : l.status === 'urgente' ? 'warn' : 'grey'}">${STATUS[l.status].label}</span>${l.draftQty ? html`<span class="badge grey">${l.draftQty} em rascunho</span>` : ''}${f?.cut ? html`<span class="badge warn">reduzido p/ ${f.qty}</span>` : ''}</span></div>
            <label class="sug-qty"><input data-qty inputmode="numeric" value="${l.qty}" aria-label="Quantidade"><small>${money(l.qty * l.unitCost)}</small></label>
          </div>`;
        })}
        <button class="btn primary block g-foot" data-make="${g.supplier}" ${sel.length ? '' : 'disabled'}>${raw(icon.check)} Revisar e criar pedido · ${money(gTotal)}</button>
      </section>`;
    }) : html`<div class="empty"><span class="bloom">${raw(icon.box)}</span><h3>Nada para repor agora</h3><p>Nenhum produto chegou ao ponto de pedido. Quando um produto que vende estiver acabando, ele aparece aqui com a quantidade certa.</p></div>`}
    ${an.costUps.length ? html`<section class="card pad"><h3 class="card-title">${raw(icon.alert)} Custos que subiram</h3>
      <p class="small muted" style="margin-bottom:8px">Compare com outro fornecedor ou negocie antes da próxima compra.</p>
      <div class="hbars">${an.costUps.slice(0, 10).map((x) => html`<div class="row between gap"><span class="clip">${x.name}</span>
        <span class="nowrap small">${money(x.costChange.prev)} → <b>${money(x.costChange.last)}</b> <span class="neg">+${Math.round(x.costChange.pct * 100)}%</span></span></div>`)}</div></section>` : ''}
    <div class="sec-head"><h3>Pedidos de compra</h3><button class="btn soft sm" data-new-order>${raw(icon.plus)} Novo pedido</button></div>
    ${ordersList(orders)}`;
}

function produtos() {
  const t = an.cfg.target_margin;
  let body;
  if (sub === 'abc') {
    const tot = (arr) => arr.reduce((a, x) => a + x.profit90, 0);
    body = html`<p class="small muted">Produtos ordenados pelo lucro dos últimos 90 dias. A curva <b>A</b> traz 80% do lucro: nunca pode faltar. A <b>C</b> é a que menos contribui: compre pouco e com cuidado.</p>
      <div class="kpis abc-kpis">${['A', 'B', 'C'].map((c) => kpi(`Curva ${c}`, `${an.abc[c].length} produtos`, `${money(tot(an.abc[c]))} de lucro`, `abc-k-${c}`))}</div>
      ${['A', 'B', 'C'].map((c) => (an.abc[c].length ? html`<details class="card abc-list" ${c === 'A' ? 'open' : ''}><summary><span class="abc abc-${c}">${c}</span> Curva ${c} · ${an.abc[c].length}</summary>
        <div class="slist">${an.abc[c].map((x) => prodRow(x, html`<b>${money(x.profit90)}</b><small class="muted">${Math.round(x.share * 100)}%</small>`, html`<small class="muted">${x.sold90} vendidos em 90 dias · estoque ${x.stock}</small>`))}</div></details>` : ''))}
      ${an.items.filter((x) => x.p.active && !x.abc).length ? html`<p class="small muted">${an.items.filter((x) => x.p.active && !x.abc).length} produtos ativos não venderam nos últimos 90 dias.</p>` : ''}`;
  } else if (sub === 'margens') {
    const gain = an.opportunities.repricing;
    body = html`<p class="small muted">Produtos com margem abaixo da meta de <b>${t}%</b> (ajuste em Ajustes). O preço sugerido é o custo ÷ (1 − meta), terminando em ,90.${gain > 0 ? html` Mantido o volume de vendas, o ajuste rende cerca de <b>${money(gain)} por mês</b>.` : ''}</p>
      ${an.margins.length ? html`<button class="btn soft block" data-apply-all>${raw(icon.check)} Aplicar todos os preços sugeridos (${an.margins.length})</button>
      <div class="card slist">${an.margins.map((x) => html`<div class="srow g-line" data-prod-line="${x.id}">${thumb(x.p)}
        <span class="grow"><strong class="two">${x.name} ${abcTag(x)}</strong><small class="muted">custo ${money(x.cost)} · margem <b class="neg">${pct(x.fullMargin)}</b></small></span>
        <span class="right"><s class="muted small">${money(x.p.sale_price)}</s> <b>${money(x.suggestedPrice)}</b>
          <button class="btn soft sm" data-price="${x.id}">Aplicar</button></span></div>`)}</div>`
      : html`<div class="empty"><span class="bloom">${raw(icon.tag)}</span><h3>Todas as margens na meta</h3><p>Nenhum produto com custo cadastrado está abaixo de ${t}%.</p></div>`}`;
  } else if (sub === 'encalhados') {
    body = html`<p class="small muted">Sem venda há ${an.cfg.stale_days} dias ou mais. O dinheiro parado aqui (${money(an.opportunities.staleCapital)}) poderia virar compra de produto que gira. A promoção sugerida é ~20% abaixo do preço, sem ficar abaixo do custo.</p>
      ${an.stale.length ? html`<div class="card slist">${an.stale.map((x) => html`<div class="srow g-line">${thumb(x.p)}
        <span class="grow"><strong class="two">${x.name}</strong><small class="muted">${x.stock} un. · ${money(x.tied)} parados · ${x.daysSinceSale === null ? 'nunca vendeu' : `última venda há ${Math.floor(x.daysSinceSale)} dias`}</small>
          ${x.price < Number(x.p.sale_price) ? '' : html`<small>Promoção sugerida: <b>${money(x.promoSuggestion)}</b> <s class="muted">${money(x.p.sale_price)}</s></small>`}</span>
        <span class="right">${x.price < Number(x.p.sale_price) ? html`<span class="badge ok">Em promoção<br>${money(x.price)}</span>`
          : html`<button class="btn soft sm" data-promo="${x.id}">Aplicar</button>`}</span></div>`)}</div>`
      : html`<div class="empty"><span class="bloom">${raw(icon.clock)}</span><h3>Nada encalhado</h3><p>Todos os produtos com estoque venderam nos últimos ${an.cfg.stale_days} dias.</p></div>`}`;
  } else if (sub === 'excesso') {
    body = html`<p class="small muted">Produtos que vendem, mas com estoque para mais de 3 meses. Segure as próximas compras deles e use em kits ou vitrine.</p>
      ${an.excess.length ? html`<div class="card slist">${an.excess.map((x) => prodRow(x, html`<b>${x.excessUnits} un.</b><small class="muted">${money(x.excessUnits * x.cost)}</small>`, html`<small class="muted">estoque ${x.stock} · dura ~${Math.round(x.coverDays)} dias</small>`))}</div>`
      : html`<div class="empty"><span class="bloom">${raw(icon.box)}</span><h3>Sem excesso</h3><p>Nenhum produto com estoque muito acima do giro.</p></div>`}`;
  } else {
    body = html`<p class="small muted">Produtos que as clientes costumam levar juntos (últimos 90 dias). Monte um kit com ~10% de desconto, deixe lado a lado no balcão e ofereça o segundo item na hora da venda.</p>
      ${an.pairs.length ? html`<div class="card slist">${an.pairs.map((k) => html`<div class="mrow"><span class="grow"><strong class="two">${k.a.name} + ${k.b.name}</strong>
        <small class="muted">Vendidos juntos ${k.n} vezes · separado ${money(k.full)}${k.kitMargin !== null ? ` · margem do kit ${pct(k.kitMargin)}` : ''}</small></span><b class="right nowrap">Kit ${money(k.kit)}</b></div>`)}</div>`
      : html`<div class="empty"><span class="bloom">${raw(icon.star)}</span><h3>Ainda sem combinações</h3><p>Quando duas peças forem vendidas juntas algumas vezes, a sugestão de kit aparece aqui.</p></div>`}`;
  }
  return html`<div class="chips">${SUBS.map(([k, n]) => html`<button class="chip" data-sub="${k}" aria-pressed="${k === sub}">${n}</button>`)}</div>${body}`;
}

function ajustes() {
  const c = an.cfg;
  return html`<form class="card pad stack" data-cfg novalidate>
    <h3 class="card-title" style="margin:0">${raw(icon.sliders)} Parâmetros da análise</h3>
    <label class="field"><span>Meta de margem (%)</span><input name="target_margin" inputmode="decimal" value="${num(c.target_margin)}">
      <span class="hint">Margem = (preço − custo) ÷ preço. Com 50%, um produto que custa R$ 10 sai por R$ 19,90.</span></label>
    <label class="field"><span>Prazo de entrega do fornecedor (dias)</span><input name="lead_time_days" inputmode="numeric" value="${c.lead_time_days}">
      <span class="hint">Do pedido até a mercadoria chegar na loja.</span></label>
    <label class="field"><span>Comprar para quantos dias de venda</span><input name="cover_days" inputmode="numeric" value="${c.cover_days}">
      <span class="hint">Menos dias = compras menores e mais frequentes, com menos dinheiro parado.</span></label>
    <label class="field"><span>Considerar encalhado depois de (dias sem venda)</span><input name="stale_days" inputmode="numeric" value="${c.stale_days}"></label>
    <button class="btn primary block" type="submit">Salvar parâmetros</button>
  </form>
  <section class="card pad small stack"><h3 class="card-title" style="margin:0">Como as sugestões são calculadas</h3>
    <p><b>Giro</b>: média de unidades vendidas por dia, pesando 25% a última semana, 45% o último mês e 30% os últimos 3 meses.</p>
    <p><b>Ponto de pedido</b>: giro × prazo de entrega + estoque mínimo. Ao chegar nele, o produto entra na sugestão.</p>
    <p><b>Quanto comprar</b>: giro × (prazo + dias de cobertura) + mínimo − estoque − o que já está a caminho, arredondado para caixas fechadas.</p>
    <p><b>Curva ABC</b>: A = produtos que somam 80% do lucro, B = os 15% seguintes, C = o restante.</p>
    <p class="muted">Para as caixas e o fornecedor aparecerem certos, preencha “Compra e fornecedor” no cadastro de cada produto.</p></section>`;
}

// ---------------------------------------------------------------------
// Montagem
// ---------------------------------------------------------------------
function draw() {
  if (!root?.isConnected) return;
  root.querySelectorAll('[data-sec]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.sec === section));
  const box = $('[data-body]', root);
  if (section === 'ia') { mountIA(box, { getData: () => (an ? snapshot(an, { storeName: state.settings?.name || 'Florzinha' }) : null) }); return; }
  if (!an) { box.innerHTML = '<div class="spinner"></div>'; return; }
  const fn = { painel, alertas, compras, produtos, ajustes }[section] || painel;
  box.innerHTML = html`<div class="stack">${fn()}</div>`.s;
}

async function load() {
  if (!an) draw();
  try { await prefetch(); } catch (e) {
    if (!an && root?.isConnected) $('[data-body]', root).innerHTML = html`<div class="card pad">Não foi possível carregar a análise. ${e.message || ''}</div>`.s;
    return;
  }
  if (section !== 'ia' || !$('[data-body] .ai-box, [data-body] .ai-setup', root)) draw();
}

function go(target) {
  if (SUBS.some(([k]) => k === target)) { sub = target; target = 'produtos'; }
  section = target; store.set('florzinha-gestao-aba', section); draw(); root.closest('.app-main')?.scrollTo?.(0, 0); window.scrollTo(0, 0);
}

async function setPrice(x, price, promo = false) {
  const row = promo ? { promo_price: price } : { sale_price: price };
  if (!promo && x.p.promo_price !== null && Number(x.p.promo_price) >= price) row.promo_price = null;
  await q(db.from('products').update(row).eq('id', x.id));
  await refreshProduct(x.id);
}

export function mount(el) {
  root = el;
  el.innerHTML = html`<div class="chips g-tabs">${SECTIONS.map(([k, n]) => html`<button class="chip" data-sec="${k}" aria-pressed="${k === section}">${k === 'ia' ? raw(icon.spark) : ''}${n}</button>`)}</div><div data-body></div>`.s;

  el.addEventListener('click', async (e) => {
    const t = e.target;
    const sec = t.closest('[data-sec]'); if (sec) { go(sec.dataset.sec); return; }
    const g = t.closest('[data-go]'); if (g) { go(g.dataset.go); return; }
    const sb = t.closest('[data-sub]'); if (sb) { sub = sb.dataset.sub; draw(); return; }
    const af = t.closest('[data-af]'); if (af) { alertFilter = af.dataset.af; draw(); return; }
    if (t.closest('[data-skip], [data-qty], [data-budget]')) return;
    const make = t.closest('[data-make]');
    if (make) {
      const supplier = make.dataset.make;
      const all = buyLines().filter((l) => !skip.has(l.id) && l.qty > 0);
      const lines = (budget ? fitBudget(all, budget).lines : all).filter((l) => (l.p.supplier || l.p.brand || 'Sem fornecedor') === supplier);
      const id = await editOrder({ supplier: supplier === 'Sem fornecedor' ? '' : supplier, lines: lines.map((l) => ({ product_id: l.id, qty: l.qty, unit_cost: l.unitCost })) });
      if (id) { lines.forEach((l) => edits.delete(l.id)); await prefetch().catch(() => {}); draw(); await openOrder(id); await prefetch().catch(() => {}); draw(); }
      return;
    }
    if (t.closest('[data-new-order]')) { const id = await editOrder(); if (id) { await prefetch().catch(() => {}); draw(); await openOrder(id); await prefetch().catch(() => {}); draw(); } return; }
    const ord = t.closest('[data-order]'); if (ord) { await openOrder(ord.dataset.order); await prefetch().catch(() => {}); draw(); return; }
    const pr = t.closest('[data-price]');
    if (pr) { const x = an.byId.get(pr.dataset.price); await busy(pr, async () => { await setPrice(x, x.suggestedPrice); toast(`Novo preço: ${money(x.suggestedPrice)}`); }); dataChanged('products'); return; }
    if (t.closest('[data-apply-all]')) {
      const list = [...an.margins];
      if (!await confirmBox(`Ajustar o preço de ${list.length} produtos para a meta de ${an.cfg.target_margin}%? A vitrine mostra os novos preços na hora.`, { ok: 'Ajustar preços' })) return;
      await busy(t.closest('[data-apply-all]'), async () => { for (const x of list) await setPrice(x, x.suggestedPrice); toast(`${list.length} preços ajustados`); });
      dataChanged('products'); return;
    }
    const pm = t.closest('[data-promo]');
    if (pm) {
      const x = an.byId.get(pm.dataset.promo);
      if (!(x.promoSuggestion < Number(x.p.sale_price))) { toast('O preço já está no limite do custo. Considere um kit.', 'err'); return; }
      await busy(pm, async () => { await setPrice(x, x.promoSuggestion, true); toast(`${x.name} em promoção por ${money(x.promoSuggestion)}`); });
      dataChanged('products'); return;
    }
    const pd = t.closest('[data-prod]');
    if (pd) { const p = state.byId.get(pd.dataset.prod); if (p) { await openProductForm(p); recompute(); draw(); } }
  });

  el.addEventListener('change', (e) => {
    const t = e.target;
    if (t.matches('[data-budget]')) { const v = parseMoney(t.value); budget = v && v > 0 ? v : null; draw(); return; }
    const row = t.closest('[data-sug]'); if (!row) return;
    if (t.matches('[data-skip]')) { if (t.checked) skip.delete(row.dataset.sug); else skip.add(row.dataset.sug); draw(); }
    if (t.matches('[data-qty]')) { const n = parseQty(t.value); edits.set(row.dataset.sug, n ?? 0); draw(); }
  });
  el.addEventListener('submit', (e) => {
    const f = e.target.closest('[data-cfg]'); if (!f) return;
    e.preventDefault();
    busy($('button[type=submit]', f), async () => {
      const val = (n) => Number(String(f.elements[n].value).replace(',', '.'));
      const row = { target_margin: val('target_margin'), lead_time_days: Math.round(val('lead_time_days')), cover_days: Math.round(val('cover_days')), stale_days: Math.round(val('stale_days')) };
      if (!(row.target_margin >= 5 && row.target_margin <= 90)) throw new Error('A meta de margem deve ficar entre 5% e 90%.');
      if (!(row.lead_time_days >= 0 && row.lead_time_days <= 120)) throw new Error('O prazo de entrega deve ficar entre 0 e 120 dias.');
      if (!(row.cover_days >= 7 && row.cover_days <= 180)) throw new Error('A cobertura deve ficar entre 7 e 180 dias.');
      if (!(row.stale_days >= 15 && row.stale_days <= 365)) throw new Error('Os dias para encalhe devem ficar entre 15 e 365.');
      const saved = await q(db.from('analysis_settings').update(row).eq('id', true).select().single());
      raw0.settings = saved; recompute(); toast('Parâmetros salvos'); draw();
    });
  });
  load();
}
export const refresh = () => { load(); };
