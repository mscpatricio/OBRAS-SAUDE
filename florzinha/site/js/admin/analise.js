// Motor de análise da gestão: giro, reposição, margens, curva ABC, encalhe, alertas e oportunidades.
// Só cálculos (sem banco e sem tela): a aba Gestão mostra o resultado e a consultora com IA o recebe resumido.
import { priceOf } from '../lib.js';

const DAY = 86400000;
const r2 = (n) => Math.round(n * 100) / 100;
const nameOf = (p) => (p.shade ? `${p.name} · ${p.shade}` : p.name);

/** Arredonda para cima terminando em ,90 (12,31 → 12,90; 12,90 → 12,90). */
export const up90 = (v) => r2(Math.max(1, Math.ceil(Math.round((Number(v) + 0.1) * 100) / 100 - 1e-9)) - 0.1);
/** Arredonda para baixo terminando em ,90 (12,31 → 11,90). */
export const down90 = (v) => r2(Math.max(0.9, Math.floor(Math.round((Number(v) + 0.1) * 100) / 100 + 1e-9) - 0.1));

export const DEFAULTS = { target_margin: 50, lead_time_days: 7, cover_days: 30, stale_days: 60 };
export const STATUS = {
  ruptura: { rank: 4, label: 'Esgotado com procura' },
  urgente: { rank: 3, label: 'Acaba antes de chegar' },
  repor: { rank: 2, label: 'Hora de repor' },
  minimo: { rank: 1, label: 'Abaixo do mínimo' },
  ok: { rank: 0, label: 'Em dia' },
  parado: { rank: 0, label: 'Sem vendas' },
};
const ABC_RANK = { A: 3, B: 2, C: 1 };
const LEVELS = { critico: 0, atencao: 1, info: 2 };

/**
 * Analisa a loja.
 * @param products  todos os produtos (com supplier, pack_size, cost_price…)
 * @param sales     vendas dos últimos ~180 dias com sale_items(product_id, product_name, qty, total, unit_cost)
 * @param entries   entradas de estoque (kind 'entrada') com product_id, unit_cost, created_at
 * @param orders    pedidos de compra com purchase_order_items(product_id, qty)
 * @param settings  parâmetros (meta de margem, prazo do fornecedor, cobertura, dias para encalhe)
 */
