import { useState } from 'react'
import { Estado, GraficoBarras, GraficoSerie, Kpi, NotaFonte, Pagina, Secao, useDados } from '../componentes/ui'
import { fmt, Fonte, Indicador } from '../servicos/api'

type Dados = {
  indicadores: Indicador[]; agravos: { agravo: string; serie: { ano: number; valor: number }[] }[]
  peconhentos_por_tipo: { tipo: string; total: number }[]; malaria_amapa: { municipio: string; casos: number }[]
  nascimentos_previsao: { ano: number; valor: number; min: number; max: number; metodo: string; fonte: Fonte }; fontes: Fonte[]
}

export default function Vigilancia() {
  const { dados, erro } = useDados<Dados>('/m/m1/vigilancia')
  const [agravo, setAgravo] = useState(0)
  if (!dados) return <Pagina titulo="Vigilância em saúde"><Estado erro={erro} carregando /></Pagina>
  const vac = dados.indicadores.filter((i) => i.codigo.startsWith('VAC_'))
  const outros = dados.indicadores.filter((i) => !i.codigo.startsWith('VAC_'))
  const ag = dados.agravos[agravo]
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

      <Secao titulo="Doenças e agravos notificados" descricao="Casos notificados no SINAN por ano de notificação.">
        <div className="card p-5">
          <label htmlFor="agravo" className="rotulo block mb-1">Agravo</label>
          <select id="agravo" className="campo mb-4" value={agravo} onChange={(e) => setAgravo(Number(e.target.value))}>
            {dados.agravos.map((a, k) => <option key={a.agravo} value={k}>{a.agravo}</option>)}
          </select>
          <GraficoSerie rotulo={`Casos de ${ag.agravo} por ano`} series={[{ nome: ag.agravo, pontos: ag.serie.map((p) => ({ periodo: String(p.ano), valor: p.valor })) }]} altura={220} />
          <div className="mt-2">{dados.fontes.slice(0, 1).map((f, k) => <NotaFonte key={k} fonte={f} />)}</div>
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
