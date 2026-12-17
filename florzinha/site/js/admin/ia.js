// Consultora com IA: os números da loja vão resumidos para o Claude (Anthropic), que devolve um plano de ação.
// A chave da Anthropic fica guardada no servidor (o navegador nunca a lê de volta).
import { html, raw, $, icon, toast, busy, sheet, confirmBox, money, fmtWhen, waLink } from '../lib.js';
import { db, q } from './core.js';

const EXEMPLOS = [
  'O que eu compro primeiro se tiver só R$ 1.000 este mês?',
  'Quais produtos devo colocar em promoção e por quanto?',
  'Como aumentar o ticket médio da loja?',
  'Onde estou perdendo dinheiro?',
];
const PRIO = { alta: ['Alta', 'bad'], media: ['Média', 'warn'], baixa: ['Baixa', 'grey'] };
const CAT = { compras: 'Compras', precos: 'Preços', promocao: 'Promoção', estoque: 'Estoque', vendas: 'Vendas', custos: 'Custos' };

async function callAI(body) {
  const { data, error } = await db.functions.invoke('consultora', { body });
  if (error) {
    let msg = error.message || 'A consultora não respondeu.';
    try { const j = await error.context.json(); if (j?.error) msg = j.error; } catch { /* sem corpo */ }
    if (/Failed to send a request|Failed to fetch/i.test(msg)) msg = 'Não consegui falar com a consultora. Confira a internet e tente de novo.';
    throw new Error(msg);
  }
  return data;
}

/** Plano devolvido pela IA. Todo texto passa pelo escape do html``. */
export function reportHTML(c, { question = '', when = null } = {}) {
  const acoes = [...(c.acoes || [])].sort((a, b) => Object.keys(PRIO).indexOf(a.prioridade) - Object.keys(PRIO).indexOf(b.prioridade));
  const nota = Math.max(0, Math.min(10, Number(c.nota_saude) || 0));
  return html`<div class="ai-report stack">
    ${when ? html`<small class="muted">${fmtWhen(when)}</small>` : ''}
    ${question ? html`<div class="ai-q"><small>Sua pergunta</small><p>${question}</p></div>` : ''}
    ${c.resposta ? html`<div class="card pad ai-answer"><p class="pre">${c.resposta}</p></div>` : ''}
    <div class="ai-health card pad"><div class="ai-score" style="--p:${nota * 10}"><b>${nota}</b><small>/10</small></div>
      <div class="grow"><small class="muted">Saúde da loja</small><p>${c.comentario_nota}</p></div></div>
    ${c.resumo ? html`<p class="pre">${c.resumo}</p>` : ''}
    ${acoes.length ? html`<div class="sec-head"><h3>${raw(icon.check)} Plano de ação</h3></div>
      <div class="card slist">${acoes.map((a) => html`<div class="ai-act">
        <div class="row between gap"><strong>${a.titulo}</strong>${a.impacto_reais_mes > 0 ? html`<b class="pos nowrap">+${money(a.impacto_reais_mes)}/mês</b>` : ''}</div>
        <p class="pre small">${a.detalhe}</p>
        <div class="row gap wrap"><span class="badge ${PRIO[a.prioridade]?.[1] || 'grey'}">${PRIO[a.prioridade]?.[0] || a.prioridade}</span><span class="badge grey">${CAT[a.categoria] || a.categoria}</span><span class="badge grey">${a.prazo}</span></div>
      </div>`)}</div>` : ''}
    ${c.compras?.length ? html`<div class="sec-head"><h3>${raw(icon.box)} O que comprar</h3></div>
      <div class="card slist">${c.compras.map((x) => html`<div class="mrow"><span class="grow"><strong class="clip">${x.produto}</strong><small class="muted pre">${x.motivo}</small></span><b class="right nowrap">${x.quantidade} un.</b></div>`)}</div>` : ''}
    ${c.precos?.length ? html`<div class="sec-head"><h3>${raw(icon.tag)} Preços</h3></div>
      <div class="card slist">${c.precos.map((x) => html`<div class="mrow"><span class="grow"><strong class="clip">${x.produto}</strong><small class="muted pre">${x.motivo}</small></span>
        <span class="right nowrap"><s class="muted small">${money(x.preco_atual)}</s> <b>${money(x.preco_sugerido)}</b></span></div>`)}</div>` : ''}
    ${c.promocoes?.length ? html`<div class="sec-head"><h3>${raw(icon.star)} Promoções e kits</h3></div>
      <div class="card slist">${c.promocoes.map((x) => html`<div class="ai-act"><strong>${x.titulo}</strong><p class="small">${x.mecanica}</p>
        ${x.produtos?.length ? html`<small class="muted">${x.produtos.join(' · ')}</small>` : ''}<p class="small muted pre">${x.motivo}</p></div>`)}</div>` : ''}
    ${c.riscos?.length ? html`<div class="sec-head"><h3>${raw(icon.alert)} Riscos</h3></div>
      <ul class="ai-risks">${c.riscos.map((r) => html`<li>${r}</li>`)}</ul>` : ''}
    <p class="tiny muted">Sugestões geradas por IA a partir dos números da loja. Confira antes de aplicar.</p>
  </div>`;
}

