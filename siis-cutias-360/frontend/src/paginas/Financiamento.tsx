import { useMemo, useState } from 'react'
import { Estado, GraficoSerie, Kpi, NotaFonte, Pagina, Secao, SeloDemo, useDados } from '../componentes/ui'
import { fmt, Fonte, Indicador, moeda } from '../servicos/api'

type Faixa = { nome: string; nota_min: number; fator: number }
type Dados = {
  indicadores: Indicador[]; classificacao: Indicador; isf: { quadrimestre: string; isf: number }[]; fns_aps: Indicador
  pagamentos_parcela: { parcela: string; valor: number }[]; equipes: { ine: string; tipo: string; nome: string }[]
  cadastro_equipes: any[]; fonte_pagamentos: Fonte
  parametros: { situacao: string; norma: string; componentes: { codigo: string; nome: string; descricao: string; valor_oficial: string }[]; valores_mensais_demo: Record<string, Record<string, number>>; faixas_qualidade_demo: Faixa[] }
}

function tipoEquipe(t: string) {
  const x = t.toLowerCase()
  return x.includes('multi') ? 'eMulti' : x.includes('sb') || x.includes('bucal') ? 'eSB' : 'eSF'
}

export default function Financiamento() {
  const { dados, erro } = useDados<Dados>('/m/m2/financiamento')
  if (!dados) return <Pagina titulo="Financiamento da Atenção Primária"><Estado erro={erro} carregando /></Pagina>
  return (
    <Pagina titulo="Financiamento da Atenção Primária" intro="Quanto o Ministério da Saúde repassa para a Atenção Primária de Cutias e quais indicadores mexem nesse valor.">
      <Secao titulo="Repasses">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] grade-kpi">
          <Kpi i={dados.fns_aps} />
          <Kpi i={dados.classificacao} compacto />
        </div>
        <div className="card p-5 mt-4">
          <p className="font-medium mb-3">Valor pago por parcela mensal (Atenção Primária)</p>
          <GraficoSerie rotulo="Valor pago por parcela mensal" unidade="R$" series={[{ nome: 'Parcela', pontos: dados.pagamentos_parcela.map((p) => ({ periodo: p.parcela, valor: p.valor })) }]} altura={220} />
          <div className="mt-2"><NotaFonte fonte={dados.fonte_pagamentos} /></div>
        </div>
      </Secao>

      <Secao titulo="Indicadores de qualidade" descricao="Últimos resultados publicados no SISAB (modelo Previne Brasil, encerrado em 2024). As metas do novo modelo de cofinanciamento ainda precisam ser conferidas na norma.">
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] grade-kpi">{dados.indicadores.map((i) => <Kpi key={i.codigo} i={i} />)}</div>
      </Secao>

      <Simulador d={dados} />
    </Pagina>
  )
}

function Simulador({ d }: { d: Dados }) {
  const p = d.parametros
  const inds = d.indicadores.filter((i) => typeof i.atual.valor === 'number' && typeof i.meta.valor === 'number')
  const [alvo, setAlvo] = useState<Record<string, number>>(() => Object.fromEntries(inds.map((i) => [i.codigo, Math.round(i.atual.valor as number)])))
  const contagem = useMemo(() => {
    const c: Record<string, number> = { eSF: 0, eSB: 0, eMulti: 0 }
    d.equipes.forEach((e) => (c[tipoEquipe(e.tipo)] += 1))
    return c
  }, [d.equipes])
  const nota = (vals: Record<string, number>) => inds.reduce((s, i) => s + Math.min(vals[i.codigo] / (i.meta.valor as number), 1), 0) / inds.length * 100
  const faixa = (n: number) => [...p.faixas_qualidade_demo].sort((a, b) => b.nota_min - a.nota_min).find((f) => n >= f.nota_min)!
  const teto = Object.entries(contagem).reduce((s, [t, n]) => s + n * (p.valores_mensais_demo[t]?.QUALIDADE ?? 0), 0)
  const atualN = nota(Object.fromEntries(inds.map((i) => [i.codigo, i.atual.valor as number])))
  const simN = nota(alvo)
  const fa = faixa(atualN), fs = faixa(simN)
  const dif = (fs.fator - fa.fator) * teto
  return (
    <Secao titulo="Simulador: quanto vale melhorar os indicadores" descricao="Mova os indicadores e veja o efeito no componente de qualidade. Os valores em reais e as faixas são fictícios, só para demonstrar o cálculo; o responsável técnico preenche os valores oficiais na planilha de parâmetros." acoes={<SeloDemo texto="Valores fictícios" />}>
      <div className="card p-5 demo-borda grid lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] gap-6">
        <div className="space-y-4">
          {inds.map((i) => (
            <div key={i.codigo}>
              <div className="flex justify-between gap-3">
                <label htmlFor={'s' + i.codigo} className="min-w-0">{i.nome}</label>
                <span className="num whitespace-nowrap"><span className="font-semibold">{alvo[i.codigo]}%</span> <span className="text-ink-3 text-caption">hoje {fmt(i.atual.valor, 0)}%, meta {fmt(i.meta.valor as number)}%</span></span>
              </div>
              <input id={'s' + i.codigo} type="range" min={0} max={100} value={alvo[i.codigo]} onChange={(e) => setAlvo({ ...alvo, [i.codigo]: Number(e.target.value) })} className="w-full accent-[var(--color-accent)] h-8" />
            </div>
          ))}
          <button className="btn" onClick={() => setAlvo(Object.fromEntries(inds.map((i) => [i.codigo, i.meta.valor as number])))}>Simular todas as metas atingidas</button>
        </div>
        <div className="space-y-4 lg:border-s lg:border-line lg:ps-6">
          <dl className="grid grid-cols-2 gap-4">
            <div><dt className="text-caption text-ink-3">Nota hoje</dt><dd className="num text-[1.375rem] font-semibold">{fmt(atualN, 0)}</dd><dd className="text-ink-2">{fa.nome}</dd></div>
            <div><dt className="text-caption text-ink-3">Nota simulada</dt><dd className="num text-[1.375rem] font-semibold">{fmt(simN, 0)}</dd><dd className="text-ink-2">{fs.nome}</dd></div>
          </dl>
          <div className="rounded-lg bg-sunken p-4">
            <p className="text-caption text-ink-3">Diferença no componente de qualidade</p>
            <p className={`num text-figure font-semibold ${dif > 0 ? 'text-good' : dif < 0 ? 'text-bad' : ''}`}>{dif > 0 ? '+' : ''}{moeda(dif)}<span className="text-caption font-normal text-ink-3"> por mês</span></p>
            <p className="num text-ink-2">{dif > 0 ? '+' : ''}{moeda(dif * 12)} por ano</p>
          </div>
          <p className="text-caption text-ink-3">Equipes consideradas (CNES): {contagem.eSF} eSF, {contagem.eSB} eSB, {contagem.eMulti} eMulti. Nota = média do alcance de cada meta. Base normativa: {p.norma}. Situação dos parâmetros: a conferir na norma.</p>
        </div>
      </div>
    </Secao>
  )
}
