import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useMeta } from '../App'
import { CartaoAlerta, PODE_PLANEJAR } from '../componentes/alerta'
import { ANIM, AoAparecer, Estado, Kpi, NotaFonte, Pagina, Secao, useDados } from '../componentes/ui'
import { lazy, Suspense } from 'react'
import { Alerta, competencia, data, fmt, Indicador } from '../servicos/api'

const MapaMini = lazy(() => import('../componentes/mapa-mini'))

const DIMENSAO: Record<string, string> = { BASE: 'População e Atenção Primária', M1: 'Vigilância', M2: 'Financiamento da APS', M4: 'Equipes e produtividade', M5: 'Custos, frota e TFD', M6: 'Planejamento e contas', M7: 'Rede e regulação', M9: 'Compras' }

type Painel = {
  cartoes: (Indicador & { modulo: string })[]; alertas: Alerta[]; total_alertas: number
  resumo: { texto: string; modo: string; situacao: string; fontes: string[] }
  previsao_atendimentos: { historico: { periodo: string; valor: number }[]; previsao: { periodo: string; valor: number; min: number; max: number }[]; erro_medio_pct: number; metodo: string; fonte: any }
}

export default function Painel() {
  const { meta } = useMeta()
  const { dados, erro } = useDados<Painel>('/painel')
  if (!dados) return <Pagina titulo="Painel 360"><Estado erro={erro} carregando /></Pagina>
  const altas = dados.alertas.filter((a) => a.prioridade === 1).length
  const [titulo, ...linhas] = dados.resumo.texto.split('\n').filter(Boolean)
  return (
    <Pagina titulo="Painel 360" intro={<>Situação da saúde de Cutias com os dados disponíveis em {data(meta!.data_referencia)}. {altas > 0 && <>Há <strong className="font-semibold text-ink">{altas} {altas === 1 ? 'assunto' : 'assuntos'} de prioridade alta</strong> para decidir.</>}</>}
      acoes={<a className="btn btn-primario" href="#/alertas">Ver os {dados.total_alertas} alertas</a>}>

      <div className="grid lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] gap-5 items-start">
        <section aria-labelledby="t-rede">
          <h2 id="t-rede" className="text-section font-semibold mb-3">A rede no território</h2>
          <Suspense fallback={<div className="card h-[380px]" />}><MapaMini /></Suspense>
        </section>
        <section aria-labelledby="t-resumo">
          <h2 id="t-resumo" className="text-section font-semibold mb-3">Resumo da semana</h2>
          <div className="card p-5">
            <p className="font-medium">{titulo}</p>
            <ul className="mt-2 space-y-1.5 text-ink-2">
              {linhas.map((l, k) => <li key={k}>{l.replace(/^•\s*/, '– ')}</li>)}
            </ul>
            <p className="text-caption text-ink-3 mt-4 pt-3 border-t border-line">Texto gerado a partir dos números; é um rascunho, revise antes de divulgar. Fontes: {dados.resumo.fontes.join(', ')}.</p>
          </div>
        </section>
      </div>

      <Secao titulo="O que precisa de decisão" descricao="Os três alertas mais urgentes. Cada um cruza pelo menos duas informações e traz opções com custo e prazo.">
        <div className="grid gap-4">
          {dados.alertas.slice(0, 3).map((a) => <CartaoAlerta key={a.codigo} a={a} podePlanejar={PODE_PLANEJAR.includes(meta!.usuario.perfil)} />)}
        </div>
        {dados.alertas.length > 3 && <p className="mt-3"><a className="link" href="#/alertas">Ver todos os alertas e planos de ação</a></p>}
      </Secao>

      <Secao titulo="Indicadores principais" descricao="Cada número tem uma ficha com fórmula e fonte. Clique em “Fonte” para ver de onde veio.">
        <div className="space-y-6">
          {Object.entries(agrupar(dados.cartoes)).map(([mod, cs]) => (
            <div key={mod}>
              <h3 className="text-ink-2 font-semibold mb-2">{DIMENSAO[mod] ?? mod}</h3>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] grade-kpi">
                {cs.map((c) => <Kpi key={c.codigo} i={c} />)}
              </div>
            </div>
          ))}
        </div>
      </Secao>

      <Previsao p={dados.previsao_atendimentos} />
    </Pagina>
  )
}