function reportText(c, question) {
  const out = ['*Plano da Consultora Florzinha*', ''];
  if (question) out.push(`Pergunta: ${question}`, '');
  if (c.resposta) out.push(c.resposta, '');
  if (c.resumo) out.push(c.resumo, '');
  (c.acoes || []).forEach((a, n) => out.push(`${n + 1}. ${a.titulo} (${a.prazo})${a.impacto_reais_mes > 0 ? ` · +${money(a.impacto_reais_mes)}/mês` : ''}\n   ${a.detalhe}`));
  return out.join('\n');
}

export function openReport(r) {
  const c = r.content || {};
  const s = sheet({
    title: r.kind === 'pergunta' ? 'Resposta da consultora' : 'Análise da consultora', full: true,
    body: html`${reportHTML(c, { question: r.question, when: r.created_at })}
      <div class="row gap" style="margin-top:14px"><button class="btn soft grow" data-share>${raw(icon.share)} Compartilhar</button></div>`,
  });
  $('[data-share]', s.el).addEventListener('click', async () => {
    const text = reportText(c, r.question);
    if (navigator.share) { try { await navigator.share({ text }); return; } catch (e) { if (e?.name === 'AbortError') return; } }
    window.open(waLink('', text), '_blank', 'noopener');
  });
  return s.closed;
}

