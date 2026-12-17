import { Estado, GraficoSerie, Kpi, NotaFonte, Pagina, Rolavel, Secao, useDados } from '../componentes/ui'
import { data, fmt, Fonte, Indicador, Ponto } from '../servicos/api'

type Dados = {
  asps: Indicador; projecao_asps: { ano: number; acumulado_5bim: number; projecao: number; min: number; max: number; minimo_legal: number; anos_usados: number; metodo: string; fonte: Fonte }
  fns_total: Indicador; fns_grupos: { grupo: string; serie: Ponto[] }[]
  instrumentos: { instrumento: string; exercicio: string; fase: string; situacao: string }[]
  vencidos: { instrumento: string; exercicio: string; fase: string; situacao: string; prazo: string }[]
  prazos: { instrumento: string; descricao: string; data_limite: string }[]; fontes: Fonte[]
}

export default function Planejamento() {
  const { dados, erro } = useDados<Dados>('/m/m6/planejamento')
  if (!dados) return <Pagina titulo="Planejamento e prestação de contas"><Estado erro={erro} carregando /></Pagina>
  const p = dados.projecao_asps
  const escala = (v: number) => ((v - 12) / (18 - 12)) * 100
  return (
    <Pagina titulo="Planejamento e prestação de contas" intro="Aplicação mínima em saúde, repasses federais e a situação dos relatórios que a lei exige (RDQA, RAG, PAS, PMS).">
      <Secao titulo="Aplicação de recursos próprios em saúde" descricao="A Lei Complementar 141/2012 exige pelo menos 15% da receita de impostos.">
        <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] gap-4">
          <Kpi i={dados.asps} compacto />
          <div className="card p-5">
            <p className="font-medium">Projeção para o fechamento de {p.ano}</p>
            <p className="text-ink-2 mt-1">Até o 5º bimestre: <span className="num font-semibold text-ink">{fmt(p.acumulado_5bim, 2)}%</span>. Em anos anteriores, o percentual caiu no último bimestre; aplicando essa queda, o ano deve fechar em <span className="num font-semibold text-ink">{fmt(p.projecao, 1)}%</span>, entre {fmt(p.min, 1)}% e {fmt(p.max, 1)}%.</p>
            <div className="mt-5 mb-2 relative h-10" role="img" aria-label={`Faixa provável de ${fmt(p.min, 1)}% a ${fmt(p.max, 1)}%, mínimo legal de 15%`}>
              <div className="absolute inset-x-0 top-4 h-2 rounded-full bg-sunken" />
              <div className="absolute top-4 h-2 rounded-full bg-accent-line" style={{ left: `${escala(p.min)}%`, width: `${escala(p.max) - escala(p.min)}%` }} />
              <div className="absolute top-2 h-6 w-0.5 bg-ink" style={{ left: `${escala(p.projecao)}%` }} />
              <div className="absolute top-0 h-10 border-s-2 border-dashed border-bad" style={{ left: `${escala(p.minimo_legal)}%` }} />
              <span className="absolute -top-5 text-caption text-bad -translate-x-1/2" style={{ left: `${escala(p.minimo_legal)}%` }}>mínimo 15%</span>
            </div>
            <div className="flex justify-between text-caption text-ink-3 num"><span>12%</span><span>18%</span></div>
            <p className="text-caption text-ink-3 mt-3">Calculado com {p.anos_usados} anos de histórico do SIOPS. {p.metodo}.</p>
            <div className="mt-2"><NotaFonte fonte={p.fonte} /></div>
          </div>
        </div>
      </Secao>

      <Secao titulo="Relatórios de gestão com prazo vencido" descricao="Situação no DigiSUS Gestor. Prazos: 1º RDQA até 31/05, 2º até 30/09, 3º até 28/02 do ano seguinte; RAG até 30/03.">
        <Rolavel rotulo="Instrumentos vencidos">
          <table className="tabela">
            <thead><tr><th>Instrumento</th><th>Exercício</th><th>Situação no DigiSUS</th><th>Prazo</th></tr></thead>
            <tbody>{dados.vencidos.map((v, k) => <tr key={k}><td className="font-medium">{v.instrumento}</td><td className="num">{v.exercicio}</td><td className="text-bad">{v.situacao}</td><td className="num">{data(v.prazo)}</td></tr>)}</tbody>
          </table>
        </Rolavel>
      </Secao>

      <Secao titulo="Próximos prazos">
        <ul className="card divide-y divide-line">
          {dados.prazos.map((x, k) => <li key={k} className="flex flex-wrap justify-between gap-2 px-4 py-3"><span>{x.descricao}</span><span className="num text-ink-2">{data(x.data_limite)}</span></li>)}
        </ul>
      </Secao>

      <Secao titulo="Repasses federais por bloco" descricao="Fundo Nacional de Saúde, valores anuais. 2026 vai até 17/12.">
        <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] gap-4">
          <Kpi i={dados.fns_total} compacto />
          <div className="card p-5"><GraficoSerie rotulo="Repasses por bloco e ano" unidade="R$" series={dados.fns_grupos.slice(0, 4).map((g) => ({ nome: g.grupo, pontos: g.serie }))} /></div>
        </div>
      </Secao>
      <div className="space-y-1">{dados.fontes.map((f, k) => <NotaFonte key={k} fonte={f} />)}</div>
    </Pagina>
  )
}