export function analyze({ products = [], sales = [], entries = [], orders = [], settings = {}, now = new Date() }) {
  const cfg = { ...DEFAULTS };
  for (const k of Object.keys(DEFAULTS)) if (settings?.[k] !== undefined && settings[k] !== null) cfg[k] = Number(settings[k]);
  const target = cfg.target_margin / 100; const lead = cfg.lead_time_days; const cover = cfg.cover_days;
  const T = now.getTime();
  const ageDays = (d) => (T - new Date(d).getTime()) / DAY;
  const done = sales.filter((s) => s.status === 'concluida');
  const span = Math.max(1, ...done.map((s) => ageDays(s.created_at)));

  // ------------------------------------------------------------- por produto
  const M = new Map();
  for (const p of products) {
    M.set(p.id, { id: p.id, p, name: nameOf(p), sold7: 0, sold30: 0, sold90: 0, sold180: 0, rev30: 0, rev90: 0, cogs90: 0, profit90: 0, lastSale: null, onOrder: 0, draftQty: 0, costs: [] });
  }
  const pairCount = new Map();
  for (const s of done) {
    const age = ageDays(s.created_at);
    const items = s.sale_items || [];
    const sub = items.reduce((a, i) => a + Number(i.total), 0);
    const f = sub > 0 ? Number(s.total) / sub : 1; // rateia o desconto da venda entre os itens
    const ids = new Set();
    for (const i of items) {
      const x = M.get(i.product_id); if (!x) continue;
      ids.add(i.product_id);
      const rev = Number(i.total) * f; const cost = i.qty * Number(i.unit_cost ?? x.p.cost_price ?? 0);
      x.sold180 += i.qty;
      if (age <= 90) { x.sold90 += i.qty; x.rev90 += rev; x.cogs90 += cost; x.profit90 += rev - cost; }
      if (age <= 30) { x.sold30 += i.qty; x.rev30 += rev; }
      if (age <= 7) x.sold7 += i.qty;
      if (!x.lastSale || s.created_at > x.lastSale) x.lastSale = s.created_at;
    }
    if (age <= 90 && ids.size > 1) {
      const list = [...ids].sort();
      for (let a = 0; a < list.length; a++) for (let b = a + 1; b < list.length; b++) {
        const k = `${list[a]}|${list[b]}`; pairCount.set(k, (pairCount.get(k) || 0) + 1);
      }
    }
  }
  for (const o of orders) {
    if (!['rascunho', 'enviado'].includes(o.status)) continue;
    for (const i of o.purchase_order_items || []) {
      const x = M.get(i.product_id); if (!x) continue;
      if (o.status === 'enviado') x.onOrder += i.qty; else x.draftQty += i.qty;
    }
  }
  for (const e of [...entries].sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)))) {
    const x = M.get(e.product_id);
    if (x && Number(e.unit_cost) > 0) x.costs.push({ at: e.created_at, cost: Number(e.unit_cost) });
  }

  const items = [];
  for (const x of M.values()) {
    const p = x.p;
    const age = p.created_at ? Math.max(0, ageDays(p.created_at)) : span;
    const obs = (w) => Math.min(w, Math.max(7, Math.min(age, span)));
    const r7 = x.sold7 / obs(7); const r30 = x.sold30 / obs(30); const r90 = x.sold90 / obs(90);
    x.velocity = 0.25 * r7 + 0.45 * r30 + 0.3 * r90; // unidades por dia (pesa mais o recente)
    x.trend = x.sold7 >= 3 && r7 > 1.5 * r30 ? 'subindo' : x.sold30 >= 4 && r7 < 0.5 * r30 ? 'caindo' : 'estavel';
    x.stock = Number(p.stock_qty) || 0;
    x.pack = Math.max(1, Number(p.pack_size) || 1);
    x.cost = Number(p.cost_price) || 0;
    x.price = priceOf(p);
    x.unitProfit = x.price - x.cost;
    x.coverDays = x.velocity > 0 ? Math.max(0, x.stock) / x.velocity : Infinity;
    x.reorderPoint = Math.ceil(x.velocity * lead + Number(p.min_stock || 0));
    x.targetStock = Math.ceil(x.velocity * (lead + cover) + Number(p.min_stock || 0));
    x.lastCost = x.costs.length ? x.costs[x.costs.length - 1].cost : x.cost;
    x.daysSinceSale = x.lastSale ? ageDays(x.lastSale) : null;
    x.age = age;

    // situação do estoque
    const have = x.stock + x.onOrder;
    if (!p.active) x.status = 'ok';
    else if (x.velocity > 0 && x.stock <= 0) x.status = 'ruptura';
    else if (x.velocity > 0 && x.coverDays <= lead && have <= x.reorderPoint) x.status = 'urgente';
    else if (x.velocity > 0 && have <= x.reorderPoint) x.status = 'repor';
    else if (Number(p.min_stock) > 0 && have < Number(p.min_stock)) x.status = 'minimo';
    else x.status = x.velocity > 0 ? 'ok' : 'parado';

    // sugestão de compra (arredondada para caixas fechadas)
    x.suggestQty = 0;
    if (['ruptura', 'urgente', 'repor', 'minimo'].includes(x.status)) {
      const need = x.status === 'minimo' ? Number(p.min_stock) - have : x.targetStock - have;
      if (need > 0) x.suggestQty = Math.ceil(need / x.pack) * x.pack;
    }

    // margem (sobre o preço cheio) e preço sugerido para a meta
    x.margin = x.price > 0 && x.cost > 0 ? (x.price - x.cost) / x.price : null;
    x.fullMargin = Number(p.sale_price) > 0 && x.cost > 0 ? (Number(p.sale_price) - x.cost) / Number(p.sale_price) : null;
    x.belowTarget = x.fullMargin !== null && x.fullMargin < target - 0.02;
    x.suggestedPrice = x.cost > 0 ? up90(x.cost / (1 - target)) : null;

    // custo de compra: compara a última entrada com a anterior
    x.costChange = null;
    if (x.costs.length >= 2) {
      const last = x.costs[x.costs.length - 1].cost; const prev = x.costs[x.costs.length - 2].cost;
      if (prev > 0 && Math.abs(last - prev) / prev >= 0.05) x.costChange = { prev, last, pct: (last - prev) / prev, at: x.costs[x.costs.length - 1].at };
    }

    // encalhe e excesso
    x.stale = p.active && x.stock > 0 && age >= cfg.stale_days && (x.daysSinceSale === null || x.daysSinceSale >= cfg.stale_days);
    x.excessUnits = 0;
    if (p.active && x.velocity > 0 && x.coverDays > Math.max(90, 3 * cover)) x.excessUnits = Math.max(0, x.stock - x.targetStock);
    x.tied = Math.max(0, x.stock) * x.cost;
    if (x.stale) {
      const promo = down90(Number(p.sale_price) * 0.8);
      x.promoSuggestion = x.cost > 0 && promo <= x.cost * 1.1 ? up90(x.cost * 1.1) : promo;
    }
    items.push(x);
  }

  // ------------------------------------------------------------- curva ABC (lucro dos últimos 90 dias)
  const ranked = items.filter((x) => x.profit90 > 0).sort((a, b) => b.profit90 - a.profit90);
  const totalProfit = ranked.reduce((a, x) => a + x.profit90, 0);
  let acc = 0;
  for (const x of ranked) { const before = acc; acc += x.profit90; x.abc = before / totalProfit < 0.8 ? 'A' : before / totalProfit < 0.95 ? 'B' : 'C'; x.share = x.profit90 / totalProfit; }
  for (const x of items) if (!x.abc) { x.abc = x.sold90 > 0 ? 'C' : null; x.share = 0; }
  const abc = { A: [], B: [], C: [] };
  for (const x of ranked) abc[x.abc].push(x);

  // ------------------------------------------------------------- números da loja
  const sum = (arr, f) => arr.reduce((a, s) => a + f(s), 0);
  const inDays = (from, to) => done.filter((s) => { const a = ageDays(s.created_at); return a >= from && a < to; });
  const period = (list) => {
    const revenue = sum(list, (s) => Number(s.total)); const cogs = sum(list, (s) => Number(s.cost_total || 0));
    return { revenue, cogs, profit: revenue - cogs, n: list.length, ticket: list.length ? revenue / list.length : 0, margin: revenue > 0 ? (revenue - cogs) / revenue : null };
  };
  const last30 = period(inDays(0, 30)); const prev30 = period(inDays(30, 60));
  const monthStart = new Date(now.getFullYear(), now.getMonth(), 1);
  const mtd = period(done.filter((s) => new Date(s.created_at) >= monthStart));
  const dim = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const elapsed = Math.max(1, (T - monthStart.getTime()) / DAY);
  const active = items.filter((x) => x.p.active);
  const stockCost = sum(active, (x) => Math.max(0, x.stock) * x.cost);
  const stockPrice = sum(active, (x) => Math.max(0, x.stock) * x.price);
  const cogs90 = sum(items, (x) => x.cogs90);
  const dailyCogs = cogs90 / Math.min(90, Math.max(7, span));
  const weekday = Array.from({ length: 7 }, (_, d) => ({ d, revenue: 0, n: 0 }));
  const hours = Array.from({ length: 24 }, (_, h) => ({ h, revenue: 0, n: 0 }));
  for (const s of inDays(0, 90)) { const d = new Date(s.created_at); weekday[d.getDay()].revenue += Number(s.total); weekday[d.getDay()].n += 1; hours[d.getHours()].revenue += Number(s.total); hours[d.getHours()].n += 1; }
  const kpis = {
    last30, prev30, growth: prev30.revenue > 0 ? (last30.revenue - prev30.revenue) / prev30.revenue : null,
    mtd, projection: mtd.revenue / elapsed * dim, projectionProfit: mtd.profit / elapsed * dim,
    stockUnits: sum(active, (x) => Math.max(0, x.stock)), stockCost, stockPrice, stockProfit: stockPrice - stockCost,
    daysOfStock: dailyCogs > 0 ? stockCost / dailyCogs : null, turnoverYear: dailyCogs > 0 && stockCost > 0 ? (dailyCogs * 365) / stockCost : null,
    span, weekday, hours: hours.filter((h) => h.n > 0),
  };

  // ------------------------------------------------------------- listas
  const suggestions = items.filter((x) => x.suggestQty > 0)
    .sort((a, b) => STATUS[b.status].rank - STATUS[a.status].rank || (ABC_RANK[b.abc] || 0) - (ABC_RANK[a.abc] || 0) || b.velocity * b.unitProfit - a.velocity * a.unitProfit);
  const stale = items.filter((x) => x.stale).sort((a, b) => b.tied - a.tied);
  const excess = items.filter((x) => x.excessUnits > 0).sort((a, b) => b.excessUnits * b.cost - a.excessUnits * a.cost);
  const margins = items.filter((x) => x.p.active && x.belowTarget && x.suggestedPrice > Number(x.p.sale_price)).sort((a, b) => (b.suggestedPrice - Number(b.p.sale_price)) * (b.velocity || 0.01) - (a.suggestedPrice - Number(a.p.sale_price)) * (a.velocity || 0.01));
  const costUps = items.filter((x) => x.costChange && x.costChange.pct > 0).sort((a, b) => b.costChange.pct - a.costChange.pct);
  const costDowns = items.filter((x) => x.costChange && x.costChange.pct < 0);
  const pairs = [...pairCount.entries()].filter(([, n]) => n >= 2).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k, n]) => {
    const [a, b] = k.split('|').map((id) => M.get(id));
    const full = a.price + b.price; const kit = down90(full * 0.9); const cost = a.cost + b.cost;
    return { a, b, n, full, kit, kitMargin: kit > 0 && cost > 0 ? (kit - cost) / kit : null };
  }).filter((k) => k.a.p.active && k.b.p.active);

  // ------------------------------------------------------------- oportunidades (R$)
  const opportunities = {
    repricing: sum(margins, (x) => (x.suggestedPrice - Number(x.p.sale_price)) * x.velocity * 30),
    lostProfit: sum(items.filter((x) => x.status === 'ruptura' || x.status === 'urgente'), (x) => Math.max(0, x.unitProfit) * x.velocity * 30),
    staleCapital: sum(stale, (x) => x.tied),
    excessCapital: sum(excess, (x) => x.excessUnits * x.cost),
    purchaseTotal: sum(suggestions, (x) => x.suggestQty * x.lastCost),
  };

  // ------------------------------------------------------------- alertas
  const alerts = [];
  const A = (level, kind, title, text, extra = {}) => alerts.push({ level, kind, title, text, ...extra });
  const brl = (n) => `R$ ${Number(n).toFixed(2).replace('.', ',')}`;
  const dias = (n) => (n < 1 ? 'menos de 1 dia' : `${Math.floor(n)} ${Math.floor(n) === 1 ? 'dia' : 'dias'}`);
  for (const x of items) {
    const p = x.p; if (!p.active) continue;
    if (!(Number(p.sale_price) > 0)) A('critico', 'sem_preco', x.name, 'Está sem preço de venda. Ninguém consegue comprar pela vitrine e o caixa vende de graça.', { x });
    else if (x.cost > 0 && x.price < x.cost) A('critico', 'abaixo_custo', x.name, `Vendido a ${brl(x.price)} e custa ${brl(x.cost)}: cada venda dá prejuízo.`, { x });
    if (x.status === 'ruptura') A('critico', 'ruptura', x.name, `Esgotado, mas vende ~${num1(x.velocity * 7)} por semana. Cada semana sem ele deixa de render ~${brl(Math.max(0, x.unitProfit) * x.velocity * 7)} de lucro.`, { x });
    else if (x.status === 'urgente') A('atencao', 'urgente', x.name, `Dá para ${dias(x.coverDays)} e o fornecedor leva ~${lead} dias para entregar. Peça hoje.`, { x });
    else if (x.status === 'repor') A('atencao', 'repor', x.name, `Chegou ao ponto de pedido (${x.reorderPoint} un.). Estoque para ~${dias(x.coverDays)}.`, { x });
    else if (x.status === 'minimo') A('atencao', 'minimo', x.name, `Tem ${x.stock} un. e o mínimo combinado é ${p.min_stock}.`, { x });
    if (x.costChange && x.costChange.pct > 0) A('atencao', 'custo_subiu', x.name, `O custo subiu ${pct(x.costChange.pct)} (de ${brl(x.costChange.prev)} para ${brl(x.costChange.last)}). Negocie ou compare outro fornecedor${x.belowTarget ? `; para manter a meta, o preço iria a ${brl(x.suggestedPrice)}` : ''}.`, { x });
    if (x.belowTarget && x.suggestedPrice > Number(p.sale_price) && !(x.cost > 0 && x.price < x.cost)) A('atencao', 'margem', x.name, `Margem de ${pct(x.fullMargin)}, abaixo da meta de ${cfg.target_margin}%. Preço sugerido: ${brl(x.suggestedPrice)}.`, { x });
    if (x.stale) A('info', 'encalhado', x.name, `${x.daysSinceSale === null ? 'Nunca vendeu' : `Sem venda há ${Math.floor(x.daysSinceSale)} dias`} e prende ${brl(x.tied)} em ${x.stock} un. Sugestão: promoção a ${brl(x.promoSuggestion)}.`, { x });
    if (x.excessUnits > 0) A('info', 'excesso', x.name, `Estoque para ~${Math.round(x.coverDays)} dias. Há ${x.excessUnits} un. a mais (${brl(x.excessUnits * x.cost)} parados). Segure as próximas compras.`, { x });
    if (x.cost <= 0 && x.stock > 0) A('info', 'sem_custo', x.name, 'Sem custo cadastrado: não dá para calcular margem nem lucro dele.', { x });
    if (p.show_in_catalog && x.stock > 0 && !p.image_url) A('info', 'sem_foto', x.name, 'Está na vitrine sem foto. Produtos com foto vendem mais.', { x });
    if (x.trend === 'subindo' && x.status === 'ok') A('info', 'subindo', x.name, `As vendas da última semana estão acima do normal (${x.sold7} un.). Fique de olho no estoque.`, { x });
  }
  for (const o of orders) {
    if (o.status !== 'enviado' || !o.sent_at) continue;
    const d = ageDays(o.sent_at);
    if (d > lead + 3) A('atencao', 'pedido_atrasado', `Pedido nº ${o.number}${o.supplier ? ` · ${o.supplier}` : ''}`, `Enviado há ${Math.floor(d)} dias e ainda não foi recebido. Cobre o fornecedor.`, { order: o });
  }
  alerts.sort((a, b) => LEVELS[a.level] - LEVELS[b.level]);

  return {
    cfg, items, byId: new Map(items.map((x) => [x.id, x])), kpis, abc, suggestions, stale, excess, margins,
    costUps, costDowns, pairs, opportunities, alerts,
    counts: { critico: alerts.filter((a) => a.level === 'critico').length, atencao: alerts.filter((a) => a.level === 'atencao').length, info: alerts.filter((a) => a.level === 'info').length },
  };
}

