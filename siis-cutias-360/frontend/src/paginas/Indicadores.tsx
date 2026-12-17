import { useSearchParams } from 'react-router-dom'
import { useState } from 'react'
import { Estado, GraficoSerie, NotaFonte, Pagina, Secao, Semaforo, useDados } from '../componentes/ui'
import { Indicador, valorIndicador } from '../servicos/api'

const SITUACAO: Record<string, string> = { oficial: 'Meta oficial', referencia_local: 'Referência definida pelo município', CONFERIR_NORMA: 'A conferir na norma vigente' }
const POLARIDADE: Record<string, string> = { maior_melhor: 'Quanto maior, melhor', menor_melhor: 'Quanto menor, melhor', faixa: 'Bom quando fica dentro da faixa' }

export default function Indicadores() {
  const [q, setQ] = useSearchParams()
  const c = q.get('c')
  return c ? <Ficha codigo={c} voltar={() => setQ({})} /> : <Catalogo abrir={(x) => setQ({ c: x })} />
}

function Catalogo({ abrir }: { abrir: (c: string) => void }) {
  const { dados, erro } = useDados<Indicador[]>('/indicadores')
  const [busca, setBusca] = useState('')
  if (!dados) return <Pagina titulo="Fichas de indicadores"><Estado erro={erro} carregando /></Pagina>
  const f = dados.filter((i) => !busca || (i.nome + i.codigo).toLowerCase().includes(busca.toLowerCase()))
  const grupos = Array.from(new Set(f.map((i) => i.dimensao)))
  return (
    <Pagina titulo="Fichas de indicadores" intro="Cada número do SIIS tem uma única fórmula, escrita numa ficha que pode ser conferida e ajustada sem mexer no programa.">
      <div className="max-w-sm">
        <label htmlFor="bi" className="rotulo block mb-1">Buscar indicador</label>
        <input id="bi" type="search" className="campo w-full" value={busca} onChange={(e) => setBusca(e.target.value)} autoComplete="off" />
      </div>
      {grupos.map((g) => (
        <Secao key={g} titulo={g}>
          <ul className="card divide-y divide-line">{f.filter((i) => i.dimensao === g).map((i) => (
            <li key={i.codigo}>
              <button onClick={() => abrir(i.codigo)} className="w-full text-start flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 hover:bg-hover">
                <span className="min-w-0 flex-1"><span className="font-medium">{i.nome}</span><br /><span className="text-caption text-ink-3">{i.codigo}, módulo {i.modulo}</span></span>
                <span className="num font-semibold">{valorIndicador(i)}</span>
                <Semaforo s={i.semaforo} />
              </button>
            </li>
          ))}</ul>
        </Secao>
      ))}
    </Pagina>
  )
}

function Ficha({ codigo, voltar }: { codigo: string; voltar: () => void }) {
  const { dados: i, erro } = useDados<Indicador & { ficha_completa: any }>('/indicadores/' + codigo)
  if (!i) return <Pagina titulo="Ficha do indicador"><Estado erro={erro} carregando /></Pagina>
  const fc = i.ficha_completa || {}
  const meta = i.meta.valor
  return (
    <Pagina titulo={i.nome} intro={i.explicacao} acoes={<button className="btn" onClick={voltar}>Voltar às fichas</button>}>
      <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)] gap-4">
        <div className="card p-5 space-y-3"><dl className="space-y-3">
          <div><dt className="rotulo">Valor atual</dt><dd className="num text-figure font-semibold">{valorIndicador(i)} <span className="text-caption font-normal text-ink-3">{String(i.atual.periodo)}</span></dd><dd className="mt-1"><Semaforo s={i.semaforo} /></dd></div>
          <div><dt className="rotulo">Fórmula</dt><dd>{i.formula}</dd></div>
          <div><dt className="rotulo">Meta</dt><dd>{meta === null || meta === undefined ? 'Sem meta definida' : Array.isArray(meta) ? `Entre ${meta[0]} e ${meta[1]}` : `${meta}${i.unidade === '%' ? '%' : ''}`}{i.meta.situacao && <><br /><span className="text-ink-2">{SITUACAO[i.meta.situacao] ?? i.meta.situacao}</span></>}</dd>{i.meta.origem && <dd className="text-caption text-ink-3">{i.meta.origem}</dd>}</div>
          <div><dt className="rotulo">Leitura</dt><dd>{POLARIDADE[i.polaridade] ?? i.polaridade}</dd></div>
          <div><dt className="rotulo">Periodicidade</dt><dd>{fc.periodicidade ?? '–'}</dd></div>
          <div><dt className="rotulo">Código e ficha</dt><dd className="[overflow-wrap:anywhere]"><code className="text-caption">{i.codigo}</code><br /><code className="text-caption">{i.ficha}</code></dd></div>
        </dl><NotaFonte fonte={i.fonte} /></div>
        <div className="card p-5">
          <p className="font-medium mb-3">Série histórica</p>
          {i.serie.length > 1 && typeof i.serie[0].valor === 'number'
            ? <GraficoSerie rotulo={`Série histórica de ${i.nome}`} unidade={i.unidade} meta={typeof meta === 'number' ? meta : null} series={[{ nome: i.nome, pontos: i.serie }]} altura={280} />
            : <p className="text-ink-3">Este indicador não tem série numérica.</p>}
          {i.serie.some((p) => p.parcial) && <p className="text-caption text-ink-3 mt-2">O último ano ainda está em andamento e não entra na comparação com o ano anterior.</p>}
        </div>
      </div>
    </Pagina>
  )
}
