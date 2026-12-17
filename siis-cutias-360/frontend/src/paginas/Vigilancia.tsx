import { useState } from 'react'
import { CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ANIM, AoAparecer, Estado, GraficoBarras, GraficoSerie, Kpi, NotaFonte, Pagina, Rolavel, Secao, useDados } from '../componentes/ui'
import { fmt, Fonte, Indicador } from '../servicos/api'

type Dados = {
  indicadores: Indicador[]; agravos: { agravo: string; serie: { ano: number; valor: number }[] }[]
  peconhentos_por_tipo: { tipo: string; total: number }[]; malaria_amapa: { municipio: string; casos: number }[]
  nascimentos_previsao: { ano: number; valor: number; min: number; max: number; metodo: string; fonte: Fonte }; fontes: Fonte[]
  diagrama: { ano_avaliado: number; metodo: string; agravos: Agravo[] }
}
type PontoD = { ano: number; valor: number | null; parcial: boolean; media: number | null; limite: number | null; fora: boolean | null; anos_na_base: number }
type Agravo = {
  agravo: string; fonte: Fonte; nota?: string; pontos: PontoD[]; ultimo: PontoD | null; situacao: string
  anos_fora: { ano: number; valor: number; limite: number }[]
}

const SITUACAO: Record<string, string> = { 'acima do esperado': 'text-bad bg-bad-soft', 'dentro do esperado': 'text-ink-2 bg-sunken', 'sem base': 'text-ink-3 bg-sunken', 'sem dado': 'text-ink-3 bg-sunken' }

function PontoAgravo(props: any) {
  const { cx, cy, payload } = props
  if (cx === undefined || cy === undefined || payload.valor === null) return null
  if (payload.parcial) return <circle cx={cx} cy={cy} r={3.5} fill="var(--color-surface)" stroke="var(--color-accent-ink)" strokeWidth={1.5} />
  return payload.fora
    ? <g><circle className="pulso-fora" cx={cx} cy={cy} r={5} fill="none" stroke="var(--color-bad)" strokeWidth={2} /><circle cx={cx} cy={cy} r={5} fill="var(--color-bad)" stroke="var(--color-surface)" strokeWidth={2} /></g>
    : <circle cx={cx} cy={cy} r={2.5} fill="var(--color-accent-ink)" />
}