function Previsao({ p }: { p: Painel['previsao_atendimentos'] }) {
  const d = [
    ...p.historico.slice(-18).map((h, k, arr) => ({ periodo: h.periodo, real: h.valor, ...(k === arr.length - 1 ? { previsto: h.valor } : {}) })),
    ...p.previsao.map((x) => ({ periodo: x.periodo, previsto: x.valor, faixa: [x.min, x.max] })),
  ]
  const prox = p.previsao[0]
  return (
    <Secao titulo="Atendimentos na Atenção Primária: próximos 6 meses" descricao={`Previsão em faixa, não em número exato. Nos testes com meses passados, a previsão errou em média ${fmt(p.erro_medio_pct, 0)}%.`}>
      <div className="card p-5">
        <p className="text-ink-2 mb-3">Para {competencia(prox.periodo)}, o esperado é entre <strong className="num font-semibold text-ink">{fmt(prox.min)}</strong> e <strong className="num font-semibold text-ink">{fmt(prox.max)}</strong> atendimentos individuais.</p>
        <div role="img" aria-label={`Atendimentos mensais dos últimos 18 meses e previsão para os próximos 6, entre ${fmt(prox.min)} e ${fmt(prox.max)} no primeiro mês`}>
          <AoAparecer altura={260}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={d} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--color-line)" />
              <XAxis dataKey="periodo" tickFormatter={competencia} tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={{ stroke: 'var(--color-line-strong)' }} minTickGap={16} />
              <YAxis tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={false} width={48} />
              <Tooltip labelFormatter={(l) => competencia(String(l))} formatter={(v: any, n: any) => [Array.isArray(v) ? `${fmt(v[0])} a ${fmt(v[1])}` : fmt(v), n === 'faixa' ? 'Faixa provável' : n === 'real' ? 'Registrado' : 'Previsto']} contentStyle={{ borderRadius: 8, border: 'none', boxShadow: 'var(--shadow-pop)', fontSize: 13 }} itemStyle={{ color: 'var(--color-ink)' }} />
              <Area dataKey="faixa" stroke="none" fill="var(--color-accent-soft)" {...ANIM} animationBegin={ANIM.animationBegin + ANIM.animationDuration} animationDuration={500} />
              <Line dataKey="real" stroke="var(--color-accent-ink)" strokeWidth={2} dot={false} {...ANIM} />
              <Line dataKey="previsto" stroke="var(--color-accent-ink)" strokeWidth={2} strokeDasharray="5 4" dot={false} {...ANIM} animationBegin={ANIM.animationBegin + ANIM.animationDuration} animationDuration={500} />
            </ComposedChart>
          </ResponsiveContainer>
          </AoAparecer>
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-caption text-ink-2">
          <span className="inline-flex items-center gap-1.5"><span className="inline-block w-4 h-0.5 bg-accent-ink" />Registrado</span>
          <span className="inline-flex items-center gap-1.5"><span className="inline-block w-4 border-t-2 border-dashed border-accent-ink" />Previsto</span>
          <span className="inline-flex items-center gap-1.5"><span className="inline-block w-4 h-2.5 bg-accent-soft" />Faixa provável</span>
        </div>
        <div className="mt-3"><NotaFonte fonte={p.fonte} extra={<p>Método: {p.metodo}</p>} /></div>
      </div>
    </Secao>
  )
}

function agrupar<T extends { modulo: string }>(xs: T[]) {
  const o: Record<string, T[]> = {}
  xs.forEach((x) => (o[x.modulo] ??= []).push(x))
  return o
}