/** Desenha a seção "Consultora IA" dentro de `box`. getData() devolve o resumo da análise. */
export async function mountIA(host, { getData }) {
  const box = document.createElement('div'); box.className = 'stack'; host.replaceChildren(box);
  const again = () => mountIA(host, { getData });
  box.innerHTML = '<div class="spinner"></div>';
  let st; let history = [];
  try {
    [st, history] = await Promise.all([
      q(db.rpc('ai_status')),
      q(db.from('ai_reports').select('id, created_at, kind, question, content, author_name').order('created_at', { ascending: false }).limit(20)),
    ]);
  } catch (e) { console.error(e); box.innerHTML = html`<div class="card pad">Não foi possível abrir a consultora agora. Toque em atualizar (↻) no alto.</div>`.s; return; }

  if (!st.configured) {
    box.innerHTML = html`<section class="card pad stack ai-setup">
      <div class="ai-hero">${raw(icon.spark)}<div><h3>Consultora com inteligência artificial</h3>
        <p class="muted small">Ela lê os números da loja (vendas, estoque, margens, alertas) e devolve um plano: o que comprar, que preço ajustar, que promoção fazer e onde está o risco. Usa o Claude, da Anthropic.</p></div></div>
      <ol class="steps small">
        <li>Entre em <b>console.anthropic.com</b> com o seu e-mail e cadastre uma forma de pagamento (o uso é cobrado pela Anthropic, por análise: em geral alguns centavos de dólar cada).</li>
        <li>Vá em <b>API Keys › Create Key</b> e copie a chave (começa com <code>sk-ant-</code>).</li>
        <li>Cole abaixo e toque em <b>Ativar</b>. A chave fica guardada no servidor da loja e não aparece mais aqui.</li>
      </ol>
      <form class="stack" data-key-form autocomplete="off">
        <label class="field"><span>Chave da API da Anthropic</span><input name="key" type="password" autocomplete="off" spellcheck="false" placeholder="sk-ant-…" required></label>
        <button class="btn primary block" type="submit">${raw(icon.spark)} Ativar consultora</button>
      </form>
      <p class="tiny muted">Os números enviados são só da loja (produtos, quantidades, preços e totais). Nome, telefone ou documento de clientes não vão para a IA.</p>
    </section>`.s;
    const form = $('[data-key-form]', box);
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      busy($('button', form), async () => {
        await q(db.rpc('ai_set_key', { p_key: form.elements.key.value })); form.reset();
        toast('Consultora ativada'); again();
      });
    });
    return;
  }

  const left = Math.max(0, st.daily_limit - st.used_today);
  box.innerHTML = html`<section class="card pad stack ai-box">
      <div class="ai-hero">${raw(icon.spark)}<div><h3>Consultora com IA</h3><p class="muted small">Ela recebe o resumo da análise (giro, margens, estoque, alertas) e devolve um plano de ação com impacto em reais.</p></div></div>
      <button class="btn primary lg block" data-run ${left ? '' : 'disabled'}>${raw(icon.spark)} Gerar análise completa da loja</button>
      <form class="stack" data-ask>
        <label class="field"><span>Ou pergunte à consultora</span><textarea name="q" maxlength="500" rows="2" placeholder="Ex.: ${EXEMPLOS[0]}"></textarea></label>
        <div class="chips wrap">${EXEMPLOS.map((x) => html`<button type="button" class="chip" data-ex="${x}">${x}</button>`)}</div>
        <button class="btn soft block" type="submit" ${left ? '' : 'disabled'}>Perguntar</button>
      </form>
      <p class="tiny muted" data-usage>${left} de ${st.daily_limit} consultas restantes nas últimas 24 h · leva de 30 segundos a 2 minutos.</p>
    </section>
    <div data-out></div>
    <div class="sec-head"><h3>Histórico</h3></div>
    ${history.length ? html`<div class="card slist">${history.map((r) => html`<button class="srow" data-rep="${r.id}">
      <span class="grow"><strong class="clip">${r.kind === 'pergunta' ? r.question : 'Análise completa'}</strong>
        <small class="muted clip">${fmtWhen(r.created_at)}${r.author_name ? ` · ${r.author_name}` : ''}${r.content?.nota_saude !== undefined ? ` · saúde ${r.content.nota_saude}/10` : ''}</small></span>${raw(icon.right)}</button>`)}</div>`
      : html`<div class="card pad muted small">As análises feitas ficam guardadas aqui.</div>`}
    <button class="link-btn danger-link" data-off>Desativar consultora (apagar a chave)</button>`.s;

  const out = $('[data-out]', box);
  const run = (btn, body) => busy(btn, async () => {
    const d = getData();
    if (!d) throw new Error('Os números da loja ainda estão carregando. Tente em alguns segundos.');
    out.innerHTML = html`<div class="card pad ai-wait"><div class="spinner"></div><p>A consultora está estudando os números da loja…<br><small class="muted">Pode levar até 2 minutos. Não feche esta tela.</small></p></div>`.s;
    out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    try {
      const r = await callAI({ ...body, dados: d });
      out.innerHTML = '';
      toast('Análise pronta');
      await openReport({ ...r, kind: body.modo, question: body.pergunta || '', created_at: new Date().toISOString() });
      again();
    } catch (e) { out.innerHTML = ''; throw e; }
  });
  $('[data-run]', box).addEventListener('click', (e) => run(e.currentTarget, { modo: 'analise' }));
  const ask = $('[data-ask]', box);
  ask.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = ask.elements.q.value.trim();
    if (text.length < 5) { toast('Escreva a sua pergunta.', 'err'); return; }
    run($('button[type=submit]', ask), { modo: 'pergunta', pergunta: text });
  });
  box.addEventListener('click', async (e) => {
    const ex = e.target.closest('[data-ex]'); if (ex) { ask.elements.q.value = ex.dataset.ex; ask.elements.q.focus(); return; }
    const rep = e.target.closest('[data-rep]'); if (rep) { const r = history.find((x) => x.id === rep.dataset.rep); if (r) openReport(r); return; }
    if (e.target.closest('[data-off]') && await confirmBox('A chave da Anthropic será apagada do servidor. Para voltar a usar, será preciso colar uma chave de novo.', { ok: 'Desativar', danger: true })) {
      await busy(e.target.closest('[data-off]'), async () => { await q(db.rpc('ai_set_key', { p_key: '' })); toast('Consultora desativada'); again(); });
    }
  });
}