const num1 = (n) => (n >= 10 ? String(Math.round(n)) : String(Math.round(n * 10) / 10).replace('.', ','));
const pct = (n) => `${Math.round(n * 100)}%`;

/** Agrupa a sugestão de compra por fornecedor. */
export function bySupplier(list) {
  const g = new Map();
  for (const x of list) {
    const k = x.p.supplier || x.p.brand || 'Sem fornecedor';
    if (!g.has(k)) g.set(k, []);
    g.get(k).push(x);
  }
  return [...g.entries()].map(([supplier, rows]) => ({ supplier, rows, total: rows.reduce((a, x) => a + x.qty * x.unitCost, 0) }))
    .sort((a, b) => b.total - a.total);
}

/**
 * Cabe no orçamento? Escolhe primeiro o que está esgotado/urgente, depois a curva A, depois o que mais dá lucro por dia.
 * Se um item não couber inteiro, leva menos caixas (nunca menos de uma).
 */
export function fitBudget(lines, budget) {
  const order = [...lines].sort((a, b) => STATUS[b.status].rank - STATUS[a.status].rank || (ABC_RANK[b.abc] || 0) - (ABC_RANK[a.abc] || 0) || b.velocity * b.unitProfit - a.velocity * a.unitProfit);
  let left = Number(budget) || 0; const out = [];
  for (const l of order) {
    const full = l.qty * l.unitCost;
    if (full <= left) { out.push({ ...l }); left -= full; continue; }
    const packCost = l.pack * l.unitCost;
    const packs = packCost > 0 ? Math.floor(left / packCost) : 0;
    if (packs >= 1) { out.push({ ...l, qty: packs * l.pack, cut: true }); left -= packs * packCost; }
  }
  return { lines: out, total: (Number(budget) || 0) - left, left };
}