function Diagrama({ a }: { a: Agravo }) {
  const dados = a.pontos.filter((p) => p.ano >= 2015)
  const texto = (p: PontoD) => `${p.ano}${p.parcial ? ' (parcial, não avaliado)' : ''}: ${fmt(p.valor)} casos` + (p.limite !== null ? `, limite ${fmt(p.limite, 1)}` : '')
  return (
    <figure>
      <div role="img" aria-label={`Diagrama de controle de ${a.agravo}. ${dados.filter((p) => p.valor !== null).map(texto).join('; ')}`}>
        <AoAparecer altura={240}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={dados} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="ano" tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={{ stroke: 'var(--color-line-strong)' }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={false} width={36} />
            <Tooltip
              formatter={(v: any, n: any) => [v === null ? '–' : fmt(v, n === 'Casos' ? 0 : 1), n]}
              labelFormatter={(l, p: any) => { const x = p?.[0]?.payload; return `${l}${x?.parcial ? ' · ano em curso, parcial' : x?.fora ? ' · acima do limite' : ''}` }}
              contentStyle={{ borderRadius: 8, border: 'none', boxShadow: 'var(--shadow-pop)', fontSize: 13 }} itemStyle={{ color: 'var(--color-ink)' }} />
            <Line type="step" dataKey="limite" name="Limite" stroke="var(--color-bad)" strokeDasharray="4 3" strokeWidth={1.5} dot={false} connectNulls={false} isAnimationActive={false} className="linha-ref" />
            <Line type="step" dataKey="media" name="Média da base" stroke="var(--color-ink-3)" strokeDasharray="2 3" strokeWidth={1} dot={false} connectNulls={false} isAnimationActive={false} className="linha-ref" />
            <Line type="linear" dataKey="valor" name="Casos" stroke="var(--color-accent-ink)" strokeWidth={2} dot={<PontoAgravo />} activeDot={{ r: 5 }} connectNulls={false} {...ANIM} />
          </ComposedChart>
        </ResponsiveContainer>
        </AoAparecer>
      </div>
      <figcaption className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-caption text-ink-2">
        <span className="inline-flex items-center gap-1.5"><span className="inline-block w-3 h-0.5 bg-accent-ink" />Casos notificados</span>
        <span className="inline-flex items-center gap-1.5"><span className="inline-block w-3 border-t-2 border-dashed border-bad" />Limite do ano (calculado com os anos anteriores)</span>
        <span className="inline-flex items-center gap-1.5"><span className="inline-block w-2.5 h-2.5 rounded-full bg-bad" />Acima do limite</span>
        <span className="inline-flex items-center gap-1.5"><span className="inline-block w-2.5 h-2.5 rounded-full border-[1.5px] border-accent-ink" />Ano em curso (parcial)</span>
      </figcaption>
    </figure>
  )
}

export default function Vigilancia() {
  const { dados, erro } = useDados<Dados>('/m/m1/vigilancia')
  const [agravo, setAgravo] = useState(0)
  if (!dados) return <Pagina titulo="Vigilância em saúde"><Estado erro={erro} carregando /></Pagina>
  const vac = dados.indicadores.filter((i) => i.codigo.startsWith('VAC_'))
  const outros = dados.indicadores.filter((i) => !i.codigo.startsWith('VAC_'))
  const ag = dados.diagrama.agravos[agravo]
  const n = dados.nascimentos_previsao
  return (
    <Pagina titulo="Vigilância em saúde" intro="Vacinação, nascimentos, óbitos e doenças de notificação, com dados oficiais do DATASUS. Vacinação por município só é publicada abertamente até 2022.">
      <Secao titulo="Vacinação" descricao="Meta do Programa Nacional de Imunizações: 95% (BCG: 90%).">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,230px),1fr))] grade-kpi">{vac.map((i) => <Kpi key={i.codigo} i={i} />)}</div>
        <div className="card p-5 mt-4">
          <GraficoSerie rotulo="Cobertura vacinal por ano e vacina" unidade="%" meta={95} series={vac.map((i) => ({ nome: i.nome.replace('Cobertura vacinal – ', ''), pontos: i.serie }))} />
        </div>
      </Secao>

      <Secao titulo="Nascimentos, óbitos e acidentes">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,230px),1fr))] grade-kpi">{outros.map((i) => <Kpi key={i.codigo} i={i} />)}</div>
      </Secao>

      <Secao titulo="Nascimentos esperados" descricao="Ajuda a planejar pré-natal, vacinas e leitos de parto.">
        <div className="card p-5 max-w-2xl">
          <p>Em {n.ano}, o esperado é entre <strong className="num font-semibold">{fmt(n.min)}</strong> e <strong className="num font-semibold">{fmt(n.max)}</strong> nascimentos de mães de Cutias (valor central: <span className="num">{fmt(n.valor)}</span>).</p>
          <div className="mt-3"><NotaFonte fonte={n.fonte} extra={<p>Método: {n.metodo}</p>} /></div>
        </div>
      </Secao>

      <Secao titulo="Doenças e agravos: diagrama de controle" descricao={<>{dados.diagrama.metodo} Dados reais do SINAN e do SIVEP-Malária.</>}>
        <Rolavel rotulo="Situação dos agravos">
          <table className="tabela">
            <thead><tr><th>Agravo</th><th className="text-end">Último ano fechado</th><th className="text-end">Casos</th><th className="text-end">Limite</th><th>Situação</th><th>Anos que passaram do limite</th></tr></thead>
            <tbody>{dados.diagrama.agravos.map((a, k) => (
              <tr key={a.agravo}>
                <td><button type="button" className={`text-start font-medium underline-offset-2 hover:underline ${k === agravo ? 'text-accent-ink' : ''}`} aria-pressed={k === agravo} onClick={() => setAgravo(k)}>{a.agravo}</button></td>
                <td className="num text-end">{a.ultimo?.ano ?? '–'}</td>
                <td className="num text-end">{fmt(a.ultimo?.valor)}</td>
                <td className="num text-end">{a.ultimo?.limite !== null && a.ultimo?.limite !== undefined ? fmt(a.ultimo.limite, 1) : '–'}</td>
                <td><span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${SITUACAO[a.situacao] ?? ''}`}>{a.situacao[0].toUpperCase() + a.situacao.slice(1)}</span></td>
                <td className="text-caption">{a.anos_fora.length ? a.anos_fora.map((x) => `${x.ano}: ${fmt(x.valor)} (limite ${fmt(x.limite, 1)})`).join('; ') : <span className="text-ink-3">Nenhum</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
        <div className="card p-5 mt-4">
          <div className="flex flex-wrap items-end justify-between gap-3 mb-3">
            <h3 className="font-semibold">{ag.agravo}</h3>
            <div>
              <label htmlFor="agravo" className="sr-only">Agravo</label>
              <select id="agravo" className="campo" value={agravo} onChange={(e) => setAgravo(Number(e.target.value))}>
                {dados.diagrama.agravos.map((a, k) => <option key={a.agravo} value={k}>{a.agravo}</option>)}
              </select>
            </div>
          </div>
          <Diagrama key={ag.agravo} a={ag} />
          {ag.nota && <p className="text-caption text-ink-2 mt-2">{ag.nota}</p>}
          <div className="mt-2"><NotaFonte fonte={ag.fonte} /></div>
        </div>
      </Secao>

      <div className="grid lg:grid-cols-2 gap-6">
        <Secao titulo="Acidentes com animais peçonhentos" descricao="Total de notificações desde 2015, por tipo de animal.">
          <div className="card p-5"><GraficoBarras dados={dados.peconhentos_por_tipo} chave="tipo" valor="total" rotulo="Acidentes por tipo de animal" altura={220} /></div>
        </Secao>
        <Secao titulo="Malária no Amapá" descricao="Casos autóctones por município, último ano disponível. Cutias tem poucos casos: o risco vem dos vizinhos.">
          <div className="card p-5"><GraficoBarras dados={dados.malaria_amapa.slice(0, 10)} chave="municipio" valor="casos" rotulo="Casos de malária por município do Amapá" altura={300} /></div>
        </Secao>
      </div>
      <div className="space-y-1">{dados.fontes.map((f, k) => <NotaFonte key={k} fonte={f} />)}</div>
    </Pagina>
  )
}