/** Resumo enxuto para a consultora com IA (sem custos de outros clientes, sem dados pessoais). */
export function snapshot(an, { storeName = 'Florzinha' } = {}) {
  const k = an.kpis; const r = (n) => (n === null || n === undefined || !Number.isFinite(n) ? null : r2(n));
  const prod = (x) => ({
    produto: x.name.slice(0, 70), marca: x.p.brand || undefined, fornecedor: x.p.supplier || undefined, estoque: x.stock,
    vendidos_7d: x.sold7, vendidos_30d: x.sold30, vendidos_90d: x.sold90, giro_dia: r(x.velocity),
    dias_de_estoque: Number.isFinite(x.coverDays) ? Math.round(x.coverDays) : null, custo: r(x.cost), preco: r(Number(x.p.sale_price)),
    promocao: x.price < Number(x.p.sale_price) ? r(x.price) : undefined, margem_pct: x.fullMargin === null ? null : Math.round(x.fullMargin * 100),
    lucro_90d: r(x.profit90), curva: x.abc || undefined, situacao: STATUS[x.status].label, em_pedido: x.onOrder || undefined,
    caixa_com: x.pack > 1 ? x.pack : undefined, tendencia: x.trend !== 'estavel' ? x.trend : undefined,
    dias_sem_vender: x.daysSinceSale === null ? 'nunca vendeu' : Math.floor(x.daysSinceSale),
  });
  const actives = an.items.filter((x) => x.p.active);
  const important = new Set([...an.suggestions, ...an.abc.A, ...an.margins.slice(0, 15), ...an.stale.slice(0, 15), ...an.excess.slice(0, 10), ...an.costUps.slice(0, 10)].map((x) => x.id));
  const rest = actives.filter((x) => !important.has(x.id)).sort((a, b) => b.profit90 - a.profit90 || b.tied - a.tied);
  const chosen = [...actives.filter((x) => important.has(x.id)), ...rest].slice(0, 120);
  const WD = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];
  return {
    loja: storeName, segmento: 'loja de maquiagem (física e vitrine online)', data: new Date().toISOString().slice(0, 10),
    dias_de_historico: Math.round(k.span),
    parametros: { meta_margem_pct: an.cfg.target_margin, prazo_entrega_fornecedor_dias: an.cfg.lead_time_days, cobertura_desejada_dias: an.cfg.cover_days, dias_para_encalhe: an.cfg.stale_days },
    resultados: {
      ultimos_30d: { faturamento: r(k.last30.revenue), lucro_bruto: r(k.last30.profit), margem_pct: k.last30.margin === null ? null : Math.round(k.last30.margin * 100), vendas: k.last30.n, ticket_medio: r(k.last30.ticket) },
      '30d_anteriores': { faturamento: r(k.prev30.revenue), lucro_bruto: r(k.prev30.profit), vendas: k.prev30.n },
      mes_atual: { faturamento_ate_hoje: r(k.mtd.revenue), projecao_faturamento: r(k.projection), projecao_lucro: r(k.projectionProfit) },
      estoque: { unidades: k.stockUnits, valor_custo: r(k.stockCost), valor_venda: r(k.stockPrice), dias_de_estoque: k.daysOfStock === null ? null : Math.round(k.daysOfStock), giro_ano: r(k.turnoverYear) },
      faturamento_por_dia_semana_90d: Object.fromEntries(k.weekday.map((w) => [WD[w.d], r(w.revenue)])),
      faturamento_por_hora_90d: Object.fromEntries(k.hours.map((h) => [`${h.h}h`, r(h.revenue)])),
    },
    oportunidades_calculadas: {
      ganho_mensal_ajustando_precos: r(an.opportunities.repricing), lucro_mensal_em_risco_por_falta: r(an.opportunities.lostProfit),
      capital_parado_em_encalhados: r(an.opportunities.staleCapital), capital_em_excesso: r(an.opportunities.excessCapital),
      total_da_sugestao_de_compra: r(an.opportunities.purchaseTotal),
    },
    sugestao_de_compra: an.suggestions.slice(0, 40).map((x) => ({ produto: x.name.slice(0, 70), fornecedor: x.p.supplier || x.p.brand || undefined, quantidade: x.suggestQty, custo_unit: r(x.lastCost), motivo: STATUS[x.status].label })),
    combinacoes_frequentes: an.pairs.map((pp) => ({ itens: [pp.a.name.slice(0, 60), pp.b.name.slice(0, 60)], vendas_juntas_90d: pp.n, preco_separado: r(pp.full), kit_sugerido: r(pp.kit) })),
    aumentos_de_custo: an.costUps.slice(0, 15).map((x) => ({ produto: x.name.slice(0, 70), de: r(x.costChange.prev), para: r(x.costChange.last) })),
    alertas: an.alerts.slice(0, 40).map((a) => `[${a.level}] ${a.title}: ${a.text}`),
    produtos: chosen.map(prod),
    total_de_produtos_ativos: actives.length,
  };
}
